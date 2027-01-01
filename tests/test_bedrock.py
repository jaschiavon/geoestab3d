"""Superfície cortada por camada fraca ou topo rochoso (D037)."""

import json
import math

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.api import app
from backend.browser import run_json
from backend.geometry import discretize_cylinder, drawdown_pore_pressure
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
    SphereSurface,
    SurchargeParams,
)
from backend.search import auto_search_critical_surface, grid_search_critical_surface
from backend.solver import (
    Bishop3DError,
    solve_bishop_3d,
    solve_bishop_3d_columns,
    solve_bishop_3d_ellipsoid,
    solve_critical_kh,
)

# --- Casos publicados, em pés, com a origem no pé do talude ---------------------------------------------
FK_SLOPE = SlopeParams(40.0, math.degrees(math.atan(0.5)))
FK_SOIL = SoilParams(600.0, 20.0, 120.0)
FK_WATER = PorePressureParams("piezometric", water_profile=((-40, 0), (0, 0), (140, 20)), gamma_water=62.4)


def _weak_layer(top, c=0.0, phi=10.0):
    return [SoilLayer("Solo", 100.0, 600.0, 20.0, 120.0), SoilLayer("Camada fraca", top, c, phi, 120.0)]


@pytest.mark.parametrize("water, published", [
    (None, 1.377), (PorePressureParams("ru", ru=0.25), 1.124), (FK_WATER, 1.248),
])
def test_fredlund_e_krahn_1977_2d(water, published):
    """Círculo de 80 ft cortado na base da camada fraca, a 5 ft do pé (Bishop)."""
    cols, vol, weight = discretize_cylinder(
        FK_SLOPE, FK_SOIL, 20.0, 70.0, 80.0, nx=600, layers=_weak_layer(-4.0), pore_pressure=water,
        bedrock=BedrockParams(-5.0),
    )
    assert solve_bishop_3d_columns(cols, FK_SOIL, vol, weight).fs == pytest.approx(published, rel=0.01)


@pytest.mark.parametrize("water, ry, volume, lam, clara", [
    (None, 79 / 0.3048, 13032, 1.607, 1.62), (FK_WATER, 99 / 0.3048, 16290, 1.511, 1.54),
])
def test_lam_e_fredlund_1993_3d(water, ry, volume, lam, clara):
    """Elipsoide cortado. A cota da camada (3 ft abaixo do pé) foi lida na figura 17; ry vem do volume publicado."""
    res = solve_bishop_3d_ellipsoid(
        FK_SLOPE, FK_SOIL, EllipsoidSurface(20, 0, 70, 80, ry, 80), GridParams(100, 100), layers=_weak_layer(-2.0),
        pore_pressure=water, bedrock=BedrockParams(-3.0),
    )
    assert res.total_volume * 0.3048**3 == pytest.approx(volume, rel=0.005)
    assert res.fs == pytest.approx(lam, rel=0.005)
    assert res.fs == pytest.approx(clara, rel=0.025)


# --- Integração independente, com o momento da força normal explícito ------------------------------------
SLOPE, SOIL = SlopeParams(10.0, 45.0), SoilParams(15.0, 25.0, 18.0)
SPHERE = SphereSurface(1.0, 0.0, 16.0, 18.5)
WEAK = [SoilLayer("Solo", 20.0, 15.0, 25.0, 18.0), SoilLayer("Fraca", 0.0, 3.0, 12.0, 20.0)]


