"""Testes do payload didático passo a passo — Etapa 3."""

import math

from backend.models import GridParams, PorePressureParams, SlopeParams, SoilParams, SphereSurface
from backend.solver import solve_bishop_3d


def test_didactic_payload_reconstructs_fs_exactly():
    slope = SlopeParams(height=10.0, slope_angle_deg=45.0, x_toe=0.0, z_base=0.0)
    soil = SoilParams(cohesion=15.0, phi_deg=25.0, unit_weight=18.0)
    sphere = SphereSurface(x0=2.0, y0=0.0, z0=14.0, radius=15.0)
    grid = GridParams(nx=25, ny=25)
    pp = PorePressureParams(mode="ru", ru=0.2)

    res = solve_bishop_3d(slope, soil, sphere, grid, pore_pressure=pp, include_didactic=True)
    assert res.converged
    assert res.didactic is not None

    payload = res.didactic
    assert "equations" in payload
    assert "summary" in payload
    assert len(payload["columns"]) == res.n_active_columns
    assert len(payload["iterations"]) == res.iterations

    # Reconstrução manual independente usando os dados por coluna exportados
    res_sum = 0.0
    drv_sum = 0.0
    for c in payload["columns"]:
        tan_phi = math.tan(math.radians(c["phi_deg"]))
        area_plan = c["area_plan"]
        m_a = c["cos_theta"] + (c["sin_alpha_x"] * tan_phi) / res.fs
        r_i = (c["cohesion"] * area_plan + (c["weight"] - c["pore_pressure"] * area_plan) * tan_phi) / m_a
        d_i = c["weight"] * c["sin_alpha_x"]
        res_sum += r_i * c["arm"]
        drv_sum += d_i * c["arm"]

    manual_fs = res_sum / drv_sum
    assert abs(manual_fs - res.fs) < 1e-4  # diferença limitada pela tolerância do ponto fixo (tol=1e-4)
    assert abs(payload["summary"]["rebuilt_fs"] - res.fs) < 1e-4
