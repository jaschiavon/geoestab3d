"""Testes de múltiplas camadas geotécnicas — Etapa 3."""

from backend.models import GridParams, SlopeParams, SoilLayer, SoilParams, SphereSurface
from backend.solver import solve_bishop_3d


def _base_case():
    slope = SlopeParams(height=10.0, slope_angle_deg=45.0, x_toe=0.0, z_base=0.0)
    soil = SoilParams(cohesion=15.0, phi_deg=25.0, unit_weight=18.0)
    sphere = SphereSurface(x0=2.0, y0=0.0, z0=14.0, radius=15.0)
    grid = GridParams(nx=30, ny=30)
    return slope, soil, sphere, grid


def test_two_identical_layers_match_homogeneous():
    slope, soil, sphere, grid = _base_case()
    res_hom = solve_bishop_3d(slope, soil, sphere, grid)

    layers = [
        SoilLayer(name="camada_sup", z_top=10.0, cohesion=15.0, phi_deg=25.0, unit_weight=18.0),
        SoilLayer(name="camada_inf", z_top=4.0, cohesion=15.0, phi_deg=25.0, unit_weight=18.0),
    ]
    res_lay = solve_bishop_3d(slope, soil, sphere, grid, layers=layers)

    assert res_lay.converged
    assert abs(res_hom.fs - res_lay.fs) < 1e-12
    assert abs(res_hom.total_weight - res_lay.total_weight) < 1e-9
    layer_names = {c.layer_name for c in res_lay.columns}
    assert layer_names == {"camada_sup", "camada_inf"}


def test_weaker_lower_layer_reduces_fs():
    slope, soil, sphere, grid = _base_case()
    res_hom = solve_bishop_3d(slope, soil, sphere, grid)

    layers_weak = [
        SoilLayer(name="areia_compacta", z_top=10.0, cohesion=15.0, phi_deg=25.0, unit_weight=18.0),
        SoilLayer(name="argila_mole", z_top=4.0, cohesion=5.0, phi_deg=15.0, unit_weight=17.0),
    ]
    res_weak = solve_bishop_3d(slope, soil, sphere, grid, layers=layers_weak)

    assert res_weak.converged
    assert res_weak.fs < res_hom.fs
