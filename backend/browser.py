"""Ponte entre o frontend e o núcleo numérico quando o Python roda no navegador (Pyodide).

Recebe e devolve JSON com o mesmo formato de /analyze, /search e /search/auto da API FastAPI,
sem depender de FastAPI ou Pydantic. As validações ficam nas dataclasses de models.py.
"""

from __future__ import annotations

import json
from dataclasses import fields
from typing import Any, Optional

from backend.geometry import drawdown_pore_pressure
from backend.models import (
    AutoSearchConfig,
    BedrockParams,
    DirectionParams,
    EllipsoidSurface,
    GridParams,
    GridSearchConfig,
    GridSearchResult,
    PlanShape,
    PorePressureParams,
    SlopeParams,
    SoilLayer,
    SoilParams,
    SphereSurface,
    SurchargeParams,
    TensionCrackParams,
)
from backend.search import auto_search_critical_surface, grid_search_critical_surface
from backend.solver import OBLIQUE_CRITICAL_KH, Bishop3DError, solve_bishop_3d, solve_bishop_3d_ellipsoid, solve_critical_kh
from backend.spencer import validate_method

_ANALYZE_OPTIONS = ("fs_init", "tol", "max_iter", "m_alpha_min", "damping", "auto_damping")
_SEARCH_OPTIONS = ("fs_init", "tol", "max_iter")


def _build(cls: type, data: dict, **required: Any) -> Any:
    """Cria a dataclass ignorando campos extras e nulos. `required` entra mesmo se for nulo."""
    names = {f.name for f in fields(cls)}
    return cls(**{k: v for k, v in data.items() if k in names and v is not None} | required)


def _points(data: dict, name: str) -> dict:
    """Cópia de `data` com a lista de pontos `name` como tuplas."""
    points = data.get(name)
    return {**data, name: None if points is None else tuple(tuple(p) for p in points)}


def _options(req: dict, names: tuple) -> dict:
    return {k: req[k] for k in names if req.get(k) is not None}


def _layer(data: dict) -> SoilLayer:
    """Camada com topo horizontal (z_top) ou por pontos (top_profile)."""
    return _build(SoilLayer, _points(data, "top_profile"), z_top=data.get("z_top"))


def _common(req: dict) -> dict:
    layers = [_layer(lyr) for lyr in req.get("layers") or []]
    plan = req["slope"].get("plan")
    slope = _build(
        SlopeParams,
        _points(req["slope"], "profile"),
        plan=_build(PlanShape, plan, shape=plan.get("shape")) if plan else None,
    )
    pore: Optional[PorePressureParams] = None
    if (req.get("pore_pressure") or {}).get("mode") == "drawdown":
        data = req["pore_pressure"]
        pore = drawdown_pore_pressure(
            slope, data.get("z_water"), data.get("z_drawdown"), data.get("gamma_water", 9.81)
        )
    elif req.get("pore_pressure"):
        data = dict(req["pore_pressure"])
        if data.get("water_profile"):
            data["water_profile"] = tuple(tuple(p) for p in data["water_profile"])
        pore = _build(PorePressureParams, data)
    return {
        "slope": slope,
        "soil": _build(SoilParams, req["soil"]),
        "layers": layers or None,
        "pore_pressure": pore,
        "kh": 0.0 if req.get("kh") is None else req["kh"],
        "kv": 0.0 if req.get("kv") is None else req["kv"],
        "surcharge": _build(SurchargeParams, req["surcharge"]) if req.get("surcharge") else None,
        "bedrock": _build(BedrockParams, _points(req["bedrock"], "top_profile")) if req.get("bedrock") else None,
        "crack": None if req.get("tension_crack") is None else _build(TensionCrackParams, req["tension_crack"]),
        "direction": DirectionParams(req.get("kh_angle_deg") or 0.0, bool(req.get("sliding_direction", False))),
        "method": req.get("method") or "bishop",
    }


def _grid(req: dict, default: GridParams) -> GridParams:
    data = req.get("grid")
    if not data:
        return default
    for name in ("nx", "ny", "refine_subdiv"):
        if name in data and data[name] != int(data[name]):
            raise ValueError(f"O campo '{name}' da malha deve ser inteiro.")
    ints = {k: int(data[k]) for k in ("nx", "ny", "refine_subdiv") if k in data}
    return _build(GridParams, {**data, **ints})


