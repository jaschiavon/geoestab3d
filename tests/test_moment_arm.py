"""Braço de momento (D035): o FS vem do momento em torno do eixo, e não da soma das forças."""

import math

import numpy as np
import pytest

from backend.geometry import discretize_cylinder, discretize_ellipsoid
from backend.models import EllipsoidSurface, GridParams, SlopeParams, SoilParams, SphereSurface
from backend.solver import solve_bishop_3d, solve_bishop_3d_columns, solve_bishop_3d_ellipsoid, solve_critical_kh


def test_esfera_em_argila_solucao_exata():
    """Hungr et al. (1989), exemplo 1: esfera de raio 1 a 0,5 de um talude 2H:1V, com phi = 0. Exato: 1,402."""
    beta = math.atan(0.5)
    center = 4.0 - 0.5 * math.sin(beta), 2.0 + 0.5 * math.cos(beta)
    fs = solve_bishop_3d(
        SlopeParams(4.0, math.degrees(beta)), SoilParams(0.1, 0.0, 1.0),
        SphereSurface(center[0], 0.0, center[1], 1.0), GridParams(160, 160),
    ).fs
    assert fs == pytest.approx(1.402, abs=0.002)


@pytest.mark.parametrize("x0, z0, publicado", [
    (-0.70, 1.90, 1.25),  # Leshchinsky et al. (1985), analítico; CLARA: 1,23; Cheng e Yip (2007): 1,22
    (-0.67, 1.717, 1.262),  # SLOPE3D, manual do GeoStudio, item 3.2; PLAXIS-LE: 1,251
])
def test_elipsoide_em_talude_de_60_graus(x0, z0, publicado):
    """Hungr et al. (1989), exemplo 2: phi = 15°, c/(gama H) = 0,116 e ry/rx = 0,66, com saída no pé."""
    r = math.hypot(x0, z0) * 0.99995
    fs = solve_bishop_3d_ellipsoid(
        SlopeParams(1.0, 60.0), SoilParams(1.16, 15.0, 10.0),
        EllipsoidSurface(x0, 0.0, z0, r, 0.66 * r, r), GridParams(160, 160),
    ).fs
    assert fs == pytest.approx(publicado, rel=0.01)


@pytest.mark.parametrize("ry", [8.0, 15.0, 40.0])
def test_braco_e_a_distancia_ao_eixo(ry):
    """Com rx = rz, o braço é a distância da base da coluna ao eixo de rotação."""
    cols, _, _ = discretize_ellipsoid(
        SlopeParams(10.0, 45.0), SoilParams(15.0, 25.0, 18.0), EllipsoidSurface(2.0, 0.0, 14.0, 15.0, ry, 15.0), GridParams()
    )
    for c in cols:
        assert c.arm == pytest.approx(math.hypot(c.x - 2.0, 14.0 - c.z_base), rel=1e-9)
        assert c.sin_alpha_x * c.arm == pytest.approx(c.x - 2.0, abs=1e-9)  # braço do peso


def test_2d_nao_muda():
    """No cilindro, o braço é constante e sai da conta."""
    slope, soil = SlopeParams(10.0, 45.0), SoilParams(15.0, 25.0, 18.0)
    cols, vol, weight = discretize_cylinder(slope, soil, 2.0, 14.0, 15.0)
    assert {c.arm for c in cols} == {15.0}
    fs = solve_bishop_3d_columns(cols, soil, vol, weight).fs
    for c in cols:
        c.arm = 1.0
    assert solve_bishop_3d_columns(cols, soil, vol, weight).fs == pytest.approx(fs, rel=1e-12)


def _fs_2d_eliptico(slope, soil, x0, z0, rx, rz, spencer):
    """Seção elíptica (rx != rz) em 2D, escrita à parte do núcleo: Spencer ou Bishop sem braço."""
    edges = np.linspace(x0 - rx, x0 + rx, 4001)
    x, b = (edges[1:] + edges[:-1]) / 2, edges[1] - edges[0]
    root = np.sqrt(1 - ((x - x0) / rx) ** 2)
    base = z0 - rz * root
    top = np.clip(x * math.tan(math.radians(slope.slope_angle_deg)), 0, slope.height)
    k = top > base
    u, h, a = x[k] - x0, z0 - base[k], np.arctan(rz / rx**2 * (x[k] - x0) / root[k])
    w, t, c = soil.unit_weight * (top - base)[k] * b, math.tan(math.radians(soil.phi_deg)), soil.cohesion
    if not spencer:
        fs = 1.5
        for _ in range(300):
            fs = ((c * b + w * t) / (np.cos(a) + np.sin(a) * t / fs)).sum() / (w * np.sin(a)).sum()
        return fs
    from scipy.optimize import fsolve

    def residual(v):
        fs, theta = v
        q = (w * np.sin(a) - (c * b / np.cos(a) + w * np.cos(a) * t) / fs) / (
            np.cos(a - theta) * (1 + np.tan(a - theta) * t / fs)
        )
        return [q.sum(), (q * (np.cos(theta) * h + np.sin(theta) * u)).sum()]

    solution, _, ok, _ = fsolve(residual, [1.5, 0.25], full_output=True)
    assert ok == 1
    return solution[0]


@pytest.mark.parametrize("ratio", [0.6, 0.8, 1.3])
def test_secao_eliptica_contra_spencer(ratio):
    """Com rx != rz, a soma dentro de cada seção fica a até 2% do equilíbrio completo (Spencer)."""
    slope, soil = SlopeParams(10.0, 45.0), SoilParams(15.0, 25.0, 18.0)
    reference = _fs_2d_eliptico(slope, soil, 2.0, 14.0, 15.0 / ratio, 15.0, spencer=True)
    assert _fs_2d_eliptico(slope, soil, 2.0, 14.0, 15.0 / ratio, 15.0, spencer=False) == pytest.approx(reference, rel=0.02)


def test_kh_critico_usa_o_mesmo_braco():
    slope, soil = SlopeParams(10.0, 45.0), SoilParams(15.0, 25.0, 18.0)
    sphere, grid = SphereSurface(2.0, 0.0, 14.0, 15.0), GridParams(40, 40)
    kh = solve_critical_kh(slope, soil, sphere, grid, kv_ratio=0.5).kh
    assert solve_bishop_3d(slope, soil, sphere, grid, kh=kh, kv=0.5 * kh, tol=1e-9).fs == pytest.approx(1.0, abs=1e-7)
