"""Rebaixamento rápido em três estágios (Etapa 11.2), de Duncan, Wright e Wong (1990)."""

import json
import math
from dataclasses import replace

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.api import app
from backend.browser import run_json
from backend.drawdown import UnstableBeforeDrawdownError, isotropic_envelope, undrained_strength
from backend.geometry import discretize_cylinder
from backend.models import (
    AutoSearchConfig,
    EllipsoidSurface,
    GridParams,
    GridSearchConfig,
    PorePressureParams,
    SlopeParams,
    SoilLayer,
    SoilParams,
    SphereSurface,
    SurchargeParams,
)
from backend.search import _auto_bounds, _minimize, auto_search_critical_surface, grid_search_critical_surface
from backend.solver import Bishop3DError, solve_bishop_3d, solve_bishop_3d_ellipsoid, solve_surface_columns

SLOPE = SlopeParams(profile=((0, 0), (20, 8), (26, 8), (41, 14)))
SOIL = SoilParams(5.0, 30.0, 20.0, c_r=30.0, phi_r_deg=16.0)
SPHERE = SphereSurface(12.0, 0.0, 28.0, 29.0)


def niveis(z_i, z_f, gamma_water=9.81):
    return PorePressureParams("drawdown_staged", z_water=z_i, z_drawdown=z_f, gamma_water=gamma_water)


def cilindro(slope, soil, x0, z0, r, pore, nx=400, **extra):
    return solve_surface_columns(
        lambda p: discretize_cylinder(slope, soil, x0, z0, r, nx=nx, pore_pressure=p),
        slope, soil, x0, z0, pore_pressure=pore, **extra,
    )


# --- Casos publicados, em 2D e nas unidades originais (ft, psf e pcf) ------------------------------


def test_usace_apendice_g():
    """EM 1110-2-1902 (2003), exemplo do apêndice G resolvido por Bishop: 2,20, 1,52 e 1,44."""
    slope = SlopeParams(profile=((0, 0), (222, 74), (312, 110)))  # 3H:1V até a cota 74 e 2,5H:1V acima
    soil = SoilParams(0.0, 30.0, 135.0, c_r=1200.0, phi_r_deg=16.0)
    fs = cilindro(slope, soil, 169.5, 210.0, 210.0, niveis(103.0, 24.0, 62.4), nx=1000).stages
    assert fs["fs_before"] == pytest.approx(2.20, abs=0.01)
    assert fs["fs_undrained"] == pytest.approx(1.52, abs=0.01)
    assert fs["fs_final"] == pytest.approx(1.44, abs=0.01)


def test_pilarcitos():
    """Barragem de Pilarcitos, que rompeu em 1969: FS = 1,05 em Duncan, Wright e Wong (1990)."""
    slope = SlopeParams(profile=((0, 0), (145, 58), (205, 78)))  # 2,5H:1V até 58 ft e 3H:1V acima
    soil = SoilParams(0.0, 45.0, 135.0, c_r=60.0, phi_r_deg=23.0)
    pore = niveis(72.0, 37.0, 62.4)

    def evaluate(point, fine):
        x0, z0, low = point
        try:
            res = cilindro(
                slope, soil, x0, z0, z0 - low, pore, nx=300 if fine else 100,
                accept=lambda cols: len(cols) > 15 and max(c.height for c in cols) > 7.8,
            )
        except ValueError:
            return None
        return res and res.fs

    best = _minimize(evaluate, *_auto_bounds(slope, AutoSearchConfig()))[0]
    assert evaluate(best, True) == pytest.approx(1.05, rel=0.015)


# --- Resistência não drenada -----------------------------------------------------------------------


def test_envoltoria_isotropica_do_exemplo_usace():
    d, tan_psi = isotropic_envelope(1200.0, 16.0, 30.0)
    assert d == pytest.approx(1379.1, abs=0.1)
    assert math.degrees(math.atan(tan_psi)) == pytest.approx(18.24, abs=0.01)


def test_limites_da_interpolacao():
    """Kc = 1 dá a envoltória isotrópica; na ruptura (FS = 1), a efetiva."""
    d, tan_psi = isotropic_envelope(30.0, 16.0, 30.0)
    tau, kc = undrained_strength(80.0, 0.0, 5.0, 30.0, 30.0, 16.0)
    assert (tau, kc) == (pytest.approx(d + 80 * tan_psi), 1.0)
    efetiva = 5.0 + 80.0 * math.tan(math.radians(30.0))
    tau, _ = undrained_strength(80.0, efetiva, 5.0, 30.0, 30.0, 16.0)
    assert tau == pytest.approx(efetiva)


