"""Trecho central de seção constante entre as duas metades do elipsoide (Etapa 21, D059 e D060)."""

import json
import math

import pytest
from fastapi.testclient import TestClient

from backend.api import app
from backend.browser import run_json
from backend.geometry import discretize_cylinder, discretize_ellipsoid
from backend.models import (
    AutoSearchConfig, BedrockParams, DirectionParams, EllipsoidSurface, GridParams, PlanShape, PorePressureParams,
    SlopeParams, SoilLayer, SoilParams, SurchargeParams, TensionCrackParams,
)
from backend.search import auto_search_critical_surface
from backend.solver import solve_bishop_3d_columns, solve_bishop_3d_ellipsoid, solve_critical_kh
from backend.spencer import solve_spencer

SLOPE, SOIL = SlopeParams(10.0, 45.0), SoilParams(15.0, 25.0, 18.0)
SURFACE = dict(x0=0.0, y0=0.0, z0=14.0, rx=14.5, ry=14.5, rz=14.5)
TAN20 = math.tan(math.radians(20.0))


def search(slope=SLOPE, soil=SOIL, width=50.0, **problem):
    options = {k: problem.pop(k) for k in ("objective", "flat_center") if k in problem}
    return auto_search_critical_surface(slope, soil, AutoSearchConfig(max_width=width, **options), **problem)


def surface_of(c):
    return EllipsoidSurface(c.x0, c.y0, c.z0, c.rx, c.ry, c.rz, c.center_length)


# F/tan(phi) lido nas figuras 5 a 7 de Michalowski e Martel (2011), com leitura a cerca de 0,05
CHARTS = {45: {3.0: 3.60, 5.0: 3.45}, 60: {3.0: 3.05, 5.0: 2.92}, 75: {3.0: 2.60, 5.0: 2.48}}


@pytest.mark.parametrize("angle, ratio, published", [(a, b, v) for a, row in CHARTS.items() for b, v in row.items()])
def test_abacos_em_rupturas_largas(angle, ratio, published):
    slope, soil = SlopeParams(10.0, angle), SoilParams(0.4 * 18.0 * 10.0 * TAN20, 20.0, 18.0)
    best = search(slope, soil, 10.0 * ratio, kh=0.2).critical
    assert best.fs / TAN20 == pytest.approx(published, rel=0.02)
    assert best.ry == best.rx == best.rz and best.center_length > 0.0
    assert best.width == pytest.approx(10.0 * ratio, abs=0.01)
    # O limite de divisões da busca não muda a comparação
    fine = solve_bishop_3d_ellipsoid(slope, soil, surface_of(best), GridParams(300, 300), kh=0.2).fs
    assert best.fs == pytest.approx(fine, rel=0.004)


def test_michalowski_drescher_talude_vertical():
    """Michalowski e Drescher (2009), tabela 1: 90°, phi = 0 e B = 10·H, gamma·H/c = 4,018."""
    slope = SlopeParams(10.0, 89.9)
    fs = search(slope, SoilParams(18.0 * 10.0 / 4.018, 0.0, 18.0), 100.0).critical.fs
    assert fs == pytest.approx(1.0, abs=0.02)


# Ângulo, c', phi', kh, B e menor FS de uma otimização à parte, com código próprio
INDEPENDENT = [
    (60, 20, 20, 0.0, 20, 1.1877),
    (75, 15, 25, 0.0, 50, 0.8069),
    (60, 10, 35, 0.15, 30, 0.9155),
    (45, 10, 35, 0.0, 50, 1.4469),
    (45, 15, 25, 0.0, 30, 1.3916),
    (75, 40, 10, 0.1, 50, 1.1603),
    (30, 10, 20, 0.1, 40, 1.1222),
    (60, 20, 20, 0.0, 100, 1.0844),
]


@pytest.mark.parametrize("angle, cohesion, phi, kh, width, expected", INDEPENDENT)
def test_otimizacao_independente(angle, cohesion, phi, kh, width, expected):
    best = search(SlopeParams(10.0, angle), SoilParams(cohesion, phi, 18.0), width, kh=kh).critical
    assert best.fs == pytest.approx(expected, rel=0.012)


