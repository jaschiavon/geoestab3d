"""Canto e arco em planta, convexos e côncavos (Etapa 12.1 e 12.2)."""

import json
import math

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend import browser
from backend.api import app
from backend.geometry import (
    discretize_cylinder,
    drawdown_pore_pressure,
    surcharge_setback,
    terrain_elevation,
    terrain_grid,
)
from backend.models import (
    AutoSearchConfig,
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
from backend.solver import solve_bishop_3d, solve_bishop_3d_ellipsoid

SOIL = SoilParams(cohesion=15.0, phi_deg=25.0, unit_weight=19.0)
H, W, XC = 10.0, 20.0, 20.0  # talude 1V:2H com pé em x = 0 e crista em x = 20 m
ANGLE = math.degrees(math.atan(H / W))
GRID = GridParams(160, 160)


def corner(angle, curvature="convex", **kw):
    return SlopeParams(H, ANGLE, plan=PlanShape("corner", curvature, angle_deg=angle), **kw)


def arc(radius, curvature="convex"):
    return SlopeParams(H, ANGLE, plan=PlanShape("arc", curvature, radius=radius))


def reference_terrain(slope, x, y):
    """Terreno por equações de planos e cone, sem usar o núcleo."""
    plan = slope.plan
    sign = 1.0 if plan.curvature == "convex" else -1.0
    if plan.shape == "corner":
        half = math.radians(plan.angle_deg / 2)
        sides = [H + ((x - XC) * math.sin(half) + k * y * math.cos(half)) * H / W for k in (1, -1)]
        face = np.minimum(*sides) if sign > 0 else np.maximum(*sides)
    else:
        r = np.hypot(x - (XC + sign * plan.radius), y)
        face = H - sign * (r - plan.radius) * H / W
    return np.clip(face, 0.0, H)


ALL_SHAPES = [corner(90), corner(135), corner(90, "concave"), corner(135, "concave"), arc(8), arc(30), arc(30, "concave")]


@pytest.mark.parametrize("slope", ALL_SHAPES)
def test_terreno(slope):
    x, y = np.meshgrid(np.linspace(-30, 45, 61), np.linspace(-25, 25, 41))
    esperado = reference_terrain(slope, x, y)
    assert terrain_grid(x, y, slope) == pytest.approx(esperado, abs=1e-9)
    for a, b, z in zip(x.flat[::37], y.flat[::37], esperado.flat[::37]):
        assert terrain_elevation(a, b, slope) == pytest.approx(z, abs=1e-9)


def test_pe_no_eixo():
    for slope in ALL_SHAPES:
        assert terrain_elevation(slope.x_toe_axis, 0.0, slope) == pytest.approx(0.0, abs=1e-9)
        assert terrain_elevation(slope.x_toe_axis + 0.1, 0.0, slope) > 0.01


@pytest.mark.parametrize("plan", [PlanShape("corner", c, angle_deg=180.0) for c in ("convex", "concave")])
@pytest.mark.parametrize("water", [None, "externa", "rebaixamento"])
def test_canto_de_180_graus_igual_ao_reto(plan, water):
    fs = []
    for slope in (SlopeParams(H, ANGLE), SlopeParams(H, ANGLE, plan=plan)):
        pore = {
            None: None,
            "externa": PorePressureParams("piezometric", z_water=6.0),
            "rebaixamento": drawdown_pore_pressure(slope, 8.0, 2.0),
        }[water]
        load = SurchargeParams(40.0, 21.0, 25.0, length=6.0)
        fs.append(solve_bishop_3d(slope, SOIL, SphereSurface(5, 0, 21, 22), pore_pressure=pore, surcharge=load, kh=0.1).fs)
    assert fs[1] == pytest.approx(fs[0], rel=1e-9)


def test_arco_de_raio_muito_grande_tende_ao_reto():
    sphere = SphereSurface(5, 0, 21, 22)
    reto = solve_bishop_3d(SlopeParams(H, ANGLE), SOIL, sphere).fs
    for curvature in ("convex", "concave"):
        assert solve_bishop_3d(arc(1e6, curvature), SOIL, sphere).fs == pytest.approx(reto, rel=1e-4)


def integrated_fs(slope, s, kh=0.0, zw=None, load=None, n=1600):
    """FS por integração numérica fina, com a esfera `s`, escrita à parte do núcleo."""
    d = 2 * s.radius / n
    x, y = np.meshgrid(*(c - s.radius + (np.arange(n) + 0.5) * d for c in (s.x0, 0.0)), indexing="ij")
    rem = s.radius**2 - (x - s.x0) ** 2 - y**2
    top = reference_terrain(slope, x, y)
    with np.errstate(invalid="ignore"):
        base = s.z0 - np.sqrt(rem)
    m = (rem > 0) & (top > np.nan_to_num(base, nan=1e9))
    x, y, top, base = x[m], y[m], top[m], base[m]
    depth, lever = s.z0 - base, x - s.x0
    r = np.hypot(lever, depth)
    weight = SOIL.unit_weight * (top - base)
    vertical, moment = weight.copy(), weight * lever
    u = np.zeros_like(x)
    if zw is not None:
        p = 9.81 * np.maximum(0.0, zw - top)
        e = 1e-5
        slope_x = (reference_terrain(slope, x + e, y) - reference_terrain(slope, x - e, y)) / (2 * e)
        vertical += p
        moment += p * lever - p * slope_x * (s.z0 - top)
        u = 9.81 * np.maximum(0.0, zw - base)
    if load is not None:
        q = load.q * ((x >= load.x_start) & (x <= load.x_end) & (np.abs(y - load.y_center) <= load.length / 2))
        vertical += q
        moment += q * lever + kh * q * (s.z0 - top)
    moment += kh * weight * (s.z0 - 0.5 * (top + base))
    tan = math.tan(math.radians(SOIL.phi_deg))
    fs = 1.0
    for _ in range(100):
        m_alpha = depth / s.radius + lever / r * tan / fs
        fs = float(((SOIL.cohesion + (vertical - u) * tan) / m_alpha).sum() / (moment / r).sum())
    return fs


CASES = [
    (corner(90), SphereSurface(12, 0, 29, 30.5), {}),
    (corner(90), SphereSurface(12, 0, 29, 30.5), {"zw": 6.0, "kh": 0.1}),
    (corner(135), SphereSurface(8, 0, 22, 23), {"load": SurchargeParams(80, 22, 26, length=4.0)}),
    (corner(135), SphereSurface(8, 0, 22, 23), {"zw": 5.0}),
    (corner(90, "concave"), SphereSurface(1, 0, 24, 29), {"kh": 0.15}),
    (corner(90, "concave"), SphereSurface(1, 0, 24, 29), {"zw": 7.0}),
    (corner(135, "concave"), SphereSurface(4, 0, 21, 24), {"zw": 5.0, "kh": 0.1, "load": SurchargeParams(50, 21, 27, length=8.0)}),
    (arc(8), SphereSurface(5, 0, 21, 22), {"zw": 5.0, "kh": 0.1, "load": SurchargeParams(50, 22, 25, length=3.0)}),
    (arc(30, "concave"), SphereSurface(4, 0, 21, 23), {"zw": 5.0}),
]


@pytest.mark.parametrize("slope, sphere, extra", CASES)
def test_integracao_numerica_independente(slope, sphere, extra):
    water = PorePressureParams("piezometric", z_water=extra["zw"]) if "zw" in extra else None
    res = solve_bishop_3d(
        slope, SOIL, sphere, GRID, pore_pressure=water, kh=extra.get("kh", 0.0), surcharge=extra.get("load"), tol=1e-7
    )
    assert res.fs == pytest.approx(integrated_fs(slope, sphere, **extra), rel=0.005)


@pytest.mark.parametrize("slope", [corner(90), corner(90, "concave"), arc(10), arc(30, "concave")])
def test_submerso_equivale_ao_seco_com_peso_submerso(slope):
    sphere = SphereSurface(6, 0, 22, 24)
    submerso = solve_bishop_3d(slope, SOIL, sphere, GRID, pore_pressure=PorePressureParams("piezometric", z_water=14.0))
    seco = solve_bishop_3d(slope, SoilParams(15.0, 25.0, 19.0 - 9.81), sphere, GRID)
    # Com essa malha, as colunas cortadas pelo pé, pela crista e pelo canto dão até 0,5% de diferença
    assert submerso.fs == pytest.approx(seco.fs, rel=0.01)


def test_nivel_rebaixado_acompanha_a_face_em_planta():
    slope = corner(90)
    res = solve_bishop_3d(slope, SOIL, SphereSurface(12, 0, 29, 30.5), pore_pressure=drawdown_pore_pressure(slope, 8.0, 2.0))
    for c in res.columns:
        level = min(8.0, max(float(reference_terrain(slope, c.x, c.y)), 2.0))
        assert c.pore_pressure == pytest.approx(9.81 * max(0.0, level - c.z_base), abs=1e-6)


def test_tres_estagios_sem_rebaixamento_e_malha_completa():
    soil = SoilParams(15.0, 25.0, 19.0, c_r=20.0, phi_r_deg=15.0)
    pore = PorePressureParams("drawdown_staged", z_water=8.0, z_drawdown=2.0)
    res = solve_bishop_3d(corner(135), soil, SphereSurface(8, 0, 22, 23), pore_pressure=pore)
    assert res.stages["fs_final"] <= res.stages["fs_undrained"] < res.stages["fs_before"]


def test_camadas_cortadas_pelo_terreno_do_canto():
    layers = [SoilLayer("a", 10.0, 15.0, 25.0, 19.0), SoilLayer("b", 4.0, 15.0, 25.0, 19.0)]
    for slope in (corner(90), corner(90, "concave")):
        sphere = SphereSurface(6, 0, 22, 24)
        res = solve_bishop_3d(slope, SOIL, sphere, layers=layers)
        assert res.fs == pytest.approx(solve_bishop_3d(slope, SOIL, sphere).fs, rel=1e-9)
        assert not res.warnings


# --- Caso publicado: cone truncado de Huang et al. (2002) ----------------------------------------

CONE = SlopeParams(6.0, math.degrees(math.atan(0.5)), plan=PlanShape("arc", radius=7.5))
CONE_SOIL = SoilParams(cohesion=9.81, phi_deg=20.0, unit_weight=16.68)


def test_cone_de_huang_contra_slide3():
    """Ruptura esférica contida no cone. Slide3, Bishop: 2,099 (2D Swept Verification #10)."""
    res = auto_search_critical_surface(CONE, CONE_SOIL, AutoSearchConfig(z_low_min=0.0))
    assert res.critical.fs == pytest.approx(2.099, rel=0.01)


# --- Busca, limites e interfaces -----------------------------------------------------------------


def test_busca_compara_com_o_talude_reto():
    res = auto_search_critical_surface(corner(90), SOIL)
    reto = auto_search_critical_surface(SlopeParams(H, ANGLE), SOIL)
    assert res.straight.fs == pytest.approx(reto.critical.fs, rel=1e-12)
    assert res.critical.fs > res.straight.fs
    assert any("talude reto de mesma seção tem FS menor" in w for w in res.warnings)
    assert reto.straight is None
    # A superfície da tabela, recalculada com a malha dela, dá o mesmo FS
    c = res.critical
    again = solve_bishop_3d(corner(90), SOIL, SphereSurface(c.x0, 0.0, c.z0, c.rx), GridParams(c.nx, c.ny))
    assert again.fs == pytest.approx(c.fs, rel=1e-9)


@pytest.mark.parametrize("slope", [corner(90), corner(90, "concave"), arc(8), arc(30, "concave")])
def test_busca_nao_fica_acima_de_uma_varredura_densa(slope):
    best = auto_search_critical_surface(slope, SOIL).critical.fs
    rng = np.random.default_rng(3)
    for _ in range(250):
        x0, z0, low = rng.uniform(-10, 25), rng.uniform(10, 45), rng.uniform(-6, 5)
        try:
            res = solve_bishop_3d(slope, SOIL, SphereSurface(x0, 0, z0, z0 - low), GridParams(50, 50))
        except ValueError:
            continue
        if res.n_active_columns >= 100 and max(c.height for c in res.columns) >= 1.0:
            assert res.fs > best * 0.99


def test_carga_no_talude_reto_usa_a_menor_distancia_a_borda():
    load = SurchargeParams(100.0, 31.7 - 1.0, 34.0, length=4.0)
    setback = surcharge_setback(corner(90), load)
    assert setback == pytest.approx((30.7 - 20) * math.sqrt(0.5) - 2 * math.sqrt(0.5))
    res = auto_search_critical_surface(corner(90), SOIL, surcharge=load)
    reto = auto_search_critical_surface(
        SlopeParams(H, ANGLE), SOIL, surcharge=SurchargeParams(100.0, 20 + setback, 23.3 + setback, length=4.0)
    )
    assert res.straight.fs == pytest.approx(reto.critical.fs, rel=1e-9)


@pytest.mark.parametrize("slope", ALL_SHAPES)
@pytest.mark.parametrize("y_center", [0.0, 3.0, -8.0])
def test_distancia_da_carga_a_borda(slope, y_center):
    load = SurchargeParams(10.0, 21.0, 27.0, y_center=y_center, length=6.0)
    x, y = np.meshgrid(np.linspace(21, 27, 61), np.linspace(y_center - 3, y_center + 3, 61))
    from backend.geometry import section_abscissa

    assert surcharge_setback(slope, load) == pytest.approx(section_abscissa(x, y, slope).min() - 20, abs=0.02)


def test_entradas_recusadas():
    with pytest.raises(ValueError, match="ângulo do canto"):
        PlanShape("corner", angle_deg=20.0)
    with pytest.raises(ValueError, match="ângulo do canto"):
        PlanShape("corner")
    with pytest.raises(ValueError, match="raio"):
        PlanShape("arc", radius=0.0)
    with pytest.raises(ValueError, match="largura da face"):
        arc(15.0, "concave")
    sphere = SphereSurface(5, 0, 21, 22)
    with pytest.raises(ValueError, match="comprimento da sobrecarga"):
        solve_bishop_3d(corner(90), SOIL, sphere, surcharge=SurchargeParams(10, 21, 24))
    with pytest.raises(ValueError, match="toda na crista"):
        solve_bishop_3d(corner(90), SOIL, sphere, surcharge=SurchargeParams(10, 21, 24, length=6.0))
    with pytest.raises(ValueError, match="eixo de simetria"):
        solve_bishop_3d_ellipsoid(corner(90), SOIL, EllipsoidSurface(5, 1, 21, 22, 22, 22))
    with pytest.raises(ValueError, match="eixo de simetria"):
        auto_search_critical_surface(corner(90), SOIL, AutoSearchConfig(y0=2.0))
    with pytest.raises(ValueError, match="eixo de simetria"):
        grid_search_critical_surface(corner(90), SOIL, GridSearchConfig((5.0,), (1.0,), (21.0,), (22.0,)))
    with pytest.raises(ValueError, match="2D"):
        discretize_cylinder(corner(90), SOIL, 5, 21, 22)


def test_api_e_navegador_iguais():
    slope = {"height": 6, "slope_angle_deg": 26.565, "plan": {"shape": "arc", "radius": 7.5}}
    soil = {"cohesion": 9.81, "phi_deg": 20, "unit_weight": 16.68}
    client = TestClient(app)
    for url, kind, body in (
        ("/analyze", "analyze", {"surface": {"type": "sphere", "x0": 3.5, "y0": 0, "z0": 14.7, "radius": 14.7}}),
        ("/search/auto", "search_auto", {"search": {"z_low_min": 0}}),
    ):
        req = {"slope": slope, "soil": soil, **body}
        api = client.post(url, json=req)
        assert api.status_code == 200, api.text
        local = json.loads(browser.run_json(kind, json.dumps(req)))["result"]
        assert local == api.json()
    ruim = {"slope": {**slope, "plan": {"shape": "corner"}}, "soil": soil}
    assert client.post("/search/auto", json=ruim).status_code == 422
    assert "ângulo do canto" in json.loads(browser.run_json("search_auto", json.dumps(ruim)))["error"]