@pytest.mark.parametrize("sigma, tau", [(3.0, 1.0), (10.0, 20.0), (-5.0, 1.0), (0.0, 0.0)])
def test_tensao_principal_nao_positiva_usa_a_menor_envoltoria(sigma, tau):
    d, tan_psi = isotropic_envelope(30.0, 16.0, 30.0)
    esperado = max(0.0, min(d + sigma * tan_psi, 5.0 + sigma * math.tan(math.radians(30.0))))
    assert undrained_strength(sigma, tau, 5.0, 30.0, 30.0, 16.0) == (pytest.approx(esperado), None)


# --- Integração independente em 3D -----------------------------------------------------------------


def _tres_estagios_por_integracao(ry, camadas, q, z_i, z_f):
    """Bishop 3D em três estágios por quadratura polar, sem usar o núcleo.

    Face SLOPE, centro em (12; 0; 28), rx = rz = 29 m. Com `camadas`, abaixo da cota 5 há um solo
    não drenado e, acima, um drenante.
    """
    nr, nt, r, x0, z0 = 1000, 1440, 29.0, 12.0, 28.0
    rho, ang = np.meshgrid((np.arange(nr) + 0.5) / nr, (np.arange(nt) + 0.5) * 2 * np.pi / nt)
    x, y = x0 + r * rho * np.cos(ang), ry * rho * np.sin(ang)
    da = r * ry * rho / nr * 2 * np.pi / nt
    s = np.sqrt(1 - rho**2)
    zb, zt = z0 - r * s, np.interp(x, [0, 20, 26, 41], [0, 8, 8, 14])
    ok = zt > zb
    x, y, da, s, zb, zt = (v[ok] for v in (x, y, da, s, zb, zt))
    if camadas:
        baixo = zb < 5
        w = 20 * np.maximum(0, zt - np.maximum(zb, 5)) + 19 * np.maximum(0, np.minimum(zt, 5) - zb)
        c, phi = np.where(baixo, 8.0, 0.0), np.radians(np.where(baixo, 26.0, 36.0))
        cr, pr = 15.0, math.radians(14.0)
    else:
        baixo = np.ones_like(x, bool)
        w, c, phi = 20 * (zt - zb), np.full_like(x, 5.0), np.full_like(x, math.radians(30.0))
        cr, pr = 30.0, math.radians(16.0)
    w = w + np.where((x >= 42) & (x <= 48) & (abs(y) <= 6), q, 0.0)
    gx, gy = (x - x0) / (r * s), r * y / (ry**2 * s)
    sen, cos = gx / np.sqrt(1 + gx**2), 1 / np.sqrt(1 + gx**2 + gy**2)
    face = np.where((x > 0) & (x < 20), 0.4, np.where((x > 26) & (x < 41), 0.4, 0.0))
    braco = np.hypot(x - x0, z0 - zb)

    def bishop(coh, tan, zw):
        u, p = 9.81 * np.maximum(0, zw - zb), 9.81 * np.maximum(0, zw - zt)
        motor = (da * braco * ((w + p) * sen - p * face * (z0 - zt) / braco)).sum()
        fs = 1.5
        for _ in range(200):
            fs = (da * braco * (coh + (w + p - u) * tan) / (cos + sen * tan / fs)).sum() / motor
        # por unidade de área inclinada
        normal = (w + p - u - coh * sen / cos / fs) / (cos + sen * tan / fs) * cos
        return fs, normal

    tan = np.tan(phi)
    f1, n1 = bishop(c, tan, z_i)
    t1 = (c + n1 * tan) / f1
    # Círculos de Mohr: tensões principais no adensamento, com ruptura a 45 + phi/2
    s1, s3 = n1 + t1 * (1 + np.sin(phi)) / np.cos(phi), n1 - t1 * (1 - np.sin(phi)) / np.cos(phi)
    kf = (n1 + c * np.cos(phi)) * (1 + np.sin(phi)) / ((n1 - c * np.cos(phi)) * (1 - np.sin(phi)))
    iso = np.cos(phi) / (1 - math.sin(pr)) * (cr * math.cos(pr) + n1 * math.sin(pr))
    efe = c + n1 * tan
    valido = (s3 > 0) & (n1 > c * np.cos(phi))
    with np.errstate(all="ignore"):
        tau = np.where(valido, iso + (s1 / s3 - 1) / (kf - 1) * (efe - iso), np.minimum(iso, efe))
    tau = np.maximum(tau, 0)
    f2, n2 = bishop(np.where(baixo, tau, c), np.where(baixo, 0.0, tan), z_f)
    drenada = ~baixo | (np.maximum(0, c + n2 * tan) < tau)
    f3, _ = bishop(np.where(drenada, c, tau), np.where(drenada, tan, 0.0), z_f)
    return f1, f2, f3


