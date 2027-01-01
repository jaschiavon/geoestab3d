"""Testes do sismo pseudoestático (kh) e da sobrecarga na crista (Etapa 8)."""

import json
import math

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.api import app
from backend.browser import run_json
from backend.geometry import discretize_cylinder, discretize_ellipsoid, drawdown_pore_pressure
from backend.models import (
    EllipsoidSurface,
    GridParams,
    GridSearchConfig,
    PorePressureParams,
    SlopeParams,
    SoilLayer,
    SoilParams,
    SphereSurface,
    SurchargeParams,
)
from backend.search import auto_search_critical_surface, grid_search_critical_surface
from backend.solver import solve_bishop_3d, solve_bishop_3d_columns, solve_bishop_3d_ellipsoid

SLOPE = SlopeParams(10.0, 45.0)
SOIL = SoilParams(15.0, 25.0, 18.0)
SPHERE = SphereSurface(2.0, 0.0, 14.0, 15.0)
LAYERS = (SoilLayer("topo", 10.0, 15.0, 25.0, 18.0), SoilLayer("base", 4.0, 5.0, 15.0, 20.0))
STRIP = SurchargeParams(20.0, 10.0, 30.0)


def fs_3d(**kwargs):
    return solve_bishop_3d(SLOPE, SOIL, SPHERE, GridParams(50, 50), **kwargs).fs


def fs_2d(slope, soil, x0, z0, r, nx=1000, **kwargs):
    cols, vol, wt = discretize_cylinder(slope, soil, x0, z0, r, nx=nx, **kwargs)
    return solve_bishop_3d_columns(cols, soil, vol, wt, tol=1e-7).fs


# --- Sismo ---------------------------------------------------------------------------------------


def test_loukidis_circulo_do_manual_do_slide():
    """Loukidis et al. (2003), exemplo 1, no problema 62 do manual do Slide: Bishop = 0,987.

    H = 25 m, 3H:1V, c' = 25 kPa, phi' = 30°, gamma = 20 kN/m³, ru = 0,5, kh = 0,132. O círculo
    crítico (centro e raio) está na figura 62.5 do manual.
    """
    slope = SlopeParams(25.0, math.degrees(math.atan(1 / 3)))
    fs = fs_2d(
        slope, SoilParams(25.0, 30.0, 20.0), 22.259, 82.177, 85.138,
        pore_pressure=PorePressureParams("ru", ru=0.5), kh=0.132,
    )
    assert fs == pytest.approx(0.987, abs=0.001)


@pytest.mark.parametrize("kh, ru, referencia", [(0.432, 0.0, 0.991), (0.132, 0.5, 0.987)])
def test_loukidis_menor_fs_em_circulos_pelo_pe(kh, ru, referencia):
    """Mesmo problema, com o círculo crítico procurado entre os que passam pelo pé."""
    slope = SlopeParams(25.0, math.degrees(math.atan(1 / 3)))
    soil = SoilParams(25.0, 30.0, 20.0)
    pore = PorePressureParams("ru", ru=ru)
    menor = min(
        fs_2d(slope, soil, x0, z0, math.hypot(x0, z0), nx=200, pore_pressure=pore, kh=kh)
        for x0 in np.arange(8.0, 32.0, 2.0)
        for z0 in np.arange(65.0, 145.0, 5.0)
    )
    assert menor == pytest.approx(referencia, abs=0.003)


def test_fs_diminui_com_kh():
    valores = [fs_3d(kh=k) for k in (0.0, 0.05, 0.1, 0.2, 0.3)]
    assert valores == sorted(valores, reverse=True)
    assert valores[0] == fs_3d()


# --- Comparação com programa independente ----------------------------------------------------------

