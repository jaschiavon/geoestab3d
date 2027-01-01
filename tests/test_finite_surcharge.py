"""Testes da sobrecarga retangular, com comprimento finito em y (Etapa 10)."""

import json
import math

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.api import app
from backend.browser import run_json
from backend.geometry import discretize_cylinder, discretize_ellipsoid
from backend.models import (
    AutoSearchConfig,
    EllipsoidSurface,
    GridParams,
    PorePressureParams,
    SlopeParams,
    SoilLayer,
    SoilParams,
    SphereSurface,
    SurchargeParams,
)
from backend.search import RY_RATIOS, auto_search_critical_surface
from backend.solver import solve_bishop_3d, solve_bishop_3d_ellipsoid

SLOPE = SlopeParams(10.0, 45.0)
SOIL = SoilParams(15.0, 25.0, 18.0)
SPHERE = SphereSurface(2.0, 0.0, 14.0, 15.0)
LAYERS = (SoilLayer("topo", 10.0, 15.0, 25.0, 18.0), SoilLayer("base", 4.0, 5.0, 15.0, 20.0))
AGUA = PorePressureParams("piezometric", water_profile=((0.0, 0.0), (10.0, 4.0)))


def carga(length=None, y=0.0, q=40.0, x1=10.5, x2=14.0):
    return SurchargeParams(q, x1, x2, y_center=y, length=length)


def fs_3d(surcharge, **kwargs):
    return solve_bishop_3d(SLOPE, SOIL, SPHERE, GridParams(50, 50), surcharge=surcharge, **kwargs).fs


# --- Núcleo --------------------------------------------------------------------------------------


@pytest.mark.parametrize("n", [21, 50, 83])
@pytest.mark.parametrize("y", [0.0, 1.37])
def test_carga_total_nao_depende_da_malha(n, y):
    """Colunas cortadas pela borda, em x ou em y, recebem só a parte coberta."""
    area = carga(3.3, y, 30.0, 10.3, 12.1)
    cols, _, _ = discretize_ellipsoid(SLOPE, SOIL, EllipsoidSurface.from_sphere(SPHERE), GridParams(n, n), surcharge=area)
    assert sum(c.surcharge_load for c in cols) == pytest.approx(30.0 * 1.8 * 3.3)


def test_comprimento_maior_que_a_cunha_equivale_ao_ilimitado():
    assert fs_3d(carga(1000.0)) == pytest.approx(fs_3d(carga()), rel=1e-12)


def test_fs_diminui_com_o_comprimento_ate_o_caso_ilimitado():
    valores = [fs_3d(None)] + [fs_3d(carga(L)) for L in (1.0, 3.0, 6.0, 12.0)] + [fs_3d(carga())]
    assert valores == sorted(valores, reverse=True)
    assert len(set(valores)) == len(valores)


def test_cunha_e_carga_deslocadas_juntas_dao_o_mesmo_fs():
    movida = solve_bishop_3d(SLOPE, SOIL, SphereSurface(2.0, 7.0, 14.0, 15.0), GridParams(50, 50), surcharge=carga(4.0, 7.0))
    assert movida.fs == pytest.approx(fs_3d(carga(4.0)), rel=1e-9)
    assert fs_3d(carga(4.0, 3.0)) == pytest.approx(fs_3d(carga(4.0, -3.0)), rel=1e-9)


def test_aviso_quando_a_carga_fica_ao_lado_da_cunha():
    res = solve_bishop_3d(SLOPE, SOIL, SPHERE, GridParams(50, 50), surcharge=carga(4.0, 40.0))
    assert res.fs == fs_3d(None)
    assert any("fora da cunha" in w for w in res.warnings)


def test_meia_cunha_e_caso_2d_recusam_carga_incompativel():
    elipsoide = EllipsoidSurface.from_sphere(SPHERE)
    with pytest.raises(ValueError, match="centrada"):
        discretize_ellipsoid(SLOPE, SOIL, elipsoide, GridParams(20, 20), half=True, surcharge=carga(4.0, 1.0))
    with pytest.raises(ValueError, match="2D"):
        discretize_cylinder(SLOPE, SOIL, 2.0, 14.0, 15.0, surcharge=carga(4.0))


