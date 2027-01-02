"""Etapa 13: massas separadas em taludes íngremes, sismo vertical (kv) e kh crítico."""

import json
import math

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.api import app
from backend.browser import run_json
from backend.geometry import SEPARATE_MASS_WARNING, discretize_cylinder, sliding_band
from backend.models import (
    AutoSearchConfig,
    EllipsoidSurface,
    GridParams,
    PlanShape,
    PorePressureParams,
    SlopeParams,
    SoilLayer,
    SoilParams,
    SphereSurface,
    SurchargeParams,
)
from backend.search import auto_search_critical_surface
from backend.solver import (
    KH_REF,
    NO_CRITICAL_KH,
    NO_STATIC_STABILITY,
    Bishop3DError,
    critical_kh_value,
    solve_bishop_3d,
    solve_bishop_3d_columns,
    solve_bishop_3d_ellipsoid,
    solve_critical_kh,
)

SLOPE = SlopeParams(10.0, 45.0)
SOIL = SoilParams(15.0, 25.0, 18.0)
SPHERE = SphereSurface(2.0, 0.0, 14.0, 15.0)
GRID = GridParams(50, 50)
LAYERS = (SoilLayer("topo", 10.0, 15.0, 25.0, 18.0), SoilLayer("base", 4.0, 5.0, 15.0, 20.0))
STRIP = SurchargeParams(20.0, 10.0, 30.0)
STEEP, STEEP_SOIL = SlopeParams(10.0, 60.0), SoilParams(20.0, 25.0, 16.0)


def toe_sphere(x0, z0):
    return SphereSurface(x0, 0.0, z0, math.hypot(x0, z0))


def fs_2d(slope, soil, x0, z0, r, nx=1500, **kwargs):
    cols, vol, wt = discretize_cylinder(slope, soil, x0, z0, r, nx=nx, **kwargs)
    return solve_bishop_3d_columns(cols, soil, vol, wt, tol=1e-7).fs


def independent_2d(x0, z0, kh=0.0, kv=0.0, n=4000):
    """Bishop 2D escrito à parte: talude STEEP e círculo pelo pé, só com a massa do talude."""
    c, t, g, h_slope = 20.0, math.tan(math.radians(25.0)), 16.0, 10.0
    r = math.hypot(x0, z0)
    b = (x0 + math.sqrt(r * r - (z0 - h_slope) ** 2)) / n
    x = (np.arange(n) + 0.5) * b
    base = z0 - np.sqrt(r * r - (x - x0) ** 2)
    top = np.minimum(h_slope, x * math.tan(math.radians(60.0)))
    w = g * (top - base) * b
    sa = (x - x0) / r
    ca = np.sqrt(1.0 - sa**2)
    driving = ((1 + kv) * w * sa).sum() + kh * (w * (z0 - 0.5 * (base + top))).sum() / r
    fs = 1.0
    for _ in range(200):
        fs = ((c * b + (1 + kv) * w * t) / (ca + sa * t / fs)).sum() / driving
    return fs


# --- Massas separadas ------------------------------------------------------------------------------


@pytest.mark.parametrize("x0, z0", [(-2.0, 12.0), (-3.6, 15.8), (-5.0, 15.0), (-5.0, 20.0)])
def test_circulo_pelo_pe_igual_a_calculo_independente(x0, z0):
    """A parte que volta a passar sob o terreno, à frente do pé, não resiste ao deslizamento."""
    assert fs_2d(STEEP, STEEP_SOIL, x0, z0, math.hypot(x0, z0)) == pytest.approx(independent_2d(x0, z0), rel=2e-3)


def test_massa_a_frente_do_pe_sai_do_calculo_3d():
    res = solve_bishop_3d(STEEP, STEEP_SOIL, toe_sphere(-5.0, 15.0), GridParams(80, 80))
    assert min(c.x for c in res.columns) > 0.0
    assert res.total_volume == pytest.approx(sum(c.volume for c in res.columns))
    assert SEPARATE_MASS_WARNING in res.warnings


def test_superficie_abaixo_do_pe_continua_inteira():
    """Com solo acima da superfície no pé, a massa à frente dele faz parte da cunha."""
    sphere = SphereSurface(2.0, 0.0, 14.0, 17.0)
    assert sliding_band(SLOPE, EllipsoidSurface.from_sphere(sphere)) is None
    res = solve_bishop_3d(SLOPE, SOIL, sphere, GRID)
    assert min(c.x for c in res.columns) < 0.0
    assert SEPARATE_MASS_WARNING not in res.warnings


