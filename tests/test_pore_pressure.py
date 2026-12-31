"""Testes de poropressão (ru e superfície piezométrica) — Etapa 3."""

import pytest

from backend.models import GridParams, PorePressureParams, SlopeParams, SoilParams, SphereSurface
from backend.solver import solve_bishop_3d


def _base_case():
    slope = SlopeParams(height=10.0, slope_angle_deg=45.0, x_toe=0.0, z_base=0.0)
    soil = SoilParams(cohesion=15.0, phi_deg=25.0, unit_weight=18.0)
    sphere = SphereSurface(x0=2.0, y0=0.0, z0=14.0, radius=15.0)
    grid = GridParams(nx=30, ny=30)
    return slope, soil, sphere, grid


def test_ru_zero_matches_dry():
    slope, soil, sphere, grid = _base_case()
    res_dry = solve_bishop_3d(slope, soil, sphere, grid)
    res_ru0 = solve_bishop_3d(
        slope, soil, sphere, grid, pore_pressure=PorePressureParams(mode="ru", ru=0.0)
    )
    assert abs(res_dry.fs - res_ru0.fs) < 1e-12


def test_ru_reduces_fs_monotonically():
    slope, soil, sphere, grid = _base_case()
    fs_values = []
    for ru in (0.0, 0.15, 0.30, 0.45):
        res = solve_bishop_3d(
            slope, soil, sphere, grid, pore_pressure=PorePressureParams(mode="ru", ru=ru)
        )
        assert res.converged
        fs_values.append(res.fs)

    assert fs_values[0] > fs_values[1] > fs_values[2] > fs_values[3]


def test_piezometric_water_table_reduces_fs():
    slope, soil, sphere, grid = _base_case()
    res_dry = solve_bishop_3d(slope, soil, sphere, grid)
    res_wt = solve_bishop_3d(
        slope,
        soil,
        sphere,
        grid,
        # no nível do pé não há água externa; acima dele, ela também estabiliza o talude
        pore_pressure=PorePressureParams(mode="piezometric", z_water=0.0, gamma_water=9.81),
    )
    assert res_wt.converged
    assert res_wt.fs < res_dry.fs
    assert any(c.pore_pressure > 0.0 for c in res_wt.columns)


def test_piezometric_profile_piecewise_linear():
    slope, soil, sphere, grid = _base_case()
    res_dry = solve_bishop_3d(slope, soil, sphere, grid)
    pp = PorePressureParams(
        mode="piezometric",
        water_profile=((-5.0, 0.5), (0.0, 1.0), (10.0, 7.0), (20.0, 8.0)),
    )
    res_prof = solve_bishop_3d(slope, soil, sphere, grid, pore_pressure=pp)
    assert res_prof.converged
    assert res_prof.fs < res_dry.fs


def _external_water_case(z_water, unit_weight=18.0, n=80):
    slope, _, sphere, _ = _base_case()
    soil = SoilParams(cohesion=15.0, phi_deg=25.0, unit_weight=unit_weight)
    pp = None if z_water is None else PorePressureParams(mode="piezometric", z_water=z_water)
    return solve_bishop_3d(slope, soil, sphere, GridParams(nx=n, ny=n), tol=1e-7, pore_pressure=pp)


def test_talude_submerso_equivale_ao_peso_submerso():
    """Referência independente: submerso em água parada = talude seco com gamma' = gamma - gamma_w."""
    ref = _external_water_case(None, unit_weight=18.0 - 9.81)
    for z_water in (10.0, 13.0):
        assert _external_water_case(z_water).fs == pytest.approx(ref.fs, rel=0.01)


@pytest.mark.parametrize("z_water", [2.0, 4.0, 6.0, 8.0])
def test_submersao_parcial_confere_com_empuxo_de_arquimedes(z_water):
    """Referência independente: a ação total da água no momento é o empuxo do volume submerso."""
    res = _external_water_case(z_water)
    esperado = sum(
        (c.weight - 9.81 * max(0.0, min(c.z_top, z_water) - c.z_base) * c.dx * c.dy) * c.sin_alpha_x
        for c in res.columns
    )
    assert sum(c.driving_term for c in res.columns) == pytest.approx(esperado, rel=0.01)
    # Nas colunas submersas, a carga efetiva é o peso submerso e nunca fica negativa
    for c in res.columns:
        if c.z_top < z_water:
            efetiva = c.weight + c.water_load - c.pore_pressure * c.dx * c.dy
            assert efetiva == pytest.approx((18.0 - 9.81) * c.volume, abs=1e-9)


def test_sem_agua_acima_do_terreno_nada_muda():
    res = _external_water_case(0.0)
    assert all(c.water_load == 0.0 and c.water_resisting == 0.0 for c in res.columns)
    assert any(c.pore_pressure > 0.0 for c in res.columns)
