"""Etapa 16: sismo em qualquer direção e direção de deslizamento."""

import json
import math
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.api import app
from backend.browser import run_json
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
from backend.solver import Bishop3DError, solve_bishop_3d, solve_bishop_3d_ellipsoid

BETA = math.degrees(math.atan(0.5))
# Exemplos 3 e 4 de Wan et al. (2018)
SLOPE = SlopeParams(12.2, BETA, 12.2, 12.2)
SOIL = SoilParams(29.0, 20.0, 18.8)
SURFACE = EllipsoidSurface(20.48, 0.0, 34.53, 25.09, 30.0, 25.09)
GRID = GridParams(80, 80)
LAYERS = (SoilLayer("topo", 30.0, 20.0, 25.0, 18.0), SoilLayer("base", 15.0, 35.0, 15.0, 20.0))
LOAD = SurchargeParams(60.0, 38.0, 42.0, 5.0, 8.0)
WATER = PorePressureParams("piezometric", z_water=16.0)


def solve(surface=SURFACE, grid=GRID, slope=SLOPE, soil=SOIL, angle=0.0, find=True, **kwargs):
    return solve_bishop_3d_ellipsoid(
        slope, soil, surface, grid, tol=1e-9, direction=DirectionParams(angle, find), **kwargs
    )


def independent(s, angle, kh, kv=0.0, layers=None, load=None, zw=None, ru=0.0, n=900):
    """FS e direção por integração numérica, com a normal e os momentos explícitos.

    Não usa a forma reduzida do núcleo: soma os momentos de todas as forças, inclusive os das
    verticais, em relação aos eixos x e y que passam por um ponto fora do centro do elipsoide em y.
    """
    x = s.x0 + s.rx * (2 * (np.arange(n) + 0.5) / n - 1)
    y = s.y0 + s.ry * (2 * (np.arange(n) + 0.5) / n - 1)
    x, y = (v.ravel() for v in np.meshgrid(x, y, indexing="ij"))
    area = 4 * s.rx * s.ry / n**2
    q = 1 - ((x - s.x0) / s.rx) ** 2 - ((y - s.y0) / s.ry) ** 2
    zb = s.z0 - s.rz * np.sqrt(np.maximum(q, 1e-12))
    zt = np.clip(12.2 + (x - 12.2) * 0.5, 12.2, 24.4)
    ok = (q > 1e-9) & (zb < zt)
    x, y, zb, zt = x[ok], y[ok], zb[ok], zt[ok]
    layers = layers or (SoilLayer("s", 99.0, SOIL.cohesion, SOIL.phi_deg, SOIL.unit_weight),)
    weight, moment, c, t = (np.zeros_like(x) for _ in range(4))
    for k, lyr in enumerate(layers):
        below = layers[k + 1].z_top if k + 1 < len(layers) else -99.0
        above = lyr.z_top if k else 99.0
        hi, lo = np.minimum(zt, above), np.maximum(zb, below)
        part = np.maximum(hi - lo, 0.0) * lyr.unit_weight * area
        weight += part
        moment += part * 0.5 * (hi + lo)
        here = (zb < above) & (zb >= below)
        c[here], t[here] = lyr.cohesion, math.tan(math.radians(lyr.phi_deg))
    zg = moment / weight
    surcharge = np.zeros_like(x)
    if load:
        inside = (x > load.x_start) & (x < load.x_end) & (np.abs(y - load.y_center) < 0.5 * load.length)
        surcharge = load.q * area * inside
    pore = ru * weight / area
    water = thrust = np.zeros_like(x)
    if zw is not None:
        pore = 9.81 * np.maximum(zw - zb, 0.0)
        water = 9.81 * np.maximum(zw - zt, 0.0) * area
        thrust = water * np.where((x > 12.2) & (x < 36.6), 0.5, 0.0)  # sentido +x
    v = weight + surcharge + water + kv * (weight + surcharge)
    nx, ny = -(x - s.x0) / s.rx**2 / ((s.z0 - zb) / s.rz**2), -(y - s.y0) / s.ry**2 / ((s.z0 - zb) / s.rz**2)
    nz = 1 / np.sqrt(1 + nx**2 + ny**2)
    nx, ny = nx * nz, ny * nz
    base, theta = area / nz, math.radians(angle)
    py = s.y0 + 3.0  # polo dos momentos em relação a x, fora do plano central

    def residual(p):
        fs, a = p
        sx, sy = math.cos(a), -math.sin(a)  # sentido da resistência, oposto ao do movimento
        mz = -(sx * nx + sy * ny) / nz
        mx, my = sx / np.sqrt(1 + mz**2), sy / np.sqrt(1 + mz**2)
        mz = mz / np.sqrt(1 + mz**2)
        normal = (v - (c - pore * t) * base * mz / fs) / (nz + t * mz / fs)
        shear = (c * base + (normal - pore * base) * t) / fs
        fx, fy, fz = (normal * n_ + shear * m_ for n_, m_ in ((nx, mx), (ny, my), (nz, mz)))
        qx = -kh * math.cos(theta)
        qy = kh * math.sin(theta)
        inertia = weight * (zg - s.z0) + surcharge * (zt - s.z0)
        my_sum = np.sum((zb - s.z0) * fx - (x - s.x0) * (fz - v) + (zt - s.z0) * thrust) + qx * inertia.sum()
        mx_sum = np.sum((y - py) * (fz - v) - (zb - s.z0) * fy) - qy * inertia.sum()
        return np.array([my_sum, mx_sum]) / weight.sum()

    p = np.array([1.5, 0.0])
    for _ in range(50):
        r = residual(p)
        jac = np.column_stack([(residual(p + d) - r) / 1e-6 for d in 1e-6 * np.eye(2)])
        step = np.linalg.solve(jac, r)
        p = p - step
        if np.abs(step).max() < 1e-10:
            return float(p[0]), math.degrees(p[1])
    raise AssertionError("integração sem convergência")