@pytest.mark.parametrize("plan", [
    PlanShape("corner", "convex", angle_deg=90.0),
    PlanShape("corner", "concave", angle_deg=120.0),
    PlanShape("arc", "convex", radius=15.0),
    PlanShape("arc", "concave", radius=30.0),
])
def test_massas_separadas_com_forma_em_planta(plan):
    slope = SlopeParams(10.0, 70.0, plan=plan)
    toe = slope.x_toe_axis
    touching = EllipsoidSurface(toe - 5.0, 0.0, 15.0, *(3 * [math.hypot(5.0, 15.0)]))
    below = EllipsoidSurface(toe - 5.0, 0.0, 15.0, *(3 * [math.hypot(5.0, 15.0) + 1.0]))
    if plan.curvature == "convex":
        assert sliding_band(slope, touching)[0] == pytest.approx(slope.x_toe)
    assert sliding_band(slope, below) is None


def test_massas_separadas_em_berma():
    """Superfície que aflora no canto interno da berma: vale a massa de maior momento motor."""
    slope = SlopeParams(profile=((0.0, 0.0), (4.0, 6.0), (12.0, 6.0), (18.0, 16.0)))
    surface = EllipsoidSurface(8.0, 0.0, 20.0, *(3 * [math.hypot(4.0, 14.0)]))
    assert sliding_band(slope, surface) == (12.0, math.inf)


def test_busca_em_talude_ingreme_sai_pelo_pe():
    """A busca não fica acima da varredura de esferas que afloram no pé (folga de 1,5%)."""
    found = auto_search_critical_surface(STEEP, SOIL)
    sweep = min(
        solve_bishop_3d(STEEP, SOIL, toe_sphere(x0, z0), GridParams(60, 60)).fs
        for x0 in (-7.0, -5.0, -3.0) for z0 in (11.0, 14.0, 17.0)
    )
    assert found.critical.fs <= 1.015 * sweep
    c = found.critical
    again = solve_bishop_3d(STEEP, SOIL, SphereSurface(c.x0, 0.0, c.z0, c.rx), GridParams(c.nx, c.ny))
    assert again.fs == c.fs  # "Aplicar" repete o valor


# --- Sismo vertical --------------------------------------------------------------------------------


@pytest.mark.parametrize("kh, kv", [(0.1, 0.05), (0.2, -0.1), (0.0, 0.1), (0.0, -0.3)])
def test_kv_equivale_a_peso_especifico_majorado(kh, kv):
    """Sem água nem sobrecarga: gamma * (1 + kv) e kh / (1 + kv) dão o mesmo FS."""
    fs = solve_bishop_3d(SLOPE, SOIL, SPHERE, GRID, kh=kh, kv=kv, tol=1e-9).fs
    heavy = SoilParams(15.0, 25.0, 18.0 * (1 + kv))
    assert fs == pytest.approx(solve_bishop_3d(SLOPE, heavy, SPHERE, GRID, kh=kh / (1 + kv), tol=1e-9).fs, rel=1e-7)


def test_kv_igual_a_calculo_2d_independente():
    for kv in (0.05, -0.05):
        fs = fs_2d(STEEP, STEEP_SOIL, -4.7, 14.5, math.hypot(4.7, 14.5), kh=0.1, kv=kv)
        assert fs == pytest.approx(independent_2d(-4.7, 14.5, 0.1, kv), rel=2e-3)


def test_sahoo_e_shukla_com_kv_para_baixo():
    """Sahoo e Shukla (2019): talude de 10 m a 60°, kh = 0,1 e kv = 0,05 para baixo.

    O artigo dá 1,09 (ábaco) e 1,084 (Plaxis), sem informar o círculo. O menor valor entre os
    círculos que afloram no pé fica até 3% acima.
    """
    fs = min(
        fs_2d(STEEP, STEEP_SOIL, x0, z0, math.hypot(x0, z0), nx=300, kh=0.1, kv=0.05)
        for x0 in np.arange(-8.0, 0.1, 1.0) for z0 in np.arange(10.0, 22.0, 1.0)
    )
    assert fs == pytest.approx(1.09, rel=0.03)