COMBINATIONS = {
    "seco": {},
    "camadas": {"layers": [SoilLayer(name="a", z_top=10.0, cohesion=15.0, phi_deg=25.0, unit_weight=18.0), SoilLayer(name="b", z_top=3.0, cohesion=8.0, phi_deg=18.0, unit_weight=19.0)]},
    "agua": {"pore_pressure": PorePressureParams("piezometric", z_water=4.0)},
    "sismo": {"kh": 0.15, "kv": 0.05},
    "sobrecarga": {"surcharge": SurchargeParams(40.0, 11.0, 13.0), "kh": 0.1},
    "rocha": {"bedrock": BedrockParams(top_profile=((0.0, -0.3), (30.0, 5.0)))},
    "trinca": {"crack": TensionCrackParams(depth=2.0, water=0.5)},
}


@pytest.mark.parametrize("method", ["bishop", "spencer"])
@pytest.mark.parametrize("name", COMBINATIONS)
def test_soma_das_pontas_com_o_trecho_2d(name, method):
    """O trecho central é o caso 2D com comprimento L: juntar as colunas dos dois dá o mesmo FS."""
    problem, length = COMBINATIONS[name], 20.0
    ends, v1, w1 = discretize_ellipsoid(SLOPE, SOIL, EllipsoidSurface(**SURFACE), GridParams(600, 200), **problem)
    middle, v2, w2 = discretize_cylinder(SLOPE, SOIL, 0.0, 14.0, 14.5, nx=2000, width_y=length, **problem)
    fs = solve_bishop_3d_columns(ends + middle, SOIL, v1 + v2, w1 + w2).fs
    if method == "spencer":
        fs = solve_spencer(ends + middle, SOIL, v1 + v2, w1 + w2, 0.0, 14.0, fs).fs
    flat = EllipsoidSurface(**SURFACE, center_length=length)
    found = solve_bishop_3d_ellipsoid(SLOPE, SOIL, flat, GridParams(200, 100), method=method, **problem)
    assert found.fs == pytest.approx(fs, rel=0.003)
    assert found.total_volume == pytest.approx(v1 + v2, rel=0.003)


def test_trecho_longo_tende_ao_caso_2d():
    columns, volume, weight = discretize_cylinder(SLOPE, SOIL, 0.0, 14.0, 14.5, nx=2000)
    plane = solve_bishop_3d_columns(columns, SOIL, volume, weight).fs
    values = [
        solve_bishop_3d_ellipsoid(SLOPE, SOIL, EllipsoidSurface(**SURFACE, center_length=length), GridParams(160, 60)).fs
        for length in (0.0, 20.0, 100.0, 5000.0)
    ]
    assert values == sorted(values, reverse=True)
    assert values[-1] == pytest.approx(plane, rel=0.002)


@pytest.mark.parametrize("ny", [2, 3, 7, 40, 41])
def test_malha_cobre_a_superficie(ny):
    flat = EllipsoidSurface(**SURFACE, center_length=20.0)
    columns, _, _ = discretize_ellipsoid(SLOPE, SOIL, flat, GridParams(40, ny))
    rows = sorted({(c.y, c.dy) for c in columns})
    for (y1, d1), (y2, d2) in zip(rows[:-1], rows[1:]):
        assert y2 - y1 == pytest.approx(0.5 * (d1 + d2))
    assert rows[0][0] == pytest.approx(-rows[-1][0])


def test_largura_menor_nao_usa_o_trecho():
    narrow = search(width=10.0).critical
    assert narrow.center_length == 0.0 and narrow.ry <= narrow.rx
    assert narrow.fs == pytest.approx(search(width=10.0, flat_center=False).critical.fs, abs=1e-9)
    wide, ellipsoid = search().critical, search(flat_center=False).critical
    assert ellipsoid.center_length == 0.0 and ellipsoid.ry > ellipsoid.rx
    assert wide.fs < 0.97 * ellipsoid.fs


@pytest.mark.parametrize(
    "problem",
    [{}, {"method": "spencer", "kh": 0.1}, {"crack": TensionCrackParams(depth=2.0, water=0.5)},
     {"bedrock": BedrockParams(z_top=1.0)}, {"pore_pressure": PorePressureParams("piezometric", z_water=4.0)}],
)
def test_aplicar_repete_a_busca(problem):
    best = search(**problem).critical
    assert best.center_length > 0.0 and best.width == pytest.approx(50.0, abs=0.01)
    again = solve_bishop_3d_ellipsoid(SLOPE, SOIL, surface_of(best), GridParams(best.nx, best.ny), **problem)
    assert again.fs == pytest.approx(best.fs, abs=1e-6)