CASES = {
    "sismo a 30°": dict(angle=30.0, kh=0.2),
    "sismo a 90°": dict(angle=90.0, kh=0.3),
    "sismo a -60° com kv": dict(angle=-60.0, kh=0.2, kv=0.1),
    "camadas": dict(angle=45.0, kh=0.15, layers=LAYERS),
    "carga descentrada": dict(angle=0.0, kh=0.0, load=LOAD),
    "carga descentrada e sismo oposto": dict(angle=-45.0, kh=0.1, kv=-0.05, load=LOAD),
    "ru": dict(angle=60.0, kh=0.1, ru=0.3),
    "água externa": dict(angle=45.0, kh=0.15, zw=16.0),
    "tudo": dict(angle=70.0, kh=0.2, kv=0.1, layers=LAYERS, load=LOAD, zw=16.0),
}


@pytest.mark.parametrize("name", CASES)
def test_integracao_independente(name):
    case = CASES[name]
    fs, a = independent(SURFACE, **case)
    core = dict(case)
    load, zw, ru = core.pop("load", None), core.pop("zw", None), core.pop("ru", 0.0)
    pore = PorePressureParams("piezometric", z_water=zw) if zw else PorePressureParams("ru", ru=ru) if ru else None
    res = solve(grid=GridParams(200, 200), surcharge=load, pore_pressure=pore, **core)
    assert res.converged
    assert res.fs == pytest.approx(fs, rel=3e-3)
    assert res.direction_deg == pytest.approx(a, abs=0.1)


@pytest.mark.parametrize("kwargs", [{}, {"kh": 0.2, "kv": 0.1}, {"kh": 0.1, "layers": LAYERS, "pore_pressure": WATER}])
def test_caso_simetrico_repete_o_calculo_de_sempre(kwargs):
    usual = solve_bishop_3d_ellipsoid(SLOPE, SOIL, SURFACE, GRID, tol=1e-9, **kwargs)
    res = solve(**kwargs)
    assert res.fs == pytest.approx(usual.fs, rel=1e-7)
    assert res.direction_deg == pytest.approx(0.0, abs=1e-6)
    for new, old in zip(res.columns, usual.columns):
        assert new.arm == pytest.approx(old.arm)
        assert new.driving_term == pytest.approx(old.driving_term, abs=1e-6 * max(1.0, old.weight))
        assert new.shear_resistance == pytest.approx(old.shear_resistance, rel=1e-6)


