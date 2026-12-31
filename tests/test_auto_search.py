"""Testes da busca com faixa adaptada ao talude (Etapa 7.1)."""

import math

import pytest

from backend.geometry import discretize_cylinder
from backend.models import (
    AutoSearchConfig,
    GridParams,
    PorePressureParams,
    SlopeParams,
    SoilParams,
    SphereSurface,
)
from backend.search import _auto_bounds, _minimize, auto_search_critical_surface
from backend.solver import Bishop3DError, solve_bishop_3d, solve_bishop_3d_columns

SLOPE = SlopeParams(height=10.0, slope_angle_deg=45.0)
SOIL = SoilParams(cohesion=15.0, phi_deg=25.0, unit_weight=18.0)

# ACADS 1(a), Giam e Donald (1989): H = 10 m, 2H:1V
ACADS_SLOPE = SlopeParams(height=10.0, slope_angle_deg=math.degrees(math.atan(0.5)))
ACADS_SOIL = SoilParams(cohesion=3.0, phi_deg=19.6, unit_weight=20.0)


def test_melhor_que_a_faixa_fixa_da_etapa_6():
    res = auto_search_critical_surface(SLOPE, SOIL)
    assert res.critical.fs <= 1.521219
    assert res.warnings == []
    assert res.critical.fs == min(c.fs for c in res.candidates)


@pytest.mark.parametrize("escala, x_toe, z_base", [(0.5, 0.0, 0.0), (3.0, 100.0, 50.0)])
def test_taludes_semelhantes_tem_o_mesmo_fs(escala, x_toe, z_base):
    """Mesma forma e mesmo c/(gamma*H): o FS crítico não depende da altura nem da posição."""
    ref = auto_search_critical_surface(SLOPE, SOIL).critical
    slope = SlopeParams(10.0 * escala, 45.0, x_toe=x_toe, z_base=z_base)
    c = auto_search_critical_surface(slope, SoilParams(15.0 * escala, 25.0, 18.0)).critical
    assert c.fs == pytest.approx(ref.fs, rel=2e-3)


def test_acads_1a_em_3d():
    """Superfície esférica crítica, Bishop: 1,045 no Slide3 (manual de verificação, problema 1)."""
    res = auto_search_critical_surface(ACADS_SLOPE, ACADS_SOIL)
    assert res.critical.fs == pytest.approx(1.045, rel=0.01)


def test_acads_1a_em_2d():
    """O mesmo algoritmo, com superfície cilíndrica: referência 1,00; Bishop no Slide, 0,987."""

    def evaluate(point, fine):
        x0, z0, z_low = point
        cols, vol, wt = discretize_cylinder(ACADS_SLOPE, ACADS_SOIL, x0, z0, z0 - z_low, nx=300 if fine else 100)
        if not cols or max(c.height for c in cols) < 1.0:
            return None
        try:
            return solve_bishop_3d_columns(cols, ACADS_SOIL, vol, wt).fs
        except Bishop3DError:
            return None

    best = _minimize(evaluate, *_auto_bounds(ACADS_SLOPE, AutoSearchConfig()))[0]
    assert evaluate(best, True) == pytest.approx(0.987, rel=0.01)


@pytest.mark.parametrize(
    "slope, soil, pore",
    [
        (SlopeParams(25.0, 60.0), SoilParams(50.0, 20.0, 18.0), None),
        (SlopeParams(6.0, 20.0), SoilParams(4.0, 18.0, 19.0), None),
        (SLOPE, SOIL, PorePressureParams(mode="ru", ru=0.3)),
    ],
)
def test_nenhuma_esfera_de_uma_grade_ampla_e_mais_critica(slope, soil, pore):
    """Varredura independente, com malha fina; a folga de 1% cobre o erro de malha."""
    fs = auto_search_critical_surface(slope, soil, pore_pressure=pore).critical.fs
    width = slope.height / math.tan(math.radians(slope.slope_angle_deg))
    face, h = math.hypot(slope.height, width), slope.height
    n = 0
    for x0 in (-0.4, -0.2, 0.0, 0.2, 0.4):
        for z0 in (0.1, 0.4, 0.8, 1.2, 1.6):
            for low in (-0.4, -0.2, 0.0, 0.2):
                sphere = SphereSurface(x0 * face, 0.0, h + z0 * face, h + z0 * face - low * h)
                try:
                    res = solve_bishop_3d(slope, soil, sphere, GridParams(60, 60), pore_pressure=pore)
                except Bishop3DError:
                    continue
                if res.n_active_columns < 200:
                    continue
                n += 1
                assert res.fs >= 0.99 * fs
    assert n > 30


def test_limites_manuais_sao_respeitados_e_avisados():
    cfg = AutoSearchConfig(x0_min=2.0, x0_max=4.0, z0_min=13.0, z0_max=17.0, z_low_min=-1.0)
    res = auto_search_critical_surface(SLOPE, SOIL, cfg)
    for c in res.candidates:
        assert 2.0 <= c.x0 <= 4.0
        assert 13.0 <= c.z0 <= 17.0
        assert c.z0 - c.rz >= -1.0 - 1e-6
    assert any("x0" in w for w in res.warnings)
    assert res.critical.fs > auto_search_critical_surface(SLOPE, SOIL).critical.fs


def test_solo_sem_coesao_avisa_ruptura_superficial():
    res = auto_search_critical_surface(SLOPE, SoilParams(0.0, 35.0, 18.0))
    assert any("superficial" in w for w in res.warnings)


@pytest.mark.parametrize(
    "limites",
    [{"x0_min": 5.0, "x0_max": 1.0}, {"z0_max": 5.0}, {"x0_min": 500.0, "x0_max": 510.0}],
)
def test_faixa_invalida_retorna_erro(limites):
    with pytest.raises(ValueError):
        auto_search_critical_surface(SLOPE, SOIL, AutoSearchConfig(**limites))
