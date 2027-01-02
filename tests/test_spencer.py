"""Método de Spencer em 3D (D045 e D046)."""

import json
import math
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from scipy.optimize import fsolve

from backend.api import app
from backend.browser import run_json
from backend.geometry import discretize_cylinder
from backend.models import (
    AutoSearchConfig,
    BedrockParams,
    DirectionParams,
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
    TensionCrackParams,
)
from backend.search import auto_search_critical_surface, grid_search_critical_surface
from backend.solver import Bishop3DError, solve_bishop_3d, solve_bishop_3d_columns, solve_bishop_3d_ellipsoid
from backend.spencer import NoSpencerSolutionError, solve_spencer

client = TestClient(app)


def plane(dip_deg, z):
    """Limite inferior com inclinação constante e cota z em x = 0."""
    t = math.tan(math.radians(dip_deg))
    return BedrockParams(top_profile=((-200.0, z - 200.0 * t), (200.0, z + 200.0 * t)))


def solve_2d(slope, soil, x0, z0, r, nx=800, **kwargs):
    cols, vol, weight = discretize_cylinder(slope, soil, x0, z0, r, nx=nx, **kwargs)
    bishop = solve_bishop_3d_columns(cols, soil, vol, weight, tol=1e-8).fs
    return solve_spencer(cols, soil, vol, weight, x0, z0, bishop, tol=1e-6)


# --- Casos publicados ---------------------------------------------------------------------------

FK_SLOPE, FK_SOIL = SlopeParams(40.0, math.degrees(math.atan(0.5))), SoilParams(600.0, 20.0, 120.0)
FK_WATER = PorePressureParams("piezometric", water_profile=((-40, 0), (0, 0), (140, 20)), gamma_water=62.4)
FK_WEAK = dict(
    layers=[SoilLayer("Solo", 100.0, 600.0, 20.0, 120.0), SoilLayer("Camada fraca", -4.0, 0.0, 10.0, 120.0)],
    bedrock=BedrockParams(-5.0),
)


@pytest.mark.parametrize("water, homogeneous, weak", [
    (None, 2.073, 1.373), (PorePressureParams("ru", ru=0.25), 1.761, 1.118), (FK_WATER, 1.830, 1.245),
])
def test_fredlund_e_krahn_1977(water, homogeneous, weak):
    """Spencer, em 2D, pelo manual do Slide2 (problemas 21 e 22)."""
    assert solve_2d(FK_SLOPE, FK_SOIL, 20, 70, 80, pore_pressure=water).fs == pytest.approx(homogeneous, rel=0.003)
    assert solve_2d(FK_SLOPE, FK_SOIL, 20, 70, 80, pore_pressure=water, **FK_WEAK).fs == pytest.approx(weak, rel=0.006)


def test_talbingo():
    """ACADS 2(b), círculo dado: Bishop 2,208 e Spencer 2,292 (Slide2, problema 6); referência, 2,29.

    O programa não aceita a descida após a crista, que aqui segue horizontal, nem a parte do núcleo em
    balanço junto a ela. Com essa adaptação, um cálculo à parte dá 2,194 e 2,277.
    """
    slope = SlopeParams(162.0, math.degrees(math.atan(162.0 / 315.5)))
    layers = [
        SoilLayer("Enrocamento", 400.0, 0.0, 45.0, 20.4),
        SoilLayer("Núcleo", None, 85.0, 23.0, 18.1, top_profile=((200.7, 0.0), (311.9, 130.6), (319.5, 162.0))),
        SoilLayer("Filtro", None, 0.0, 45.0, 20.4, top_profile=((307.1, 0.0), (331.3, 130.6), (334.0, 162.0))),
    ]
    res = solve_2d(slope, SoilParams(0.0, 45.0, 20.4), 100.3, 291.0, 278.8, nx=3000, layers=layers)
    assert res.fs_bishop == pytest.approx(2.208, rel=0.007)
    assert res.fs == pytest.approx(2.292, rel=0.007)
    assert res.fs / res.fs_bishop == pytest.approx(2.292 / 2.208, rel=0.002)


def test_zhang_1988():
    """Elipsoide dado, com os solos de um artigo que cita Zhang (1988): 2,122."""
    res = solve_bishop_3d_ellipsoid(
        SlopeParams(12.2, 26.565), SoilParams(29.3, 20.0, 19.2), EllipsoidSurface(6.1, 0, 21.3, 24.4, 66.9, 24.4),
        GridParams(80, 80), method="spencer",
    )
    assert res.fs == pytest.approx(2.122, rel=0.015)