def test_face_por_pontos():
    points = SlopeParams(profile=((12.2, 12.2), (24.4, 18.3), (36.6, 24.4)))
    assert solve(slope=points, angle=45.0, kh=0.2).fs == pytest.approx(solve(angle=45.0, kh=0.2).fs, rel=1e-9)


def test_sem_sismo_obliquo_nada_muda():
    usual = solve_bishop_3d_ellipsoid(SLOPE, SOIL, SURFACE, GRID, kh=0.1, surcharge=LOAD)
    for direction in (None, DirectionParams()):
        res = solve_bishop_3d_ellipsoid(SLOPE, SOIL, SURFACE, GRID, kh=0.1, surcharge=LOAD, direction=direction)
        assert (res.fs, res.iterations, res.direction_deg) == (usual.fs, usual.iterations, None)
    # O ângulo não tem efeito sem sismo
    still = solve_bishop_3d_ellipsoid(SLOPE, SOIL, SURFACE, GRID, direction=DirectionParams(30.0))
    assert still.direction_deg is None


def test_espelho():
    right = solve(angle=50.0, kh=0.2, surcharge=LOAD)
    mirrored = SurchargeParams(60.0, 38.0, 42.0, -5.0, 8.0)
    left = solve(angle=-50.0, kh=0.2, surcharge=mirrored)
    assert left.fs == pytest.approx(right.fs, rel=1e-9)
    assert left.direction_deg == pytest.approx(-right.direction_deg)


def test_deslocar_em_y_nao_muda_o_resultado():
    moved = EllipsoidSurface(20.48, 7.0, 34.53, 25.09, 30.0, 25.09)
    a, b = solve(angle=40.0, kh=0.2), solve(moved, angle=40.0, kh=0.2)
    assert b.fs == pytest.approx(a.fs, rel=1e-9)
    assert b.direction_deg == pytest.approx(a.direction_deg)


def test_carga_descentrada_desvia_a_massa():
    """Do lado +y, a base desce para o plano central: a carga ali empurra a massa para -y."""
    res = solve_bishop_3d(
        SLOPE, SOIL, SphereSurface(20.48, 0.0, 34.53, 25.09), GRID, surcharge=LOAD, direction=DirectionParams(find=True)
    )
    assert -5.0 < res.direction_deg < 0.0


# --- Wan, Gao e Zhang (2018) ----------------------------------------------------------------------

WAN_1 = [  # Ry, Xc, Zc, Rx e FS (Bishop) da tabela 1, nas linhas de Zhang (2008) e do artigo
    (24.4, 13.59, 26.01, 22.31, 2.246), (48.8, 13.57, 25.64, 22.45, 2.155),
    (73.2, 13.52, 25.67, 22.25, 2.133), (97.6, 13.52, 25.68, 22.70, 2.130),
    (24.4, 13.76, 27.83, 24.19, 2.237), (48.8, 13.88, 28.12, 24.95, 2.133),
    (73.2, 13.94, 28.14, 24.96, 2.112), (97.6, 13.93, 28.42, 25.34, 2.104),
]


@pytest.mark.parametrize("ry, x, z, r, fs", WAN_1)
def test_wan_exemplo_1(ry, x, z, r, fs):
    slope = SlopeParams(12.2, BETA, 6.1, 6.1)
    res = solve(EllipsoidSurface(x, 0.0, z, r, ry, r), GridParams(120, 120), slope, SoilParams(29.3, 20.0, 19.2))
    assert res.fs == pytest.approx(fs, rel=3e-3)


