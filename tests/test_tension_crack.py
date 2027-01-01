"""Trinca de tração na crista, seca ou com água (D039, D040)."""

import json
import math

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.api import app
from backend.browser import run_json
from backend.geometry import crack_depth, discretize_cylinder
from backend.models import (
    AutoSearchConfig,
    BedrockParams,
    EllipsoidSurface,
    GridParams,
    GridSearchConfig,
    PlanShape,
    PorePressureParams,
    SlopeParams,
    SoilLayer,
    SoilParams,
    SurchargeParams,
    TensionCrackParams,
)
from backend.search import _auto_bounds, _minimize, auto_search_critical_surface, grid_search_critical_surface
from backend.solver import (
    Bishop3DError,
    build_didactic_payload,
    solve_bishop_3d_columns,
    solve_bishop_3d_ellipsoid,
    solve_critical_kh,
)

# ACADS 1(b), Giam e Donald (1989): H = 10 m, 2H:1V
ACADS_SLOPE = SlopeParams(10.0, math.degrees(math.atan(0.5)))
ACADS_SOIL = SoilParams(32.0, 10.0, 20.0)
SLOPE, SOIL = SlopeParams(10.0, 45.0), SoilParams(15.0, 25.0, 18.0)
SPHERE = EllipsoidSurface(1.0, 0.0, 15.0, 17.0, 17.0, 17.0)
GRID = GridParams(80, 80)
LAYERS = [SoilLayer("Solo", 10.0, 15.0, 25.0, 18.0), SoilLayer("Base", 4.0, 8.0, 18.0, 19.0)]
WATER = PorePressureParams("piezometric", water_profile=((0, 0), (4, 4), (50, 4)))


# --- Casos publicados e programa independente, em 2D -------------------------------------------------------

@pytest.mark.parametrize("water, published", [(1.0, 1.596), (0.0, 1.664)])
def test_acads_1b_2d(water, published):
    """Com busca. Cheia: Slide, 1,596. Seca: 1,664, valor do GeoStudio, que o manual descreve como cheia."""
    crack = TensionCrackParams(3.64, water)

    def evaluate(point, fine):
        x0, z0, z_low = point
        if z0 <= z_low:
            return None
        try:
            cols, vol, weight = discretize_cylinder(
                ACADS_SLOPE, ACADS_SOIL, x0, z0, z0 - z_low, nx=300 if fine else 100, crack=crack
            )
            if not cols or max(c.height for c in cols) < 1.0:
                return None
            return solve_bishop_3d_columns(cols, ACADS_SOIL, vol, weight).fs
        except ValueError:
            return None

    best = _minimize(evaluate, *_auto_bounds(ACADS_SLOPE, AutoSearchConfig()))[0]
    assert evaluate(best, True) == pytest.approx(published, rel=0.005)


@pytest.mark.parametrize("slope, soil, circle, depth, water, kwargs, xslope", [
    (SLOPE, SOIL, (1, 15, 17), 2.0, 0.0, {}, 1.677268),
    (SLOPE, SOIL, (1, 15, 17), 2.0, 1.0, {}, 1.660534),
    (SLOPE, SOIL, (1, 15, 17), 3.0, 0.5, {}, 1.676734),
    (SLOPE, SOIL, (1, 15, 17), 2.0, 1.0, {"kh": 0.15}, 1.292545),
    (SLOPE, SOIL, (1, 15, 17), 2.0, 1.0, {"surcharge": SurchargeParams(30.0, 10.0, 80.0)}, 1.509692),
    (SLOPE, SOIL, (1, 15, 17), 2.0, 0.5, {"pore_pressure": WATER}, 1.286081),
    (SLOPE, SOIL, (1, 15, 17), 2.0, 1.0, {"layers": LAYERS}, 1.130252),
    (ACADS_SLOPE, ACADS_SOIL, (7.53, 18.39, 19.89), 3.64, 1.0, {}, 1.592665),
    (ACADS_SLOPE, ACADS_SOIL, (7.92, 16.71, 19.04), 3.64, 0.0, {}, 1.659015),
])
def test_2d_igual_ao_xslope(slope, soil, circle, depth, water, kwargs, xslope):
    """Bishop do xslope 1.2.2, com 200 fatias."""
    cols, vol, weight = discretize_cylinder(
        slope, soil, *circle, nx=400, crack=TensionCrackParams(depth, water), **kwargs
    )
    assert solve_bishop_3d_columns(cols, soil, vol, weight, tol=1e-8).fs == pytest.approx(xslope, rel=5e-4)