# xslope 1.2.2 (Jones, código aberto), Bishop 2D com 200 fatias: talude de 10 m a 45°, círculo com
# centro (2; 16) e R = 16,5 m, camadas LAYERS e nível d'água horizontal. O xslope não aplica o sismo
# à sobrecarga; nos casos com os dois, essa parcela é retirada antes de comparar.
XSLOPE = [
    ({}, 1.5447),
    ({"kh": 0.1}, 1.3025),
    ({"kh": 0.3}, 0.9758),
    ({"surcharge": SurchargeParams(50.0, 11.0, 14.0)}, 1.4336),
    ({"kh": 0.15, "surcharge": STRIP}, 1.1378),
    ({"layers": LAYERS}, 0.8891),
    ({"layers": LAYERS, "kh": 0.2}, 0.6243),
    ({"layers": LAYERS, "kh": 0.2, "surcharge": SurchargeParams(30.0, 12.0, 15.0)}, 0.6115),
    ({"pore_pressure": PorePressureParams("piezometric", z_water=4.0), "kh": 0.1, "surcharge": STRIP}, 1.1411),
    (
        {
            "layers": LAYERS,
            "pore_pressure": PorePressureParams("piezometric", z_water=4.0),
            "kh": 0.1,
            "surcharge": STRIP,
        },
        0.6548,
    ),
    ({"pore_pressure": PorePressureParams("ru", ru=0.3), "kh": 0.1, "surcharge": STRIP}, 0.9299),
]


@pytest.mark.parametrize("cargas, referencia", XSLOPE)
def test_combinacoes_contra_xslope(cargas, referencia):
    x0, z0, r = 2.0, 16.0, 16.5
    cols, vol, wt = discretize_cylinder(SLOPE, SOIL, x0, z0, r, nx=1000, **cargas)
    for c in cols:
        c.seismic_driving -= cargas.get("kh", 0.0) * c.surcharge_load * (z0 - c.z_top) / r
    assert solve_bishop_3d_columns(cols, SOIL, vol, wt).fs == pytest.approx(referencia, rel=0.001)


# --- Sobrecarga ----------------------------------------------------------------------------------


def test_capacidade_de_carga_analitica():
    """Faixa carregada em argila (phi = 0, sem peso): Nc = min 4*t/sen²(t) = 5,52 (Fellenius, 1927)."""
    c, b, q, borda = 20.0, 4.0, 100.0, 40.0
    soil = SoilParams(c, 0.0, 18.0)
    for t in (1.0, 1.1656, 1.3):
        r = b / math.sin(t)
        z0 = 10.0 + r * math.cos(t)
        cols, vol, wt = discretize_cylinder(
            SLOPE, soil, borda, z0, r, nx=4000, surcharge=SurchargeParams(q, borda, borda + b)
        )
        for col in cols:
            col.weight = 0.0
        fs = solve_bishop_3d_columns(cols, soil, vol, wt).fs
        assert fs * q / c == pytest.approx(4 * t / math.sin(t) ** 2, rel=0.002)
    assert 4 * 1.1656 / math.sin(1.1656) ** 2 == pytest.approx(5.52, abs=0.005)


@pytest.mark.parametrize("nx", [7, 24, 50])
def test_carga_total_nao_depende_da_malha(nx):
    """Colunas cortadas pelo limite da faixa recebem só a parte coberta."""
    faixa = SurchargeParams(30.0, 11.3, 13.1)
    cols, _, _ = discretize_cylinder(SLOPE, SOIL, 2.0, 14.0, 15.0, nx=nx, surcharge=faixa)
    assert sum(c.surcharge_load for c in cols) == pytest.approx(30.0 * 1.8)


def test_sobrecarga_nao_altera_a_poropressao():
    ru = PorePressureParams("ru", ru=0.3)
    com = discretize_ellipsoid(SLOPE, SOIL, EllipsoidSurface.from_sphere(SPHERE), GridParams(20, 20),
                               pore_pressure=ru, surcharge=STRIP)[0]
    sem = discretize_ellipsoid(SLOPE, SOIL, EllipsoidSurface.from_sphere(SPHERE), GridParams(20, 20),
                               pore_pressure=ru)[0]
    assert [c.pore_pressure for c in com] == [c.pore_pressure for c in sem]


# --- 3D ------------------------------------------------------------------------------------------