WAN_4 = {  # kh: {ângulo: (F/F0, direção)}, lidos nas figuras 11 e 12
    0.1: {45: (1.047, 9.4), 90: (1.200, 15.2)},
    0.2: {45: (1.073, 16.5), 90: (1.335, 29.2)},
    0.3: {45: (1.088, 21.3), 90: (1.405, 40.8)},
}
CRITICAL_4 = {  # centro e cota mais baixa da superfície crítica, com Ry = 30 m (valor deduzido)
    (0.1, 0): (20.35, 34.99, 9.14), (0.1, 45): (19.96, 35.24, 9.33), (0.1, 90): (20.02, 33.49, 9.49),
    (0.2, 0): (20.54, 36.68, 9.28), (0.2, 45): (20.30, 36.34, 9.02), (0.2, 90): (20.48, 34.53, 9.44),
    (0.3, 0): (20.72, 38.52, 8.92), (0.3, 45): (20.47, 37.47, 9.18), (0.3, 90): (20.33, 35.02, 9.13),
}


@pytest.mark.parametrize("kh", WAN_4)
def test_wan_exemplo_4(kh):
    def at(angle):
        x, z, low = CRITICAL_4[kh, angle]
        return solve(EllipsoidSurface(x, 0.0, z, z - low, 30.0, z - low), angle=angle, kh=kh)

    f0 = at(0).fs
    for angle, (ratio, direction) in WAN_4[kh].items():
        res = at(angle)
        assert res.fs / f0 == pytest.approx(ratio, rel=0.025)
        assert res.direction_deg == pytest.approx(direction, abs=3.5)


# --- Buscas ---------------------------------------------------------------------------------------

SMALL = dict(slope=SlopeParams(10.0, 45.0), soil=SoilParams(15.0, 25.0, 18.0))


def test_busca_automatica():
    front = auto_search_critical_surface(kh=0.2, **SMALL).critical
    res = auto_search_critical_surface(kh=0.2, direction=DirectionParams(60.0), **SMALL)
    best = res.critical
    assert front.direction_deg is None
    assert best.fs > front.fs
    assert 5.0 < best.direction_deg < 60.0
    # A superfície da tabela, com a malha dela, dá o mesmo resultado
    again = solve_bishop_3d(
        SMALL["slope"], SMALL["soil"], SphereSurface(best.x0, best.y0, best.z0, best.rx),
        GridParams(best.nx, best.ny), kh=0.2, direction=DirectionParams(60.0),
    )
    assert again.fs == pytest.approx(best.fs, abs=1e-6)
    assert again.direction_deg == pytest.approx(best.direction_deg, abs=1e-4)


def test_busca_em_grade():
    config = GridSearchConfig((1.0, 2.0), (0.0,), (14.0, 15.0), (14.0, 15.0))
    res = grid_search_critical_surface(config=config, kh=0.2, direction=DirectionParams(60.0), **SMALL)
    assert res.critical.direction_deg > 5.0


# --- Entradas recusadas ---------------------------------------------------------------------------


@pytest.mark.parametrize("angle", [-91.0, 90.5, float("nan")])
def test_angulo_invalido(angle):
    with pytest.raises(ValueError, match="ângulo do sismo"):
        DirectionParams(angle)


REFUSED = {
    "rx diferente de rz": dict(surface=EllipsoidSurface(20.48, 0.0, 34.53, 30.0, 30.0, 25.09)),
    "limite inferior": dict(bedrock=BedrockParams(11.0)),
    "trinca": dict(crack=TensionCrackParams(1.0)),
    "planta": dict(slope=SlopeParams(12.2, BETA, 12.2, 12.2, plan=PlanShape("corner", angle_deg=90.0))),
}


@pytest.mark.parametrize("what", REFUSED)
def test_combinacoes_recusadas(what):
    with pytest.raises(ValueError, match=what):
        solve(angle=30.0, kh=0.1, **REFUSED[what])


def test_combinacoes_recusadas_nas_buscas():
    oblique = DirectionParams(30.0)
    with pytest.raises(ValueError, match="trinca"):
        auto_search_critical_surface(kh=0.1, direction=oblique, crack=TensionCrackParams(1.0), **SMALL)
    with pytest.raises(ValueError, match="rx diferente"):
        config = AutoSearchConfig("ellipsoid", rz_ratio=0.8)
        auto_search_critical_surface(kh=0.1, direction=oblique, config=config, **SMALL)
    with pytest.raises(ValueError, match="kh crítico"):
        auto_search_critical_surface(direction=oblique, config=AutoSearchConfig(objective="kh"), **SMALL)
    with pytest.raises(ValueError, match="três estágios"):
        soil = SoilParams(15.0, 25.0, 18.0, 10.0, 15.0)
        pore = PorePressureParams("drawdown_staged", z_water=8.0, z_drawdown=2.0)
        auto_search_critical_surface(SMALL["slope"], soil, direction=DirectionParams(find=True), pore_pressure=pore)


