"""Testes das camadas com topo por pontos (Etapa 9)."""

import json
import math

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.api import app
from backend.browser import run_json
from backend.geometry import discretize_cylinder
from backend.models import (
    AutoSearchConfig,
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

# Talude de 10 m, 2H:1V, com pé em (30; 25) e crista em (50; 35)
SLOPE = SlopeParams(10.0, math.degrees(math.atan(0.5)), 30.0, 25.0)
SOIL = SoilParams(0.0, 38.0, 19.5)

# Problemas 1(c) e 1(d) da ACADS (Giam e Donald, 1989). O solo 2 termina em x = 40.
ACADS = (
    SoilLayer("Solo 1", 35.0, 0.0, 38.0, 19.5),
    SoilLayer("Solo 2", None, 5.3, 23.0, 19.5, ((30, 25), (40, 27), (50, 29), (54, 31), (70, 31))),
    SoilLayer("Solo 3", None, 7.2, 20.0, 19.5, ((30, 25), (40, 27), (52, 24), (70, 24))),
)
# A camada B aflora na face em (34; 27), e o topo da C cruza o da B em (50; 31)
MERGULHO = (
    SoilLayer("A", 35.0, 6.0, 32.0, 18.0),
    SoilLayer("B", None, 4.0, 20.0, 20.0, ((34, 27), (50, 31))),
    SoilLayer("C", None, 15.0, 26.0, 21.0, ((30, 21), (54, 33))),
)
AGUA = PorePressureParams("piezometric", water_profile=((10, 25), (30, 25), (50, 31), (80, 33)))
RU = PorePressureParams("ru", ru=0.25)
FAIXA = SurchargeParams(30.0, 50.0, 54.0)

CIRCULO_C = (34.54, 42.48, 18.21)
CIRCULO_D = (34.41, 44.99, 20.58)
CIRCULO_M = (35.0, 45.0, 22.5)


def colunas_2d(layers, circulo, nx=2000, **cargas):
    return discretize_cylinder(SLOPE, SOIL, *circulo, nx=nx, layers=layers, **cargas)


def fs_2d(layers, circulo, **kwargs):
    cols, vol, wt = colunas_2d(layers, circulo, **kwargs)
    return solve_bishop_3d_columns(cols, SOIL, vol, wt, tol=1e-6).fs


# --- ACADS 1(c) e 1(d) -----------------------------------------------------------------------------


@pytest.mark.parametrize("kh, circulo, slide", [(0.0, CIRCULO_C, 1.405), (0.15, CIRCULO_D, 1.014)])
def test_acads_em_2d(kh, circulo, slide):
    """Bishop 2D no Slide: 1,405 e 1,014 (Scoops3D, USGS TM 14-A1, tabela 6.16)."""
    assert fs_2d(ACADS, circulo, kh=kh) == pytest.approx(slide, rel=0.003)
    x0, z0, r = circulo
    menor = min(
        fs_2d(ACADS, (x0 + a, z0 + b, r + b + c), kh=kh, nx=400)
        for a in (-1, 0, 1) for b in (-1.5, 0, 1.5) for c in (-0.5, 0, 0.5)
    )
    assert menor == pytest.approx(slide, rel=0.005)


@pytest.mark.parametrize("kh, scoops3d, slide3", [(0.0, 1.51, 1.519), (0.15, 1.09, 1.093)])
def test_acads_em_3d_pela_busca(kh, scoops3d, slide3):
    """Esfera crítica: Scoops3D e CLARA-W (TM 14-A1, tabela 6.11) e Slide3 (problemas 3 e 5)."""
    res = auto_search_critical_surface(SLOPE, SOIL, AutoSearchConfig(), layers=ACADS, kh=kh)
    assert res.critical.fs == pytest.approx(scoops3d, rel=0.01)
    assert res.critical.fs == pytest.approx(slide3, rel=0.005)
    assert not res.warnings

    c = res.critical
    aplicada = solve_bishop_3d(
        SLOPE, SOIL, SphereSurface(c.x0, 0.0, c.z0, c.rx), GridParams(c.nx, c.ny), layers=ACADS, kh=kh
    )
    grade = GridSearchConfig((c.x0,), (0.0,), (c.z0,), (c.rx,))
    na_grade = grid_search_critical_surface(SLOPE, SOIL, grade, GridParams(c.nx, c.ny), layers=ACADS, kh=kh)
    assert aplicada.fs == c.fs == na_grade.critical.fs


# --- Combinações contra programa independente --------------------------------------------------------

CARGAS = {
    "seco": {},
    "sismo": {"kh": 0.15},
    "agua": {"pore_pressure": AGUA},
    "ru e sismo": {"pore_pressure": RU, "kh": 0.1},
    "sobrecarga": {"surcharge": FAIXA},
    "tudo": {"pore_pressure": AGUA, "kh": 0.1, "surcharge": FAIXA},
}
# xslope 1.2.2 (Jones, código aberto), Bishop 2D com 400 fatias e solos dados por polígonos. O xslope
# não aplica o sismo à sobrecarga; essa parcela é retirada antes de comparar.
XSLOPE = [
    (ACADS, CIRCULO_C, (1.4031, 1.0158, 1.1022, 0.8346, 1.3732, 0.8622)),
    (ACADS, CIRCULO_D, (1.4118, 1.0142, 1.1207, 0.8322, 1.3595, 0.8671)),
    (MERGULHO, CIRCULO_M, (1.9371, 1.3708, 1.4203, 1.1797, 1.8262, 1.0687)),
]


@pytest.mark.parametrize("layers, circulo, referencias", XSLOPE, ids=["1c", "1d", "mergulho"])
def test_combinacoes_contra_xslope(layers, circulo, referencias):
    x0, z0, r = circulo
    for (nome, cargas), ref in zip(CARGAS.items(), referencias, strict=True):
        cols, vol, wt = colunas_2d(layers, circulo, **cargas)
        for c in cols:
            c.seismic_driving -= cargas.get("kh", 0.0) * c.surcharge_load * (z0 - c.z_top) / r
        assert solve_bishop_3d_columns(cols, SOIL, vol, wt, tol=1e-6).fs == pytest.approx(ref, rel=0.001), nome


# --- 3D contra integração independente ----------------------------------------------------------------


def _fs_por_integracao(rx, ry, rz, kh, q, agua):
    """Bishop 3D por quadratura em coordenadas polares, com as camadas MERGULHO escritas à parte."""
    x0, z0, nr, nt = 35.0, 45.0, 900, 900
    rho, ang = np.meshgrid((np.arange(nr) + 0.5) / nr, (np.arange(nt) + 0.5) * 2 * np.pi / nt)
    x, dy = x0 + rx * rho * np.cos(ang), ry * rho * np.sin(ang)
    area = rx * ry * rho / nr * 2 * np.pi / nt
    s = np.sqrt(1 - rho**2)
    zb, zt = z0 - rz * s, np.clip(25 + (x - 30) / 2, 25, 35)
    ok = zt > zb
    x, dy, area, s, zb, zt = (v[ok] for v in (x, dy, area, s, zb, zt))
    tb = np.interp(x, [34, 50], [27, 31])
    tc = np.minimum(tb, np.interp(x, [30, 54], [21, 33]))
    w = m = 0.0
    for topo, fundo, gama in ((zt, tb, 18.0), (tb, tc, 20.0), (tc, zb, 21.0)):
        alto, baixo = np.minimum(zt, topo), np.maximum(zb, fundo)
        parte = gama * np.maximum(0, alto - baixo)
        w, m = w + parte, m + parte * (z0 - (alto + baixo) / 2)
    na_base = [zb > tb, zb > tc]
    c, tan = np.select(na_base, [6.0, 4.0], 15.0), np.tan(np.radians(np.select(na_base, [32.0, 20.0], 26.0)))
    u = 9.81 * np.maximum(0, np.interp(x, [10, 30, 50, 80], [25, 25, 31, 33]) - zb) if agua else 0.0
    p = np.where((x >= 50) & (x <= 54), q, 0.0)
    gx, gy = rz * (x - x0) / (rx**2 * s), rz * dy / (ry**2 * s)
    sen, cos = gx / np.sqrt(1 + gx**2), 1 / np.sqrt(1 + gx**2 + gy**2)
    braco = np.hypot(x - x0, z0 - zb)  # momento em torno do eixo, e não soma de forças
    motor = (area * braco * ((w + p) * sen + kh * (m + p * (z0 - zt)) / braco)).sum()
    fs = 1.0
    for _ in range(100):
        fs = (area * braco * (c + (w + p - u) * tan) / (cos + sen * tan / fs)).sum() / motor
    return fs


@pytest.mark.parametrize("ry", [22.5, 14.0])
@pytest.mark.parametrize("kh, q, agua", [(0.0, 0.0, False), (0.15, 0.0, True), (0.15, 30.0, True)])
def test_3d_contra_integracao_independente(ry, kh, q, agua):
    res = solve_bishop_3d_ellipsoid(
        SLOPE, SOIL, EllipsoidSurface(35.0, 0.0, 45.0, 22.5, ry, 22.5), GridParams(200, 200), layers=MERGULHO,
        kh=kh, surcharge=SurchargeParams(q, 50.0, 54.0), pore_pressure=AGUA if agua else None,
    )
    assert res.fs == pytest.approx(_fs_por_integracao(22.5, ry, 22.5, kh, q, agua), rel=0.002)


# --- Hipóteses geométricas ----------------------------------------------------------------------------


def test_topo_por_pontos_na_horizontal_equivale_a_z_top():
    esfera, grid = SphereSurface(35.0, 0.0, 45.0, 22.5), GridParams(30, 30)
    cotas = (35.0, 29.0, 26.0)
    solos = [(f"s{k}", 5.0 + k, 30.0 - 4 * k, 18.0 + k) for k in range(3)]
    por_cota = [SoilLayer(n, z, c, f, g) for z, (n, c, f, g) in zip(cotas, solos)]
    por_pontos = [SoilLayer(n, None, c, f, g, ((0, z), (90, z))) for z, (n, c, f, g) in zip(cotas, solos)]
    a, b = (
        solve_bishop_3d(SLOPE, SOIL, esfera, grid, layers=layers, kh=0.1, pore_pressure=AGUA)
        for layers in (por_cota, por_pontos)
    )
    assert a.fs == b.fs
    assert a.columns == b.columns
    # só com topos horizontais, a ordem da lista não importa
    assert solve_bishop_3d(SLOPE, SOIL, esfera, grid, layers=por_cota[::-1], kh=0.1, pore_pressure=AGUA).fs == a.fs


def test_afloramento_prolongamento_e_peso():
    cols, _, _ = colunas_2d(MERGULHO, CIRCULO_M, nx=400, kh=0.1)
    for c in cols:
        tb = np.interp(c.x, [34, 50], [27, 31])
        tc = min(tb, np.interp(c.x, [30, 54], [21, 33]))
        hb = [max(0.0, min(c.z_top, a) - max(c.z_base, b)) for a, b in ((99, tb), (tb, tc), (tc, -99))]
        assert sum(hb) == pytest.approx(c.height)
        assert c.weight == pytest.approx(c.dx * (18 * hb[0] + 20 * hb[1] + 21 * hb[2]))
        assert c.layer_name == ("A" if c.z_base > tb else "B" if c.z_base > tc else "C")
        assert c.z_base < c.z_cg < c.z_top
    assert "A" not in {c.layer_name for c in cols if c.x < 34}
    assert "B" not in {c.layer_name for c in cols if c.x > 50}


def test_camadas_que_se_cruzam_vale_a_de_cima_com_aviso():
    esfera = SphereSurface(35.0, 0.0, 45.0, 22.5)
    res = solve_bishop_3d(SLOPE, SOIL, esfera, layers=MERGULHO)
    assert len(res.warnings) == 1 and "'C' passa acima" in res.warnings[0]
    cortada = SoilLayer("C", None, 15.0, 26.0, 21.0, ((30, 21), (50, 31), (54, 31)))
    limpa = solve_bishop_3d(SLOPE, SOIL, esfera, layers=(*MERGULHO[:2], cortada))
    assert limpa.fs == pytest.approx(res.fs, rel=1e-12)
    assert not limpa.warnings
    # cruzamento fora da cunha não gera aviso
    longe = SoilLayer("C", None, 15.0, 26.0, 21.0, ((30, 21), (58, 22), (70, 40)))
    assert not solve_bishop_3d(SLOPE, SOIL, esfera, layers=(*MERGULHO[:2], longe)).warnings


@pytest.mark.parametrize("por_pontos", [False, True])
def test_primeira_camada_vai_ate_o_terreno(por_pontos):
    """Antes, a base acima do topo da primeira camada recebia a resistência da camada mais profunda."""
    slope, esfera, grid = SlopeParams(10, 45), SphereSurface(2, 0, 14, 15), GridParams(30, 30)

    def topo(z):
        return SoilLayer("A", None if por_pontos else z, 15, 25, 18, ((0, z), (20, z)) if por_pontos else None)

    base = SoilLayer("B", 4, 1, 5, 18)
    baixa = solve_bishop_3d(slope, SOIL, esfera, grid, layers=[topo(8.0), base])
    cheia = solve_bishop_3d(slope, SOIL, esfera, grid, layers=[topo(10.0), base])
    assert baixa.fs == cheia.fs == pytest.approx(0.426608, abs=1e-6)
    assert {c.layer_name for c in baixa.columns if c.z_base > 8} == {"A"}
    assert "abaixo do terreno" in baixa.warnings[0]
    assert not cheia.warnings


# --- Interfaces ---------------------------------------------------------------------------------------


def _pedido(tipo, layers):
    base = {
        "slope": {"height": 10, "slope_angle_deg": SLOPE.slope_angle_deg, "x_toe": 30, "z_base": 25},
        "soil": {"cohesion": 0, "phi_deg": 38, "unit_weight": 19.5},
        "layers": layers,
        "pore_pressure": {"mode": "drawdown", "z_water": 31, "z_drawdown": 26},
        "kh": 0.05,
        "surcharge": {"q": 20, "x_start": 50, "x_end": 55},
    }
    if tipo == "analyze":
        esfera = {"type": "sphere", "x0": 34, "y0": 0, "z0": 44, "radius": 20.5}
        return {**base, "surface": esfera, "include_didactic": True}
    if tipo == "search":
        return {**base, "x0_values": [33, 35], "y0_values": [0], "z0_values": [44], "radius_values": [20.5]}
    return base


def _json(layers):
    return [
        {"name": c.name, "cohesion": c.cohesion, "phi_deg": c.phi_deg, "unit_weight": c.unit_weight}
        | ({"top_profile": [list(p) for p in c.top_profile]} if c.top_profile else {"z_top": c.z_top})
        for c in layers
    ]


ROTAS = [("/analyze", "analyze"), ("/search/auto", "search_auto"), ("/search", "search")]


@pytest.mark.parametrize("rota, tipo", ROTAS)
def test_api_e_navegador_iguais(rota, tipo):
    pedido = _pedido(tipo, _json(MERGULHO))
    local = json.loads(run_json(tipo, json.dumps(pedido)))["result"]
    assert local == TestClient(app).post(rota, json=pedido).json()
    if tipo == "analyze":
        assert {c["layer_name"] for c in local["didactic"]["columns"]} == {"A", "B", "C"}


@pytest.mark.parametrize("rota, tipo", ROTAS)
@pytest.mark.parametrize(
    "topo, mensagem",
    [
        ({}, "Informe a cota"),
        ({"top_profile": []}, "ao menos 2 pontos"),
        ({"top_profile": [[30, 25]]}, "ao menos 2 pontos"),
        ({"top_profile": [[30, 25], [30, 27]]}, "mesmo x"),
    ],
)
def test_topos_invalidos(rota, tipo, topo, mensagem):
    camada = {"name": "X", "cohesion": 5, "phi_deg": 20, "unit_weight": 19, **topo}
    pedido = _pedido(tipo, [*_json(ACADS[:1]), camada])
    resposta = TestClient(app).post(rota, json=pedido)
    assert resposta.status_code == 422 and mensagem in resposta.json()["detail"]
    assert mensagem in json.loads(run_json(tipo, json.dumps(pedido)))["error"]