def _fs_por_integracao(rx, ry, rz, kh, faixa):
    """Bishop 3D por quadratura em coordenadas polares, sem usar a geometria do núcleo.

    Talude de 10 m a 45°, camadas LAYERS e centro em (2; 0; 14).
    """
    nr, nt = 700, 720
    rho = (np.arange(nr) + 0.5) / nr
    ang = (np.arange(nt) + 0.5) * 2 * np.pi / nt
    rho, ang = np.meshgrid(rho, ang)
    x = 2.0 + rx * rho * np.cos(ang)
    dy = ry * rho * np.sin(ang)
    area = rx * ry * rho / nr * 2 * np.pi / nt
    s = np.sqrt(1 - rho**2)
    zb, zt = 14.0 - rz * s, np.clip(x, 0.0, 10.0)
    ok = zt > zb
    x, dy, area, s, zb, zt = (v[ok] for v in (x, dy, area, s, zb, zt))
    h1 = np.maximum(0, zt - np.maximum(zb, 4.0))  # camada de cima, 18 kN/m³
    h2 = np.maximum(0, np.minimum(zt, 4.0) - zb)  # camada de baixo, 20 kN/m³
    w = 18 * h1 + 20 * h2
    m = 18 * h1 * (14 - (zt - h1 / 2)) + 20 * h2 * (14 - (zb + h2 / 2))
    q = np.where((x >= faixa.x_start) & (x <= faixa.x_end), faixa.q, 0.0)
    gx = rz * (x - 2.0) / (rx**2 * s)
    gy = rz * dy / (ry**2 * s)
    sen, cos = gx / np.sqrt(1 + gx**2), 1 / np.sqrt(1 + gx**2 + gy**2)
    braco = np.hypot(x - 2.0, 14 - zb)  # momento em torno do eixo, e não soma de forças
    motor = (area * braco * ((w + q) * sen + kh * (m + q * (14 - zt)) / braco)).sum()
    c = np.where(zb < 4, 5.0, 15.0)
    tan = np.tan(np.radians(np.where(zb < 4, 15.0, 25.0)))
    fs = 1.0
    for _ in range(100):
        fs = (area * braco * (c + (w + q) * tan) / (cos + sen * tan / fs)).sum() / motor
    return fs


@pytest.mark.parametrize("ry", [15.0, 9.0])
@pytest.mark.parametrize("kh, q", [(0.0, 40.0), (0.2, 0.0), (0.2, 40.0)])
def test_3d_contra_integracao_independente(ry, kh, q):
    faixa = SurchargeParams(q, 10.5, 14.0)
    res = solve_bishop_3d_ellipsoid(
        SLOPE, SOIL, EllipsoidSurface(2.0, 0.0, 14.0, 15.0, ry, 15.0), GridParams(200, 200),
        layers=LAYERS, kh=kh, surcharge=faixa,
    )
    assert res.fs == pytest.approx(_fs_por_integracao(15.0, ry, 15.0, kh, faixa), rel=0.003)


def test_faixa_central_de_elipsoide_longo_equivale_ao_2d():
    longo = EllipsoidSurface(2.0, 0.0, 14.0, 15.0, 1e5, 15.0)
    cargas = {"kh": 0.15, "surcharge": STRIP, "layers": LAYERS}
    cols, vol, wt = discretize_ellipsoid(SLOPE, SOIL, longo, GridParams(400, 2), y_half_width=1.0, **cargas)
    fs = solve_bishop_3d_columns(cols, SOIL, vol, wt, tol=1e-7).fs
    assert fs == pytest.approx(fs_2d(SLOPE, SOIL, 2.0, 14.0, 15.0, nx=400, **cargas), rel=1e-6)


# --- Buscas, payload didático e interfaces ---------------------------------------------------------


def test_buscas_consideram_as_cargas():
    cargas = {"kh": 0.1, "surcharge": STRIP}
    critica = auto_search_critical_surface(SLOPE, SOIL, **cargas).critical
    aplicada = solve_bishop_3d(
        SLOPE, SOIL, SphereSurface(critica.x0, 0.0, critica.z0, critica.rx), GridParams(critica.nx, critica.ny), **cargas
    )
    assert aplicada.fs == critica.fs < fs_3d(**cargas)
    grade = GridSearchConfig((2.0,), (0.0,), (14.0,), (15.0,))
    assert grid_search_critical_surface(SLOPE, SOIL, grade, GridParams(50, 50), **cargas).critical.fs == fs_3d(**cargas)