def test_momento_motor_negativo():
    """Talude todo submerso, com solo mais leve que a água: o empuxo supera o peso."""
    water = PorePressureParams("piezometric", z_water=30.0)
    with pytest.raises(Bishop3DError, match="Momento motor"):
        solve(soil=SoilParams(5.0, 0.0, 9.0), pore_pressure=water)


@pytest.mark.parametrize("x0, kh, angle", [(45.0, 0.1, 90.0), (45.0, 0.3, -90.0), (60.0, 0.3, 90.0)])
def test_converge_com_fs_alto_e_sismo_transversal(x0, kh, angle):
    """Casos em que o sismo domina a direção, e a partida em a = 0 não basta."""
    surface = EllipsoidSurface(x0, 0.0, 34.53, 30.0, 30.0, 30.0)
    res = solve(surface, angle=angle, kh=kh)
    assert res.converged
    assert abs(res.direction_deg) > 40.0
    assert math.copysign(1.0, res.direction_deg) == math.copysign(1.0, angle)


# --- API e navegador ------------------------------------------------------------------------------

REQUEST = {
    "slope": {"height": 10.0, "slope_angle_deg": 45.0},
    "soil": {"cohesion": 15.0, "phi_deg": 25.0, "unit_weight": 18.0},
    "kh": 0.2,
    "kh_angle_deg": 60.0,
}
ANALYZE = {**REQUEST, "surface": {"x0": 2.0, "y0": 0.0, "z0": 14.0, "radius": 15.0}, "include_didactic": True}


def test_api_e_navegador():
    client = TestClient(app)
    api = client.post("/analyze", json=ANALYZE).json()
    web = json.loads(run_json("analyze", json.dumps(ANALYZE)))["result"]
    assert web["fs"] == api["fs"] and web["direction_deg"] == api["direction_deg"] > 5.0
    summary = web["didactic"]["summary"]
    assert summary["rebuilt_fs"] == pytest.approx(web["fs"], rel=1e-4)
    assert summary["direction_deg"] == web["direction_deg"]
    assert "direction" in web["didactic"]["equations"]
    assert all("alpha_slide_deg" in c for c in web["didactic"]["columns"])


def test_api_e_navegador_nas_buscas():
    client = TestClient(app)
    api = client.post("/search/auto", json=REQUEST).json()
    web = json.loads(run_json("search_auto", json.dumps(REQUEST)))["result"]
    assert web["critical"] == api["critical"]
    assert web["critical"]["direction_deg"] > 5.0
    grid = {**REQUEST, "x0_values": [2.0], "y0_values": [0.0], "z0_values": [14.0], "radius_values": [15.0]}
    api = client.post("/search", json=grid).json()
    assert json.loads(run_json("search", json.dumps(grid)))["result"]["critical"] == api["critical"]


def test_api_opcao_sem_sismo_e_kh_critico():
    client = TestClient(app)
    body = {**ANALYZE, "kh": 0.0, "kh_angle_deg": 0.0, "sliding_direction": True}
    assert client.post("/analyze", json=body).json()["direction_deg"] == pytest.approx(0.0, abs=1e-6)
    critical = {**ANALYZE, "critical_kh": True}
    assert client.post("/analyze", json=critical).status_code == 422
    assert "kh crítico" in json.loads(run_json("analyze", json.dumps(critical)))["error"]


def test_site_carrega_todos_os_modulos_do_nucleo():
    root = Path(__file__).parents[1]
    worker = (root / "frontend/src/engine/worker.ts").read_text(encoding="utf-8")
    for path in (root / "backend").glob("*.py"):
        if path.name != "api.py":
            assert f'"{path.name}": ' in worker, path.name