# --- Integração independente, em 3D ------------------------------------------------------------------------

def _integrated(s, depth, water, kh=0.0, kv=0.0, q=0.0, level=None, rock=None, weak=False, corner=None, n=1500):
    """FS por quadratura na planta, com a água da trinca somada ao longo da parede."""
    r, ry, floor, tan = s.rx, s.ry, 10.0 - depth, math.tan(math.radians(25.0))
    unit = (np.arange(n) + 0.5) / n * 2 - 1
    u, y = np.meshgrid(r * unit, ry * unit, indexing="ij")
    area = (2 * r / n) * (2 * ry / n)

    def abscissa(x, y):
        if corner is None:
            return x
        half = math.radians(corner / 2)
        return 10.0 + (x - 10.0) * math.sin(half) - np.abs(y) * math.cos(half)

    rem = r * r * (1 - (y / ry) ** 2) - u * u
    u, y, rem = u[rem > 0], y[rem > 0], rem[rem > 0]
    sec, h = abscissa(s.x0 + u, y), np.sqrt(rem)
    top, base = np.clip(sec, 0, 10), s.z0 - h
    cut = np.zeros_like(u, dtype=bool) if rock is None else base < rock
    gx, gy = np.where(cut, 0, u / h), np.where(cut, 0, (r / ry) ** 2 * y / h)
    base = np.where(cut, rock if rock is not None else 0, base)
    k = (top > base) & (base < floor)
    sec, top, base, gx, gy = (v[k] for v in (sec, top, base, gx, gy))
    ct, sa = 1 / np.sqrt(1 + gx**2 + gy**2), gx / np.sqrt(1 + gx**2)
    b = (s.z0 - base) * np.sqrt(1 + gx**2)
    c, t, w, zg = np.full_like(top, 15.0), np.full_like(top, tan), 18 * (top - base), (top + base) / 2
    if weak:
        low = np.maximum(np.minimum(top, 4.0) - base, 0)
        up = top - base - low
        w = 18 * up + 19 * low
        zg = (18 * up * (top - up / 2) + 19 * low * (base + low / 2)) / w
        c, t = np.where(base < 4, 8.0, c), np.where(base < 4, math.tan(math.radians(18)), t)
    load = np.where(sec >= 10, q, 0.0)
    pore = 0.0 if level is None else 9.81 * np.maximum(np.minimum(level, np.clip(sec, 0, level)) - base, 0)
    vertical = (w + load) * (1 + kv)
    driving = (vertical * sa * b + kh * (w * (s.z0 - zg) + load * (s.z0 - top))).sum() * area
    m = 100_000
    yw = ry * ((np.arange(m) + 0.5) / m * 2 - 1)
    half = r * r * (1 - (yw / ry) ** 2) - (s.z0 - floor) ** 2
    yw, half = yw[half > 0], np.sqrt(half[half > 0])
    for side in (1, -1):
        head = water * np.maximum(np.clip(abscissa(s.x0 + side * half, yw), 0, 10) - floor, 0)
        driving += side * (0.5 * 9.81 * head**2 * (s.z0 - floor - head / 3)).sum() * 2 * ry / m
    fs = 1.5
    for _ in range(200):
        new = ((c + (vertical - pore) * t) / (ct + sa * t / fs) * b).sum() * area / driving
        if abs(new - fs) < 1e-9:
            break
        fs = new
    return fs