CAMADAS = [
    SoilLayer("Drenante", 14.0, 0.0, 36.0, 20.0),
    SoilLayer("Argila", 5.0, 8.0, 26.0, 19.0, c_r=15.0, phi_r_deg=14.0),
]


@pytest.mark.parametrize("ry", [29.0, 18.0])
@pytest.mark.parametrize("camadas", [None, CAMADAS])
@pytest.mark.parametrize("q, z_i, z_f", [(0.0, 13.0, 3.0), (40.0, 15.0, 8.0)])
def test_3d_contra_integracao_independente(ry, camadas, q, z_i, z_f):
    carga = SurchargeParams(q, 42.0, 48.0, length=12.0) if q else None
    res = solve_bishop_3d_ellipsoid(
        SLOPE, SOIL, EllipsoidSurface(12.0, 0.0, 28.0, 29.0, ry, 29.0), GridParams(200, 200),
        layers=camadas, surcharge=carga, pore_pressure=niveis(z_i, z_f),
    )
    fs = [res.stages[k] for k in ("fs_before", "fs_undrained", "fs_final")]
    assert fs == pytest.approx(_tres_estagios_por_integracao(ry, camadas, q, z_i, z_f), rel=0.004)


# --- Coerência -------------------------------------------------------------------------------------


def test_estagio_1_e_a_analise_com_nivel_inicial():
    res = solve_bishop_3d(SLOPE, SOIL, SPHERE, pore_pressure=niveis(13.0, 3.0))
    antes = solve_bishop_3d(SLOPE, SOIL, SPHERE, pore_pressure=PorePressureParams("piezometric", z_water=13.0))
    assert res.stages["fs_before"] == antes.fs
    assert res.fs == res.stages["fs_final"] <= res.stages["fs_undrained"]
    assert res.stages["n_undrained"] + res.stages["n_drained"] == res.n_active_columns


def test_superficie_so_em_solo_drenante_usa_o_nivel_final():
    camadas = [replace(CAMADAS[0], cohesion=5.0), replace(CAMADAS[1], z_top=-50.0)]
    res = solve_bishop_3d(SLOPE, SOIL, SPHERE, layers=camadas, pore_pressure=niveis(13.0, 3.0))
    final = solve_bishop_3d(
        SLOPE, SOIL, SPHERE, layers=camadas, pore_pressure=PorePressureParams("piezometric", z_water=3.0)
    )
    assert res.fs == pytest.approx(final.fs, abs=1e-9)
    assert any("toda drenada" in w for w in res.warnings)


def test_payload_didatico_reconstroi_o_fs():
    res = solve_bishop_3d(SLOPE, SOIL, SPHERE, pore_pressure=niveis(13.0, 3.0), include_didactic=True)
    assert res.didactic["summary"]["rebuilt_fs"] == pytest.approx(res.fs, abs=2e-4)
    assert res.didactic["stages"] == res.stages
    assert {c["staged"]["strength"] for c in res.didactic["columns"]} <= {"não drenada", "drenada"}


def test_busca_usa_os_tres_estagios():
    pore = niveis(13.0, 3.0)
    busca = auto_search_critical_surface(SLOPE, SOIL, pore_pressure=pore)
    c = busca.critical
    assert c.fs < solve_bishop_3d(SLOPE, SOIL, SPHERE, pore_pressure=pore).fs
    refeita = solve_bishop_3d(
        SLOPE, SOIL, SphereSurface(c.x0, c.y0, c.z0, c.rx), GridParams(c.nx, c.ny), pore_pressure=pore
    )
    assert refeita.fs == c.fs


# --- Recusas ---------------------------------------------------------------------------------------


def test_sismo_nao_combina():
    with pytest.raises(ValueError, match="sismo"):
        solve_bishop_3d(SLOPE, SOIL, SPHERE, pore_pressure=niveis(13.0, 3.0), kh=0.1)


