"""Smoke test da Etapa 0 — verifica ambiente Python, dependências e pacote backend."""

import importlib


def test_import_numpy_and_scipy():
    np = importlib.import_module("numpy")
    scipy = importlib.import_module("scipy")
    assert np.array([1.0, 2.0]).sum() == 3.0
    assert scipy.__version__ is not None


def test_import_fastapi_and_uvicorn():
    fastapi = importlib.import_module("fastapi")
    uvicorn = importlib.import_module("uvicorn")
    assert fastapi.__version__ is not None
    assert uvicorn.__version__ is not None


def test_import_backend_package():
    backend = importlib.import_module("backend")
    assert hasattr(backend, "__version__")
