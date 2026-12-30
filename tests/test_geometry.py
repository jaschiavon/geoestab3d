"""Testes de geometria e discretização em colunas (Etapa 1)."""

import math

from backend.geometry import discretize_sphere, reference_wedge_volume_mc
from backend.models import GridParams, SlopeParams, SoilParams, SphereSurface


def test_discretized_wedge_volume_matches_reference():
    slope = SlopeParams(height=10.0, slope_angle_deg=45.0, x_toe=0.0, z_base=0.0)
    soil = SoilParams(cohesion=10.0, phi_deg=25.0, unit_weight=18.0)
    sphere = SphereSurface(x0=2.0, y0=0.0, z0=14.0, radius=16.0)

    _, vol_disc, weight_disc = discretize_sphere(slope, soil, sphere, GridParams(nx=80, ny=80))
    vol_ref = reference_wedge_volume_mc(slope, sphere, n_samples=250_000, seed=42)

    rel_err = abs(vol_disc - vol_ref) / vol_ref
    assert rel_err < 0.01, f"Erro relativo de volume muito alto: {rel_err:.4%}"
    assert math.isclose(weight_disc, vol_disc * soil.unit_weight, rel_tol=1e-9)