def integrated_3d(kh, kv, water=None, ru=0.0, q=0.0, layers=None, n=700):
    """Integração à parte, em coordenadas polares na projeção do elipsoide centrado em (2; 0; 14)."""
    rx, ry, rz = 15.0, 20.0, 15.0
    rho, th = np.meshgrid((np.arange(n) + 0.5) / n, 2 * np.pi * (np.arange(n) + 0.5) / n)
    area = rho * (2 * np.pi / n) / n * rx * ry
    dx, dy = rx * rho * np.cos(th), ry * rho * np.sin(th)
    uz = np.sqrt(1 - rho**2)
    base, top = 14.0 - rz * uz, np.clip(2.0 + dx, 0.0, 10.0)
    ok = top > base
    dx, dy, uz, base, top, area = (v[ok] for v in (dx, dy, uz, base, top, area))
    if layers:  # LAYERS: topo da camada inferior em z = 4
        upper, lower = np.maximum(top - np.maximum(base, 4.0), 0), np.maximum(np.minimum(top, 4.0) - base, 0)
        w = 18.0 * upper + 20.0 * lower
        zg = (18.0 * upper * (top - upper / 2) + 20.0 * lower * (base + lower / 2)) / w
        c, t = np.where(base >= 4.0, 15.0, 5.0), np.tan(np.radians(np.where(base >= 4.0, 25.0, 15.0)))
    else:
        w, zg, c, t = 18.0 * (top - base), (top + base) / 2, 15.0, math.tan(math.radians(25.0))
    load = np.where(2.0 + dx >= 10.0, q, 0.0)
    u = ru * w if water is None else 9.81 * np.maximum(water - base, 0)
    gx, gy = rz / rx**2 * dx / uz, rz / ry**2 * dy / uz
    ct, sa = 1 / np.sqrt(1 + gx**2 + gy**2), gx / np.sqrt(1 + gx**2)
    arm = np.hypot(dx, 14.0 - base)
    vertical = (w + load) * (1 + kv)
    driving = (area * arm * (vertical * sa + kh * (w * (14.0 - zg) + load * (14.0 - top)) / arm)).sum()
    fs = 1.0
    for _ in range(200):
        fs = (area * arm * (c + (vertical - u) * t) / (ct + sa * t / fs)).sum() / driving
    return fs


@pytest.mark.parametrize("kwargs, other", [
    ({}, {}),
    ({"pore_pressure": PorePressureParams("ru", ru=0.2)}, {"ru": 0.2}),
    ({"pore_pressure": PorePressureParams("piezometric", z_water=0.0)}, {"water": 0.0}),
    ({"surcharge": STRIP}, {"q": 20.0}),
    ({"layers": LAYERS}, {"layers": True}),
])
@pytest.mark.parametrize("kv", [0.1, -0.1])
def test_kv_3d_igual_a_integracao_independente(kwargs, other, kv):
    surface = EllipsoidSurface(2.0, 0.0, 14.0, 15.0, 20.0, 15.0)
    fs = solve_bishop_3d_ellipsoid(SLOPE, SOIL, surface, GridParams(240, 240), kh=0.2, kv=kv, **kwargs).fs
    assert fs == pytest.approx(integrated_3d(0.2, kv, **other), rel=3e-3)


def test_payload_didatico_com_kv_reconstroi_o_fs():
    res = solve_bishop_3d(SLOPE, SOIL, SPHERE, GRID, kh=0.1, kv=0.05, surcharge=STRIP, include_didactic=True)
    assert res.didactic["summary"]["rebuilt_fs"] == pytest.approx(res.fs, abs=1e-3)
    assert res.didactic["columns"][0]["seismic_vertical"] > 0.0


@pytest.mark.parametrize("kv", [1.0, -1.0, math.nan])
def test_kv_invalido(kv):
    with pytest.raises(ValueError, match="kv"):
        solve_bishop_3d(SLOPE, SOIL, SPHERE, GRID, kv=kv)


# --- kh crítico --------------------------------------------------------------------------------------


@pytest.mark.parametrize("ru, reference", [(0.0, 0.432), (0.5, 0.132)])
def test_loukidis_kh_critico(ru, reference):
    """Loukidis et al. (2003), exemplo 1: 25 m, 3H:1V, c' = 25 kPa, phi' = 30°, gamma = 20 kN/m³.

    O valor publicado é de Spencer; o Bishop do Slide dá FS de 0,991 e 0,987 com ele, e por isso o
    kh crítico de Bishop é um pouco menor.
    """
    slope, soil = SlopeParams(25.0, math.degrees(math.atan(1 / 3))), SoilParams(25.0, 30.0, 20.0)
    found = []
    for x0 in np.arange(8.0, 32.0, 2.0):
        for z0 in np.arange(65.0, 145.0, 5.0):
            cols, _, _ = discretize_cylinder(
                slope, soil, x0, z0, math.hypot(x0, z0), nx=300, pore_pressure=PorePressureParams("ru", ru=ru), kh=KH_REF
            )
            found.append(critical_kh_value(cols, soil))
    assert reference - 0.007 < min(found) < reference


CASES = [
    {},
    {"pore_pressure": PorePressureParams("ru", ru=0.2)},
    {"pore_pressure": PorePressureParams("piezometric", z_water=6.0)},
    {"surcharge": STRIP},
    {"layers": LAYERS, "surcharge": STRIP},
]