def _integrated(bed, kh=0.0, kv=0.0, water=None, q=0.0, weak=False, n=1600):
    """FS = (momento da resistência) / (momento das cargas - momento da normal), como em Fredlund e Krahn (1977)."""
    x0, z0, r = 1.0, 16.0, 18.5
    edges = np.linspace(-r, r, n + 1)
    u, y = np.meshgrid((edges[1:] + edges[:-1]) / 2, (edges[1:] + edges[:-1]) / 2)
    rem = r * r - u * u - y * y
    u, y, rem = u[rem > 0], y[rem > 0], rem[rem > 0]
    x = x0 + u
    top = np.clip(x, 0.0, 10.0)
    arc = z0 - np.sqrt(rem)
    rock, grade = bed[0] + bed[1] * x, bed[1]
    cut = rock > arc
    base = np.maximum(arc, rock)
    m = top > base
    if water is None or water <= 0.0:
        m &= True
    u, y, x, top, base, cut = (v[m] for v in (u, y, x, top, base, cut))
    h = z0 - base
    gx, gy = np.where(cut, grade, u / h), np.where(cut, 0.0, y / h)
    ct, sa, ca = 1 / np.sqrt(1 + gx**2 + gy**2), gx / np.sqrt(1 + gx**2), 1 / np.sqrt(1 + gx**2)
    c, t, w = np.full_like(x, 15.0), np.full_like(x, math.tan(math.radians(25))), 18.0 * (top - base)
    zg = (top + base) / 2
    if weak:
        low = np.maximum(np.minimum(top, 0.0) - base, 0.0)
        up = top - base - low
        zg = (18 * up * (top - up / 2) + 20 * low * (base + low / 2)) / (18 * up + 20 * low)
        w = 18 * up + 20 * low
        c, t = np.where(base < 0, 3.0, c), np.where(base < 0, math.tan(math.radians(12)), t)
    load = np.where(x >= 10.0, q, 0.0)
    p = np.zeros_like(x) if water is None else 9.81 * np.maximum(water - top, 0.0)
    pore = np.zeros_like(x) if water is None else 9.81 * np.maximum(water - base, 0.0)
    face = ((x > 0) & (x < 10)).astype(float)
    vertical = (w + load) * (1 + kv) + p
    loads = vertical * u - p * face * (z0 - top) + kh * (w * (z0 - zg) + load * (z0 - top))
    fs = 1.5
    for _ in range(300):
        shear = (c + (vertical - pore) * t) / (ct + sa * t / fs)
        normal = (vertical - shear * sa / fs) / ct  # por área em planta
        normal_moment = normal * ct * (u - gx * h)
        new = (shear * (u * sa + h * ca)).sum() / (loads - normal_moment).sum()
        if abs(new - fs) < 1e-10:
            break
        fs = new
    return fs


FLAT, DIPPING = (-1.0, 0.0), (-1.0, 0.12)
POND = PorePressureParams("piezometric", z_water=4.0)
STRIP = SurchargeParams(25.0, 10.0, 40.0)


@pytest.mark.parametrize("bed", [FLAT, DIPPING])
@pytest.mark.parametrize("kwargs, other", [
    ({}, {}),
    ({"kh": 0.15, "kv": -0.1}, {"kh": 0.15, "kv": -0.1}),
    ({"pore_pressure": POND}, {"water": 4.0}),
    ({"surcharge": STRIP, "kh": 0.1}, {"q": 25.0, "kh": 0.1}),
    ({"layers": WEAK, "kh": 0.1, "pore_pressure": POND}, {"weak": True, "kh": 0.1, "water": 4.0}),
])
def test_3d_igual_a_integracao_independente(bed, kwargs, other):
    rock = BedrockParams(bed[0]) if bed[1] == 0 else BedrockParams(top_profile=tuple((x, bed[0] + bed[1] * x) for x in (-50, 50)))
    fs = solve_bishop_3d(SLOPE, SOIL, SPHERE, GridParams(80, 80), bedrock=rock, **kwargs).fs
    assert fs == pytest.approx(_integrated(bed, **other), rel=0.004)


