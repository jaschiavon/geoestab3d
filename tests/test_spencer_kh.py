"""kh crítico pelo método de Spencer (Etapa 18, D048)."""

import json
import math

import pytest
from fastapi.testclient import TestClient
from scipy.optimize import fsolve, minimize
from test_spencer import A, SPHERE_3D, STEEP_SOIL, STRIP, _level, independent, plane

from backend.api import app
from backend.browser import run_json
from backend.geometry import discretize_cylinder
from backend.models import (
    AutoSearchConfig,
    BedrockParams,
    DirectionParams,
    EllipsoidSurface,
    GridParams,
    PorePressureParams,
    SlopeParams,
    SoilLayer,
    SoilParams,
    SphereSurface,
    TensionCrackParams,
)
from backend.search import auto_search_critical_surface
from backend.solver import (
    KH_REF,
    NO_CRITICAL_KH,
    NO_STATIC_STABILITY,
    Bishop3DError,
    solve_bishop_3d_ellipsoid,
    solve_critical_kh,
)
from backend.spencer import NoSpencerKhError, inclination_warnings, spencer_critical_kh

LOUKIDIS = SlopeParams(25.0, math.degrees(math.atan(1 / 3))), SoilParams(25.0, 30.0, 20.0)


@pytest.mark.parametrize("ru, reference, start", [(0.0, 0.432, (18, 100)), (0.5, 0.132, (22, 80))])
def test_loukidis_2003(ru, reference, start):
    """Exemplo 1, em 2D, com o círculo crítico pelo pé: o valor publicado é de Spencer."""
    slope, soil = LOUKIDIS

    def value(p):
        x0, z0 = p
        if z0 <= slope.height:
            return 9.0
        cols, _, _ = discretize_cylinder(
            slope, soil, x0, z0, math.hypot(x0, z0), nx=300, pore_pressure=PorePressureParams("ru", ru=ru), kh=KH_REF
        )
        return spencer_critical_kh(cols, soil, x0, z0, KH_REF)[0]

    assert minimize(value, start, method="Nelder-Mead", options={"fatol": 1e-5}).fun == pytest.approx(reference, abs=0.002)


WEAK_BED = plane(15, -1.5)
WEAK_LAYERS = [
    SoilLayer("Solo", 100.0, 15.0, 25.0, 18.0),
    SoilLayer("Fraca", None, 2.0, 12.0, 18.0, top_profile=tuple((x, z + 0.001) for x, z in WEAK_BED.top_profile)),
]


@pytest.mark.parametrize("surface, ratio, kwargs, other", [
    (SPHERE_3D, 0.0, {}, {}),
    ((1.0, 16.0, 18.5, 30.0, 18.5), 0.5, {}, {}),
    ((0.0, 16.0, 24.0, 24.0, 17.0), -0.5, {}, {}),
    (SPHERE_3D, 0.5, {"pore_pressure": _level(4.0)}, {"water": 4.0}),
    (SPHERE_3D, 0.5, {"surcharge": STRIP}, {"q": 25.0}),
    (SPHERE_3D, 0.0, {"bedrock": plane(20, -1.0)}, {"rock": (20, -1.0)}),
    (SPHERE_3D, 0.5, {"bedrock": WEAK_BED, "layers": WEAK_LAYERS}, {"rock": (15, -1.5), "weak": (2.0, 12.0)}),
    (SPHERE_3D, -0.5, {"crack": TensionCrackParams(depth=2.0, water=1.0)}, {"crack": (2.0, 1.0)}),
])
def test_3d_igual_a_integracao_independente(surface, ratio, kwargs, other):
    """Outro polo, sistema 2 x 2 por coluna e solução conjunta de kh e da inclinação, com FS = 1."""
    x0, z0, rx, ry, rz = surface
    found = solve_critical_kh(
        *A, EllipsoidSurface(x0, 0.0, z0, rx, ry, rz), GridParams(100, 100), kv_ratio=ratio, method="spencer", **kwargs
    )

    def residual(v):
        return independent(surface, *A, kh=v[0], kv=ratio * v[0], n=400, **other)([1.0, v[1]])

    solution, _, ok, _ = fsolve(
        residual, [found.kh * 1.03, math.radians(found.side_force_deg) + 0.02], full_output=True
    )
    assert ok == 1
    assert found.kh == pytest.approx(solution[0], abs=0.002)
    assert found.side_force_deg == pytest.approx(math.degrees(solution[1]), abs=0.6)