@pytest.mark.parametrize("kwargs", CASES)
@pytest.mark.parametrize("ratio", [0.0, 0.5, -0.5])
def test_kh_critico_leva_a_fs_1(kwargs, ratio):
    critical = solve_critical_kh(SLOPE, SOIL, SPHERE, GRID, kv_ratio=ratio, **kwargs)
    if critical.kh is None:  # só o caso de duas camadas fica abaixo de 1 sem sismo
        assert solve_bishop_3d(SLOPE, SOIL, SPHERE, GRID, **kwargs).fs < 1.0
        return
    fs = solve_bishop_3d(SLOPE, SOIL, SPHERE, GRID, kh=critical.kh, kv=critical.kv, tol=1e-9, **kwargs).fs
    assert fs == pytest.approx(1.0, abs=1e-7)


def test_sem_kh_critico():
    weak = solve_critical_kh(SLOPE, SoilParams(1.0, 15.0, 18.0), SPHERE, GRID)
    strong = solve_critical_kh(SLOPE, SoilParams(500.0, 40.0, 18.0), SPHERE, GRID)
    assert (weak.kh, weak.message) == (None, NO_STATIC_STABILITY)
    assert (strong.kh, strong.message) == (None, NO_CRITICAL_KH)


@pytest.mark.parametrize("ratio", [0.0, 0.5])
def test_busca_do_kh_critico(ratio):
    """A superfície de menor kh crítico é a que tem FS = 1 na busca comum com esse sismo."""
    critical = auto_search_critical_surface(SLOPE, SOIL, AutoSearchConfig(objective="kh", kv_ratio=ratio)).critical
    assert critical.fs == pytest.approx(1.0, abs=2e-4)
    assert critical.kv_critical == pytest.approx(ratio * critical.kh_critical)
    usual = auto_search_critical_surface(SLOPE, SOIL, kh=critical.kh_critical, kv=critical.kv_critical)
    found = usual.critical  # a busca do FS usa malha mais grossa (D053): a superfície é conferida com malha fina
    surface = SphereSurface(found.x0, found.y0, found.z0, found.rz)
    fine = solve_bishop_3d(SLOPE, SOIL, surface, GridParams(160, 120), kh=critical.kh_critical, kv=critical.kv_critical)
    assert fine.fs == pytest.approx(1.0, abs=5e-3)
    assert found.fs == pytest.approx(1.0, abs=0.01)


def test_busca_do_kh_critico_em_talude_instavel():
    with pytest.raises(Bishop3DError, match="sem sismo é menor que 1"):
        auto_search_critical_surface(SLOPE, SoilParams(1.0, 15.0, 18.0), AutoSearchConfig(objective="kh"))


def test_combinacoes_recusadas():
    staged = PorePressureParams("drawdown_staged", z_water=8.0, z_drawdown=2.0)
    soil = SoilParams(15.0, 25.0, 18.0, c_r=20.0, phi_r_deg=12.0)
    with pytest.raises(ValueError, match="três estágios"):
        solve_bishop_3d(SLOPE, soil, SPHERE, GRID, pore_pressure=staged, kv=0.1)
    with pytest.raises(ValueError, match="três estágios"):
        solve_critical_kh(SLOPE, soil, SPHERE, GRID, pore_pressure=staged)
    with pytest.raises(ValueError, match="kv/kh"):
        solve_critical_kh(SLOPE, SOIL, SPHERE, GRID, kv_ratio=1.5)
    with pytest.raises(ValueError, match="não informe kh"):
        auto_search_critical_surface(SLOPE, SOIL, AutoSearchConfig(objective="kh"), kh=0.1)


@pytest.mark.parametrize("path, kind, extra", [
    ("/analyze", "analyze", {"kh": 0.1, "kv": -0.05, "critical_kh": True, "kv_ratio": 0.5}),
    ("/search/auto", "search_auto", {"kh": 0.1, "kv": 0.05}),
    ("/search/auto", "search_auto", {"search": {"objective": "kh", "kv_ratio": -0.5}}),
])
def test_api_igual_ao_navegador(path, kind, extra):
    body = {
        "slope": {"height": 10, "slope_angle_deg": 45},
        "soil": {"cohesion": 15, "phi_deg": 25, "unit_weight": 18},
        **extra,
    }
    if kind == "analyze":
        body["surface"] = {"type": "sphere", "x0": 2, "y0": 0, "z0": 14, "radius": 15}
    response = TestClient(app).post(path, json=body)
    assert response.status_code == 200
    local = json.loads(run_json(kind, json.dumps(body)))["result"]
    assert json.loads(json.dumps(response.json())) == json.loads(json.dumps(local))
