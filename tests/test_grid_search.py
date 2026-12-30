"""Testes da busca automática da superfície crítica (Grid Search) — Etapa 3."""

from backend.models import GridParams, GridSearchConfig, SlopeParams, SoilParams, SphereSurface
from backend.search import grid_search_critical_surface
from backend.solver import solve_bishop_3d


def test_grid_search_finds_minimum_fs():
    slope = SlopeParams(height=10.0, slope_angle_deg=45.0, x_toe=0.0, z_base=0.0)
    soil = SoilParams(cohesion=15.0, phi_deg=25.0, unit_weight=18.0)
    grid = GridParams(nx=16, ny=16)

    config = GridSearchConfig(
        x0_values=(0.0, 2.0, 4.0),
        y0_values=(0.0,),
        z0_values=(12.0, 14.0),
        radius_values=(13.0, 15.0),
        surface_type="sphere",
    )
    gs = grid_search_critical_surface(slope, soil, config, grid=grid, include_didactic_for_critical=True)

    assert gs.n_total == 12
    assert gs.n_valid > 0
    assert gs.n_valid + gs.n_discarded == gs.n_total
    assert gs.critical.fs == gs.candidates[0].fs
    assert gs.critical_result.didactic is not None

    # Confere contra superfícies manuais da mesma grade
    for x0 in config.x0_values:
        for z0 in config.z0_values:
            for r in config.radius_values:
                manual = solve_bishop_3d(slope, soil, SphereSurface(x0=x0, y0=0.0, z0=z0, radius=r), grid)
                assert gs.critical.fs <= manual.fs + 1e-12
