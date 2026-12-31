"""Garante que os roteiros acadêmicos (site, documento e núcleo) mostram os mesmos dados e resultados."""

import json
import re
from pathlib import Path

import pytest

from backend.browser import run_json
from backend.geometry import discretize_cylinder
from backend.models import SlopeParams, SoilParams
from backend.solver import solve_bishop_3d_columns

ROOT = Path(__file__).resolve().parent.parent
ROTEIROS = json.loads((ROOT / "frontend/src/examples/roteiros.json").read_text(encoding="utf-8"))
DOC = (ROOT / "docs/EXEMPLOS_ACADEMICOS.md").read_text(encoding="utf-8")
EXEMPLOS = {ex["id"]: ex for ex in ROTEIROS["exemplos"]}


def run(kind, payload):
    out = json.loads(run_json(kind, json.dumps(payload)))
    assert "error" not in out, out
    return out["result"]


def tabela_entradas(ex) -> str:
    """Tabela de entradas exatamente como deve aparecer no documento."""
    e = ex["entradas"]
    t, s, g = e["slope"], e["surface"], e["grid"]

    def solo(c):
        return f"c' = {c['cohesion']} kPa; φ' = {c['phi_deg']}°; γ = {c['unit_weight']} kN/m³"

    linhas = [
        ("Talude", f"H = {t['height']} m; β = {t['slope_angle_deg']}°; x pé = {t['x_toe']} m; z base = {t['z_base']} m")
    ]
    if e.get("layers"):
        linhas += [(f"Camada: {c['name']}", f"z_top = {c['z_top']} m; {solo(c)}") for c in e["layers"]]
    else:
        linhas.append(("Solo", solo(e["soil"])))
    p = e.get("pore_pressure")
    if p is None:
        linhas.append(("Poropressão", "Seco"))
    elif p["mode"] == "ru":
        linhas.append(("Poropressão", f"Coeficiente ru = {p['ru']}"))
    elif p["mode"] == "drawdown":
        linhas.append((
            "Poropressão",
            f"Rebaixamento rápido: nível inicial = {p['z_water']} m; nível final = {p['z_drawdown']} m; "
            f"γw = {p['gamma_water']} kN/m³",
        ))
    else:
        linhas.append(("Poropressão", f"Nível d'água z = {p['z_water']} m; γw = {p['gamma_water']} kN/m³"))
    centro = f"centro ({s['x0']}; {s['y0']}; {s['z0']}) m"
    if s["type"] == "sphere":
        linhas.append(("Superfície", f"Esfera: {centro}; R = {s['radius']} m"))
    else:
        linhas.append(("Superfície", f"Elipsoide: {centro}; rx = {s['rx']} m; ry = {s['ry']} m; rz = {s['rz']} m"))
    linhas.append(("Malha", f"{g['nx']} × {g['ny']}, {'com' if g['refine_border'] else 'sem'} refino de borda"))
    return "\n".join(["| Entrada | Valor |", "| :--- | :--- |"] + [f"| {a} | {b} |" for a, b in linhas])


def secao(n: int) -> str:
    m = re.search(rf"^## Exemplo {n} — .*?(?=^## |\Z)", DOC, re.S | re.M)
    assert m, f"Exemplo {n} não encontrado no documento"
    return m.group(0)


@pytest.mark.parametrize("n", EXEMPLOS)
def test_gabarito_confere_com_o_nucleo(n):
    ex = EXEMPLOS[n]
    res = run("analyze", ex["entradas"])
    gab = ex["gabarito"]
    assert res["converged"]
    assert res["fs"] == pytest.approx(gab["fs"], abs=1e-6)
    assert res["iterations"] == gab["iterations"]
    assert res["n_active_columns"] == gab["n_active_columns"]
    assert res["total_volume"] == pytest.approx(gab["total_volume"], abs=0.01)


@pytest.mark.parametrize("n", EXEMPLOS)
def test_documento_confere_com_o_site(n):
    ex, texto = EXEMPLOS[n], secao(n)
    gab = ex["gabarito"]
    assert ex["titulo"] in texto
    assert tabela_entradas(ex) in texto
    assert f"**FS = {gab['fs']:.4f}**" in texto
    assert (
        f"{gab['iterations']} iterações; {gab['n_active_columns']} colunas ativas; "
        f"volume {gab['total_volume']:.1f} m³"
    ) in texto


