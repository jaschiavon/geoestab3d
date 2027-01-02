"""Largura máxima da ruptura na busca (Etapa 20, D056)."""

import json
import math
from dataclasses import replace

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.api import app
from backend.browser import run_json
from backend.geometry import discretize_ellipsoid, half_width_fraction
from backend.models import (
    AutoSearchConfig, BedrockParams, DirectionParams, EllipsoidSurface, GridParams, PlanShape, PorePressureParams,
    SlopeParams, SoilLayer, SoilParams, SurchargeParams, TensionCrackParams,
)
from backend.search import auto_search_critical_surface
from backend.solver import solve_bishop_3d_ellipsoid, solve_critical_kh

SLOPE, SOIL = SlopeParams(10.0, 45.0), SoilParams(15.0, 25.0, 18.0)
TAN20 = math.tan(math.radians(20.0))


def search(slope=SLOPE, soil=SOIL, width=20.0, objective="fs", flat_center=True, **problem):
    config = AutoSearchConfig(max_width=width, objective=objective, flat_center=flat_center)
    return auto_search_critical_surface(slope, soil, config, **problem)


def ellipsoid(c):
    return EllipsoidSurface(c.x0, c.y0, c.z0, c.rx, c.ry, c.rz, c.center_length)


def test_michalowski_martel_exemplo_resolvido():
    """Michalowski e Martel (2011): escavação de 30 m, 45°, 15 m e kh = 0,2. Publicado: F = 1,42."""
    best = search(SlopeParams(15.0, 45.0), SoilParams(40.0, 20.0, 18.0), 30.0, kh=0.2).critical
    assert best.fs == pytest.approx(1.42, rel=0.01)
    assert best.width == pytest.approx(30.0, abs=0.01)


# F/tan(phi) lido nas figuras 5 a 7, com kh = 0,2 e c/(gamma*H*tan(phi)) = 0,4; leitura a cerca de 0,05
CHARTS = {
    45: {1.5: 4.05, 2.0: 3.85, 3.0: 3.60},
    60: {1.5: 3.47, 2.0: 3.25, 3.0: 3.05},
    75: {1.5: 2.95, 2.0: 2.80, 3.0: 2.60},
}


@pytest.mark.parametrize("angle, ratio, published", [(a, b, v) for a, row in CHARTS.items() for b, v in row.items()])
def test_michalowski_martel_abacos(angle, ratio, published):
    soil = SoilParams(0.4 * 18.0 * 10.0 * TAN20, 20.0, 18.0)
    fs = search(SlopeParams(10.0, angle), soil, 10.0 * ratio, kh=0.2).critical.fs
    assert fs / TAN20 == pytest.approx(published, rel=0.06)


def test_ruptura_mais_larga_tem_fs_menor():
    """A esfera não é a mais crítica: com largura maior que a dela, o FS cai."""
    values = [search(width=10.0 * b).critical.fs for b in (1, 2, 3, 5)]
    assert values == sorted(values, reverse=True)
    sphere = auto_search_critical_surface(SLOPE, SOIL).critical
    assert values[-1] < 0.97 * sphere.fs
    assert values[0] > 1.05 * sphere.fs
    # Com a largura da esfera crítica, o elipsoide dá o resultado dela; o trecho central, um FS pouco menor
    assert search(width=sphere.width, flat_center=False).critical.fs == pytest.approx(sphere.fs, rel=0.005)
    assert 0.98 * sphere.fs < search(width=sphere.width).critical.fs <= sphere.fs


# Só com o elipsoide: ângulo, c', phi', kh, B e menor FS de uma otimização à parte, com código próprio e malha de 300 x 300
INDEPENDENT = [
    (60, 20, 20, 0.0, 20, 1.2124),
    (75, 40, 10, 0.1, 10, 1.5510),
    (75, 40, 10, 0.1, 20, 1.3324),
    (75, 15, 25, 0.0, 50, 0.8536),
    (60, 10, 35, 0.15, 30, 0.9472),
    (45, 10, 35, 0.0, 50, 1.5002),
]


@pytest.mark.parametrize("angle, cohesion, phi, kh, width, expected", INDEPENDENT)
def test_otimizacao_independente(angle, cohesion, phi, kh, width, expected):
    slope, soil = SlopeParams(10.0, angle), SoilParams(cohesion, phi, 18.0)
    best = search(slope, soil, width, kh=kh, flat_center=False).critical
    assert best.fs == pytest.approx(expected, rel=0.015)
    # Malha informada diretamente: não passa pelo limite de divisões da busca
    fine = solve_bishop_3d_ellipsoid(slope, soil, ellipsoid(best), GridParams(300, 300), kh=kh).fs
    assert 0.998 * expected <= fine <= 1.01 * expected


COMBINATIONS = {
    "camadas": {"layers": [SoilLayer(name="a", z_top=10.0, cohesion=15.0, phi_deg=25.0, unit_weight=18.0), SoilLayer(name="b", z_top=3.0, cohesion=8.0, phi_deg=18.0, unit_weight=19.0)]},
    "agua": {"pore_pressure": PorePressureParams("piezometric", water_profile=((0.0, 0.0), (20.0, 8.0)))},
    "rocha": {"bedrock": BedrockParams(z_top=1.0)},
    "rocha_inclinada": {"bedrock": BedrockParams(top_profile=((0.0, -1.0), (30.0, 5.0)))},
    "trinca": {"crack": TensionCrackParams(depth=2.0, water=0.5)},
    "spencer": {"method": "spencer", "kh": 0.1},
    "obliquo": {"kh": 0.1, "direction": DirectionParams(45.0)},
    "kv": {"kh": 0.1, "kv": 0.05},
    "sobrecarga_ilimitada": {"surcharge": SurchargeParams(30.0, 11.0, 14.0)},
}