# --- xslope 1.2.2 (Jones, código aberto), Spencer 2D com 200 fatias: (FS, inclinação das forças) ---------

A, B = (SlopeParams(10.0, 45.0), SoilParams(15.0, 25.0, 18.0)), (SlopeParams(12.0, 26.565), SoilParams(10.0, 30.0, 19.0))
C_A, C_B = (2.0, 16.0, 16.5), (5.0, 24.0, 25.5)


def _level(z):
    return PorePressureParams("piezometric", z_water=z)


@pytest.mark.parametrize("problem, circle, kwargs, fs, theta", [
    (A, C_A, {}, 1.5420, 20.76),
    (B, C_B, {}, 1.9410, 19.20),
    (A, C_A, {"pore_pressure": _level(5.0)}, 1.5266, 12.77),
    (B, C_B, {"pore_pressure": _level(5.0)}, 1.7480, 13.21),
    (A, C_A, {"kh": 0.15}, 1.2084, 33.94),
    (B, C_B, {"kh": 0.15}, 1.4223, 25.96),
    (A, C_A, {"surcharge": SurchargeParams(20.0, 10.0, 90.0)}, 1.4173, 22.91),
    (A, C_A, {"crack": TensionCrackParams(depth=2.0, water=1.0)}, 1.5046, 22.98),
    (A, C_A, {"crack": TensionCrackParams(depth=2.0, water=0.5), "kh": 0.1, "pore_pressure": _level(4.0)}, 1.2079, 24.27),
    (B, C_B, {"crack": TensionCrackParams(depth=2.0, water=0.5), "kh": 0.1, "pore_pressure": _level(4.0)}, 1.3374, 19.09),
])
def test_2d_igual_ao_xslope(problem, circle, kwargs, fs, theta):
    res = solve_2d(*problem, *circle, **kwargs)
    assert res.fs == pytest.approx(fs, rel=0.0015)
    assert res.side_force_deg == pytest.approx(theta, abs=0.15)


STEEP_SOIL = SoilParams(20.0, 20.0, 18.0)


@pytest.mark.parametrize("beta, x0, z0", [(60.0, -3.0, 14.0), (75.0, -3.0, 14.0), (75.0, -4.0, 18.0), (75.0, -8.0, 25.0)])
def test_sem_solucao_como_no_xslope(beta, x0, z0):
    """O xslope também não encontra solução nestes círculos pelo pé; com trinca, os dois encontram."""
    args = (SlopeParams(10.0, beta), STEEP_SOIL, x0, z0, math.hypot(x0, z0))
    with pytest.raises(NoSpencerSolutionError, match="trinca de tração"):
        solve_2d(*args)
    expected = {(60.0, -3.0): 1.0465, (75.0, -3.0): 1.0006, (75.0, -4.0): 1.0629, (75.0, -8.0): 1.0563}[beta, x0]
    assert solve_2d(*args, crack=TensionCrackParams(depth=2.0)).fs == pytest.approx(expected, rel=0.0005)


def test_varias_raizes():
    """Aqui as curvas quase se tocam e há duas soluções; vale a de forças que descem para o pé, como no xslope."""
    res = solve_2d(SlopeParams(10.0, 45.0), STEEP_SOIL, -3.0, 14.0, math.hypot(3, 14))
    assert res.fs == pytest.approx(1.5719, rel=0.0015)
    assert res.side_force_deg == pytest.approx(20.6, abs=0.5)


# --- Integração independente em 3D: outro polo, sistema 2 x 2 por coluna e outro método de solução ---------