def _spencer_2d(slope, soil, weak, x0, z0, r, rock, n=6000):
    """Equilíbrio completo de forças e momentos em 2D, com a base cortada por um plano (cota em x = 0, declividade)."""
    from scipy.optimize import fsolve

    edges = np.linspace(x0 - r, x0 + r, n + 1)
    x, b = (edges[1:] + edges[:-1]) / 2, edges[1] - edges[0]
    arc, plane = z0 - np.sqrt(r * r - (x - x0) ** 2), rock[0] + rock[1] * x
    cut, base = plane > arc, np.maximum(arc, plane)
    top = np.clip(x * math.tan(math.radians(slope.slope_angle_deg)), 0, slope.height)
    k = (top > base) & ((x > 0) | (rock[0] < 0))
    u, h = x[k] - x0, z0 - base[k]
    a = np.arctan(np.where(cut[k], rock[1], u / h))
    c, t = np.where(cut[k], weak[0], soil.cohesion), np.tan(np.radians(np.where(cut[k], weak[1], soil.phi_deg)))
    w = soil.unit_weight * (top - base)[k] * b

    def residual(v):
        fs, theta = v
        q = (w * np.sin(a) - (c * b / np.cos(a) + w * np.cos(a) * t) / fs) / (
            np.cos(a - theta) * (1 + np.tan(a - theta) * t / fs)
        )
        return [q.sum(), (q * (np.cos(theta) * h + np.sin(theta) * u)).sum()]

    solution, _, ok, _ = fsolve(residual, [1.5, 0.2], full_output=True)
    assert ok == 1
    return solution[0]


@pytest.mark.parametrize("dip", [0, 5, 10, 15])
@pytest.mark.parametrize("slope, x0, z0, soil, weak", [
    (SlopeParams(10.0, 45.0), 0.0, 16.0, SOIL, (5.0, 15.0)),
    (SlopeParams(10.0, 26.565), 6.0, 24.0, SoilParams(10.0, 30.0, 18.0), (0.0, 18.0)),
])
def test_2d_contra_spencer(dip, slope, x0, z0, soil, weak):
    """Até 15° de inclinação do limite, o FS fica a até 2% do equilíbrio completo."""
    t = math.tan(math.radians(dip))
    rock = BedrockParams(top_profile=((-60, -60 * t - 1), (60, 60 * t - 1)))
    cols, vol, weight = discretize_cylinder(slope, soil, x0, z0, z0 + 4, nx=2000, bedrock=rock)
    for col in cols:
        if col.on_bedrock:
            col.cohesion, col.phi_deg = weak
    fs = solve_bishop_3d_columns(cols, soil, vol, weight).fs
    assert fs == pytest.approx(_spencer_2d(slope, soil, weak, x0, z0, z0 + 4, (-1.0, t)), rel=0.02)


# --- Comportamento ----------------------------------------------------------------------------------------

def test_limite_fundo_nao_altera_nada():
    sem = solve_bishop_3d(SLOPE, SOIL, SPHERE, GridParams(40, 40))
    com = solve_bishop_3d(SLOPE, SOIL, SPHERE, GridParams(40, 40), bedrock=BedrockParams(-2.5))
    assert com.fs == sem.fs and com.n_active_columns == sem.n_active_columns
    assert com.warnings == [*sem.warnings, "O limite inferior fica abaixo da superfície e não altera o FS dela."]


@pytest.mark.parametrize("rock_layer", [False, True])
def test_resistencia_e_a_do_solo_logo_acima(rock_layer):
    """A rocha pode estar também na lista de camadas, com o topo no limite: vale o solo de cima."""
    layers = [*WEAK, *([SoilLayer("Rocha", -1.0, 500.0, 45.0, 25.0)] if rock_layer else [])]
    res = solve_bishop_3d(SLOPE, SOIL, SPHERE, GridParams(40, 40), layers=layers, bedrock=BedrockParams(-1.0))
    assert {c.layer_name for c in res.columns if c.on_bedrock} == {"Fraca"}
    assert min(c.z_base for c in res.columns) == -1.0