def test_exemplo_5_busca():
    base, gab, texto = EXEMPLOS[1]["entradas"], ROTEIROS["busca"]["gabarito"], secao(5)
    c = run("search_auto", base)["critical"]
    assert c["fs"] == pytest.approx(gab["fs"], abs=1e-6)
    assert (c["x0"], c["z0"], c["rx"], c["nx"], c["ny"]) == (
        gab["x0"], gab["z0"], gab["radius"], gab["nx"], gab["ny"]
    )
    assert f"**FS = {gab['fs']:.4f}** para x0 = {gab['x0']} m, z0 = {gab['z0']} m e R = {gab['radius']} m" in texto

    # "Aplicar" repete a superfície com a mesma malha: o FS tem de ser o mesmo
    superficie = {"type": "sphere", "x0": c["x0"], "y0": 0, "z0": c["z0"], "radius": c["rx"]}
    aplicada = run("analyze", {**base, "surface": superficie, "grid": {"nx": c["nx"], "ny": c["ny"]}})
    assert aplicada["fs"] == c["fs"]

    alto = {**base, "slope": {**base["slope"], "height": 20}}
    fs_alto = run("search_auto", alto)["critical"]["fs"]
    fs_semelhante = run("search_auto", {**alto, "soil": {**base["soil"], "cohesion": 30}})["critical"]["fs"]
    limitada = run("search_auto", {**base, "search": {"x0_min": 2}})
    assert f"FS = {fs_alto:.4f}" in texto
    assert fs_semelhante == pytest.approx(gab["fs"], abs=5e-5)
    assert f"FS = {limitada['critical']['fs']:.4f}" in texto
    assert limitada["warnings"]


def test_exemplo_3_agua_limitada_ao_terreno():
    """O documento informa o FS sem a água externa, mantendo a poropressão."""
    e = EXEMPLOS[3]["entradas"]
    pore = {"mode": "piezometric", "water_profile": [[0, 0], [6, 6], [40, 6]]}
    assert f"FS = {run('analyze', {**e, 'pore_pressure': pore})['fs']:.3f}" in secao(3)


def test_exemplo_9_antes_e_depois():
    e, texto = EXEMPLOS[9]["entradas"], secao(9)
    pore = e["pore_pressure"]

    def fs(**mudancas):
        return run("analyze", {**e, "pore_pressure": {**pore, **mudancas}})["fs"]

    assert fs(mode="piezometric") == pytest.approx(EXEMPLOS[3]["gabarito"]["fs"], abs=1e-6)
    parciais = [f"{fs(z_drawdown=z):.4f}" for z in (6, 4, 2, 0)]
    assert f"{', '.join(parciais[:-1])} e {parciais[-1]}" in texto
    iniciais = [f"{fs(z_water=z):.4f}" for z in (2, 4, 6, 8, 10)]
    assert f"{', '.join(iniciais[:-1])} e {iniciais[-1]}" in texto
    for p in (pore, {**pore, "mode": "piezometric"}):
        critica = run("search_auto", {**e, "pore_pressure": p})["critical"]["fs"]
        assert f"FS = {critica:.4f}" in texto


def test_exemplo_8_confere_com_a_literatura():
    """2D: Fredlund e Krahn (1977), Bishop = 2,080. 3D: Zhang (1988), FS = 2,122."""
    e = EXEMPLOS[8]["entradas"]
    s, soil = e["surface"], SoilParams(**e["soil"])
    cols, vol, wt = discretize_cylinder(SlopeParams(**e["slope"]), soil, s["x0"], s["z0"], s["rx"], nx=400)
    fs_2d = solve_bishop_3d_columns(cols, soil, vol, wt, tol=1e-6).fs
    assert fs_2d == pytest.approx(2.080, rel=0.005)

    fs_3d = run("analyze", e)["fs"]
    assert fs_3d == pytest.approx(2.122, rel=0.03)
    assert fs_3d > fs_2d