def independent(surface, slope, soil, kh=0.0, kv=0.0, water=None, q=0.0, rock=None, weak=None, crack=None, n=700):
    """`surface` = (x0, z0, rx, ry, rz); `crack` = (profundidade, fração de água)."""
    x0, z0, rx, ry, rz = surface
    h_slope, tan_b = slope.height, math.tan(math.radians(slope.slope_angle_deg))
    floor = h_slope - crack[0] if crack else math.inf
    s = (np.arange(n) + 0.5) / n
    half = s * ry  # metade, por simetria
    rem = 1.0 - s**2
    # Limites em x de cada seção: onde a base encontra o terreno, o fundo da trinca ou a borda do elipsoide
    total = []
    for y, k in zip(half, rem):
        a = rx * math.sqrt(k)
        fine = np.linspace(x0 - a, x0 + a, 20001)[1:-1]
        arc = z0 - rz * np.sqrt(np.maximum(k - ((fine - x0) / rx) ** 2, 0.0))
        plane_z = -np.inf if rock is None else rock[1] + math.tan(math.radians(rock[0])) * fine
        base = np.maximum(arc, plane_z)
        inside = (np.clip(fine * tan_b, 0.0, h_slope) > base) & (base < floor)
        if not inside.any():
            continue
        lo, hi = fine[inside][0], fine[inside][-1]
        x = lo + s * (hi - lo)
        total.append((x, np.full(n, y), np.full(n, (hi - lo) / n), np.full(n, hi)))
    x, y, dx, x_end = (np.concatenate(v) for v in zip(*total))
    da = dx * ry / n * 2.0
    k = 1.0 - (y / ry) ** 2 - ((x - x0) / rx) ** 2
    arc = z0 - rz * np.sqrt(k)
    gx, gy = rz**2 / rx**2 * (x - x0) / (z0 - arc), rz**2 / ry**2 * y / (z0 - arc)
    base, cut = arc, np.zeros_like(x, dtype=bool)
    if rock is not None:
        t = math.tan(math.radians(rock[0]))
        cut = rock[1] + t * x > arc
        base, gx, gy = np.where(cut, rock[1] + t * x, arc), np.where(cut, t, gx), np.where(cut, 0.0, gy)
    top = np.clip(x * tan_b, 0.0, h_slope)
    c = np.where(cut & (weak is not None), 0.0 if weak is None else weak[0], soil.cohesion)
    tan_f = np.tan(np.radians(np.where(cut & (weak is not None), 0.0 if weak is None else weak[1], soil.phi_deg)))
    w = soil.unit_weight * (top - base) * da
    load = np.where(x >= h_slope / tan_b, q, 0.0) * da
    pond = np.zeros_like(x) if water is None else 9.81 * np.maximum(water - top, 0.0) * da
    u = np.zeros_like(x) if water is None else 9.81 * np.maximum(water - base, 0.0)
    face = np.where((x > 0) & (x < h_slope / tan_b), tan_b, 0.0)
    vertical = (w + load) * (1 + kv) + pond
    # Polo na origem, com as forças das cargas em (+x, +z)
    horizontal = -kh * (w + load) + pond * face
    moment = vertical * x - kh * (w * 0.5 * (top + base) + load * top) + pond * face * top  # -(x*F_z - z*F_x)
    if crack:
        wall = np.minimum(np.clip(x_end * tan_b, 0.0, h_slope), h_slope) - floor
        last = np.abs(x + 0.5 * dx - x_end) < 1e-9 * (1 + np.abs(x_end))
        head = np.where(last, np.maximum(wall, 0.0) * crack[1], 0.0)
        thrust = 0.5 * 9.81 * head**2 * ry / n * 2.0
        horizontal = horizontal - thrust
        moment = moment - thrust * (floor + head / 3.0)
    area = da * np.sqrt(1 + gx**2 + gy**2)
    nx, nz = -gx * da / area, da / area
    sx, sz = 1 / np.sqrt(1 + gx**2), gx / np.sqrt(1 + gx**2)

    def residual(v):
        fs, delta = v
        # N*(nz + t*sz) + Q*sen = P - k*sz ; N*(nx + t*sx) + Q*cos = -H - k*sx
        t, coh = tan_f / fs, (c - u * tan_f) * area / fs
        a11, a12, b1 = nz + t * sz, np.sin(delta), vertical - coh * sz
        a21, a22, b2 = nx + t * sx, np.cos(delta), -horizontal - coh * sx
        det = a11 * a22 - a12 * a21
        normal = (b1 * a22 - a12 * b2) / det
        force = (a11 * b2 - a21 * b1) / det
        shear = coh + normal * t
        fx, fz = normal * nx + shear * sx, normal * nz + shear * sz
        return [force.sum() / w.sum(), (moment - (fz * x - fx * base)).sum() / (w.sum() * h_slope)]

    return residual


SPHERE_3D = (1.0, 16.0, 18.5, 18.5, 18.5)
STRIP = SurchargeParams(25.0, 10.0, 90.0)