# --- Integração independente -----------------------------------------------------------------------


def _fs_por_integracao(ry, kh, area_q, agua):
    """Bishop 3D por quadratura em coordenadas polares, sem usar a geometria do núcleo.

    Talude de 10 m a 45°, camadas LAYERS, centro em (2; 0; 14) e rx = rz = 15 m. O nível d'água
    vai da cota 0, no pé, à cota 4, na crista, sempre abaixo do terreno.
    """
    nr, nt, rx, rz = 1000, 1440, 15.0, 15.0
    rho, ang = np.meshgrid((np.arange(nr) + 0.5) / nr, (np.arange(nt) + 0.5) * 2 * np.pi / nt)
    x, y = 2.0 + rx * rho * np.cos(ang), ry * rho * np.sin(ang)
    area = rx * ry * rho / nr * 2 * np.pi / nt
    s = np.sqrt(1 - rho**2)
    zb, zt = 14.0 - rz * s, np.clip(x, 0.0, 10.0)
    ok = zt > zb
    x, y, area, s, zb, zt = (v[ok] for v in (x, y, area, s, zb, zt))
    h1 = np.maximum(0, zt - np.maximum(zb, 4.0))
    h2 = np.maximum(0, np.minimum(zt, 4.0) - zb)
    w = 18 * h1 + 20 * h2
    m = 18 * h1 * (14 - (zt - h1 / 2)) + 20 * h2 * (14 - (zb + h2 / 2))
    dentro = (x >= area_q.x_start) & (x <= area_q.x_end) & (abs(y - area_q.y_center) <= area_q.length / 2)
    q = np.where(dentro, area_q.q, 0.0)
    u = 9.81 * np.maximum(0, 0.4 * np.clip(x, 0.0, 10.0) - zb) if agua else 0.0
    gx, gy = rz * (x - 2.0) / (rx**2 * s), rz * y / (ry**2 * s)
    sen, cos = gx / np.sqrt(1 + gx**2), 1 / np.sqrt(1 + gx**2 + gy**2)
    braco = np.hypot(x - 2.0, 14 - zb)  # momento em torno do eixo, e não soma de forças
    motor = (area * braco * ((w + q) * sen + kh * (m + q * (14 - zt)) / braco)).sum()
    c = np.where(zb < 4, 5.0, 15.0)
    tan = np.tan(np.radians(np.where(zb < 4, 15.0, 25.0)))
    fs = 1.0
    for _ in range(100):
        fs = (area * braco * (c + (w + q - u) * tan) / (cos + sen * tan / fs)).sum() / motor
    return fs


@pytest.mark.parametrize("ry", [15.0, 9.0])
@pytest.mark.parametrize("y", [0.0, 2.5])
@pytest.mark.parametrize("kh, agua", [(0.0, False), (0.2, False), (0.0, True), (0.2, True)])
def test_3d_contra_integracao_independente(ry, y, kh, agua):
    area = carga(4.0, y, 80.0)
    res = solve_bishop_3d_ellipsoid(
        SLOPE, SOIL, EllipsoidSurface(2.0, 0.0, 14.0, 15.0, ry, 15.0), GridParams(200, 200),
        layers=LAYERS, kh=kh, surcharge=area, pore_pressure=AGUA if agua else None,
    )
    assert res.fs == pytest.approx(_fs_por_integracao(ry, kh, area, agua), rel=0.003)


# --- Buscas ----------------------------------------------------------------------------------------


# Cheng, Li e Yang (2015), NHESS 15, 2227-2240: H = 6 m, 45°, c = phi = 20, gamma = 20 kN/m³ e
# 100 kPa em B = 2 m, a 1 m da crista. FS por redução de resistência (FLAC3D) para cada L/B.
@pytest.mark.parametrize("l_b, flac3d", [(8, 1.30), (6, 1.33)])
def test_cheng_2015(l_b, flac3d):
    res = auto_search_critical_surface(
        SlopeParams(6.0, 45.0), SoilParams(20.0, 20.0, 20.0),
        AutoSearchConfig(surface_type="ellipsoid", try_ry_ratios=True),
        surcharge=SurchargeParams(100.0, 7.0, 9.0, length=2.0 * l_b),
    )
    assert res.critical.fs == pytest.approx(flac3d, rel=0.06)


