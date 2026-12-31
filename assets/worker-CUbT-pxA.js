var i=`"""Geometria analítica do talude simples, superfícies esférica/elipsoidal, camadas e poropressão."""

from __future__ import annotations

import math
from typing import List, Optional, Sequence, Tuple

import numpy as np

from backend.models import (
    ColumnData,
    EllipsoidSurface,
    GridParams,
    PorePressureParams,
    SlopeParams,
    SoilLayer,
    SoilParams,
    SphereSurface,
)


def slope_elevation(x: float, slope: SlopeParams) -> float:
    """Retorna a cota z do terreno em x para um talude simples."""
    tan_beta = math.tan(math.radians(slope.slope_angle_deg))
    x_crest = slope.x_toe + slope.height / tan_beta
    if x <= slope.x_toe:
        return slope.z_base
    if x >= x_crest:
        return slope.z_base + slope.height
    return slope.z_base + (x - slope.x_toe) * tan_beta


def sphere_base_elevation(x: float, y: float, sphere: SphereSurface) -> float | None:
    """Retorna a cota inferior z_s(x, y) da esfera ou None se fora da projeção."""
    dx = x - sphere.x0
    dy = y - sphere.y0
    rem = sphere.radius * sphere.radius - dx * dx - dy * dy
    if rem <= 0.0:
        return None
    return sphere.z0 - math.sqrt(rem)


def ellipsoid_base_elevation(x: float, y: float, ellipsoid: EllipsoidSurface) -> float | None:
    """Retorna a cota inferior z_s(x, y) do elipsoide ou None se fora da projeção."""
    ux = (x - ellipsoid.x0) / ellipsoid.rx
    uy = (y - ellipsoid.y0) / ellipsoid.ry
    rem = 1.0 - ux * ux - uy * uy
    if rem <= 0.0:
        return None
    return ellipsoid.z0 - ellipsoid.rz * math.sqrt(rem)


def water_elevation(x: float, pore_pressure: Optional[PorePressureParams]) -> float | None:
    """Retorna a cota do nível d'água em x (apenas para mode='piezometric')."""
    if pore_pressure is None or pore_pressure.mode != "piezometric":
        return None
    if pore_pressure.water_profile:
        pts = sorted(pore_pressure.water_profile, key=lambda p: p[0])
        if x <= pts[0][0]:
            return pts[0][1]
        if x >= pts[-1][0]:
            return pts[-1][1]
        for (x1, z1), (x2, z2) in zip(pts[:-1], pts[1:]):
            if x1 <= x <= x2:
                if abs(x2 - x1) <= 1e-12:
                    return 0.5 * (z1 + z2)
                t = (x - x1) / (x2 - x1)
                return z1 + t * (z2 - z1)
    return pore_pressure.z_water


def _sorted_layers(soil: SoilParams, layers: Optional[Sequence[SoilLayer]]) -> List[SoilLayer]:
    """Retorna camadas ordenadas do topo para a base (z_top decrescente)."""
    if not layers:
        return [
            SoilLayer(
                name="default",
                z_top=math.inf,
                cohesion=soil.cohesion,
                phi_deg=soil.phi_deg,
                unit_weight=soil.unit_weight,
            )
        ]
    return sorted(layers, key=lambda lyr: lyr.z_top, reverse=True)


def _column_weight_and_base_soil(
    z_base: float,
    z_top: float,
    area_plan: float,
    ordered_layers: List[SoilLayer],
    fallback_soil: SoilParams,
) -> Tuple[float, float, float, str]:
    """Integra o peso da coluna através das camadas e obtém (c', phi', nome) na base."""
    if len(ordered_layers) == 1 and math.isinf(ordered_layers[0].z_top):
        lyr = ordered_layers[0]
        weight = (z_top - z_base) * area_plan * lyr.unit_weight
        return weight, lyr.cohesion, lyr.phi_deg, lyr.name

    weight = 0.0
    n = len(ordered_layers)
    base_layer = ordered_layers[-1]

    for idx, lyr in enumerate(ordered_layers):
        layer_top = lyr.z_top
        layer_bottom = ordered_layers[idx + 1].z_top if idx + 1 < n else -math.inf

        seg_top = min(z_top, layer_top)
        seg_bot = max(z_base, layer_bottom)
        if seg_top > seg_bot:
            weight += (seg_top - seg_bot) * area_plan * lyr.unit_weight

        if layer_bottom <= z_base <= layer_top:
            base_layer = lyr

    # Se z_top estiver acima do topo da primeira camada, completa com fallback_soil
    if z_top > ordered_layers[0].z_top:
        weight += (z_top - ordered_layers[0].z_top) * area_plan * fallback_soil.unit_weight

    return weight, base_layer.cohesion, base_layer.phi_deg, base_layer.name


def _column_pore_pressure(
    x: float,
    z_base: float,
    weight: float,
    area_plan: float,
    pore_pressure: Optional[PorePressureParams],
) -> float:
    """Calcula a poropressão u [kPa] na base da coluna."""
    if pore_pressure is None or pore_pressure.mode == "none":
        return 0.0
    if pore_pressure.mode == "ru":
        return pore_pressure.ru * (weight / area_plan)
    zw = water_elevation(x, pore_pressure)
    if zw is None or zw <= z_base:
        return 0.0
    return pore_pressure.gamma_water * (zw - z_base)


def _eval_ellipsoid_column(
    i: int,
    j: int,
    x: float,
    y: float,
    dx: float,
    dy: float,
    slope: SlopeParams,
    soil: SoilParams,
    ellipsoid: EllipsoidSurface,
    ordered_layers: List[SoilLayer],
    pore_pressure: Optional[PorePressureParams] = None,
    is_refined: bool = False,
) -> ColumnData | None:
    """Avalia uma única coluna prismática vertical para superfície elipsoidal."""
    ux = (x - ellipsoid.x0) / ellipsoid.rx
    uy = (y - ellipsoid.y0) / ellipsoid.ry
    rem = 1.0 - ux * ux - uy * uy
    if rem <= 0.0:
        return None

    uz = math.sqrt(rem)
    z_base = ellipsoid.z0 - ellipsoid.rz * uz
    z_top = slope_elevation(x, slope)
    h = z_top - z_base
    if h <= 0.0:
        return None

    area_plan = dx * dy
    volume = h * area_plan
    weight, cohesion, phi_deg, layer_name = _column_weight_and_base_soil(
        z_base=z_base,
        z_top=z_top,
        area_plan=area_plan,
        ordered_layers=ordered_layers,
        fallback_soil=soil,
    )
    u = _column_pore_pressure(x, z_base, weight, area_plan, pore_pressure)

    # Gradiente de z_base(x, y) = z0 - rz * sqrt(1 - ux^2 - uy^2)
    dz_dx = (ellipsoid.rz / ellipsoid.rx) * (ux / uz)
    dz_dy = (ellipsoid.rz / ellipsoid.ry) * (uy / uz)

    norm = math.sqrt(1.0 + dz_dx * dz_dx + dz_dy * dz_dy)
    cos_theta = 1.0 / norm
    if cos_theta <= 1e-12:
        return None

    base_area = area_plan / cos_theta
    # Direção de escorregamento no plano xz: sin(alpha_x) = dz_dx / sqrt(1 + dz_dx^2)
    sin_alpha_x = dz_dx / math.sqrt(1.0 + dz_dx * dz_dx)
    alpha_x_deg = math.degrees(math.atan(dz_dx))
    alpha_y_deg = math.degrees(math.atan(dz_dy))

    return ColumnData(
        i=i,
        j=j,
        x=x,
        y=y,
        dx=dx,
        dy=dy,
        z_top=z_top,
        z_base=z_base,
        height=h,
        volume=volume,
        weight=weight,
        base_area=base_area,
        alpha_x_deg=alpha_x_deg,
        alpha_y_deg=alpha_y_deg,
        sin_alpha_x=sin_alpha_x,
        cos_theta=cos_theta,
        is_refined=is_refined,
        cohesion=cohesion,
        phi_deg=phi_deg,
        pore_pressure=u,
        layer_name=layer_name,
    )


def _cell_is_partially_cut(
    x_center: float,
    y_center: float,
    dx: float,
    dy: float,
    slope: SlopeParams,
    ellipsoid: EllipsoidSurface,
) -> bool:
    """Verifica se os 4 cantos da célula cruzam a borda da cunha de ruptura."""
    hx = 0.5 * dx
    hy = 0.5 * dy
    active_count = 0
    for sx in (-hx, hx):
        for sy in (-hy, hy):
            cx = x_center + sx
            cy = y_center + sy
            zb = ellipsoid_base_elevation(cx, cy, ellipsoid)
            if zb is not None and (slope_elevation(cx, slope) - zb) > 0.0:
                active_count += 1
    return 0 < active_count < 4


def discretize_ellipsoid(
    slope: SlopeParams,
    soil: SoilParams,
    ellipsoid: EllipsoidSurface,
    grid: GridParams,
    y_half_width: float | None = None,
    layers: Optional[Sequence[SoilLayer]] = None,
    pore_pressure: Optional[PorePressureParams] = None,
) -> Tuple[List[ColumnData], float, float]:
    """Discretiza uma cunha de ruptura elipsoidal em colunas prismáticas verticais."""
    ordered_layers = _sorted_layers(soil, layers)
    x_min = ellipsoid.x0 - ellipsoid.rx
    x_max = ellipsoid.x0 + ellipsoid.rx

    half_y = ellipsoid.ry if y_half_width is None else min(ellipsoid.ry, abs(y_half_width))
    y_min = ellipsoid.y0 - half_y
    y_max = ellipsoid.y0 + half_y

    dx = (x_max - x_min) / grid.nx
    dy = (y_max - y_min) / grid.ny

    columns: List[ColumnData] = []
    total_volume = 0.0
    total_weight = 0.0

    for i in range(grid.nx):
        x = x_min + (i + 0.5) * dx
        for j in range(grid.ny):
            y = y_min + (j + 0.5) * dy

            if grid.refine_border and _cell_is_partially_cut(x, y, dx, dy, slope, ellipsoid):
                n_sub = grid.refine_subdiv
                sub_dx = dx / n_sub
                sub_dy = dy / n_sub
                x0_cell = x - 0.5 * dx
                y0_cell = y - 0.5 * dy
                for si in range(n_sub):
                    sx = x0_cell + (si + 0.5) * sub_dx
                    for sj in range(n_sub):
                        sy = y0_cell + (sj + 0.5) * sub_dy
                        col = _eval_ellipsoid_column(
                            i=i,
                            j=j,
                            x=sx,
                            y=sy,
                            dx=sub_dx,
                            dy=sub_dy,
                            slope=slope,
                            soil=soil,
                            ellipsoid=ellipsoid,
                            ordered_layers=ordered_layers,
                            pore_pressure=pore_pressure,
                            is_refined=True,
                        )
                        if col is not None:
                            columns.append(col)
                            total_volume += col.volume
                            total_weight += col.weight
                continue

            col = _eval_ellipsoid_column(
                i=i,
                j=j,
                x=x,
                y=y,
                dx=dx,
                dy=dy,
                slope=slope,
                soil=soil,
                ellipsoid=ellipsoid,
                ordered_layers=ordered_layers,
                pore_pressure=pore_pressure,
                is_refined=False,
            )
            if col is not None:
                columns.append(col)
                total_volume += col.volume
                total_weight += col.weight

    return columns, total_volume, total_weight


def discretize_sphere(
    slope: SlopeParams,
    soil: SoilParams,
    sphere: SphereSurface,
    grid: GridParams,
    y_half_width: float | None = None,
    layers: Optional[Sequence[SoilLayer]] = None,
    pore_pressure: Optional[PorePressureParams] = None,
) -> Tuple[List[ColumnData], float, float]:
    """Discretiza a cunha de ruptura esférica em colunas prismáticas verticais."""
    return discretize_ellipsoid(
        slope=slope,
        soil=soil,
        ellipsoid=EllipsoidSurface.from_sphere(sphere),
        grid=grid,
        y_half_width=y_half_width,
        layers=layers,
        pore_pressure=pore_pressure,
    )


def discretize_cylinder(
    slope: SlopeParams,
    soil: SoilParams,
    x0: float,
    z0: float,
    radius: float,
    nx: int = 80,
    width_y: float = 1.0,
    layers: Optional[Sequence[SoilLayer]] = None,
    pore_pressure: Optional[PorePressureParams] = None,
) -> Tuple[List[ColumnData], float, float]:
    """Discretiza uma superfície cilíndrica (caso 2D equivalente) para benchmark."""
    ordered_layers = _sorted_layers(soil, layers)
    x_min = x0 - radius
    x_max = x0 + radius
    dx = (x_max - x_min) / nx
    area_plan = dx * width_y

    columns: List[ColumnData] = []
    total_volume = 0.0
    total_weight = 0.0

    for i in range(nx):
        x = x_min + (i + 0.5) * dx
        z_top = slope_elevation(x, slope)
        rx = x - x0
        rem = radius * radius - rx * rx
        if rem <= 0.0:
            continue

        rz = math.sqrt(rem)
        z_base = z0 - rz
        h = z_top - z_base
        if h <= 0.0:
            continue

        volume = h * area_plan
        weight, cohesion, phi_deg, layer_name = _column_weight_and_base_soil(
            z_base=z_base,
            z_top=z_top,
            area_plan=area_plan,
            ordered_layers=ordered_layers,
            fallback_soil=soil,
        )
        u = _column_pore_pressure(x, z_base, weight, area_plan, pore_pressure)

        cos_alpha = rz / radius
        if cos_alpha <= 1e-12:
            continue

        sin_alpha = rx / radius
        base_area = area_plan / cos_alpha
        alpha_x_deg = math.degrees(math.atan(rx / rz))

        col = ColumnData(
            i=i,
            j=0,
            x=x,
            y=0.0,
            dx=dx,
            dy=width_y,
            z_top=z_top,
            z_base=z_base,
            height=h,
            volume=volume,
            weight=weight,
            base_area=base_area,
            alpha_x_deg=alpha_x_deg,
            alpha_y_deg=0.0,
            sin_alpha_x=sin_alpha,
            cos_theta=cos_alpha,
            cohesion=cohesion,
            phi_deg=phi_deg,
            pore_pressure=u,
            layer_name=layer_name,
        )
        columns.append(col)
        total_volume += volume
        total_weight += weight

    return columns, total_volume, total_weight


def reference_wedge_volume_mc(
    slope: SlopeParams,
    sphere: SphereSurface,
    n_samples: int = 200_000,
    seed: int = 42,
) -> float:
    """Estima o volume de referência da cunha por integração numérica de alta resolução."""
    rng = np.random.default_rng(seed)
    r = sphere.radius
    u = rng.uniform(-r, r, n_samples)
    v = rng.uniform(-r, r, n_samples)
    rem = r * r - u * u - v * v
    inside = rem > 0.0
    x = sphere.x0 + u[inside]
    z_base = sphere.z0 - np.sqrt(rem[inside])

    tan_beta = math.tan(math.radians(slope.slope_angle_deg))
    x_crest = slope.x_toe + slope.height / tan_beta
    z_top = np.where(
        x <= slope.x_toe,
        slope.z_base,
        np.where(
            x >= x_crest,
            slope.z_base + slope.height,
            slope.z_base + (x - slope.x_toe) * tan_beta,
        ),
    )
    heights = np.maximum(0.0, z_top - z_base)
    box_area = (2.0 * r) ** 2
    return float(box_area * (heights.sum() / n_samples))
`,t=`"""GeoLEM3D — Núcleo de análise de estabilidade de taludes 3D (Equilíbrio Limite)."""

__version__ = "0.3.0"
`,l=`"""Ponte entre o frontend e o núcleo numérico quando o Python roda no navegador (Pyodide).

Recebe e devolve JSON com o mesmo formato de /analyze e /search da API FastAPI,
sem depender de FastAPI ou Pydantic. As validações ficam nas dataclasses de models.py.
"""

from __future__ import annotations

import json
from dataclasses import fields
from typing import Any, Optional

from backend.models import (
    EllipsoidSurface,
    GridParams,
    GridSearchConfig,
    PorePressureParams,
    SlopeParams,
    SoilLayer,
    SoilParams,
    SphereSurface,
)
from backend.search import grid_search_critical_surface
from backend.solver import Bishop3DError, solve_bishop_3d, solve_bishop_3d_ellipsoid

_ANALYZE_OPTIONS = ("fs_init", "tol", "max_iter", "m_alpha_min", "damping", "auto_damping")
_SEARCH_OPTIONS = ("fs_init", "tol", "max_iter")


def _build(cls: type, data: dict) -> Any:
    """Cria a dataclass ignorando campos extras e campos nulos."""
    names = {f.name for f in fields(cls)}
    return cls(**{k: v for k, v in data.items() if k in names and v is not None})


def _options(req: dict, names: tuple) -> dict:
    return {k: req[k] for k in names if req.get(k) is not None}


def _common(req: dict) -> dict:
    layers = [_build(SoilLayer, lyr) for lyr in req.get("layers") or []]
    pore: Optional[PorePressureParams] = None
    if req.get("pore_pressure"):
        data = dict(req["pore_pressure"])
        if data.get("water_profile"):
            data["water_profile"] = tuple(tuple(p) for p in data["water_profile"])
        pore = _build(PorePressureParams, data)
    return {
        "slope": _build(SlopeParams, req["slope"]),
        "soil": _build(SoilParams, req["soil"]),
        "layers": layers or None,
        "pore_pressure": pore,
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
        res = solve_bishop_3d(sphere=_build(SphereSurface, surface), **kwargs)
    else:
        if any(surface.get(k) is None for k in ("rx", "ry", "rz")):
            raise ValueError("Para superfície elipsoidal, os semieixos rx, ry e rz são obrigatórios.")
        res = solve_bishop_3d_ellipsoid(ellipsoid=_build(EllipsoidSurface, surface), **kwargs)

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
    }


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
    return {
        "critical": vars(res.critical),
        "n_total": res.n_total,
        "n_valid": res.n_valid,
        "n_discarded": res.n_discarded,
        "candidates": [vars(c) for c in res.candidates],
    }


def run_json(kind: str, payload: str) -> str:
    """Ponto de entrada usado pelo Web Worker. Erros de cálculo voltam em {"error": ...}."""
    handlers = {"analyze": analyze, "search": search}
    try:
        return json.dumps({"result": handlers[kind](json.loads(payload))})
    except (Bishop3DError, ValueError) as exc:
        return json.dumps({"error": str(exc)})
`,_=`"""Estruturas de dados da Etapa 3 (GeoLEM3D)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Literal, Optional, Tuple


@dataclass(frozen=True)
class SlopeParams:
    """Geometria analítica de um talude simples (sobe no sentido +x).

    - Para x <= x_toe: patamar inferior com cota z = z_base
    - Para x_toe < x < x_toe + H / tan(beta): face inclinada
    - Para x >= x_toe + H / tan(beta): crista com cota z = z_base + H
    """

    height: float
    slope_angle_deg: float
    x_toe: float = 0.0
    z_base: float = 0.0

    def __post_init__(self) -> None:
        if self.height <= 0:
            raise ValueError("A altura do talude deve ser positiva.")
        if not (0.0 < self.slope_angle_deg < 90.0):
            raise ValueError("O ângulo do talude deve estar entre 0° e 90°.")


@dataclass(frozen=True)
class SoilParams:
    """Parâmetros de resistência (Mohr-Coulomb) e peso específico de solo homogêneo."""

    cohesion: float  # c' [kPa]
    phi_deg: float  # phi' [graus]
    unit_weight: float  # gamma [kN/m³]

    def __post_init__(self) -> None:
        if self.cohesion < 0:
            raise ValueError("A coesão c' não pode ser negativa.")
        if not (0.0 <= self.phi_deg < 90.0):
            raise ValueError("O ângulo de atrito phi' deve estar em [0°, 90°).")
        if self.unit_weight <= 0:
            raise ValueError("O peso específico gamma deve ser positivo.")


@dataclass(frozen=True)
class SoilLayer:
    """Camada horizontal de solo com topo em z_top (estende-se para baixo até a próxima camada)."""

    name: str
    z_top: float
    cohesion: float
    phi_deg: float
    unit_weight: float

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("O nome da camada não pode ser vazio.")
        if self.cohesion < 0:
            raise ValueError(f"A coesão c' da camada '{self.name}' não pode ser negativa.")
        if not (0.0 <= self.phi_deg < 90.0):
            raise ValueError(f"O ângulo de atrito phi' da camada '{self.name}' deve estar em [0°, 90°).")
        if self.unit_weight <= 0:
            raise ValueError(f"O peso específico gamma da camada '{self.name}' deve ser positivo.")


@dataclass(frozen=True)
class PorePressureParams:
    """Definição de poropressão para o método de Bishop 3D.

    Modos suportados:
    - 'none': talude seco (u = 0)
    - 'ru': razão de poropressão constante (u = ru * W / A_planta)
    - 'piezometric': superfície piezométrica horizontal (z_water) ou
      perfil linear por trechos [(x1, zw1), (x2, zw2), ...]
    """

    mode: Literal["none", "ru", "piezometric"] = "none"
    ru: float = 0.0
    z_water: Optional[float] = None
    water_profile: Optional[Tuple[Tuple[float, float], ...]] = None
    gamma_water: float = 9.81

    def __post_init__(self) -> None:
        if self.gamma_water <= 0:
            raise ValueError("gamma_water deve ser positivo.")
        if self.mode == "ru":
            if not (0.0 <= self.ru < 1.0):
                raise ValueError("O coeficiente de poropressão ru deve estar em [0, 1).")
        elif self.mode == "piezometric":
            if self.z_water is None and not self.water_profile:
                raise ValueError(
                    "Para mode='piezometric', informe 'z_water' ou 'water_profile'."
                )
            if self.water_profile is not None and len(self.water_profile) < 2:
                raise ValueError("water_profile deve conter ao menos 2 pontos (x, z_w).")


@dataclass(frozen=True)
class SphereSurface:
    """Superfície de ruptura esférica com centro (x0, y0, z0) e raio R."""

    x0: float
    y0: float
    z0: float
    radius: float

    def __post_init__(self) -> None:
        if self.radius <= 0:
            raise ValueError("O raio da esfera deve ser positivo.")


@dataclass(frozen=True)
class EllipsoidSurface:
    """Superfície de ruptura elipsoidal com centro (x0, y0, z0) e semieixos (rx, ry, rz).

    Quando rx == ry == rz == R, reproduz exatamente SphereSurface(x0, y0, z0, R).
    """

    x0: float
    y0: float
    z0: float
    rx: float
    ry: float
    rz: float

    def __post_init__(self) -> None:
        if self.rx <= 0 or self.ry <= 0 or self.rz <= 0:
            raise ValueError("Os semieixos do elipsoide (rx, ry, rz) devem ser positivos.")

    @classmethod
    def from_sphere(cls, sphere: SphereSurface) -> "EllipsoidSurface":
        """Constrói um elipsoide isotrópico equivalente a uma esfera."""
        return cls(
            x0=sphere.x0,
            y0=sphere.y0,
            z0=sphere.z0,
            rx=sphere.radius,
            ry=sphere.radius,
            rz=sphere.radius,
        )


@dataclass(frozen=True)
class GridParams:
    """Parâmetros da malha regular em planta (x, y) e refino de borda opcional."""

    nx: int = 40
    ny: int = 40
    refine_border: bool = False
    refine_subdiv: int = 2

    def __post_init__(self) -> None:
        if self.nx < 2 or self.ny < 2:
            raise ValueError("A malha deve ter ao menos nx >= 2 e ny >= 2.")
        if self.refine_subdiv < 2:
            raise ValueError("refine_subdiv deve ser >= 2.")


@dataclass
class ColumnData:
    """Dados geométricos e esforços de uma coluna prismática vertical."""

    i: int
    j: int
    x: float
    y: float
    dx: float
    dy: float
    z_top: float
    z_base: float
    height: float
    volume: float
    weight: float
    base_area: float
    alpha_x_deg: float
    alpha_y_deg: float
    sin_alpha_x: float
    cos_theta: float
    m_alpha: float = 0.0
    shear_resistance: float = 0.0
    driving_term: float = 0.0
    is_refined: bool = False
    cohesion: Optional[float] = None
    phi_deg: Optional[float] = None
    pore_pressure: float = 0.0
    layer_name: str = "default"


@dataclass
class IterationRecord:
    """Registro de uma iteração do método de Bishop 3D Simplificado."""

    iteration: int
    fs_prev: float
    fs_new: float
    delta_fs: float
    resisting_sum: float
    driving_sum: float
    min_m_alpha: float
    damping_used: float = 1.0


@dataclass
class Bishop3DResult:
    """Resultado completo da análise Bishop 3D Simplificado."""

    fs: float
    converged: bool
    iterations: int
    total_volume: float
    total_weight: float
    n_active_columns: int
    columns: List[ColumnData] = field(default_factory=list)
    history: List[IterationRecord] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    oscillation_detected: bool = False
    status: str = "converged"
    surface_type: str = "sphere"
    didactic: Optional[dict] = None


@dataclass(frozen=True)
class GridSearchConfig:
    """Configuração da busca em grade (Grid Search) pela superfície crítica."""

    x0_values: Tuple[float, ...]
    y0_values: Tuple[float, ...]
    z0_values: Tuple[float, ...]
    radius_values: Tuple[float, ...]
    ry_ratio: float = 1.0
    rz_ratio: float = 1.0
    surface_type: Literal["sphere", "ellipsoid"] = "sphere"

    def __post_init__(self) -> None:
        if not self.x0_values or not self.y0_values or not self.z0_values or not self.radius_values:
            raise ValueError("As listas de parâmetros da grade não podem ser vazias.")
        if any(r <= 0 for r in self.radius_values):
            raise ValueError("Todos os raios da grade devem ser positivos.")
        if self.ry_ratio <= 0 or self.rz_ratio <= 0:
            raise ValueError("ry_ratio e rz_ratio devem ser positivos.")


@dataclass
class SurfaceCandidateResult:
    """Resumo de uma superfície candidata avaliada no Grid Search."""

    x0: float
    y0: float
    z0: float
    rx: float
    ry: float
    rz: float
    surface_type: str
    fs: float
    converged: bool
    status: str
    iterations: int
    n_active_columns: int
    total_volume: float


@dataclass
class GridSearchResult:
    """Resultado consolidado da busca automática pela superfície crítica."""

    critical: SurfaceCandidateResult
    candidates: List[SurfaceCandidateResult]
    n_total: int
    n_valid: int
    n_discarded: int
    critical_result: Bishop3DResult
`,d=`"""Busca automática da superfície crítica via Grid Search (GeoLEM3D Etapa 3)."""

from __future__ import annotations

from typing import List, Optional, Sequence

from backend.models import (
    Bishop3DResult,
    EllipsoidSurface,
    GridParams,
    GridSearchConfig,
    GridSearchResult,
    PorePressureParams,
    SlopeParams,
    SoilLayer,
    SoilParams,
    SphereSurface,
    SurfaceCandidateResult,
)
from backend.solver import Bishop3DError, solve_bishop_3d, solve_bishop_3d_ellipsoid


def grid_search_critical_surface(
    slope: SlopeParams,
    soil: SoilParams,
    config: GridSearchConfig,
    grid: GridParams = GridParams(nx=20, ny=20),
    layers: Optional[Sequence[SoilLayer]] = None,
    pore_pressure: Optional[PorePressureParams] = None,
    fs_init: float = 1.0,
    tol: float = 1e-4,
    max_iter: int = 100,
    include_didactic_for_critical: bool = False,
) -> GridSearchResult:
    """Executa Grid Search sobre centros (x0, y0, z0) e raios/semieixos para encontrar menor FS."""
    candidates: List[SurfaceCandidateResult] = []
    best_result: Optional[Bishop3DResult] = None
    best_candidate: Optional[SurfaceCandidateResult] = None

    n_total = 0
    n_discarded = 0

    for x0 in config.x0_values:
        for y0 in config.y0_values:
            for z0 in config.z0_values:
                for r in config.radius_values:
                    n_total += 1
                    try:
                        if config.surface_type == "sphere":
                            surface = SphereSurface(x0=x0, y0=y0, z0=z0, radius=r)
                            res = solve_bishop_3d(
                                slope=slope,
                                soil=soil,
                                sphere=surface,
                                grid=grid,
                                fs_init=fs_init,
                                tol=tol,
                                max_iter=max_iter,
                                layers=layers,
                                pore_pressure=pore_pressure,
                                include_didactic=False,
                            )
                            rx, ry, rz = r, r, r
                        else:
                            rx = r
                            ry = r * config.ry_ratio
                            rz = r * config.rz_ratio
                            surface_e = EllipsoidSurface(x0=x0, y0=y0, z0=z0, rx=rx, ry=ry, rz=rz)
                            res = solve_bishop_3d_ellipsoid(
                                slope=slope,
                                soil=soil,
                                ellipsoid=surface_e,
                                grid=grid,
                                fs_init=fs_init,
                                tol=tol,
                                max_iter=max_iter,
                                layers=layers,
                                pore_pressure=pore_pressure,
                                include_didactic=False,
                            )
                    except (Bishop3DError, ValueError):
                        n_discarded += 1
                        continue

                    cand = SurfaceCandidateResult(
                        x0=x0,
                        y0=y0,
                        z0=z0,
                        rx=rx,
                        ry=ry,
                        rz=rz,
                        surface_type=config.surface_type,
                        fs=res.fs,
                        converged=res.converged,
                        status=res.status,
                        iterations=res.iterations,
                        n_active_columns=res.n_active_columns,
                        total_volume=res.total_volume,
                    )
                    candidates.append(cand)

                    if best_candidate is None or cand.fs < best_candidate.fs:
                        best_candidate = cand
                        best_result = res

    if best_candidate is None or best_result is None:
        raise Bishop3DError(
            "Nenhuma superfície válida encontrada na grade informada."
        )

    candidates.sort(key=lambda c: c.fs)

    if include_didactic_for_critical:
        from backend.solver import build_didactic_payload
        best_result.didactic = build_didactic_payload(best_result)

    return GridSearchResult(
        critical=best_candidate,
        candidates=candidates,
        n_total=n_total,
        n_valid=len(candidates),
        n_discarded=n_discarded,
        critical_result=best_result,
    )
`,p=`"""Solver robusto do método de Bishop 3D Simplificado (Mohr-Coulomb, camadas, poropressão e payload didático)."""

from __future__ import annotations

import math
from typing import List, Optional, Sequence

from backend.geometry import discretize_ellipsoid, discretize_sphere
from backend.models import (
    Bishop3DResult,
    ColumnData,
    EllipsoidSurface,
    GridParams,
    IterationRecord,
    PorePressureParams,
    SlopeParams,
    SoilLayer,
    SoilParams,
    SphereSurface,
)


class Bishop3DError(ValueError):
    """Erro descritivo durante o cálculo de Bishop 3D."""


def build_didactic_payload(result: Bishop3DResult) -> dict:
    """Gera payload didático passo a passo que permite reconstruir o FS global manualmente."""
    resisting_sum = sum(col.shear_resistance for col in result.columns)
    driving_sum = sum(col.driving_term for col in result.columns)
    rebuilt_fs = resisting_sum / driving_sum if abs(driving_sum) > 1e-12 else 0.0

    return {
        "equations": {
            "fs_formula": "FS = sum(R_i) / sum(D_i)",
            "resisting_term": "R_i = [c'_i * (A_i * cos(theta_i)) + (W_i - u_i * A_i * cos(theta_i)) * tan(phi'_i)] / m_alpha_i",
            "driving_term": "D_i = W_i * sin(alpha_x_i)",
            "m_alpha": "m_alpha_i = cos(theta_i) + [sin(alpha_x_i) * tan(phi'_i)] / FS",
        },
        "summary": {
            "fs": result.fs,
            "rebuilt_fs": rebuilt_fs,
            "resisting_sum": resisting_sum,
            "driving_sum": driving_sum,
            "converged": result.converged,
            "status": result.status,
            "surface_type": result.surface_type,
            "iterations": result.iterations,
            "n_active_columns": result.n_active_columns,
            "total_volume": result.total_volume,
            "total_weight": result.total_weight,
        },
        "iterations": [vars(rec) for rec in result.history],
        "columns": [
            {
                "i": c.i,
                "j": c.j,
                "x": c.x,
                "y": c.y,
                "dx": c.dx,
                "dy": c.dy,
                "area_plan": c.base_area * c.cos_theta,
                "z_top": c.z_top,
                "z_base": c.z_base,
                "height": c.height,
                "volume": c.volume,
                "weight": c.weight,
                "layer_name": c.layer_name,
                "cohesion": c.cohesion,
                "phi_deg": c.phi_deg,
                "pore_pressure": c.pore_pressure,
                "base_area": c.base_area,
                "alpha_x_deg": c.alpha_x_deg,
                "alpha_y_deg": c.alpha_y_deg,
                "sin_alpha_x": c.sin_alpha_x,
                "cos_theta": c.cos_theta,
                "m_alpha": c.m_alpha,
                "shear_resistance": c.shear_resistance,
                "driving_term": c.driving_term,
                "is_refined": c.is_refined,
            }
            for c in result.columns
        ],
    }


def solve_bishop_3d_columns(
    columns: List[ColumnData],
    soil: SoilParams,
    total_volume: float,
    total_weight: float,
    fs_init: float = 1.0,
    tol: float = 1e-4,
    max_iter: int = 100,
    m_alpha_min: float = 1e-4,
    m_alpha_warn: float = 0.2,
    damping: float = 1.0,
    auto_damping: bool = True,
    surface_type: str = "sphere",
    include_didactic: bool = False,
) -> Bishop3DResult:
    """Executa a iteração de ponto fixo do Bishop 3D Simplificado com diagnósticos de robustez."""
    if not columns:
        raise Bishop3DError("Nenhuma coluna ativa encontrada na interseção da superfície com o talude.")
    if not math.isfinite(fs_init) or fs_init <= 0.0:
        raise Bishop3DError("O chute inicial de FS deve ser finito e positivo.")
    if not (0.0 < damping <= 1.0):
        raise Bishop3DError("O fator de amortecimento (damping) deve estar em (0, 1].")
    if max_iter < 1:
        raise Bishop3DError("max_iter deve ser >= 1.")

    driving_sum = sum(col.weight * col.sin_alpha_x for col in columns)
    if not math.isfinite(driving_sum) or abs(driving_sum) <= 1e-12:
        raise Bishop3DError("Momento motor nulo ou inválido (divisão por zero evitada).")
    if driving_sum < 0.0:
        raise Bishop3DError(
            f"Momento motor negativo ({driving_sum:.4f}). Verifique a posição do centro (x0, z0)."
        )

    fs = fs_init
    history: List[IterationRecord] = []
    warnings: List[str] = []
    converged = False
    oscillation_detected = False
    warned_low_m_alpha = False
    current_damping = damping
    prev_signed_delta: float | None = None

    for it in range(1, max_iter + 1):
        resisting_sum = 0.0
        min_m_alpha = float("inf")

        for col in columns:
            c_val = soil.cohesion if col.cohesion is None else col.cohesion
            phi_val = soil.phi_deg if col.phi_deg is None else col.phi_deg
            tan_phi = math.tan(math.radians(phi_val))

            m_alpha = col.cos_theta + (col.sin_alpha_x * tan_phi) / fs
            if not math.isfinite(m_alpha) or m_alpha <= m_alpha_min:
                raise Bishop3DError(
                    f"m_alpha inválido ({m_alpha:.6f}) na iteração {it}, "
                    f"coluna ({col.i}, {col.j}) em (x={col.x:.2f}, y={col.y:.2f}). "
                    f"Verifique a inclinação da superfície ou reduza phi'/ajuste o centro."
                )

            # Área projetada em planta: A * cos(theta) = dx * dy (Hungr, 1987)
            area_plan = col.base_area * col.cos_theta
            effective_normal_load = col.weight - col.pore_pressure * area_plan
            num = c_val * area_plan + effective_normal_load * tan_phi
            contrib = num / m_alpha

            col.cohesion = c_val
            col.phi_deg = phi_val
            col.m_alpha = m_alpha
            col.shear_resistance = contrib
            col.driving_term = col.weight * col.sin_alpha_x

            resisting_sum += contrib
            if m_alpha < min_m_alpha:
                min_m_alpha = m_alpha

        if min_m_alpha < m_alpha_warn and not warned_low_m_alpha:
            warnings.append(
                f"m_alpha baixo detectado ({min_m_alpha:.4f} < {m_alpha_warn:.2f}) "
                f"na iteração {it}; o resultado pode apresentar sensibilidade numérica."
            )
            warned_low_m_alpha = True

        fs_raw = resisting_sum / driving_sum
        if not math.isfinite(fs_raw) or fs_raw <= 0.0:
            raise Bishop3DError(f"FS inválido ({fs_raw}) obtido na iteração {it}.")

        signed_delta = fs_raw - fs
        if prev_signed_delta is not None and (signed_delta * prev_signed_delta) < 0.0:
            if not oscillation_detected:
                oscillation_detected = True
                warnings.append(
                    f"Oscilação detectada na iteração {it} (delta anterior={prev_signed_delta:.5f}, "
                    f"atual={signed_delta:.5f})."
                )
            if auto_damping and current_damping > 0.25:
                current_damping = max(0.25, current_damping * 0.5)

        fs_next = fs + current_damping * signed_delta
        if not math.isfinite(fs_next) or fs_next <= 0.0:
            raise Bishop3DError(f"FS amortecido inválido ({fs_next}) na iteração {it}.")

        delta_fs = abs(fs_raw - fs)
        history.append(
            IterationRecord(
                iteration=it,
                fs_prev=fs,
                fs_new=fs_next,
                delta_fs=delta_fs,
                resisting_sum=resisting_sum,
                driving_sum=driving_sum,
                min_m_alpha=min_m_alpha,
                damping_used=current_damping,
            )
        )

        prev_signed_delta = signed_delta
        fs = fs_next
        if delta_fs < tol:
            converged = True
            break

    if converged:
        status = "converged"
    elif oscillation_detected:
        status = "oscillating_non_converged"
        warnings.append(
            f"Método não convergiu em {max_iter} iterações (oscilação persistente; delta_fs final={history[-1].delta_fs:.6f})."
        )
    else:
        status = "non_converged"
        warnings.append(
            f"Método não convergiu em {max_iter} iterações (delta_fs final={history[-1].delta_fs:.6f})."
        )

    result = Bishop3DResult(
        fs=fs,
        converged=converged,
        iterations=len(history),
        total_volume=total_volume,
        total_weight=total_weight,
        n_active_columns=len(columns),
        columns=columns,
        history=history,
        warnings=warnings,
        oscillation_detected=oscillation_detected,
        status=status,
        surface_type=surface_type,
    )
    if include_didactic:
        result.didactic = build_didactic_payload(result)
    return result


def solve_bishop_3d(
    slope: SlopeParams,
    soil: SoilParams,
    sphere: SphereSurface,
    grid: GridParams = GridParams(),
    fs_init: float = 1.0,
    tol: float = 1e-4,
    max_iter: int = 100,
    m_alpha_min: float = 1e-4,
    m_alpha_warn: float = 0.2,
    damping: float = 1.0,
    auto_damping: bool = True,
    layers: Optional[Sequence[SoilLayer]] = None,
    pore_pressure: Optional[PorePressureParams] = None,
    include_didactic: bool = False,
) -> Bishop3DResult:
    """Resolve um talude simples com superfície esférica via Bishop 3D."""
    columns, total_volume, total_weight = discretize_sphere(
        slope, soil, sphere, grid, layers=layers, pore_pressure=pore_pressure
    )
    return solve_bishop_3d_columns(
        columns=columns,
        soil=soil,
        total_volume=total_volume,
        total_weight=total_weight,
        fs_init=fs_init,
        tol=tol,
        max_iter=max_iter,
        m_alpha_min=m_alpha_min,
        m_alpha_warn=m_alpha_warn,
        damping=damping,
        auto_damping=auto_damping,
        surface_type="sphere",
        include_didactic=include_didactic,
    )


def solve_bishop_3d_ellipsoid(
    slope: SlopeParams,
    soil: SoilParams,
    ellipsoid: EllipsoidSurface,
    grid: GridParams = GridParams(),
    fs_init: float = 1.0,
    tol: float = 1e-4,
    max_iter: int = 100,
    m_alpha_min: float = 1e-4,
    m_alpha_warn: float = 0.2,
    damping: float = 1.0,
    auto_damping: bool = True,
    layers: Optional[Sequence[SoilLayer]] = None,
    pore_pressure: Optional[PorePressureParams] = None,
    include_didactic: bool = False,
) -> Bishop3DResult:
    """Resolve um talude simples com superfície elipsoidal via Bishop 3D."""
    columns, total_volume, total_weight = discretize_ellipsoid(
        slope, soil, ellipsoid, grid, layers=layers, pore_pressure=pore_pressure
    )
    return solve_bishop_3d_columns(
        columns=columns,
        soil=soil,
        total_volume=total_volume,
        total_weight=total_weight,
        fs_init=fs_init,
        tol=tol,
        max_iter=max_iter,
        m_alpha_min=m_alpha_min,
        m_alpha_warn=m_alpha_warn,
        damping=damping,
        auto_damping=auto_damping,
        surface_type="ellipsoid",
        include_didactic=include_didactic,
    )
`;const c="numpy-2.6.0-cp314-cp314-pyemscripten_2026_0_wasm32.whl",u={"__init__.py":t,"browser.py":l,"geometry.py":i,"models.py":_,"search.py":d,"solver.py":p};async function f(){const e=new URL("/geolem3d/pyodide/",self.location.origin).href,{loadPyodide:r}=await import(`${e}pyodide.mjs`),n=await r({indexURL:e});await n.loadPackage(e+c),n.FS.mkdirTree("/app/backend");for(const[o,a]of Object.entries(u))n.FS.writeFile(`/app/backend/${o}`,a);return n.runPython("import sys; sys.path.insert(0, '/app')"),n.pyimport("backend.browser").run_json}const s=f();s.then(()=>self.postMessage({type:"ready"}),e=>self.postMessage({type:"failed",error:String(e)}));self.onmessage=async e=>{const{id:r,kind:n,payload:o}=e.data;try{const a=await s;self.postMessage({type:"done",id:r,output:a(n,o)})}catch(a){self.postMessage({type:"done",id:r,output:JSON.stringify({error:String(a)})})}};