@pytest.mark.parametrize("surface, kwargs, other", [
    (SPHERE_3D, {}, {}),
    ((1.0, 16.0, 18.5, 30.0, 18.5), {"kh": 0.15, "kv": -0.1}, {"kh": 0.15, "kv": -0.1}),
    (SPHERE_3D, {"pore_pressure": _level(4.0)}, {"water": 4.0}),
    (SPHERE_3D, {"surcharge": STRIP, "kh": 0.1}, {"q": 25.0, "kh": 0.1}),
    ((0.0, 16.0, 24.0, 24.0, 17.0), {"kh": 0.1}, {"kh": 0.1}),
    ((1.0, 20.0, 15.0, 15.0, 21.0), {}, {}),
    (SPHERE_3D, {"bedrock": plane(0, -1.0)}, {"rock": (0, -1.0)}),
    (SPHERE_3D, {"bedrock": plane(20, -1.0)}, {"rock": (20, -1.0)}),
    (SPHERE_3D, {"bedrock": plane(28, -1.0), "kh": 0.1, "pore_pressure": _level(4.0)}, {"rock": (28, -1.0), "kh": 0.1, "water": 4.0}),
    (SPHERE_3D, {"crack": TensionCrackParams(depth=2.0, water=1.0), "kh": 0.1}, {"crack": (2.0, 1.0), "kh": 0.1}),
])
def test_3d_igual_a_integracao_independente(surface, kwargs, other):
    x0, z0, rx, ry, rz = surface
    res = solve_bishop_3d_ellipsoid(*A, EllipsoidSurface(x0, 0.0, z0, rx, ry, rz), GridParams(100, 100), method="spencer", **kwargs)
    residual = independent(surface, *A, **other)
    solution, _, ok, _ = fsolve(residual, [res.fs * 1.02, math.radians(res.side_force_deg) + 0.02], full_output=True)
    assert ok == 1
    assert res.fs == pytest.approx(solution[0], rel=0.004)
    assert res.side_force_deg == pytest.approx(math.degrees(solution[1]), abs=0.6)


@pytest.mark.parametrize("dip, gain", [(20, 0.10), (25, 0.28)])
def test_camada_fraca_ingreme(dip, gain):
    """Com a base fraca íngreme, Bishop subestima o FS, e o aviso sobre isso não aparece com Spencer."""
    slope, soil = SlopeParams(12.2, 26.565), SoilParams(28.7, 20.0, 18.85)
    bed = plane(dip, -1.5)
    layers = [
        SoilLayer("Solo", 100.0, 28.7, 20.0, 18.85),
        SoilLayer("Fraca", None, 0.0, 10.0, 18.85, top_profile=tuple((x, z + 0.3) for x, z in bed.top_profile)),
    ]
    sphere, grid = SphereSurface(24.7, 0.0, 45.2, 53.4), GridParams(60, 60)
    bishop = solve_bishop_3d(slope, soil, sphere, grid, layers=layers, bedrock=bed)
    spencer = solve_bishop_3d(slope, soil, sphere, grid, layers=layers, bedrock=bed, method="spencer")
    assert spencer.fs_bishop == pytest.approx(bishop.fs, rel=1e-12)
    assert spencer.fs / bishop.fs - 1 == pytest.approx(gain, abs=0.02)
    assert any("subestimar" in w for w in bishop.warnings) and not any("subestimar" in w for w in spencer.warnings)


# --- Comportamento --------------------------------------------------------------------------------

ELLIPSOID = EllipsoidSurface(0.0, 0.0, 16.0, 24.0, 30.0, 17.0)


def test_equilibrio_e_didatico():
    res = solve_bishop_3d_ellipsoid(
        *A, ELLIPSOID, GridParams(40, 40), method="spencer", include_didactic=True, kh=0.1, pore_pressure=_level(3.0),
    )
    cols, summary = res.didactic["columns"], res.didactic["summary"]
    assert sum(c["shear_resistance"] * c["arm"] for c in cols) / sum(c["driving_term"] * c["arm"] for c in cols) == pytest.approx(res.fs, rel=1e-6)
    assert summary["rebuilt_fs"] == pytest.approx(res.fs, rel=1e-6)
    assert summary["resisting_force"] / summary["driving_force"] == pytest.approx(res.fs, rel=1e-5)
    weight = sum(c["weight"] for c in cols)
    assert abs(sum(c["spencer"]["side_force"] for c in cols)) < 1e-5 * weight
    # Equilíbrio vertical de cada coluna, com a parcela vertical das forças entre colunas
    lam = math.tan(math.radians(res.side_force_deg))
    for c in cols[::50]:
        vertical = c["weight"] + c["water_load"] + c["surcharge_load"] + c["seismic_vertical"]
        base = c["spencer"]["normal"] * c["cos_theta"] + c["shear_resistance"] / res.fs * c["sin_alpha_x"]
        assert base + lam * c["spencer"]["side_force"] == pytest.approx(vertical, rel=1e-6)