@pytest.mark.parametrize("name", COMBINATIONS)
def test_combinacoes_respeitam_a_largura(name):
    problem = COMBINATIONS[name]
    best = search(**problem).critical
    assert best.rx == best.rz and best.surface_type == "ellipsoid"
    assert best.width == pytest.approx(20.0, abs=0.01)
    grid = GridParams(200, 200)
    loads = {k: v for k, v in problem.items() if k not in ("method", "direction")}
    columns, _, _ = discretize_ellipsoid(SLOPE, SOIL, ellipsoid(best), grid, **loads)
    assert 2.0 * max(abs(c.y) + 0.5 * c.dy for c in columns) == pytest.approx(20.0, abs=3.0 * best.ry / 100)
    again = solve_bishop_3d_ellipsoid(SLOPE, SOIL, ellipsoid(best), GridParams(best.nx, best.ny), **problem)
    assert again.fs == pytest.approx(best.fs, abs=1e-6)  # "Aplicar" repete o valor da busca


@pytest.mark.parametrize("method", ["bishop", "spencer"])
def test_kh_critico(method):
    narrow, wide = (search(width=w, objective="kh", method=method).critical for w in (10.0, 50.0))
    assert narrow.kh_critical > wide.kh_critical
    grid = GridParams(wide.nx, wide.ny)
    again = solve_critical_kh(SLOPE, SOIL, ellipsoid(wide), grid, method=method)
    assert again.kh == pytest.approx(wide.kh_critical, abs=1e-6)


def test_face_com_berma():
    slope = SlopeParams(profile=((0.0, 0.0), (5.0, 5.0), (9.0, 5.0), (14.0, 10.0)))
    best = search(slope).critical
    assert best.width == pytest.approx(20.0, abs=0.01)


def test_carga_finita_testa_larguras_menores():
    """Com carga curta, a ruptura crítica é mais estreita que o máximo, e a busca a encontra."""
    slope, soil = SlopeParams(6.0, 45.0), SoilParams(20.0, 20.0, 20.0)
    load = SurchargeParams(300.0, 7.0, 9.0, 3.0, 4.0)
    free = auto_search_critical_surface(slope, soil, surcharge=load).critical
    result = search(slope, soil, 30.0, surcharge=load)
    assert result.critical.y0 == 3.0
    assert result.critical.width < 30.0
    assert result.critical.fs <= 1.005 * free.fs
    assert any("menos que o máximo" in w for w in result.warnings)
    assert result.critical.fs == min(c.fs for c in result.candidates)


def test_aviso_fora_da_faixa_comparada():
    assert any("·H" in w for w in search(width=8.0).warnings)
    assert not any("largura máxima" in w for w in search(width=20.0).warnings)


def test_fracao_da_largura_da_esfera():
    """Terreno quase horizontal na cota do centro: a cunha vai até o equador da esfera."""
    flat = SlopeParams(profile=((0.0, 0.0), (0.1, 0.1), (100.0, 10.0)))
    sphere = EllipsoidSurface(50.0, 0.0, 5.05, 5.0, 5.0, 5.0)
    assert half_width_fraction(flat, sphere) == pytest.approx(1.0, abs=0.01)
    # Corda do círculo no patamar da crista, com o centro 3 m acima dele
    assert half_width_fraction(SLOPE, EllipsoidSurface(30.0, 0.0, 13.0, 5.0, 5.0, 5.0)) == pytest.approx(0.8, abs=1e-4)


@pytest.mark.parametrize(
    "options", [{"max_width": 0.0}, {"max_width": math.inf}, {"max_width": 20.0, "rz_ratio": 0.8},
                {"max_width": 20.0, "surface_type": "ellipsoid", "try_ry_ratios": True}],
)
def test_opcoes_invalidas(options):
    with pytest.raises(ValueError):
        AutoSearchConfig(**options)


def test_recusa_canto_em_planta():
    with pytest.raises(ValueError, match="canto ou arco"):
        search(replace(SLOPE, plan=PlanShape("corner", "convex", angle_deg=90.0)))


@pytest.mark.parametrize("extra", [{}, {"objective": "kh"}])
def test_api_igual_ao_navegador(extra):
    payload = {
        "slope": {"height": 10.0, "slope_angle_deg": 45.0},
        "soil": {"cohesion": 15.0, "phi_deg": 25.0, "unit_weight": 18.0},
        "search": {"max_width": 20.0, **extra},
    }
    local = json.loads(run_json("search_auto", json.dumps(payload)))["result"]
    assert local == TestClient(app).post("/search/auto", json=payload).json()
    assert np.isclose(local["critical"]["width"], 20.0, atol=0.01)
    bad = {**payload, "search": {"max_width": -1.0}}
    assert "error" in json.loads(run_json("search_auto", json.dumps(bad)))
    assert TestClient(app).post("/search/auto", json=bad).status_code == 422
