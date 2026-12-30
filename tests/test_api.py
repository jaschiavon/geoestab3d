"""Testes da API REST FastAPI (GEOEstab3D Etapa 3)."""

import pytest

fastapi_testclient = pytest.importorskip("fastapi.testclient")
TestClient = fastapi_testclient.TestClient

from backend.api import app

client = TestClient(app)


def test_health_endpoint():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_openapi_schema_available():
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    data = resp.json()
    assert "/analyze" in data["paths"]
    assert "/search" in data["paths"]
    assert "/health" in data["paths"]


def test_analyze_sphere_and_ellipsoid_match():
    base_payload = {
        "slope": {"height": 10.0, "slope_angle_deg": 45.0, "x_toe": 0.0, "z_base": 0.0},
        "soil": {"cohesion": 15.0, "phi_deg": 25.0, "unit_weight": 18.0},
        "grid": {"nx": 30, "ny": 30, "refine_border": False},
    }
    p_sphere = {
        **base_payload,
        "surface": {"type": "sphere", "x0": 2.0, "y0": 0.0, "z0": 14.0, "radius": 15.0},
    }
    p_ellip = {
        **base_payload,
        "surface": {"type": "ellipsoid", "x0": 2.0, "y0": 0.0, "z0": 14.0, "rx": 15.0, "ry": 15.0, "rz": 15.0},
    }

    r1 = client.post("/analyze", json=p_sphere)
    r2 = client.post("/analyze", json=p_ellip)
    assert r1.status_code == 200 and r2.status_code == 200
    assert abs(r1.json()["fs"] - r2.json()["fs"]) < 1e-12


def test_analyze_with_pore_pressure_layers_and_didactic():
    payload = {
        "slope": {"height": 10.0, "slope_angle_deg": 45.0, "x_toe": 0.0, "z_base": 0.0},
        "soil": {"cohesion": 15.0, "phi_deg": 25.0, "unit_weight": 18.0},
        "surface": {"type": "sphere", "x0": 2.0, "y0": 0.0, "z0": 14.0, "radius": 15.0},
        "grid": {"nx": 20, "ny": 20},
        "layers": [
            {"name": "topo", "z_top": 10.0, "cohesion": 15.0, "phi_deg": 25.0, "unit_weight": 18.0},
            {"name": "base", "z_top": 4.0, "cohesion": 8.0, "phi_deg": 18.0, "unit_weight": 19.0},
        ],
        "pore_pressure": {"mode": "ru", "ru": 0.2},
        "include_didactic": True,
    }
    resp = client.post("/analyze", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["converged"] is True
    assert data["didactic"] is not None
    assert len(data["didactic"]["columns"]) == data["n_active_columns"]


def test_search_endpoint():
    payload = {
        "slope": {"height": 10.0, "slope_angle_deg": 45.0, "x_toe": 0.0, "z_base": 0.0},
        "soil": {"cohesion": 15.0, "phi_deg": 25.0, "unit_weight": 18.0},
        "x0_values": [1.0, 2.0],
        "y0_values": [0.0],
        "z0_values": [13.0, 14.0],
        "radius_values": [14.0, 15.0],
        "grid": {"nx": 15, "ny": 15},
    }
    resp = client.post("/search", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["n_total"] == 8
    assert data["n_valid"] > 0
    assert data["critical"]["fs"] == data["candidates"][0]["fs"]