def test_independe_do_polo():
    """Com equilíbrio de forças, o ponto em torno do qual se tomam os momentos não importa."""
    res = solve_bishop_3d_ellipsoid(*A, ELLIPSOID, GridParams(40, 40), method="spencer")
    for dx, dz in ((3.0, 0.0), (0.0, 5.0)):
        moved = solve_spencer(res.columns, A[1], 0.0, 0.0, ELLIPSOID.x0 + dx, ELLIPSOID.z0 + dz, res.fs_bishop, tol=1e-7)
        assert moved.fs == pytest.approx(res.fs, rel=1e-4)


@pytest.mark.parametrize("phi", [0.0, 25.0])
def test_esfera_com_phi_nulo(phi):
    """Com phi = 0, o momento define o FS, e Spencer repete Bishop."""
    soil = SoilParams(40.0, phi, 18.0)
    res = solve_bishop_3d(SlopeParams(10.0, 26.565), soil, SphereSurface(6.0, 0, 20.0, 24.0), GridParams(60, 60), method="spencer")
    assert abs(res.fs / res.fs_bishop - 1) < (1e-6 if phi == 0.0 else 0.01)


def test_canto_em_planta():
    slope = SlopeParams(10.0, 45.0, plan=PlanShape("corner", "convex", angle_deg=120.0))
    res = solve_bishop_3d(slope, A[1], SphereSurface(0.0, 0, 16.5, 16.5), GridParams(60, 60), method="spencer")
    assert res.fs == pytest.approx(res.fs_bishop, rel=0.01)


def test_sem_method_nada_muda():
    kwargs = dict(kh=0.1, pore_pressure=_level(4.0), include_didactic=True)
    default = solve_bishop_3d(*A, SphereSurface(1, 0, 16, 18.5), GridParams(30, 30), **kwargs)
    bishop = solve_bishop_3d(*A, SphereSurface(1, 0, 16, 18.5), GridParams(30, 30), method="bishop", **kwargs)
    assert default.didactic == bishop.didactic
    assert default.fs_bishop is None and default.side_force_deg is None and default.method == "bishop"
    assert "spencer" not in default.didactic["columns"][0]


REFUSED = {
    "sismo oblíquo": dict(kh=0.1, direction=DirectionParams(30.0)),
    "direção de deslizamento": dict(direction=DirectionParams(find=True)),
}


@pytest.mark.parametrize("what", REFUSED)
def test_combinacoes_recusadas(what):
    with pytest.raises(ValueError, match=what):
        solve_bishop_3d(*A, SphereSurface(1, 0, 16, 18.5), method="spencer", **REFUSED[what])
    with pytest.raises(ValueError, match=what):
        auto_search_critical_surface(*A, method="spencer", **REFUSED[what])


def test_recusa_tres_estagios_kh_critico_e_metodo_desconhecido():
    staged = PorePressureParams("drawdown_staged", z_water=6.0, z_drawdown=1.0)
    soil = SoilParams(15.0, 25.0, 18.0, c_r=20.0, phi_r_deg=15.0)
    with pytest.raises(ValueError, match="três estágios"):
        solve_bishop_3d(A[0], soil, SphereSurface(1, 0, 16, 18.5), pore_pressure=staged, method="spencer")
    with pytest.raises(ValueError, match="kh crítico"):
        auto_search_critical_surface(*A, config=AutoSearchConfig(objective="kh"), method="spencer")
    with pytest.raises(ValueError, match="Método desconhecido"):
        solve_bishop_3d(*A, SphereSurface(1, 0, 16, 18.5), method="janbu")


# --- Buscas ------------------------------------------------------------------------------------------