@pytest.mark.parametrize("method", ["bishop", "spencer"])
def test_kh_critico(method):
    wide = search(objective="kh", method=method).critical
    assert wide.center_length > 0.0
    assert wide.kh_critical < search(objective="kh", method=method, flat_center=False).critical.kh_critical
    again = solve_critical_kh(SLOPE, SOIL, surface_of(wide), GridParams(wide.nx, wide.ny), method=method)
    assert again.kh == pytest.approx(wide.kh_critical, abs=1e-6)


def test_carga_finita():
    load = SurchargeParams(60.0, 11.0, 14.0, 0.0, 12.0)
    best = search(surcharge=load).critical
    again = solve_bishop_3d_ellipsoid(SLOPE, SOIL, surface_of(best), GridParams(best.nx, best.ny), surcharge=load)
    assert again.fs == pytest.approx(best.fs, abs=1e-6)
    fine = solve_bishop_3d_ellipsoid(SLOPE, SOIL, surface_of(best), GridParams(300, 300), surcharge=load)
    assert best.fs == pytest.approx(fine.fs, rel=0.005)


STAGED = PorePressureParams("drawdown_staged", z_water=8.0, z_drawdown=2.0)
CONSOLIDATED = SoilParams(20.0, 30.0, 18.0, c_r=15.0, phi_r_deg=18.0)
BERM = SlopeParams(profile=((0.0, 0.0), (5.0, 5.0), (9.0, 5.0), (14.0, 10.0)))


@pytest.mark.parametrize("slope, soil, problem", [(SlopeParams(10.0, 30.0), CONSOLIDATED, {"pore_pressure": STAGED}), (BERM, SOIL, {})])
def test_tres_estagios_e_berma(slope, soil, problem):
    best = search(slope, soil, **problem).critical
    assert best.center_length > 0.0
    assert best.fs < search(slope, soil, flat_center=False, **problem).critical.fs
    fine = solve_bishop_3d_ellipsoid(slope, soil, surface_of(best), GridParams(300, 300), **problem)
    assert best.fs == pytest.approx(fine.fs, rel=0.01)


def test_sismo_obliquo_mantem_o_elipsoide():
    problem = {"kh": 0.1, "direction": DirectionParams(45.0)}
    result = search(**problem)
    assert result.critical.center_length == 0.0 and result.critical.ry > result.critical.rx
    assert any("alongando o elipsoide" in w for w in result.warnings)
    with pytest.raises(ValueError, match="trecho central"):
        solve_bishop_3d_ellipsoid(SLOPE, SOIL, EllipsoidSurface(**SURFACE, center_length=5.0), **problem)


def test_entradas_recusadas():
    for length in (-1.0, math.nan, math.inf):
        with pytest.raises(ValueError, match="trecho central"):
            EllipsoidSurface(**SURFACE, center_length=length)
    corner = SlopeParams(10.0, 45.0, plan=PlanShape("corner", "convex", angle_deg=90.0))
    with pytest.raises(ValueError, match="trecho central"):
        solve_bishop_3d_ellipsoid(corner, SOIL, EllipsoidSurface(**SURFACE, center_length=5.0))


def test_api_igual_ao_navegador():
    client = TestClient(app)
    case = {"slope": {"height": 10.0, "slope_angle_deg": 45.0}, "soil": {"cohesion": 15.0, "phi_deg": 25.0, "unit_weight": 18.0}}
    payload = {**case, "search": {"max_width": 50.0}}
    found = json.loads(run_json("search_auto", json.dumps(payload)))["result"]
    assert found == client.post("/search/auto", json=payload).json()
    best = found["critical"]
    surface = {"type": "ellipsoid", **{k: best[k] for k in ("x0", "y0", "z0", "rx", "ry", "rz", "center_length")}}
    analysis = {**case, "surface": surface, "grid": {"nx": best["nx"], "ny": best["ny"]}}
    local = json.loads(run_json("analyze", json.dumps(analysis)))["result"]
    assert local["fs"] == client.post("/analyze", json=analysis).json()["fs"] == pytest.approx(best["fs"], abs=1e-6)
    bad = {**analysis, "surface": {**surface, "center_length": -1.0}}
    assert client.post("/analyze", json=bad).status_code == 422