CASES = [
    {}, {"pore_pressure": PorePressureParams("ru", ru=0.2)}, {"pore_pressure": _level(6.0)}, {"surcharge": STRIP},
    {"bedrock": WEAK_BED, "layers": WEAK_LAYERS}, {"crack": TensionCrackParams(depth=2.0, water=0.5)},
]


@pytest.mark.parametrize("kwargs", CASES)
@pytest.mark.parametrize("ratio", [0.0, 0.5, -0.5])
def test_leva_a_fs_1(kwargs, ratio):
    surface, grid = EllipsoidSurface(*SPHERE_3D[:1], 0.0, *SPHERE_3D[1:]), GridParams(40, 40)
    found = solve_critical_kh(*A, surface, grid, kv_ratio=ratio, method="spencer", **kwargs)
    bishop = solve_critical_kh(*A, surface, grid, kv_ratio=ratio, **kwargs)
    res = solve_bishop_3d_ellipsoid(*A, surface, grid, kh=found.kh, kv=found.kv, method="spencer", tol=1e-7, **kwargs)
    assert res.fs == pytest.approx(1.0, abs=1e-6)
    assert res.side_force_deg == pytest.approx(found.side_force_deg, abs=1e-3)
    assert found.kv == pytest.approx(ratio * found.kh)
    assert (found.method, found.kh_bishop) == ("spencer", bishop.kh)
    assert (bishop.method, bishop.kh_bishop, bishop.side_force_deg) == ("bishop", None, None)


def test_phi_nulo_repete_bishop():
    """Com phi' = 0 na esfera, o momento define o resultado, e a inclinação das forças não gera aviso."""
    args = SlopeParams(10.0, 26.565), SoilParams(40.0, 0.0, 18.0), SphereSurface(6.0, 0, 20.0, 24.0), GridParams(40, 40)
    found = solve_critical_kh(*args, method="spencer")
    assert found.kh == pytest.approx(solve_critical_kh(*args).kh, rel=1e-9)
    assert found.warnings == []


def test_sem_kh_critico():
    sphere, grid = SphereSurface(2.0, 0.0, 14.0, 15.0), GridParams(50, 50)
    weak = solve_critical_kh(A[0], SoilParams(1.0, 15.0, 18.0), sphere, grid, method="spencer")
    strong = solve_critical_kh(A[0], SoilParams(100.0, 30.0, 18.0), sphere, grid, method="spencer")
    assert (weak.kh, weak.message) == (None, NO_STATIC_STABILITY)
    assert strong.kh is None and (strong.message == NO_CRITICAL_KH or "não tem solução" in strong.message)


def test_sem_solucao_nao_troca_de_metodo():
    """Talude íngreme em solo coesivo: o programa informa o motivo e o valor de Bishop, sem adotá-lo."""
    args = SlopeParams(10.0, 60.0), SoilParams(40.0, 35.0, 18.0), SphereSurface(-6.0, 0, 22.0, 22.0), GridParams(50, 50)
    found, bishop = solve_critical_kh(*args, method="spencer"), solve_critical_kh(*args)
    assert bishop.kh is not None
    assert (found.kh, found.kh_bishop) == (None, bishop.kh)
    assert found.message == str(NoSpencerKhError(bishop.kh)) and "trinca de tração" in found.message


def test_aviso_de_inclinacao_contraria():
    assert inclination_warnings(-30.0, 1.15, 1.39) and inclination_warnings(-30.0, 0.5, None)
    assert not inclination_warnings(-30.0, 1.390, 1.395)  # igual a Bishop: a inclinação não muda o resultado
    assert not inclination_warnings(20.0, 1.15, 1.39)


@pytest.mark.parametrize("ratio", [0.0, 0.5])
def test_busca(ratio):
    config = AutoSearchConfig(objective="kh", kv_ratio=ratio)
    best = auto_search_critical_surface(*A, config, method="spencer").critical
    assert best.fs == pytest.approx(1.0, abs=1e-4)
    assert best.kh_critical == pytest.approx(best.kh_bishop, rel=0.01)
    again = solve_critical_kh(
        *A, SphereSurface(best.x0, best.y0, best.z0, best.rz), GridParams(best.nx, best.ny), kv_ratio=ratio, method="spencer"
    )
    assert again.kh == pytest.approx(best.kh_critical, rel=1e-9)
    usual = auto_search_critical_surface(*A, kh=best.kh_critical, kv=best.kv_critical, method="spencer").critical
    fine = solve_bishop_3d_ellipsoid(  # a busca do FS usa malha mais grossa (D053)
        *A, EllipsoidSurface(usual.x0, usual.y0, usual.z0, usual.rx, usual.ry, usual.rz), GridParams(160, 120),
        kh=best.kh_critical, kv=best.kv_critical, method="spencer",
    )
    assert fine.fs == pytest.approx(1.0, abs=5e-3)
    assert usual.fs == pytest.approx(1.0, abs=0.01)