@pytest.mark.parametrize("surface, depth, water, kwargs, other", [
    (SPHERE, 2.0, 0.0, {}, {}),
    (SPHERE, 2.0, 1.0, {}, {}),
    (SPHERE, 3.0, 0.5, {}, {}),
    (EllipsoidSurface(1, 0, 15, 17, 25, 17), 2.0, 1.0, {}, {}),
    (SPHERE, 2.0, 1.0, {"kh": 0.15}, {"kh": 0.15}),
    (SPHERE, 2.0, 1.0, {"kh": 0.1, "kv": -0.05, "surcharge": SurchargeParams(30, 10, 60)}, {"kh": 0.1, "kv": -0.05, "q": 30}),
    (SPHERE, 2.0, 0.5, {"pore_pressure": WATER}, {"level": 4.0}),
    (SPHERE, 2.0, 1.0, {"bedrock": BedrockParams(-1.0)}, {"rock": -1.0}),
    (SPHERE, 2.0, 1.0, {"layers": LAYERS}, {"weak": True}),
    (SPHERE, 2.0, 1.0, {"plan": 120.0}, {"corner": 120.0}),
    (EllipsoidSurface(9, 0, 12, 11.5, 11.5, 11.5), 2.0, 1.0, {}, {}),  # parede também do lado -x
])
def test_3d_igual_a_integracao_independente(surface, depth, water, kwargs, other):
    kwargs = dict(kwargs)
    angle = kwargs.pop("plan", None)
    slope = SLOPE if angle is None else SlopeParams(10.0, 45.0, plan=PlanShape("corner", "convex", angle))
    fs = solve_bishop_3d_ellipsoid(slope, SOIL, surface, GRID, crack=TensionCrackParams(depth, water), **kwargs).fs
    assert fs == pytest.approx(_integrated(surface, depth, water, **other), rel=0.002)


# --- Comportamento -----------------------------------------------------------------------------------------

def test_empuxo_total_e_o_analitico():
    """Em 2D, o momento da água é 0,5·gamma_w·h² com braço z0 - fundo - h/3."""
    cols, _, _ = discretize_cylinder(SLOPE, SOIL, 1, 15, 17, nx=77, crack=TensionCrackParams(2.0, 0.75))
    walls = [c for c in cols if c.at_crack]
    assert len(walls) == 1 and walls[0] is max(cols, key=lambda c: c.x)
    assert walls[0].x + walls[0].dx / 2 == pytest.approx(1 + math.sqrt(17**2 - 7**2), abs=1e-4)
    assert walls[0].crack_driving * walls[0].arm == pytest.approx(0.5 * 9.81 * 1.5**2 * (15 - 8 - 0.5), rel=1e-4)


def test_profundidade_automatica():
    expected = 2 * 32 / (20 * math.sqrt((1 - math.sin(math.radians(10))) / (1 + math.sin(math.radians(10)))))
    assert crack_depth(ACADS_SLOPE, ACADS_SOIL, None, TensionCrackParams()) == pytest.approx(expected)
    # Com camadas, vale o solo da crista
    assert crack_depth(SLOPE, SoilParams(99, 0, 20), LAYERS, TensionCrackParams()) == pytest.approx(
        crack_depth(SLOPE, SOIL, None, TensionCrackParams())
    )
    auto = solve_bishop_3d_ellipsoid(ACADS_SLOPE, ACADS_SOIL, EllipsoidSurface(7, 0, 19, 23, 23, 23), GRID, crack=TensionCrackParams())
    assert auto.tension_crack == {"depth": pytest.approx(expected), "z_bottom": pytest.approx(10 - expected), "automatic": True}


def test_trinca_e_agua_mudam_o_fs_no_sentido_esperado():
    fs = [
        solve_bishop_3d_ellipsoid(SLOPE, SOIL, SPHERE, GRID, crack=TensionCrackParams(3.0, w)).fs for w in (0.0, 0.5, 1.0)
    ]
    assert fs[0] > fs[1] > fs[2]


def test_trinca_rasa_tende_ao_caso_sem_trinca():
    without = solve_bishop_3d_ellipsoid(SLOPE, SOIL, SPHERE, GridParams(160, 160)).fs
    shallow = solve_bishop_3d_ellipsoid(SLOPE, SOIL, SPHERE, GridParams(160, 160), crack=TensionCrackParams(0.01, 1.0)).fs
    assert shallow == pytest.approx(without, rel=0.002)