def _aplicar(critica, **cargas):
    elipsoide = EllipsoidSurface(critica.x0, critica.y0, critica.z0, critica.rx, critica.ry, critica.rz)
    return solve_bishop_3d_ellipsoid(SLOPE, SOIL, elipsoide, GridParams(critica.nx, critica.ny), **cargas).fs


def test_busca_centra_a_cunha_na_carga():
    area = carga(4.0, 7.0, 80.0)
    critica = auto_search_critical_surface(SLOPE, SOIL, surcharge=area).critical
    centrada = auto_search_critical_surface(SLOPE, SOIL, surcharge=carga(4.0, 0.0, 80.0)).critical
    assert critica.y0 == 7.0
    assert critica.fs == pytest.approx(centrada.fs, abs=1e-6)
    assert _aplicar(critica, surcharge=area) == critica.fs


def test_busca_com_y0_informado_usa_a_cunha_inteira():
    area = carga(4.0, 3.0, 80.0)
    fora = auto_search_critical_surface(SLOPE, SOIL, AutoSearchConfig(y0=0.0), surcharge=area).critical
    assert fora.y0 == 0.0
    assert _aplicar(fora, surcharge=area) == fora.fs
    assert fora.fs >= auto_search_critical_surface(SLOPE, SOIL, surcharge=area).critical.fs


def test_proporcoes_do_elipsoide_ficam_com_o_menor_fs():
    area = carga(4.0, 0.0, 80.0)
    todas = auto_search_critical_surface(
        SLOPE, SOIL, AutoSearchConfig(surface_type="ellipsoid", try_ry_ratios=True), surcharge=area
    )
    uma_a_uma = [
        auto_search_critical_surface(SLOPE, SOIL, AutoSearchConfig(surface_type="ellipsoid", ry_ratio=r), surcharge=area)
        for r in RY_RATIOS
    ]
    assert todas.critical.fs == min(r.critical.fs for r in uma_a_uma)
    assert todas.n_total == sum(r.n_total for r in uma_a_uma)
    assert todas.candidates[0] == todas.critical
    na_ponta = todas.critical.ry / todas.critical.rx in (RY_RATIOS[0], RY_RATIOS[-1])
    assert any("proporção" in w for w in todas.warnings) == na_ponta


# --- API e navegador -------------------------------------------------------------------------------

BASE = {
    "slope": {"height": 10, "slope_angle_deg": 45},
    "soil": {"cohesion": 15, "phi_deg": 25, "unit_weight": 18},
}
AREA = {"q": 80, "x_start": 10.5, "x_end": 14, "y_center": 2, "length": 4}
SUPERFICIE = {"surface": {"type": "sphere", "x0": 2, "y0": 0, "z0": 14, "radius": 15}, "include_didactic": True}
GRADE = {"x0_values": [0, 2], "y0_values": [0, 2], "z0_values": [14], "radius_values": [15]}
PROPORCOES = {"search": {"surface_type": "ellipsoid", "try_ry_ratios": True}}


@pytest.mark.parametrize(
    "rota, tipo, extra",
    [("/analyze", "analyze", SUPERFICIE), ("/search", "search", GRADE), ("/search/auto", "search_auto", PROPORCOES)],
)
def test_api_e_navegador_iguais_e_com_os_mesmos_erros(rota, tipo, extra):
    client = TestClient(app)
    req = {**BASE, **extra, "surcharge": AREA}
    local = json.loads(run_json(tipo, json.dumps(req)))["result"]
    assert local == client.post(rota, json=req).json()
    invalidas = [{**req, "surcharge": {**AREA, "length": v}} for v in (0, -2)]
    if tipo == "search_auto":
        invalidas.append({**req, "search": {"surface_type": "sphere", "try_ry_ratios": True}})
    for invalida in invalidas:
        assert client.post(rota, json=invalida).status_code == 422
        assert json.loads(run_json(tipo, json.dumps(invalida)))["error"]


def test_dados_nao_finitos_sao_recusados():
    for extra in ({"length": math.inf}, {"length": math.nan}, {"y_center": math.nan}):
        with pytest.raises(ValueError):
            SurchargeParams(10.0, 10.0, 12.0, **extra)
