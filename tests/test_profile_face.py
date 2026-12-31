"""Face do talude por pontos, com bermas e várias inclinações (Etapa 11.1)."""

import math

import pytest

from backend.geometry import discretize_ellipsoid, drawdown_pore_pressure, slope_elevation, water_elevation
from backend.models import (
    AutoSearchConfig,
    EllipsoidSurface,
    GridParams,
    PorePressureParams,
    SlopeParams,
    SoilParams,
    SphereSurface,
    SurchargeParams,
)
from backend.search import auto_search_critical_surface
from backend.solver import solve_bishop_3d

SOIL = SoilParams(cohesion=15.0, phi_deg=25.0, unit_weight=18.0)
SPHERE = SphereSurface(2.0, 0.0, 14.0, 15.0)
BERMA = SlopeParams(profile=((0, 0), (6, 5), (10, 5), (18, 12)))


def test_cotas_com_berma():
    esperado = {-3: 0, 0: 0, 3: 2.5, 6: 5, 8: 5, 10: 5, 14: 8.5, 18: 12, 40: 12}
    for x, z in esperado.items():
        assert slope_elevation(x, BERMA) == pytest.approx(z)


def test_campos_calculados_pelos_pontos():
    s = SlopeParams(profile=((30, 11), (-5, 1), (2, 1), (12, 6), (22, 11)))  # fora de ordem e com patamares
    assert (s.height, s.x_toe, s.z_base) == (10, 2, 1)
    assert s.x_crest == pytest.approx(22)
    assert s.slope_angle_deg == pytest.approx(math.degrees(math.atan(0.5)))


@pytest.mark.parametrize(
    "pore, extra",
    [
        (None, {}),
        (PorePressureParams("piezometric", z_water=6.0), {}),
        ("rebaixamento", {}),
        (None, {"kh": 0.1, "surcharge": SurchargeParams(30.0, 11.0, 14.0, length=6.0)}),
    ],
)
def test_face_reta_por_pontos_igual_ao_talude_simples(pore, extra):
    simples = SlopeParams(10.0, 45.0)
    pontos = SlopeParams(profile=((0, 0), (4, 4), (10, 10)))
    fs = []
    for slope in (simples, pontos):
        agua = drawdown_pore_pressure(slope, 6.0, 1.0) if pore == "rebaixamento" else pore
        fs.append(solve_bishop_3d(slope, SOIL, SPHERE, pore_pressure=agua, **extra).fs)
    assert fs[1] == pytest.approx(fs[0], rel=1e-9)


@pytest.mark.parametrize("z_i, z_f", [(11, 2), (11, 5), (8, 6), (5, 0), (20, 13), (3, 3)])
def test_rebaixamento_acompanha_a_face_com_berma(z_i, z_f):
    pore = drawdown_pore_pressure(BERMA, z_i, z_f)
    for k in range(-20, 100):
        x = 0.25 * k
        assert water_elevation(x, pore) == pytest.approx(min(z_i, max(slope_elevation(x, BERMA), z_f)), abs=1e-9)


@pytest.mark.parametrize("escala", [1.0, 2.0])
def test_empuxo_da_agua_equivale_ao_peso_submerso(escala):
    """Tudo submerso: o FS é o do talude seco com gamma - gamma_w (D016)."""
    slope = SlopeParams(profile=tuple((escala * x, escala * z) for x, z in BERMA.profile))
    esfera = SphereSurface(4.0 * escala, 0.0, 18.0 * escala, 19.0 * escala)
    malha = GridParams(320, 320)  # com água externa e berma, 160 x 160 ainda difere 0,8%
    submerso = solve_bishop_3d(
        slope, SOIL, esfera, malha, pore_pressure=PorePressureParams("piezometric", z_water=15.0 * escala)
    ).fs
    seco = solve_bishop_3d(slope, SoilParams(15.0, 25.0, 18.0 - 9.81), esfera, malha).fs
    assert submerso == pytest.approx(seco, rel=0.005)


def test_busca_com_berma_contra_varredura_densa():
    """O mínimo da busca não pode ficar acima do menor FS de uma varredura densa e independente."""
    critica = auto_search_critical_surface(BERMA, SOIL).critical
    menor = math.inf
    for x0 in range(-6, 19, 2):
        for z0 in range(12, 37, 3):
            for z_low in (-4, -2, -1, 0, 1, 3, 5, 6.5):
                r = z0 - z_low
                cunha = EllipsoidSurface(x0, 0.0, z0, r, r, r)
                colunas, *_ = discretize_ellipsoid(BERMA, SOIL, cunha, GridParams(40, 40))
                if len(colunas) < 60 or max(c.height for c in colunas) < 1.2:
                    continue
                try:
                    menor = min(menor, solve_bishop_3d(BERMA, SOIL, SphereSurface(x0, 0.0, z0, r)).fs)
                except ValueError:
                    continue
    assert critica.fs <= menor * 1.005


@pytest.mark.parametrize(
    "pontos",
    [((0, 0),), ((0, 0), (5, 5), (8, 4), (12, 9)), ((0, 0), (0, 5)), ((0, 3), (9, 3)), ((0, 0), (math.nan, 5))],
)
def test_face_invalida(pontos):
    with pytest.raises(ValueError):
        SlopeParams(profile=pontos)


def test_sem_altura_nem_pontos():
    with pytest.raises(ValueError):
        SlopeParams()


def test_sobrecarga_antes_da_crista_e_recusada():
    with pytest.raises(ValueError, match="crista"):
        solve_bishop_3d(BERMA, SOIL, SPHERE, surcharge=SurchargeParams(20.0, 7.0, 9.0))


def test_busca_elipsoide_com_berma():
    res = auto_search_critical_surface(BERMA, SOIL, AutoSearchConfig(surface_type="ellipsoid", ry_ratio=2.0))
    assert res.critical_result.converged