def test_nenhuma_coluna_passa_do_fundo_da_trinca():
    res = solve_bishop_3d_ellipsoid(SLOPE, SOIL, SPHERE, GridParams(40, 40, refine_border=True), crack=TensionCrackParams(2.0, 1.0))
    assert max(c.z_base for c in res.columns) < 8.0 and any(c.at_crack for c in res.columns)


def test_fs_pouco_sensivel_a_malha():
    def fs(n):
        return solve_bishop_3d_ellipsoid(SLOPE, SOIL, SPHERE, GridParams(n, n), crack=TensionCrackParams(2.0, 1.0)).fs

    fine = fs(160)
    assert all(fs(n) == pytest.approx(fine, rel=0.004) for n in (30, 37, 44, 51, 60))


def test_didatico_reconstroi_o_fs():
    res = solve_bishop_3d_ellipsoid(SLOPE, SOIL, SPHERE, GRID, tol=1e-9, crack=TensionCrackParams(2.0, 1.0))
    payload = build_didactic_payload(res)
    assert payload["summary"]["rebuilt_fs"] == pytest.approx(res.fs, abs=1e-6)
    assert any(c["at_crack"] and c["crack_driving"] > 0 for c in payload["columns"])


def test_kh_critico_leva_a_fs_1():
    crack = TensionCrackParams(2.0, 1.0)
    critical = solve_critical_kh(SLOPE, SOIL, SPHERE, GRID, kv_ratio=0.3, crack=crack)
    fs = solve_bishop_3d_ellipsoid(SLOPE, SOIL, SPHERE, GRID, tol=1e-9, kh=critical.kh, kv=critical.kv, crack=crack).fs
    assert fs == pytest.approx(1.0, abs=1e-6)


def test_avisos():
    low = EllipsoidSurface(-3, 0, 12, 12.2, 12.2, 12.2)  # sai na face, abaixo do fundo da trinca
    res = solve_bishop_3d_ellipsoid(SLOPE, SOIL, low, GRID, crack=TensionCrackParams(0.5))
    assert any("não corta esta superfície" in w for w in res.warnings)
    thin = [SoilLayer("Aterro", 10.0, 15.0, 25.0, 18.0), SoilLayer("Base", 9.0, 15.0, 25.0, 18.0)]
    res = solve_bishop_3d_ellipsoid(SLOPE, SOIL, SPHERE, GRID, layers=thin, crack=TensionCrackParams(2.0))
    assert any("mais de uma camada" in w for w in res.warnings)
    assert solve_bishop_3d_ellipsoid(SLOPE, SOIL, SPHERE, GRID, layers=LAYERS, crack=TensionCrackParams(2.0)).warnings == []


@pytest.mark.parametrize("crack, kwargs, message", [
    (TensionCrackParams(10.0), {}, "mais rasa"),
    (TensionCrackParams(), {"soil": SoilParams(0.0, 30.0, 18.0)}, "não tem coesão"),
    (TensionCrackParams(4.0), {"bedrock": BedrockParams(7.0)}, "atinge o limite inferior"),
    (TensionCrackParams(2.0), {
        "soil": SoilParams(15, 25, 18, 10, 15),
        "pore_pressure": PorePressureParams("drawdown_staged", z_water=6.0, z_drawdown=0.0),
    }, "três estágios"),
])
def test_combinacoes_recusadas(crack, kwargs, message):
    args = {"soil": SOIL, **kwargs}
    with pytest.raises(ValueError, match=message):
        solve_bishop_3d_ellipsoid(SLOPE, ellipsoid=SPHERE, grid=GRID, crack=crack, **args)
    with pytest.raises(ValueError, match=message):
        auto_search_critical_surface(SLOPE, crack=crack, **args)
    with pytest.raises(ValueError, match=message):
        grid_search_critical_surface(SLOPE, config=GridSearchConfig((1,), (0,), (15,), (17,)), crack=crack, **args)