def test_fs_pouco_sensivel_a_malha():
    """As colunas são divididas nas linhas de corte, de saída e de mudança de camada."""
    def fs(n):
        return solve_bishop_3d(SLOPE, SOIL, SPHERE, GridParams(n, n), layers=WEAK, bedrock=BedrockParams(-0.5)).fs

    fine = fs(200)
    assert all(fs(n) == pytest.approx(fine, rel=0.006) for n in (30, 37, 44, 51, 60))


def test_topo_rochoso_no_pe_separa_as_massas():
    """Com a rocha na cota do pé, não sobra solo à frente dele: a cunha termina no pé."""
    res = solve_bishop_3d(SLOPE, SOIL, SPHERE, GridParams(40, 40), bedrock=BedrockParams(0.0))
    assert min(c.x - c.dx / 2 for c in res.columns) >= -1e-6


def test_rocha_que_aflora_separa_as_massas():
    rock = BedrockParams(top_profile=((-20, -2), (0, -2), (5, 5.01), (8, 5.5), (30, 6)))
    res = solve_bishop_3d(SLOPE, SOIL, SPHERE, GridParams(60, 60), bedrock=rock)
    assert any("massas separadas" in w for w in res.warnings)
    assert min(c.x - c.dx / 2 for c in res.columns) >= 5 - 1e-6


def test_aviso_com_limite_ingreme():
    rock = BedrockParams(top_profile=((-20, -9), (20, 7)))
    assert any("subestimar" in w for w in solve_bishop_3d(SLOPE, SOIL, SPHERE, bedrock=rock).warnings)


def test_kh_critico_com_corte():
    rock, grid = BedrockParams(-1.0), GridParams(40, 40)
    kh = solve_critical_kh(SLOPE, SOIL, SPHERE, grid, layers=WEAK, kv_ratio=-0.5, bedrock=rock).kh
    fs = solve_bishop_3d(SLOPE, SOIL, SPHERE, grid, layers=WEAK, kh=kh, kv=-0.5 * kh, bedrock=rock, tol=1e-9).fs
    assert 0 < kh < 1 and fs == pytest.approx(1.0, abs=1e-7)


def test_tres_estagios_com_corte():
    """Com envoltória não drenada muito alta, o estágio 3 é quase todo drenado: perto do cálculo com o nível final."""
    soil, rock = SoilParams(15.0, 25.0, 18.0, c_r=500.0, phi_r_deg=30.0), BedrockParams(-1.0)
    staged = PorePressureParams("drawdown_staged", z_water=6.0, z_drawdown=1.0)
    after = PorePressureParams("piezometric", z_water=1.0)
    res = solve_bishop_3d(SLOPE, soil, SPHERE, pore_pressure=staged, bedrock=rock)
    assert res.fs == pytest.approx(solve_bishop_3d(SLOPE, SOIL, SPHERE, pore_pressure=after, bedrock=rock).fs, rel=5e-3)


def test_talude_em_arco_com_rocha_horizontal():
    plan = SlopeParams(10.0, 45.0, plan=PlanShape("arc", radius=1e6))
    sphere = SphereSurface(1.0, 0.0, 16.0, 18.5)
    reto = solve_bishop_3d(SLOPE, SOIL, sphere, bedrock=BedrockParams(-1.0)).fs
    assert solve_bishop_3d(plan, SOIL, sphere, bedrock=BedrockParams(-1.0)).fs == pytest.approx(reto, rel=1e-3)
    with pytest.raises(ValueError, match="horizontal"):
        solve_bishop_3d(plan, SOIL, sphere, bedrock=BedrockParams(top_profile=((0, 0), (10, 1))))


@pytest.mark.parametrize("dados", [{}, {"z_top": math.nan}, {"top_profile": ((0, 0),)}, {"top_profile": ((0, 0), (0, 1))}])
def test_entradas_invalidas(dados):
    with pytest.raises(ValueError):
        BedrockParams(**dados)


