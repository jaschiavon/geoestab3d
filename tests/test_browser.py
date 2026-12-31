"""Garante que o cálculo no navegador (backend/browser.py) devolve o mesmo que a API FastAPI."""

import json

import pytest
from fastapi.testclient import TestClient

from backend.api import app
from backend.browser import run_json

client = TestClient(app)

BASE = {
    "slope": {"height": 10.0, "slope_angle_deg": 45.0, "x_toe": 0.0, "z_base": 0.0},
    "soil": {"cohesion": 15.0, "phi_deg": 25.0, "unit_weight": 18.0},
}
SPHERE = {"type": "sphere", "x0": 2, "y0": 0, "z0": 14, "radius": 15, "rx": 15, "ry": 15, "rz": 15}
LAYERS = [
    {"name": "Topo", "z_top": 10, "cohesion": 15, "phi_deg": 25, "unit_weight": 18},
    {"name": "Base fraca", "z_top": 4, "cohesion": 8, "phi_deg": 18, "unit_weight": 19},
]
GRID = {"nx": 50, "ny": 50, "refine_border": False, "refine_subdiv": 2}


def run(kind, payload):
    return json.loads(run_json(kind, json.dumps(payload)))


@pytest.mark.parametrize(
    "extra, fs",
    [
        ({}, 1.644087),
        ({"pore_pressure": {"mode": "ru", "ru": 0.2, "z_water": 6, "gamma_water": 9.81}}, 1.380155),
        ({"pore_pressure": {"mode": "piezometric", "ru": 0.2, "z_water": 6, "gamma_water": 9.81}}, 1.728234),
        ({"pore_pressure": {"mode": "piezometric", "water_profile": [[-10, 2], [20, 8]]}}, None),
        ({"pore_pressure": {"mode": "drawdown", "z_water": 6, "z_drawdown": 0}}, 1.222226),
        ({"layers": LAYERS}, None),
        ({"grid": {**GRID, "refine_border": True}}, 1.637535),
        ({"surface": {"type": "ellipsoid", "x0": 2, "y0": 0, "z0": 14, "rx": 15, "ry": 10, "rz": 15}}, 1.775291),
    ],
)
def test_analyze_igual_a_api(extra, fs):
    payload = {**BASE, "surface": SPHERE, "grid": GRID, "include_didactic": True, **extra}
    local = run("analyze", payload)["result"]
    assert local == client.post("/analyze", json=payload).json()
    if fs is not None:
        assert local["fs"] == pytest.approx(fs, abs=1e-6)


@pytest.mark.parametrize("surface_type", ["sphere", "ellipsoid"])
def test_search_igual_a_api(surface_type):
    payload = {
        **BASE,
        "x0_values": [0, 2, 4],
        "y0_values": [0],
        "z0_values": [13, 15, 17],
        "radius_values": [14, 15, 16],
        "ry_ratio": 0.8,
        "surface_type": surface_type,
        "grid": {"nx": 16, "ny": 16},
    }
    assert run("search", payload)["result"] == client.post("/search", json=payload).json()


@pytest.mark.parametrize(
    "extra",
    [
        {},
        {"search": {"surface_type": "ellipsoid", "ry_ratio": 0.8, "x0_min": 2, "z_low_min": -1}, "layers": LAYERS},
        {"pore_pressure": {"mode": "drawdown", "z_water": 6, "z_drawdown": 2}},
    ],
)
def test_search_auto_igual_a_api(extra):
    payload = {**BASE, **extra}
    assert run("search_auto", payload)["result"] == client.post("/search/auto", json=payload).json()


@pytest.mark.parametrize(
    "extra",
    [
        {"slope": {**BASE["slope"], "height": 0}},
        {"grid": {**GRID, "nx": 24.5}},
        {"surface": {"type": "sphere", "x0": 0, "y0": 0, "z0": 100, "radius": 5}},
        {"surface": {"type": "sphere", "x0": 2, "y0": 0, "z0": 14}},
        {"pore_pressure": {"mode": "drawdown", "z_water": 3, "z_drawdown": 6}},
        {"pore_pressure": {"mode": "piezometric", "water_profile": [[0, 2], [0, 6]]}},
    ],
)
def test_entrada_invalida_retorna_mensagem(extra):
    out = run("analyze", {**BASE, "surface": SPHERE, "grid": GRID, **extra})
    assert out["error"] and "result" not in out