@pytest.mark.parametrize("values", [{"depth": 0.0}, {"depth": math.nan}, {"water": 1.1}, {"water": math.nan}, {"gamma_water": 0.0}])
def test_entradas_invalidas(values):
    with pytest.raises(ValueError):
        TensionCrackParams(**values)


# --- Buscas, API e navegador -------------------------------------------------------------------------------

def test_busca_reduz_o_fs_e_pode_ser_repetida():
    crack = TensionCrackParams(None, 1.0)
    without = auto_search_critical_surface(SLOPE, SOIL).critical.fs
    best = auto_search_critical_surface(SLOPE, SOIL, crack=crack).critical
    assert best.fs < 0.95 * without
    # Mínimo de uma otimização local independente, com cinco partidas: 1,3329
    assert best.fs == pytest.approx(1.3329, rel=0.003)
    again = solve_bishop_3d_ellipsoid(
        SLOPE, SOIL, EllipsoidSurface(best.x0, best.y0, best.z0, best.rx, best.ry, best.rz), GridParams(best.nx, best.ny), crack=crack
    )
    assert again.fs == pytest.approx(best.fs, abs=1e-9)


def test_busca_do_kh_critico():
    crack = TensionCrackParams(2.0, 1.0)
    best = auto_search_critical_surface(SLOPE, SOIL, AutoSearchConfig(objective="kh"), crack=crack).critical
    assert best.fs == pytest.approx(1.0, abs=1e-3)
    assert best.kh_critical < auto_search_critical_surface(SLOPE, SOIL, AutoSearchConfig(objective="kh")).critical.kh_critical


ENTRY = {
    "slope": {"height": 10, "slope_angle_deg": 45},
    "soil": {"cohesion": 15, "phi_deg": 25, "unit_weight": 18},
    "surface": {"type": "sphere", "x0": 1, "y0": 0, "z0": 15, "radius": 17},
    "grid": {"nx": 30, "ny": 30},
    "tension_crack": {"water": 0.5},
    "critical_kh": True,
    "include_didactic": True,
}


def test_api_e_navegador_iguais():
    client = TestClient(app)
    api = client.post("/analyze", json=ENTRY).json()
    assert api == json.loads(run_json("analyze", json.dumps(ENTRY)))["result"]
    assert api["tension_crack"]["automatic"] and api["tension_crack"]["depth"] == pytest.approx(2.616, abs=1e-3)
    grid = {k: ENTRY[k] for k in ("slope", "soil", "tension_crack")} | {
        "x0_values": [0, 1], "y0_values": [0], "z0_values": [15], "radius_values": [16, 17]
    }
    assert client.post("/search", json=grid).json() == json.loads(run_json("search", json.dumps(grid)))["result"]
    auto = {k: ENTRY[k] for k in ("slope", "soil", "tension_crack")}
    assert client.post("/search/auto", json=auto).json() == json.loads(run_json("search_auto", json.dumps(auto)))["result"]


def test_trinca_vazia_usa_os_valores_padrao():
    """{} é uma trinca seca com profundidade calculada; nulo é sem trinca, na API e no navegador."""
    client = TestClient(app)
    for value, present in (({}, True), (None, False)):
        entry = {**ENTRY, "tension_crack": value}
        api = client.post("/analyze", json=entry).json()
        assert api == json.loads(run_json("analyze", json.dumps(entry)))["result"]
        assert (api["tension_crack"] is not None) == present


@pytest.mark.parametrize("crack", [{"depth": -1}, {"water": 2}, {"depth": 20}])
def test_erros_na_api_e_no_navegador(crack):
    entry = {**ENTRY, "tension_crack": crack}
    assert TestClient(app).post("/analyze", json=entry).status_code == 422
    assert "error" in json.loads(run_json("analyze", json.dumps(entry)))


def test_superficie_toda_acima_do_fundo():
    with pytest.raises(Bishop3DError):
        solve_bishop_3d_ellipsoid(SLOPE, SOIL, EllipsoidSurface(9, 0, 12, 3, 3, 3), GRID, crack=TensionCrackParams(2.0))
