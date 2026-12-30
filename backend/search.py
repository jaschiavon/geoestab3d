"""Busca automática da superfície crítica via Grid Search (GEOEstab3D Etapa 3)."""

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