def test_rocha_acima_do_talude():
    with pytest.raises(Bishop3DError):
        solve_bishop_3d(SLOPE, SOIL, SPHERE, bedrock=BedrockParams(30.0))


# --- Buscas e interfaces ------------------------------------------------------------------------------------

@pytest.mark.parametrize("slope, soil, layers, rock, dense", [
    # menor FS de uma varredura à parte, com 1200 superfícies aleatórias e refino aleatório
    (SLOPE, SOIL, [SoilLayer("S", 20, 15, 25, 18), SoilLayer("F", -1, 2, 10, 18)], BedrockParams(-1.5), 1.3208),
    (SLOPE, SOIL, None, BedrockParams(0.0), 1.3784),
    (SlopeParams(10.0, 30.0), SoilParams(5.0, 25.0, 18.0), None, BedrockParams(top_profile=((0, -0.7), (17.32, 9.3))), 1.9164),
])
def test_busca_contra_varredura_densa(slope, soil, layers, rock, dense):
    res = auto_search_critical_surface(slope, soil, layers=layers, bedrock=rock)
    assert res.critical.fs < 1.01 * dense
    c = res.critical
    aplicada = solve_bishop_3d(
        slope, soil, SphereSurface(c.x0, c.y0, c.z0, c.rx), GridParams(c.nx, c.ny), layers=layers, bedrock=rock
    )
    assert aplicada.fs == c.fs  # "Aplicar" repete o valor da busca


def test_busca_do_kh_critico_com_corte():
    res = auto_search_critical_surface(
        SLOPE, SOIL, AutoSearchConfig(objective="kh"), layers=WEAK, bedrock=BedrockParams(-1.0)
    )
    fixa = solve_critical_kh(SLOPE, SOIL, SPHERE, layers=WEAK, bedrock=BedrockParams(-1.0)).kh
    assert 0 < res.critical.kh_critical < fixa


def test_grade_fixa_com_corte():
    config = GridSearchConfig((1.0,), (0.0,), (16.0,), (18.0, 18.5))
    res = grid_search_critical_surface(SLOPE, SOIL, config, GridParams(40, 40), bedrock=BedrockParams(-1.0))
    diretos = [solve_bishop_3d(SLOPE, SOIL, SphereSurface(1, 0, 16, r), GridParams(40, 40), bedrock=BedrockParams(-1.0)).fs
               for r in (18.0, 18.5)]
    assert res.critical.fs == min(diretos)


@pytest.mark.parametrize("rock", [{"z_top": -1}, {"top_profile": [[-50, -6], [50, 4]]}])
def test_navegador_igual_a_api(rock):
    base = {
        "slope": {"height": 10, "slope_angle_deg": 45}, "soil": {"cohesion": 15, "phi_deg": 25, "unit_weight": 18},
        "pore_pressure": {"mode": "drawdown", "z_water": 5, "z_drawdown": 1}, "bedrock": rock,
    }
    analyze = {**base, "surface": {"type": "sphere", "x0": 1, "y0": 0, "z0": 16, "radius": 18.5}, "critical_kh": True,
               "include_didactic": True}
    for path, kind, payload in (("/analyze", "analyze", analyze), ("/search/auto", "search_auto", base)):
        api = TestClient(app).post(path, json=payload)
        assert api.status_code == 200, api.text
        assert api.json() == json.loads(json.dumps(json.loads(run_json(kind, json.dumps(payload)))["result"]))
    direto = solve_bishop_3d(
        SLOPE, SOIL, SPHERE, pore_pressure=drawdown_pore_pressure(SLOPE, 5, 1, 9.81),
        bedrock=BedrockParams(rock.get("z_top"), rock.get("top_profile") and tuple(map(tuple, rock["top_profile"]))),
    )
    assert json.loads(run_json("analyze", json.dumps(analyze)))["result"]["fs"] == direto.fs
    erro = {**analyze, "bedrock": {}}
    assert TestClient(app).post("/analyze", json=erro).status_code == 422