def test_rebaixamento_com_sismo_e_sobrecarga():
    cargas = {"kh": 0.1, "surcharge": STRIP}
    depois = fs_3d(pore_pressure=drawdown_pore_pressure(SLOPE, 6.0, 0.0), **cargas)
    antes = fs_3d(pore_pressure=PorePressureParams("piezometric", z_water=6.0), **cargas)
    assert depois < antes < fs_3d(pore_pressure=PorePressureParams("piezometric", z_water=6.0))


def test_payload_didatico_reconstroi_as_parcelas():
    res = solve_bishop_3d(
        SLOPE, SOIL, SPHERE, GridParams(20, 20), layers=LAYERS, kh=0.1, surcharge=STRIP, include_didactic=True
    )
    assert res.didactic["summary"]["rebuilt_fs"] == pytest.approx(res.fs, rel=1e-3)
    for c in res.didactic["columns"]:
        s = 0.1 * (c["weight"] * (14 - c["z_cg"]) + c["surcharge_load"] * (14 - c["z_top"]))
        s /= math.hypot(c["x"] - 2.0, 14 - c["z_base"])
        d = (c["weight"] + c["surcharge_load"]) * c["sin_alpha_x"] + s
        assert c["seismic_driving"] == pytest.approx(s)
        assert c["driving_term"] == pytest.approx(d)


def test_aviso_quando_a_sobrecarga_nao_alcanca_a_cunha():
    longe = SurchargeParams(50.0, 60.0, 70.0)
    res = solve_bishop_3d(SLOPE, SOIL, SPHERE, GridParams(50, 50), surcharge=longe)
    assert res.fs == fs_3d()
    assert any("fora da cunha" in w for w in res.warnings)
    assert not solve_bishop_3d(SLOPE, SOIL, SPHERE, surcharge=STRIP).warnings


INVALIDAS = [
    {"kh": -0.1},
    {"kh": 1.0},
    {"surcharge": {"q": -5, "x_start": 10, "x_end": 20}},
    {"surcharge": {"q": 5, "x_start": 20, "x_end": 20}},
    {"surcharge": {"q": 5, "x_start": 8, "x_end": 20}},
]


@pytest.mark.parametrize("rota, tipo", [("/analyze", "analyze"), ("/search/auto", "search_auto"), ("/search", "search")])
def test_api_e_navegador_iguais_e_com_os_mesmos_erros(rota, tipo):
    client = TestClient(app)
    base = {
        "slope": {"height": 10, "slope_angle_deg": 45},
        "soil": {"cohesion": 15, "phi_deg": 25, "unit_weight": 18},
    }
    if tipo == "analyze":
        base |= {"surface": {"type": "sphere", "x0": 2, "y0": 0, "z0": 14, "radius": 15}, "include_didactic": True}
    elif tipo == "search":
        base |= {"x0_values": [0, 2], "y0_values": [0], "z0_values": [14], "radius_values": [15]}
    cargas = {"kh": 0.1, "surcharge": {"q": 20, "x_start": 10, "x_end": 20}}
    local = json.loads(run_json(tipo, json.dumps({**base, **cargas})))["result"]
    assert local == client.post(rota, json={**base, **cargas}).json()

    for invalida in INVALIDAS:
        assert client.post(rota, json={**base, **invalida}).status_code == 422
        assert json.loads(run_json(tipo, json.dumps({**base, **invalida})))["error"]


def test_crista_aceita_cota_arredondada():
    """tan(26,565°) põe a crista em x = 24,4001; o usuário informa 24,4."""
    slope = SlopeParams(12.2, 26.565)
    faixa = SurchargeParams(10.0, 24.4, 30.0)
    assert solve_bishop_3d(slope, SOIL, SphereSurface(6.1, 0, 21.3, 24.4), surcharge=faixa).converged