def test_busca_com_camada_fraca_sobre_rocha_inclinada():
    """Rocha a 15°: o kh crítico de Spencer fica cerca de 25% acima do de Bishop."""
    bed = ((-20.0, -6.9), (60.0, 14.5))
    problem = dict(
        slope=SlopeParams(12.2, 26.565), soil=SoilParams(28.7, 20.0, 18.85), config=AutoSearchConfig(objective="kh"),
        layers=[
            SoilLayer("Argila", 12.2, 28.7, 20.0, 18.85),
            SoilLayer("Fraca", None, 0.0, 10.0, 18.85, top_profile=tuple((x, z + 0.3) for x, z in bed)),
        ],
        bedrock=BedrockParams(top_profile=bed),
    )
    spencer = auto_search_critical_surface(**problem, method="spencer").critical
    bishop = auto_search_critical_surface(**problem).critical
    assert spencer.kh_critical == pytest.approx(0.0619, abs=0.001)
    assert bishop.kh_critical == pytest.approx(0.0495, abs=0.001)
    assert bishop.kh_bishop is None


def test_busca_em_talude_ingreme():
    """Superfícies sem solução ficam fora, com aviso; com trinca, a busca não tem essa limitação."""
    slope, config = SlopeParams(10.0, 60.0), AutoSearchConfig(objective="kh")
    res = auto_search_critical_surface(slope, STEEP_SOIL, config, method="spencer")
    assert any("kh crítico de Bishop menor" in w for w in res.warnings)
    assert res.critical.kh_critical == pytest.approx(res.critical.kh_bishop, rel=0.01)
    cracked = auto_search_critical_surface(slope, STEEP_SOIL, config, method="spencer", crack=TensionCrackParams())
    assert cracked.critical.kh_critical == pytest.approx(0.1098, abs=0.001) and cracked.critical.side_force_deg > 0


def test_busca_em_talude_instavel():
    with pytest.raises(Bishop3DError, match="sem sismo é menor que 1"):
        auto_search_critical_surface(
            SlopeParams(10.0, 45.0), SoilParams(1.0, 15.0, 18.0), AutoSearchConfig(objective="kh"), method="spencer"
        )


def test_combinacoes_ainda_recusadas():
    staged = PorePressureParams("drawdown_staged", z_water=6.0, z_drawdown=1.0)
    soil = SoilParams(15.0, 25.0, 18.0, c_r=20.0, phi_r_deg=15.0)
    with pytest.raises(ValueError, match="três estágios"):
        solve_critical_kh(A[0], soil, SphereSurface(1, 0, 16, 18.5), pore_pressure=staged, method="spencer")
    for direction in (DirectionParams(30.0), DirectionParams(find=True)):
        with pytest.raises(ValueError):
            auto_search_critical_surface(
                *A, config=AutoSearchConfig(objective="kh"), method="spencer", direction=direction
            )


@pytest.mark.parametrize("path, kind, extra", [
    ("/analyze", "analyze", {"critical_kh": True, "kv_ratio": 0.5}),
    ("/search/auto", "search_auto", {"search": {"objective": "kh"}}),
])
def test_api_igual_ao_navegador(path, kind, extra):
    body = {
        "slope": {"height": 10, "slope_angle_deg": 45}, "soil": {"cohesion": 15, "phi_deg": 25, "unit_weight": 18},
        "method": "spencer", **extra,
    }
    if kind == "analyze":
        body["surface"] = {"type": "sphere", "x0": 2, "y0": 0, "z0": 14, "radius": 15}
    response = TestClient(app).post(path, json=body)
    assert response.status_code == 200
    assert response.json() == json.loads(run_json(kind, json.dumps(body)))["result"]
    found = response.json()["critical_seismic"] if kind == "analyze" else response.json()["critical"]
    assert found["kh_bishop"] > 0