def test_exige_algum_solo_nao_drenado():
    solo = SoilParams(5.0, 30.0, 20.0)
    for chamada in (
        lambda: solve_bishop_3d(SLOPE, solo, SPHERE, pore_pressure=niveis(13.0, 3.0)),
        lambda: auto_search_critical_surface(SLOPE, solo, pore_pressure=niveis(13.0, 3.0)),
    ):
        with pytest.raises(ValueError, match="c_R"):
            chamada()


@pytest.mark.parametrize("dados", [(30.0, None), (None, 16.0), (-1.0, 16.0), (30.0, 90.0), (0.0, 0.0), (math.nan, 5.0)])
def test_envoltoria_invalida(dados):
    with pytest.raises(ValueError):
        SoilParams(5.0, 30.0, 20.0, *dados)
    with pytest.raises(ValueError):
        SoilLayer("A", 1.0, 5.0, 30.0, 20.0, None, *dados)


def test_talude_instavel_antes_do_rebaixamento():
    fraco = SoilParams(0.5, 10.0, 20.0, c_r=5.0, phi_r_deg=5.0)
    pore = niveis(13.0, 3.0)
    with pytest.raises(UnstableBeforeDrawdownError):
        solve_bishop_3d(SLOPE, fraco, SPHERE, pore_pressure=pore)
    with pytest.raises(Bishop3DError, match="antes do rebaixamento"):
        auto_search_critical_surface(SLOPE, fraco, pore_pressure=pore)
    grade = GridSearchConfig((12.0,), (0.0,), (28.0,), (29.0,))
    with pytest.raises(Bishop3DError, match="antes do rebaixamento"):
        grid_search_critical_surface(SLOPE, fraco, grade, pore_pressure=pore)


def test_geometria_direta_recusa_o_modo():
    """Sem passar pelos estágios, o modo não pode ser tratado como talude seco."""
    with pytest.raises(ValueError, match="estágio"):
        discretize_cylinder(SLOPE, SOIL, 12.0, 28.0, 29.0, pore_pressure=niveis(13.0, 3.0))


# --- API e navegador -------------------------------------------------------------------------------

PAYLOAD = {
    "slope": {"profile": [[0, 0], [20, 8], [26, 8], [41, 14]]},
    "soil": {"cohesion": 5, "phi_deg": 30, "unit_weight": 20, "c_r": 30, "phi_r_deg": 16},
    "layers": [
        {"name": "Drenante", "z_top": 14, "cohesion": 0, "phi_deg": 36, "unit_weight": 20},
        {"name": "Argila", "z_top": 5, "cohesion": 8, "phi_deg": 26, "unit_weight": 19, "c_r": 15, "phi_r_deg": 14},
    ],
    "pore_pressure": {"mode": "drawdown_staged", "z_water": 13, "z_drawdown": 3},
}
SURFACE = {"type": "sphere", "x0": 12, "y0": 0, "z0": 28, "radius": 29}


@pytest.mark.parametrize("sem_camadas", [False, True])
def test_api_e_navegador_iguais(sem_camadas):
    base = {k: v for k, v in PAYLOAD.items() if not (sem_camadas and k == "layers")}
    client = TestClient(app)
    for tipo, rota, extra in (
        ("analyze", "/analyze", {"surface": SURFACE, "include_didactic": True}),
        ("search_auto", "/search/auto", {}),
    ):
        payload = {**base, **extra}
        resposta = client.post(rota, json=payload)
        assert resposta.status_code == 200
        assert json.loads(run_json(tipo, json.dumps(payload)))["result"] == resposta.json()


@pytest.mark.parametrize(
    "troca",
    [
        {"slope": {"profile": [[0, 5], [10, 0]]}},
        {"slope": {}},
        {"soil": {**PAYLOAD["soil"], "phi_r_deg": None}},
        {"kh": 0.1},
        {"pore_pressure": {"mode": "drawdown_staged", "z_water": 3, "z_drawdown": 13}},
    ],
)
def test_entradas_invalidas(troca):
    payload = {**PAYLOAD, "surface": SURFACE, **troca}
    assert "error" in json.loads(run_json("analyze", json.dumps(payload)))
    assert TestClient(app).post("/analyze", json=payload).status_code == 422


def test_worker_carrega_todos_os_modulos():
    """O site só recebe os arquivos Python listados no Web Worker."""
    from pathlib import Path

    raiz = Path(__file__).parents[1]
    worker = (raiz / "frontend/src/engine/worker.ts").read_text(encoding="utf-8")
    for arquivo in (raiz / "backend").glob("*.py"):
        if arquivo.name != "api.py":
            assert f'"{arquivo.name}":' in worker
