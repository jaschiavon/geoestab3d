"""Testes do solver Bishop 3D Simplificado e benchmarks (Etapa 1)."""

import math

import pytest

from backend.geometry import discretize_cylinder
from backend.models import GridParams, SlopeParams, SoilParams, SphereSurface
from backend.solver import Bishop3DError, solve_bishop_3d, solve_bishop_3d_columns


def test_bishop3d_convergence_and_exports():
    slope = SlopeParams(height=10.0, slope_angle_deg=45.0, x_toe=0.0, z_base=0.0)
    soil = SoilParams(cohesion=15.0, phi_deg=25.0, unit_weight=18.0)
    sphere = SphereSurface(x0=2.0, y0=0.0, z0=14.0, radius=16.0)
    grid = GridParams(nx=40, ny=40)

    res = solve_bishop_3d(slope, soil, sphere, grid, fs_init=1.0, tol=1e-4, max_iter=100)

    assert res.converged is True
    assert res.iterations < 100
    assert res.history[-1].delta_fs < 1e-4
    assert res.n_active_columns == len(res.columns) > 0
    assert res.fs > 0.0
    # Reconstrução do FS global a partir das colunas exportadas
    rebuilt_fs = sum(c.shear_resistance * c.arm for c in res.columns) / sum(
        c.driving_term * c.arm for c in res.columns
    )
    assert math.isclose(res.fs, rebuilt_fs, rel_tol=1e-9)


def test_bishop3d_invalid_m_alpha_raises_explicit_error():
    slope = SlopeParams(height=10.0, slope_angle_deg=45.0, x_toe=0.0, z_base=0.0)
    soil = SoilParams(cohesion=5.0, phi_deg=45.0, unit_weight=18.0)
    sphere = SphereSurface(x0=2.0, y0=0.0, z0=14.0, radius=16.0)
    grid = GridParams(nx=20, ny=20)

    with pytest.raises(Bishop3DError, match="m_alpha inválido"):
        solve_bishop_3d(slope, soil, sphere, grid, fs_init=0.05)


def test_bishop3d_no_active_columns_raises_error():
    slope = SlopeParams(height=10.0, slope_angle_deg=45.0, x_toe=0.0, z_base=0.0)
    soil = SoilParams(cohesion=10.0, phi_deg=25.0, unit_weight=18.0)
    sphere = SphereSurface(x0=0.0, y0=0.0, z0=100.0, radius=5.0)

    with pytest.raises(Bishop3DError, match="Nenhuma coluna ativa"):
        solve_bishop_3d(slope, soil, sphere, GridParams(nx=10, ny=10))


def test_bishop3d_reduces_to_bishop2d_cylindrical_benchmark():
    """Compara o solver 3D aplicado a uma superfície cilíndrica contra Bishop 2D independente."""
    slope = SlopeParams(height=10.0, slope_angle_deg=45.0, x_toe=0.0, z_base=0.0)
    soil = SoilParams(cohesion=10.0, phi_deg=20.0, unit_weight=18.0)
    x0, z0, radius = 2.0, 14.0, 16.0

    # Solver Bishop 3D na malha cilíndrica
    cols, vol, wt = discretize_cylinder(slope, soil, x0=x0, z0=z0, radius=radius, nx=120, width_y=1.0)
    res_3d = solve_bishop_3d_columns(cols, soil, vol, wt, fs_init=1.0, tol=1e-6, max_iter=100)

    # Cálculo independente Bishop 2D Simplificado (equação clássica de fatias)
    tan_phi = math.tan(math.radians(soil.phi_deg))
    fs_2d = 1.0
    for _ in range(100):
        num = 0.0
        den = 0.0
        for c in cols:
            alpha = math.radians(c.alpha_x_deg)
            m_a = math.cos(alpha) + (math.sin(alpha) * tan_phi) / fs_2d
            b = c.dx
            num += (soil.cohesion * b + c.weight * tan_phi) / m_a
            den += c.weight * math.sin(alpha)
        fs_new = num / den
        if abs(fs_new - fs_2d) < 1e-6:
            fs_2d = fs_new
            break
        fs_2d = fs_new

    rel_diff = abs(res_3d.fs - fs_2d) / fs_2d
    assert rel_diff <= 0.03, f"Diferença vs Bishop 2D acima de 3%: {rel_diff:.4%}"


def test_bishop3d_greater_than_2d_for_same_center_sphere():
    """Para o mesmo centro (x0, z0) e raio R, o efeito 3D (confinamento lateral) tende a elevar FS."""
    slope = SlopeParams(height=10.0, slope_angle_deg=45.0, x_toe=0.0, z_base=0.0)
    soil = SoilParams(cohesion=15.0, phi_deg=25.0, unit_weight=18.0)
    sphere = SphereSurface(x0=2.0, y0=0.0, z0=14.0, radius=16.0)

    res_3d = solve_bishop_3d(slope, soil, sphere, GridParams(nx=50, ny=50), tol=1e-5)
    cols_2d, vol_2d, wt_2d = discretize_cylinder(slope, soil, x0=sphere.x0, z0=sphere.z0, radius=sphere.radius, nx=80)
    res_2d = solve_bishop_3d_columns(cols_2d, soil, vol_2d, wt_2d, tol=1e-5)

    assert res_3d.fs > res_2d.fs