def analyze(req: dict) -> dict:
    """Equivalente a POST /analyze."""
    kwargs = {
        **_common(req),
        **_options(req, _ANALYZE_OPTIONS),
        "grid": _grid(req, GridParams()),
        "include_didactic": bool(req.get("include_didactic", False)),
    }
    surface = req["surface"]
    if surface.get("type", "sphere") == "sphere":
        if surface.get("radius") is None:
            raise ValueError("Para superfície esférica, o raio é obrigatório.")
        shape = _build(SphereSurface, surface)
        res = solve_bishop_3d(sphere=shape, **kwargs)
    else:
        if any(surface.get(k) is None for k in ("rx", "ry", "rz")):
            raise ValueError("Para superfície elipsoidal, os semieixos rx, ry e rz são obrigatórios.")
        shape = _build(EllipsoidSurface, surface)
        res = solve_bishop_3d_ellipsoid(ellipsoid=shape, **kwargs)

    critical = None
    if req.get("critical_kh"):
        validate_method(kwargs["method"], critical_kh=True)
        if kwargs["direction"] != DirectionParams():
            raise ValueError(OBLIQUE_CRITICAL_KH)
        names = ("slope", "soil", "grid", "layers", "pore_pressure", "surcharge", "bedrock", "crack")
        ratio = 0.0 if req.get("kv_ratio") is None else req["kv_ratio"]
        critical = vars(solve_critical_kh(surface=shape, kv_ratio=ratio, **{k: kwargs[k] for k in names}))

    return {
        "fs": res.fs,
        "converged": res.converged,
        "status": res.status,
        "surface_type": res.surface_type,
        "iterations": res.iterations,
        "total_volume": res.total_volume,
        "total_weight": res.total_weight,
        "n_active_columns": res.n_active_columns,
        "oscillation_detected": res.oscillation_detected,
        "warnings": res.warnings,
        "history": [vars(rec) for rec in res.history],
        "didactic": res.didactic,
        "stages": res.stages,
        "direction_deg": res.direction_deg,
        "method": res.method,
        "fs_bishop": res.fs_bishop,
        "side_force_deg": res.side_force_deg,
        "tension_crack": res.tension_crack,
        "critical_seismic": critical,
    }


def _search_response(res: GridSearchResult) -> dict:
    return {
        "critical": vars(res.critical),
        "n_total": res.n_total,
        "n_valid": res.n_valid,
        "n_discarded": res.n_discarded,
        "candidates": [vars(c) for c in res.candidates],
        "warnings": res.warnings,
        "bounds": res.bounds,
        "straight": vars(res.straight) if res.straight else None,
    }


def search_auto(req: dict) -> dict:
    """Equivalente a POST /search/auto."""
    return _search_response(
        auto_search_critical_surface(
            config=_build(AutoSearchConfig, req.get("search") or {}),
            **_common(req),
            **_options(req, _SEARCH_OPTIONS),
        )
    )


def search(req: dict) -> dict:
    """Equivalente a POST /search."""
    config = GridSearchConfig(
        x0_values=tuple(req["x0_values"]),
        y0_values=tuple(req["y0_values"]),
        z0_values=tuple(req["z0_values"]),
        radius_values=tuple(req["radius_values"]),
        ry_ratio=req.get("ry_ratio", 1.0),
        rz_ratio=req.get("rz_ratio", 1.0),
        surface_type=req.get("surface_type", "sphere"),
    )
    res = grid_search_critical_surface(
        config=config,
        grid=_grid(req, GridParams(nx=20, ny=20)),
        **_common(req),
        **_options(req, _SEARCH_OPTIONS),
    )
    return _search_response(res)


def run_json(kind: str, payload: str) -> str:
    """Ponto de entrada usado pelo Web Worker. Erros de cálculo voltam em {"error": ...}."""
    handlers = {"analyze": analyze, "search": search, "search_auto": search_auto}
    try:
        return json.dumps({"result": handlers[kind](json.loads(payload))})
    except (Bishop3DError, ValueError) as exc:
        return json.dumps({"error": str(exc)})
