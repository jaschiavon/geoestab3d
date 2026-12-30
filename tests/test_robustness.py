"""Testes de estresse e robustez numérica da Etapa 2."""

import math
import pytest

from backend.models import ColumnData, GridParams, SlopeParams, SoilParams, SphereSurface
from backend.solver import Bishop3DError, solve_bishop_3d, solve_bishop_3d_columns


def test_negative_or_low_m_alpha_raises_descriptive_error():
    soil = SoilParams(cohesion=10.0, phi_deg=45.0, unit_weight=18.0)
    bad_col = ColumnData(
        i=0,
        j=0,
        x=0.0,
        y=0.0,
        dx=1.0,
        dy=1.0,
        z_top=5.0,
        z_base=0.0,
        height=5.0,
        volume=5.0,
        weight=90.0,
        base_area=2.0,
        alpha_x_deg=-60.0,
        alpha_y_deg=0.0,
        sin_alpha_x=-0.866,
        cos_theta=0.5,
    )
    # driving_sum seria negativo se houvesse só essa coluna; adicionamos uma motora
    good_col = ColumnData(
        i=1,
        j=0,
        x=5.0,
        y=0.0,
        dx=1.0,
        dy=1.0,
        z_top=5.0,
        z_base=0.0,
        height=5.0,
        volume=5.0,
        weight=300.0,
        base_area=1.2,
        alpha_x_deg=35.0,
        alpha_y_deg=0.0,
        sin_alpha_x=0.5736,
        cos_theta=0.8192,
    )
    with pytest.raises(Bishop3DError, match="m_alpha inválido"):
        solve_bishop_3d_columns([bad_col, good_col], soil, total_volume=10.0, total_weight=390.0, fs_init=1.0)


def test_steep_and_shallow_slopes_no_nan():
    soil = SoilParams(cohesion=20.0, phi_deg=30.0, unit_weight=19.0)
    grid = GridParams(nx=25, ny=25)

    for angle in (15.0, 45.0, 75.0):
        slope = SlopeParams(height=10.0, slope_angle_deg=angle, x_toe=0.0, z_base=0.0)
        sphere = SphereSurface(x0=2.0, y0=0.0, z0=14.0, radius=15.0)
        res = solve_bishop_3d(slope, soil, sphere, grid)
        assert math.isfinite(res.fs) and res.fs > 0.0
        assert res.status in {"converged", "non_converged", "oscillating_non_converged"}


def test_empty_intersection_raises_descriptive_error():
    slope = SlopeParams(height=10.0, slope_angle_deg=45.0)
    soil = SoilParams(cohesion=15.0, phi_deg=25.0, unit_weight=18.0)
    sphere_far = SphereSurface(x0=0.0, y0=0.0, z0=100.0, radius=5.0)
    with pytest.raises(Bishop3DError, match="Nenhuma coluna ativa"):
        solve_bishop_3d(slope, soil, sphere_far, GridParams(nx=10, ny=10))


def test_non_convergence_diagnostic_with_max_iter_1():
    slope = SlopeParams(height=10.0, slope_angle_deg=45.0)
    soil = SoilParams(cohesion=15.0, phi_deg=25.0, unit_weight=18.0)
    sphere = SphereSurface(x0=2.0, y0=0.0, z0=14.0, radius=15.0)
    res = solve_bishop_3d(slope, soil, sphere, GridParams(nx=20, ny=20), max_iter=1)
    assert not res.converged
    assert res.status == "non_converged"
    assert len(res.warnings) > 0
    assert math.isfinite(res.fs) and res.fs > 0.0


def test_low_m_alpha_emits_warning_when_threshold_triggered():
    slope = SlopeParams(height=10.0, slope_angle_deg=45.0)
    soil = SoilParams(cohesion=15.0, phi_deg=25.0, unit_weight=18.0)
    sphere = SphereSurface(x0=2.0, y0=0.0, z0=14.0, radius=15.0)
    res = solve_bishop_3d(slope, soil, sphere, GridParams(nx=20, ny=20), m_alpha_warn=0.95)
    assert res.converged
    assert any("m_alpha baixo" in w for w in res.warnings)
