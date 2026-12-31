"""Testes do rebaixamento rápido (Etapa 7.2)."""

import math

import pytest
from fastapi.testclient import TestClient

from backend.api import app
from backend.geometry import discretize_cylinder, drawdown_pore_pressure, slope_elevation, water_elevation
from backend.models import AutoSearchConfig, GridParams, PorePressureParams, SlopeParams, SoilParams, SphereSurface
from backend.search import _auto_bounds, _minimize, auto_search_critical_surface
from backend.solver import Bishop3DError, solve_bishop_3d, solve_bishop_3d_columns

SLOPE = SlopeParams(height=10.0, slope_angle_deg=45.0)
SOIL = SoilParams(cohesion=15.0, phi_deg=25.0, unit_weight=18.0)
SPHERE = SphereSurface(2.0, 0.0, 14.0, 15.0)


def fs(pore):
    return solve_bishop_3d(SLOPE, SOIL, SPHERE, GridParams(50, 50), pore_pressure=pore).fs


@pytest.mark.parametrize("z_i, z_f", [(6, 0), (6, 3), (15, 4), (15, 12), (6, -3), (-1, -3), (8, 8)])
def test_nivel_acompanha_a_face_no_trecho_exposto(z_i, z_f):
    slope = SlopeParams(10.0, 30.0, x_toe=5.0, z_base=0.0)
    pore = drawdown_pore_pressure(slope, z_i, z_f)
    for k in range(-20, 80):
        x = 0.5 * k
        esperado = min(z_i, max(slope_elevation(x, slope), z_f))
        assert water_elevation(x, pore) == pytest.approx(esperado, abs=1e-9)


@pytest.mark.parametrize("z", [0.0, 6.0, 12.0])
def test_sem_rebaixamento_e_igual_ao_nivel_horizontal(z):
    horizontal = PorePressureParams("piezometric", z_water=z)
    assert fs(drawdown_pore_pressure(SLOPE, z, z)) == pytest.approx(fs(horizontal), rel=1e-9)


def test_rebaixamento_total_equivale_a_ru():
    """Talude todo submerso e depois esvaziado: u = gamma_w * altura da coluna, ou seja, ru = gamma_w / gamma."""
    ru = PorePressureParams("ru", ru=9.81 / 18.0)
    assert fs(drawdown_pore_pressure(SLOPE, 10.0, 0.0)) == pytest.approx(fs(ru), rel=1e-6)


def test_fs_diminui_com_o_rebaixamento():
    valores = [fs(drawdown_pore_pressure(SLOPE, 6.0, z)) for z in (6, 5, 4, 3, 2, 1, 0)]
    assert valores == sorted(valores, reverse=True)


@pytest.mark.parametrize(
    "l_h, z_low, referencia, tol",
    [(1.0, 0.0, 1.20, 0.01), (0.5, 0.0, 1.52, 0.01), (0.5, 5.0, 1.48, 0.02), (0.5, 2.5, 1.41, 0.02)],
)
def test_abacos_de_morgenstern(l_h, z_low, referencia, tol):
    """2D: exemplos de Highway Research Record 345 (1971), lidos nos ábacos de Morgenstern (1963).

    Talude 3H:1V, c'/(gamma*H) = 0,025, phi' = 30°, gamma = 2*gamma_w e círculos tangentes à cota
    z_low. O último valor de referência é uma interpolação entre dois ábacos.
    """
    h, gamma = 10.0, 2 * 9.81
    slope = SlopeParams(h, math.degrees(math.atan(1 / 3)))
    soil = SoilParams(0.025 * gamma * h, 30.0, gamma)
    pore = drawdown_pore_pressure(slope, h, h * (1 - l_h))

    def evaluate(point, fine):
        x0, z0, low = point
        cols, vol, wt = discretize_cylinder(slope, soil, x0, z0, z0 - low, nx=300 if fine else 100, pore_pressure=pore)
        if not cols or max(c.height for c in cols) < 0.3:
            return None
        try:
            return solve_bishop_3d_columns(cols, soil, vol, wt).fs
        except Bishop3DError:
            return None

    bounds = _auto_bounds(slope, AutoSearchConfig(z_low_min=z_low, z_low_max=z_low))
    best = _minimize(evaluate, *bounds)[0]
    assert evaluate(best, True) == pytest.approx(referencia, rel=tol)


def test_busca_usa_a_condicao_rebaixada():
    pore = drawdown_pore_pressure(SLOPE, 6.0, 0.0)
    c = auto_search_critical_surface(SLOPE, SOIL, pore_pressure=pore).critical
    assert c.fs < fs(pore)


@pytest.mark.parametrize("z_i, z_f", [(3.0, 6.0), (None, 0.0), (6.0, None), (math.nan, 0.0)])
def test_niveis_invalidos(z_i, z_f):
    with pytest.raises(ValueError):
        drawdown_pore_pressure(SLOPE, z_i, z_f)


@pytest.mark.parametrize("perfil", [((0.0, 1.0),), ((0.0, 1.0), (0.0, 5.0)), ((0.0, 1.0), (math.inf, 5.0))])
def test_perfil_invalido(perfil):
    with pytest.raises(ValueError):
        PorePressureParams("piezometric", water_profile=perfil)


def test_api_devolve_422_para_niveis_invalidos():
    payload = {
        "slope": {"height": 10, "slope_angle_deg": 45},
        "soil": {"cohesion": 15, "phi_deg": 25, "unit_weight": 18},
        "pore_pressure": {"mode": "drawdown", "z_water": 3, "z_drawdown": 6},
    }
    surface = {"type": "sphere", "x0": 2, "z0": 14, "radius": 15}
    client = TestClient(app)
    for rota, extra in (("/analyze", {"surface": surface}), ("/search/auto", {})):
        resposta = client.post(rota, json={**payload, **extra})
        assert resposta.status_code == 422
        assert "maior que o inicial" in resposta.json()["detail"]