def test_busca_automatica():
    res = auto_search_critical_surface(*A, method="spencer")
    best = res.critical
    assert best.fs == pytest.approx(1.4752, abs=5e-4) and best.fs_bishop == pytest.approx(1.4775, abs=5e-4)
    again = solve_bishop_3d(
        *A, SphereSurface(best.x0, best.y0, best.z0, best.rz), GridParams(best.nx, best.ny), method="spencer"
    )
    assert again.fs == pytest.approx(best.fs, rel=1e-6)


def test_busca_com_camada_fraca_ingreme():
    """Varredura com Bishop e refino com Spencer; a busca toda com Spencer dá o mesmo valor (0,9686)."""
    bed = plane(20, -1.5)
    layers = [
        SoilLayer("Solo", 100.0, 28.7, 20.0, 18.85),
        SoilLayer("Fraca", None, 0.0, 10.0, 18.85, top_profile=tuple((x, z + 0.3) for x, z in bed.top_profile)),
    ]
    res = auto_search_critical_surface(
        SlopeParams(12.2, 26.565), SoilParams(28.7, 20.0, 18.85), layers=layers, bedrock=bed, method="spencer"
    )
    assert res.critical.fs == pytest.approx(0.9686, rel=0.003)


def test_busca_em_talude_ingreme_precisa_de_trinca():
    slope = SlopeParams(10.0, 60.0)
    with pytest.raises(Bishop3DError, match="não têm solução de Spencer.*trinca"):
        auto_search_critical_surface(slope, STEEP_SOIL, method="spencer")
    res = auto_search_critical_surface(slope, STEEP_SOIL, method="spencer", crack=TensionCrackParams())
    assert res.critical.fs == pytest.approx(1.1454, rel=0.003)


def test_busca_avisa_sobre_superficies_sem_solucao():
    config = GridSearchConfig((-3.0, 1.0), (0.0,), (14.0, 16.0), (14.3,))
    slope = SlopeParams(10.0, 60.0)
    res = grid_search_critical_surface(slope, STEEP_SOIL, config, method="spencer")
    bishop = grid_search_critical_surface(slope, STEEP_SOIL, config)
    assert bishop.critical.fs < res.critical.fs
    assert any("não têm solução de Spencer" in w and f"{bishop.critical.fs:.4f}" in w for w in res.warnings)


# --- API e navegador ----------------------------------------------------------------------------------

ANALYZE = {
    "slope": {"height": 10, "slope_angle_deg": 45}, "soil": {"cohesion": 15, "phi_deg": 25, "unit_weight": 18},
    "surface": {"type": "ellipsoid", "x0": 0, "y0": 0, "z0": 16, "rx": 24, "ry": 30, "rz": 17},
    "grid": {"nx": 30, "ny": 30}, "method": "spencer", "include_didactic": True, "kh": 0.1,
}


def test_api_e_navegador_iguais():
    api = client.post("/analyze", json=ANALYZE).json()
    assert api == json.loads(run_json("analyze", json.dumps(ANALYZE)))["result"]
    assert api["method"] == "spencer" and api["fs_bishop"] != api["fs"] and api["side_force_deg"] > 0
    search = {k: ANALYZE[k] for k in ("slope", "soil", "method")}
    api = client.post("/search/auto", json=search).json()
    assert api == json.loads(run_json("search_auto", json.dumps(search)))["result"]
    assert api["critical"]["fs_bishop"] is not None
    grid = {**search, "x0_values": [0, 1], "y0_values": [0], "z0_values": [16], "radius_values": [17, 18]}
    assert client.post("/search", json=grid).json() == json.loads(run_json("search", json.dumps(grid)))["result"]


def test_erros_na_api_e_no_navegador():
    request = {**ANALYZE, "critical_kh": True}
    assert client.post("/analyze", json=request).status_code == 422
    assert "kh crítico" in json.loads(run_json("analyze", json.dumps(request)))["error"]
    request = {**ANALYZE, "method": "janbu"}
    assert client.post("/analyze", json=request).status_code == 422
    assert "Método desconhecido" in json.loads(run_json("analyze", json.dumps(request)))["error"]


def test_versao():
    assert client.get("/health").json()["version"] == "0.16.0"
    assert '"spencer.py": spencerPy' in (Path(__file__).parents[1] / "frontend/src/engine/worker.ts").read_text(encoding="utf-8")
