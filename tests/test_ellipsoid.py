"""Testes da superfície elipsoidal e consistência com a esfera da Etapa 1."""

from backend.geometry import discretize_ellipsoid, discretize_sphere
from backend.models import EllipsoidSurface, GridParams, SlopeParams, SoilParams, SphereSurface
from backend.solver import solve_bishop_3d, solve_bishop_3d_ellipsoid


def _default_problem():
    slope = SlopeParams(height=10.0, slope_angle_deg=45.0, x_toe=0.0, z_base=0.0)
    soil = SoilParams(cohesion=15.0, phi_deg=25.0, unit_weight=18.0)
    sphere = SphereSurface(x0=2.0, y0=0.0, z0=14.0, radius=15.0)
    ellipsoid_iso = EllipsoidSurface(x0=2.0, y0=0.0, z0=14.0, rx=15.0, ry=15.0, rz=15.0)
    return slope, soil, sphere, ellipsoid_iso


def test_ellipsoid_isotropic_matches_sphere_exact():
    slope, soil, sphere, ellipsoid_iso = _default_problem()
    grid = GridParams(nx=50, ny=50)

    res_sphere = solve_bishop_3d(slope, soil, sphere, grid)
    res_ellip = solve_bishop_3d_ellipsoid(slope, soil, ellipsoid_iso, grid)

    assert res_sphere.converged and res_ellip.converged
    assert abs(res_sphere.fs - res_ellip.fs) < 1e-12
    assert abs(res_sphere.total_volume - res_ellip.total_volume) < 1e-12
    assert res_sphere.n_active_columns == res_ellip.n_active_columns
    assert res_ellip.surface_type == "ellipsoid"


def test_ellipsoid_anisotropic_runs_and_scales_volume():
    slope, soil, _, _ = _default_problem()
    grid = GridParams(nx=40, ny=40)

    ellip_narrow = EllipsoidSurface(x0=2.0, y0=0.0, z0=14.0, rx=15.0, ry=10.0, rz=15.0)
    ellip_wide = EllipsoidSurface(x0=2.0, y0=0.0, z0=14.0, rx=15.0, ry=20.0, rz=15.0)

    res_narrow = solve_bishop_3d_ellipsoid(slope, soil, ellip_narrow, grid)
    res_wide = solve_bishop_3d_ellipsoid(slope, soil, ellip_wide, grid)

    assert res_narrow.converged and res_wide.converged
    assert res_wide.total_volume > res_narrow.total_volume
    assert res_narrow.fs > 0.0 and res_wide.fs > 0.0


def test_border_refinement_increases_active_columns_and_keeps_volume_consistent():
    slope, soil, sphere, _ = _default_problem()
    grid_coarse = GridParams(nx=20, ny=20, refine_border=False)
    grid_refined = GridParams(nx=20, ny=20, refine_border=True, refine_subdiv=2)

    cols_c, vol_c, _ = discretize_sphere(slope, soil, sphere, grid_coarse)
    cols_r, vol_r, _ = discretize_sphere(slope, soil, sphere, grid_refined)

    assert len(cols_r) > len(cols_c)
    assert any(c.is_refined for c in cols_r)
    rel_diff = abs(vol_r - vol_c) / vol_c
    assert rel_diff < 0.05
