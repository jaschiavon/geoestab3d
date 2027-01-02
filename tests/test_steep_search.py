"""Busca em talude íngreme e com sismo (Etapa 19, D053)."""

import math

import pytest
from scipy.optimize import minimize

from backend.geometry import discretize_ellipsoid, slope_elevation
from backend.models import AutoSearchConfig, EllipsoidSurface, GridParams, SlopeParams, SoilParams
from backend.search import _divisions, auto_search_critical_surface
from backend.solver import Bishop3DError, solve_bishop_3d_columns, solve_bishop_3d_ellipsoid, solve_critical_kh

KH_SEARCH = AutoSearchConfig(objective="kh")
STEEP = SlopeParams(10.0, 60.0), SoilParams(20.0, 20.0, 18.0)  # caso da D049


def sphere(x0, z0, z_low):
    return EllipsoidSurface(x0, 0.0, z0, z0 - z_low, z0 - z_low, z0 - z_low)


def wedge_width(slope, s):
    """Maior largura da cunha em y, com a seção central variando em x."""
    half = 0.0
    for k in range(400):
        ux = (k + 0.5) / 200 - 1.0
        uz = max(0.0, (s.z0 - slope_elevation(s.x0 + s.rx * ux, slope)) / s.rz)
        half = max(half, s.ry * math.sqrt(max(0.0, 1.0 - ux * ux - uz * uz)))
    return 2.0 * half


def min_fs(slope, soil, kh, width, start):
    """Menor FS das superfícies com a largura total `width`, sem usar a busca do programa."""
    def value(p):
        x0, z0, z_low = p
        if z0 < slope.height or z_low > 0.0:
            return 9.0
        s = sphere(*p)
        natural = wedge_width(slope, s)
        if natural == 0.0:
            return 9.0
        s = EllipsoidSurface(s.x0, 0.0, s.z0, s.rx, s.ry * width / natural, s.rz)
        mesh = _divisions(slope, s, 40)
        if mesh is None:
            return 9.0
        columns, volume, weight = discretize_ellipsoid(slope, soil, s, GridParams(*mesh), half=True, kh=kh)
        try:
            return solve_bishop_3d_columns(columns, soil, volume, weight).fs
        except Bishop3DError:
            return 9.0

    x0, z0, z_low = start
    simplex = [start, (x0 - 2.0, z0, z_low - 0.3), (x0, z0 + 3.0, z_low), (x0, z0, z_low - 0.3)]
    return minimize(value, start, method="Nelder-Mead", options={"maxfev": 200, "fatol": 1e-5, "initial_simplex": simplex}).fun


def test_michalowski_martel_exemplo():
    """Michalowski e Martel (2011): 45°, 15 m, B/H = 2 e kh = 0,2. Publicado: F = 1,42."""
    fs = min_fs(SlopeParams(15.0, 45.0), SoilParams(40.0, 20.0, 18.0), 0.2, 30.0, (-0.1, 25.0, -0.02))
    assert fs == pytest.approx(1.42, rel=0.02)


def test_michalowski_martel_abaco_de_60_graus():
    """Figura 6, kh = 0,2 e B/H = 2, no talude da D049: F/tan(phi) lido em cerca de 2,7."""
    fs = min_fs(*STEEP, 0.2, 20.0, (-3.4, 14.0, -0.42))
    assert fs / math.tan(math.radians(20.0)) == pytest.approx(2.7, rel=0.04)


def test_tabela_da_busca_sem_superficies_repetidas():
    for config in (AutoSearchConfig(), KH_SEARCH):
        found = [(c.x0, c.z0, c.rz) for c in auto_search_critical_surface(*STEEP, config).candidates]
        assert len(found) == len(set(found))


def test_kh_critico_do_talude_de_60_graus():
    """A busca parava em 0,221, logo acima do pé. Uma otimização à parte chegou a 0,193, com malha fina."""
    best = auto_search_critical_surface(*STEEP, KH_SEARCH).critical
    assert best.kh_critical == pytest.approx(0.193, abs=0.005)
    again = solve_critical_kh(*STEEP, sphere(best.x0, best.z0, best.z0 - best.rz), GridParams(best.nx, best.ny))
    assert again.kh == pytest.approx(best.kh_critical, abs=1e-9)  # "Aplicar" repete o valor da busca


# Ângulo, c', phi', kh (None: kh crítico) e superfície (x0, z0, z_low) de uma otimização à parte
SURFACES = [
    (60, 20, 20, 0.15, (-4.85, 17.50, -0.655)),
    (60, 30, 15, 0.15, (-1.20, 13.04, -0.05)),
    (60, 30, 15, 0.3, (-4.79, 25.08, -0.45)),
    (70, 40, 10, 0.15, (-8.85, 24.01, -1.575)),
    (70, 10, 35, 0.3, (-21.34, 23.99, -8.11)),
    (60, 20, 20, None, (-4.88, 17.59, -0.66)),
    (60, 10, 35, None, (-10.61, 18.86, -2.775)),
    (45, 15, 25, None, (-1.33, 18.59, -0.04)),
]


@pytest.mark.parametrize("angle, cohesion, phi, kh, surface", SURFACES)
def test_busca_nao_para_acima_de_uma_otimizacao_a_parte(angle, cohesion, phi, kh, surface):
    slope, soil, mesh = SlopeParams(10.0, angle), SoilParams(cohesion, phi, 18.0), GridParams(200, 160)
    if kh is None:
        reference = solve_critical_kh(slope, soil, sphere(*surface), mesh).kh
        assert auto_search_critical_surface(slope, soil, KH_SEARCH).critical.kh_critical <= reference + 0.005
    else:
        reference = solve_bishop_3d_ellipsoid(slope, soil, sphere(*surface), mesh, kh=kh).fs
        assert auto_search_critical_surface(slope, soil, kh=kh).critical.fs <= 1.01 * reference
