"""Garante que os roteiros acadêmicos (site, documento e núcleo) mostram os mesmos dados e resultados."""

import json
import re
from pathlib import Path

import pytest

from backend.browser import run_json
from backend.geometry import discretize_cylinder
from backend.models import SlopeParams, SoilParams
from backend.solver import solve_bishop_3d_columns
from test_direction import CRITICAL_4, WAN_4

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
        nao_drenado = f"; c_R = {c['c_r']} kPa; φ_R = {c['phi_r_deg']}°" if "c_r" in c else ""
        return f"c' = {c['cohesion']} kPa; φ' = {c['phi_deg']}°; γ = {c['unit_weight']} kN/m³{nao_drenado}"

    if "profile" in t:
        linhas = [("Talude", "Face por pontos (x; z), em m: " + ", ".join(f"({x}; {z})" for x, z in t["profile"]))]
    else:
        linhas = [
            ("Talude", f"H = {t['height']} m; β = {t['slope_angle_deg']}°; x pé = {t['x_toe']} m; z base = {t['z_base']} m")
        ]
    if p := t.get("plan"):
        forma = f"{'Canto' if p['shape'] == 'corner' else 'Arco'} {'convexo' if p['curvature'] == 'convex' else 'côncavo'}"
        medida = f"de {p['angle_deg']}°" if p["shape"] == "corner" else f"com raio da crista de {p['radius']} m"
        linhas.append(("Forma em planta", f"{forma} {medida}"))
    if e.get("layers"):
        for c in e["layers"]:
            pontos = ", ".join(f"({x}; {z})" for x, z in c.get("top_profile", []))
            topo = f"topo por pontos (x; z), em m: {pontos}" if pontos else f"z_top = {c['z_top']} m"
            linhas.append((f"Camada: {c['name']}", f"{topo}; {solo(c)}"))
    else:
        linhas.append(("Solo", solo(e["soil"])))
    if b := e.get("bedrock"):
        pontos = ", ".join(f"({x}; {z})" for x, z in b.get("top_profile", []))
        linhas.append(("Limite inferior", f"Por pontos (x; z), em m: {pontos}" if pontos else f"Horizontal, z = {b['z_top']} m"))
    if k := e.get("tension_crack"):
        linhas.append(("Trinca de tração", f"Profundidade de {k['depth']} m; água em {100 * k['water']:g}% da profundidade"))
    p = e.get("pore_pressure")
    if p is None:
        linhas.append(("Poropressão", "Seco"))
    elif p["mode"] == "ru":
        linhas.append(("Poropressão", f"Coeficiente ru = {p['ru']}"))
    elif p["mode"] in ("drawdown", "drawdown_staged"):
        estagios = " em três estágios" if p["mode"] == "drawdown_staged" else ""
        linhas.append((
            "Poropressão",
            f"Rebaixamento rápido{estagios}: nível inicial = {p['z_water']} m; nível final = {p['z_drawdown']} m; "
            f"γw = {p['gamma_water']} kN/m³",
        ))
    else:
        linhas.append(("Poropressão", f"Nível d'água z = {p['z_water']} m; γw = {p['gamma_water']} kN/m³"))
    if e.get("kh"):
        angulo = f"; ângulo em planta de {e['kh_angle_deg']}° para +y" if e.get("kh_angle_deg") else ""
        linhas.append(("Sismo", f"kh = {e['kh']}{angulo}"))
    if k := e.get("critical"):
        linhas.append(("kh crítico", f"Calcular, com kv/kh = {k['kv_ratio']}"))
    if q := e.get("surcharge"):
        em_y = f"; comprimento de {q['length']} m, com centro em y = {q['y_center']} m" if "length" in q else ""
        linhas.append(("Sobrecarga", f"q = {q['q']} kPa; faixa de x = {q['x_start']} m a {q['x_end']} m{em_y}"))
    if e.get("method") == "spencer":
        linhas.append(("Método", "Spencer"))
    centro = f"centro ({s['x0']}; {s['y0']}; {s['z0']}) m"
    if s["type"] == "sphere":
        linhas.append(("Superfície", f"Esfera: {centro}; R = {s['radius']} m"))
    else:
        trecho = f"; trecho central de {s['center_length']} m" if s.get("center_length") else ""
        linhas.append(("Superfície", f"Elipsoide: {centro}; rx = {s['rx']} m; ry = {s['ry']} m; rz = {s['rz']} m{trecho}"))
    linhas.append(("Malha", f"{g['nx']} × {g['ny']}, {'com' if g['refine_border'] else 'sem'} refino de borda"))
    if b := ex.get("busca"):
        linhas.append(("Busca", f"Largura máxima da ruptura de {b['max_width']} m"))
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
    assert fs_semelhante == pytest.approx(gab["fs"], rel=5e-4) and f"({fs_semelhante:.4f})" in texto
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


def lista(valores) -> str:
    v = [f"{x:.4f}" for x in valores]
    return f"{', '.join(v[:-1])} e {v[-1]}"


def test_exemplo_10_sismo():
    e, texto = EXEMPLOS[10]["entradas"], secao(10)

    def fs(**mudancas):
        return run("analyze", {**e, **mudancas})["fs"]

    assert lista(fs(kh=k) for k in (0, 0.05, 0.1, 0.15, 0.2)) in texto
    assert "cerca de 0.348" in texto and fs(kh=0.347) > 1 > fs(kh=0.349)
    assert f"FS = {run('search_auto', e)['critical']['fs']:.4f}" in texto
    assert f"{fs(pore_pressure=EXEMPLOS[3]['entradas']['pore_pressure']):.4f}" in texto


def test_exemplo_11_sobrecarga():
    e, texto = EXEMPLOS[11]["entradas"], secao(11)

    def carga(q=20, x=10, fim=20):
        return {"surcharge": {"q": q, "x_start": x, "x_end": fim}}

    def fs(**mudancas):
        return run("analyze", {**e, **mudancas})["fs"]

    assert lista(fs(**carga(q)) for q in (0, 10, 20, 50)) in texto
    assert lista(fs(**carga(x=x, fim=x + 3)) for x in (10, 12, 14, 17)) in texto
    assert run("analyze", {**e, **carga(x=17, fim=20)})["warnings"]
    assert f"FS = {run('search_auto', e)['critical']['fs']:.4f}" in texto
    assert f"{fs(kh=0.1):.4f}" in texto
    assert f"{run('search_auto', {**e, 'kh': 0.1})['critical']['fs']:.4f}" in texto


def _busca(e):
    return run("search_auto", {k: v for k, v in e.items() if k not in ("surface", "grid")})["critical"]


def _confere_com_a_busca(e):
    """A superfície do exemplo é a da busca, arredondada."""
    c, s = _busca(e), e["surface"]
    assert (c["x0"], c["z0"], c["rx"]) == pytest.approx((s["x0"], s["z0"], s["radius"]), abs=0.006)
    return c["fs"]


def test_exemplo_12_camadas_inclinadas():
    e, texto = EXEMPLOS[12]["entradas"], secao(12)
    s1, s2, s3 = e["layers"]

    def analise(*layers):
        return run("analyze", {**e, "layers": layers})

    def horizontal(camada, z):
        return {k: v for k, v in camada.items() if k != "top_profile"} | {"z_top": z}

    busca = _confere_com_a_busca(e)
    assert f"FS = {busca:.4f}" in texto
    assert busca == pytest.approx(1.519, rel=0.005)  # Slide3
    fraco = analise(s1, {**s3, "name": "Solo 2", "top_profile": s2["top_profile"]}, s3)
    assert f"FS deve ser {fraco['fs']:.4f}" in texto
    assert f"FS deve ser {analise(s1, horizontal(s2, 29), horizontal(s3, 24))['fs']:.4f}" in texto
    assert f"deve ser {analise(s1, horizontal(s2, 27), horizontal(s3, 26))['fs']:.4f}" in texto
    trocadas = analise(s1, s3, s2)
    assert f"FS deve ser {trocadas['fs']:.4f}, com um aviso" in texto
    assert len(trocadas["warnings"]) == 1


def test_exemplo_13_camadas_inclinadas_e_sismo():
    e, texto = EXEMPLOS[13]["entradas"], secao(13)
    assert e["layers"] == EXEMPLOS[12]["entradas"]["layers"]

    def fs(**mudancas):
        return run("analyze", {**e, **mudancas})["fs"]

    busca = _confere_com_a_busca(e)
    assert f"FS = {busca:.4f}" in texto
    assert busca == pytest.approx(1.093, rel=0.005)  # Slide3
    assert f"FS = {fs(kh=0):.4f}" in texto
    assert lista(fs(kh=k) for k in (0, 0.05, 0.1, 0.15, 0.2)) in texto
    assert "cerca de 0.196" in texto and fs(kh=0.195) > 1 > fs(kh=0.197)
    agua = {"pore_pressure": {"mode": "piezometric", "water_profile": [[30, 25], [50, 31]]}}
    assert f"FS deve ser {fs(**agua):.4f}, e sem sismo, {fs(**agua, kh=0):.4f}" in texto


def test_exemplo_14_sobrecarga_retangular():
    """Cheng, Li e Yang (2015): a busca com proporções confere com a tabela do documento."""
    e, texto = EXEMPLOS[14]["entradas"], secao(14)
    base = {k: v for k, v in e.items() if k not in ("surface", "grid")}

    def carga(**mudancas):
        q = {**e["surcharge"], **mudancas}
        return {"surcharge": q if q["length"] else {k: q[k] for k in ("q", "x_start", "x_end")}}

    def fs(**mudancas):
        return run("analyze", {**e, **carga(**mudancas)})["fs"]

    def busca(length, **opcoes):
        return run("search_auto", {**base, **carga(length=length), "search": opcoes})

    proporcoes = {"surface_type": "ellipsoid", "try_ry_ratios": True}
    for comprimento, l_b, cheng, flac3d in ((20, 10, 1.278, 1.26), (8, 4, 1.466, 1.41), (4, 2, 1.706, 1.60), (2, 1, 2.080, 1.71)):
        c = busca(comprimento, **proporcoes)["critical"]
        assert f"| {l_b} | {comprimento} | {c['fs']:.3f} | {cheng:.3f} | {flac3d:.2f} |" in texto
        assert c["fs"] == pytest.approx(flac3d, rel=0.06)
        if comprimento == 4:  # a superfície do exemplo é próxima da crítica
            assert c["fs"] < fs() < 1.01 * c["fs"]
            assert f"FS = {c['fs']:.4f}" in texto
    assert f"FS = {busca(4)['critical']['fs']:.4f}" in texto
    assert lista(fs(length=v) for v in (2, 4, 8, None)) in texto
    assert lista(fs(y_center=v) for v in (0, 1, 2, 3)) in texto
    assert f"Sem a sobrecarga, FS = {run('analyze', {**e, 'surcharge': None})['fs']:.4f}" in texto


def test_exemplo_15_berma():
    e, texto = EXEMPLOS[15]["entradas"], secao(15)

    def busca(*face, **slope):
        return _busca({**e, "slope": slope or {"profile": face}})["fs"]

    assert _confere_com_a_busca(e) == busca((0, 0), (5, 5), (9, 5), (14, 10))
    assert lista(
        [busca((0, 0), (5, 5), (10, 10)), *(busca((0, 0), (5, 5), (5 + b, 5), (10 + b, 10)) for b in (2, 4, 6))]
    ) in texto
    assert f"FS = {busca(height=10, slope_angle_deg=35.5):.4f}" in texto
    baixa, alta = busca((0, 0), (2, 2), (6, 2), (14, 10)), busca((0, 0), (8, 8), (12, 8), (14, 10))
    assert f"FS = {baixa:.4f} e FS = {alta:.4f}" in texto


def test_exemplo_16_tres_estagios():
    e, texto = EXEMPLOS[16]["entradas"], secao(16)
    pore = e["pore_pressure"]

    def fs(solo=None, **agua):
        entradas = {**e, "soil": {**e["soil"], **(solo or {})}, "pore_pressure": {**pore, **agua}}
        return run("analyze", entradas)["fs"]

    estagios = run("analyze", e)["stages"]
    assert lista(estagios[k] for k in ("fs_before", "fs_undrained", "fs_final")) in texto
    busca = _confere_com_a_busca(e)
    assert f"FS = {busca:.4f}" in texto and f"3D esférica | {busca:.3f} |" in texto
    assert f"FS deve ser {fs(mode='drawdown'):.4f}" in texto
    assert lista(fs({"c_r": c}) for c in (2.87, 10, 20, 40)) in texto
    assert fs({"c_r": 20}) > fs(mode="drawdown") > fs()
    assert lista(fs(z_drawdown=z) for z in (18, 14.5, 11.3, 5)) in texto


def test_exemplo_17_cone():
    e, texto = EXEMPLOS[17]["entradas"], secao(17)

    def busca(cota_minima=None, **plan):
        slope = {**e["slope"], "plan": plan or e["slope"]["plan"]}
        res = run("search_auto", {**e, "slope": slope, "search": {"z_low_min": cota_minima}})
        return res["critical"]["fs"], res["straight"]["fs"]

    cone, reto = busca(0)
    assert cone == pytest.approx(EXEMPLOS[17]["gabarito"]["fs"], rel=2e-3)
    assert f"GeoLEM3D | {cone:.3f} |" in texto
    assert f"FS = {cone:.4f} para o cone e FS = {reto:.4f} para o talude reto" in texto
    livre, reto = busca()
    assert f"cai para {livre:.4f}, e o do talude reto, para {reto:.4f}" in texto
    assert lista(busca(shape="arc", radius=r)[0] for r in (3, 7.5, 20, 100)) in texto
    convexos = [busca(shape="corner", angle_deg=a)[0] for a in (135, 90, 60)]
    concavos = [busca(shape="corner", curvature="concave", angle_deg=a)[0] for a in (135, 90)]
    assert lista(convexos) in texto and lista(concavos) in texto
    assert min(convexos + concavos) > reto


def test_exemplo_18_kh_critico():
    e, texto = EXEMPLOS[18]["entradas"], secao(18)

    def critico(razao, **extra):
        return run("analyze", {**e, **extra, "kh": None, "critical_kh": True, "kv_ratio": razao})["critical_seismic"]["kh"]

    def busca(**extra):
        caso = {**e, **extra, "kh": None, "search": {"objective": "kh"}}
        return run("search_auto", caso)["critical"]["kh_critical"]

    def fs(base=e, **extra):
        return run("analyze", {**base, **extra})["fs"]

    assert f"Sem sismo, FS = {fs(kh=None):.4f}. O `kh` crítico desta superfície é {critico(0):.4f}" in texto
    seco, com_ru = busca(), busca(pore_pressure={"mode": "ru", "ru": 0.5})
    assert f"kh = {seco:.4f}. Repita com `ru = 0.5`: kh = {com_ru:.4f}" in texto
    assert f"| Seco | Bishop | — | 0.426 | {seco:.3f} |" in texto and f"| ru = 0,5 | Bishop | — | 0.127 | {com_ru:.3f} |" in texto
    spencer = busca(method="spencer"), busca(method="spencer", pore_pressure={"mode": "ru", "ru": 0.5})
    assert f"| Seco | Spencer | 0.432 | 0.431 | {spencer[0]:.3f} |" in texto  # 2D: test_spencer_kh.py
    assert f"| ru = 0,5 | Spencer | 0.132 | 0.132 | {spencer[1]:.3f} |" in texto
    assert f"passa a {critico(0, method='spencer'):.4f}" in texto
    assert lista(min(critico(r), critico(-r)) for r in (0.25, 0.5, 1)) in texto
    assert all(critico(-r) < critico(r) for r in (0.25, 0.5, 1))  # mais desfavorável para cima
    assert f"FS = {fs(kv=0.1):.4f} para baixo e FS = {fs(kv=-0.1):.4f} para cima" in texto
    um = EXEMPLOS[1]["entradas"]
    baixo, cima = fs(um, kh=0.1, kv=0.05), fs(um, kh=0.1, kv=-0.05)
    assert f"FS = {baixo:.4f} para baixo e FS = {cima:.4f} para cima" in texto and baixo < cima


@pytest.mark.parametrize("versao, total", [("0.9.0", 8), ("0.10.0", 13), ("0.11.0", 14), ("0.12.0", 14), ("0.13.0", 14), ("0.14.0", 14), ("0.16.0", 14), ("0.17.0", 14), ("0.18.0", 14), ("0.19.0", 14), ("0.20.0", 14), ("0.22.0", 14), ("0.23.0", 14)])
def test_arquivos_de_versoes_anteriores(versao, total, monkeypatch):
    """Análises salvas por versões anteriores: sem o braço de momento (D035), o FS é o do arquivo."""
    arquivos = json.loads((ROOT / f"tests/fixtures/analises-{versao}.json").read_text(encoding="utf-8"))
    assert len(arquivos) == total
    if versao in ("0.16.0", "0.17.0", "0.18.0", "0.19.0", "0.20.0", "0.22.0", "0.23.0"):  # já com o braço: nada muda
        for a in arquivos:
            e, kv = a["entradas"], a["entradas"].get("kv", 0)
            fs = min(run("analyze", {**e, "kv": s * kv})["fs"] for s in (1, -1))
            assert fs == pytest.approx(a["resultado"]["fs"], abs=1e-9)
        return
    for a in arquivos:  # com o braço, o FS 3D diminui; só no estágio final de alguns rebaixamentos ele quase não muda
        assert 0.9 * a["resultado"]["fs"] < run("analyze", a["entradas"])["fs"] < 1.002 * a["resultado"]["fs"] or "D0" in a[
            "identificacao"]["titulo"]
    monkeypatch.setattr("backend.geometry._section_arm", lambda uy, radius: 1.0)
    for a in arquivos:
        e, salvo = a["entradas"], a["resultado"]
        if "D023" in a["identificacao"]["titulo"]:
            # única diferença esperada: a primeira camada agora vai até o terreno
            novo = run("analyze", e)
            assert abs(novo["fs"] - salvo["fs"]) > 1e-3 and "abaixo do terreno" in novo["warnings"][0]
            continue
        if "D032" in a["identificacao"]["titulo"]:
            # a massa à frente do pé saiu do cálculo: o FS diminui
            novo = run("analyze", e)
            assert novo["fs"] < 0.95 * salvo["fs"] and "massas separadas" in novo["warnings"][-1]
            continue
        assert run("analyze", e)["fs"] == pytest.approx(salvo["fs"], abs=1e-9)
        if "fs_antes" in salvo:
            antes = {**e, "pore_pressure": {**e["pore_pressure"], "mode": "piezometric"}}
            assert run("analyze", antes)["fs"] == pytest.approx(salvo["fs_antes"], abs=1e-9)
        if "fs_sem_sismo" in salvo:
            assert run("analyze", {**e, "kh": None})["fs"] == pytest.approx(salvo["fs_sem_sismo"], abs=1e-9)


def test_exemplo_19_camada_fraca():
    """Lam e Fredlund (1993), Bishop 3D: 1,607 (seco) e 1,511 (nível d'água)."""
    e, texto = EXEMPLOS[19]["entradas"], secao(19)
    base = {k: v for k, v in e.items() if k not in ("surface", "grid")}
    argila, fraca = e["layers"]

    def fs(**mudancas):
        return run("analyze", {**e, **mudancas})["fs"]

    assert fs() == pytest.approx(1.607, rel=0.006) and f"| Seco | 1.607 | 1.62 | {fs():.3f} |" in texto
    agua = {"mode": "piezometric", "water_profile": [[0, 0], [42.7, 6.1]], "gamma_water": 9.81}
    com_agua = run("analyze", {**e, "pore_pressure": agua, "surface": {**e["surface"], "ry": 99}})
    assert com_agua["fs"] == pytest.approx(1.511, rel=0.006)
    assert f"| Com nível d'água | 1.511 | 1.54 | {com_agua['fs']:.3f} |" in texto
    assert f"FS deve ser {com_agua['fs']:.4f}" in texto

    resistente = [argila, fraca, {**argila, "name": "Base resistente", "z_top": -0.91}]
    sem, com = fs(layers=resistente, bedrock=None), fs(layers=resistente)
    assert com == fs() and sem > 1.25 * com
    assert f"FS sobe para {sem:.4f}" in texto
    assert lista(fs(layers=[argila, {**fraca, "z_top": round(0.3 - d, 2)}], bedrock={"z_top": -d}) for d in (0.3, 0.91, 1.52)) in texto
    assert f"FS deve ser {fs(layers=None):.4f}" in texto
    assert f"FS = {run('search_auto', {**base, 'search': {'surface_type': 'sphere'}})['critical']['fs']:.4f}" in texto


def test_exemplo_20_trinca_de_tracao():
    e, texto = EXEMPLOS[20]["entradas"], secao(20)
    base = {k: v for k, v in e.items() if k not in ("surface", "grid")}

    def fs(trinca):
        return run("analyze", {**e, "tension_crack": trinca})["fs"]

    def busca(trinca, caso=base):
        return run("search_auto", {**caso, "tension_crack": trinca, "search": {}})["critical"]["fs"]

    assert lista(fs({"depth": 3.64, "water": w}) for w in (0, 0.25, 0.5, 0.75, 1)) in texto
    assert f"sobe para {fs(None):.4f}" in texto
    sem, seca, cheia = busca(None), busca({"depth": 3.64, "water": 0}), busca(e["tension_crack"])
    assert sem > seca > cheia and f"FS = {cheia:.4f}" in texto
    for condicao, v2d, v3d in (("Sem trinca | —", 1.681, sem), ("Trinca seca | —", 1.659, seca), ("Trinca cheia | 1.596 (Slide)", 1.593, cheia)):
        assert f"| {condicao} | {v2d} | {v3d:.3f} |" in texto
    assert lista([busca({"depth": d, "water": 0}) for d in (1, 2, 3)] + [seca] + [busca({"depth": 5, "water": 0})]) in texto
    um = {k: EXEMPLOS[1]["entradas"][k] for k in ("slope", "soil")}
    assert f"passa de {busca(None, um):.4f}, sem trinca, para {busca({'water': 1}, um):.4f}" in texto


def test_exemplo_21_sismo_obliquo():
    """Wan et al. (2018), exemplo 4. As superfícies críticas da tabela estão em test_direction.py."""
    e, texto = EXEMPLOS[21]["entradas"], secao(21)

    def calc(**mudancas):
        return run("analyze", {**e, **mudancas})

    def solo(cohesion, phi_deg):
        return calc(soil={**e["soil"], "cohesion": cohesion, "phi_deg": phi_deg})

    def critica(kh, angulo):
        x0, z0, baixa = CRITICAL_4[kh, angulo]
        return calc(kh=kh, kh_angle_deg=angulo, surface={**e["surface"], "x0": x0, "z0": z0, "rx": z0 - baixa, "rz": z0 - baixa})

    assert f"Direção de deslizamento: {calc()['direction_deg']:.1f}° para +y" in texto
    for kh, casos in WAN_4.items():
        f0 = critica(kh, 0)["fs"]
        for angulo, (razao, direcao) in casos.items():
            r = critica(kh, angulo)
            linha = f"| {kh} | {angulo}° | {razao:.3f} | {r['fs'] / f0:.3f} | {direcao}° | {r['direction_deg']:.1f}° |"
            assert linha in texto, linha
    angulos = [calc(kh_angle_deg=a) for a in (0, 30, 45, 60, 90)]
    assert lista(r["fs"] for r in angulos) in texto
    graus = [f"{r['direction_deg'] or 0:.1f}" for r in angulos]
    assert f"{', '.join(graus[:-1])} e {graus[-1]} (em graus)" in texto
    for r in (solo(19, 20), solo(24, 25)):
        assert f"FS = {r['fs']:.4f}" in texto and f"{r['direction_deg']:.1f}" == "15.5"
    base = {k: v for k, v in e.items() if k not in ("surface", "grid")}
    s = e["surface"]
    busca = {"surface_type": "ellipsoid", "ry_ratio": s["ry"] / s["rx"], "rz_ratio": 1, "y0": 0}
    obliqua, frontal = (run("search_auto", {**base, "kh_angle_deg": a, "search": busca})["critical"] for a in (45, 0))
    assert f"FS = {obliqua['fs']:.4f}, com direção de {obliqua['direction_deg']:.1f}°" in texto
    assert f"a busca dá FS = {frontal['fs']:.4f}" in texto and frontal["fs"] < obliqua["fs"]
    carga = {**EXEMPLOS[1]["entradas"], "surcharge": {"q": 60, "x_start": 10, "x_end": 14, "y_center": 4, "length": 4}}
    sem, com = run("analyze", carga), run("analyze", {**carga, "sliding_direction": True})
    assert f"O FS é {sem['fs']:.4f}" in texto
    assert f"FS = {com['fs']:.4f}, com desvio de {-com['direction_deg']:.1f}° para −y" in texto


def test_exemplo_22_spencer():
    e, texto = EXEMPLOS[22]["entradas"], secao(22)
    base = {k: v for k, v in e.items() if k not in ("surface", "grid")}

    def busca(metodo, caso=base):
        return run("search_auto", {**caso, "method": metodo})["critical"]["fs"]

    def rocha(z0, z1):
        topo = [[-20, round(z0 + 0.3, 2)], [60, round(z1 + 0.3, 2)]]
        return {**base, "bedrock": {"top_profile": [[-20, z0], [60, z1]]}, "layers": [e["layers"][0], {**e["layers"][1], "top_profile": topo}]}

    r = run("analyze", e)
    assert f"FS de Bishop na mesma superfície: {r['fs_bishop']:.4f}" in texto and f"{r['side_force_deg']:.1f}°" in texto
    bishop = run("analyze", {**e, "method": "bishop"})
    assert bishop["fs"] == pytest.approx(r["fs_bishop"], abs=1e-9) and "Spencer" in bishop["warnings"][0]
    um = run("analyze", {**EXEMPLOS[1]["entradas"], "method": "spencer"})
    assert f"{um['fs']:.4f} por Spencer e {um['fs_bishop']:.4f} por Bishop" in texto
    for graus, z in ((10, (-5, 9.1)), (20, (-8.8, 20.3)), (30, (-13, 33.2))):
        b, s = busca("bishop", rocha(*z)), busca("spencer", rocha(*z))
        diferenca = f"{100 * (s / b - 1):+.0f}%" if graus > 10 else "menor que 1%"
        assert f"| {graus}° | (-20; {z[0]}), (60; {z[1]}) | {b:.2f} | {s:.2f} | {diferenca} |" in texto
    assert f"FS de cerca de {busca('spencer'):.2f} por Spencer e de {busca('bishop'):.2f} por Bishop" in texto
    sem = {k: v for k, v in base.items() if k != "layers"}
    assert f"FS = {busca('spencer', sem):.4f} por Spencer e FS = {busca('bishop', sem):.4f} por Bishop" in texto
    sismo = run("analyze", {**e, "kh": 0.1})
    assert f"FS deve ser {sismo['fs']:.4f}, contra {sismo['fs_bishop']:.4f} por Bishop" in texto
    um = EXEMPLOS[1]["entradas"]
    ingreme = {"slope": {**um["slope"], "slope_angle_deg": 60}, "soil": {**um["soil"], "cohesion": 20, "phi_deg": 20}}
    assert f"A busca com Bishop dá FS = {busca('bishop', ingreme):.4f}" in texto
    assert "não têm solução de Spencer" in json.loads(run_json("search_auto", json.dumps({**ingreme, "method": "spencer"})))["error"]
    assert f"Spencer: FS = {busca('spencer', {**ingreme, 'tension_crack': {'water': 0}}):.4f}" in texto


def test_exemplo_23_kh_critico_por_spencer():
    e, texto = EXEMPLOS[23]["entradas"], secao(23)
    base = {k: v for k, v in e.items() if k not in ("surface", "grid", "kh")}

    def critico(razao=0):
        return run("analyze", {**e, "critical_kh": True, "kv_ratio": razao})["critical_seismic"]

    def busca(metodo, caso=base):
        return run("search_auto", {**caso, "method": metodo, "search": {"objective": "kh"}})["critical"]["kh_critical"]

    r, c = run("analyze", e), critico()
    assert f"FS de Bishop na mesma superfície: {r['fs_bishop']:.4f}" in texto and r["fs_bishop"] < 1 < r["fs"]
    assert f"é {c['kh']:.4f} por Spencer e {c['kh_bishop']:.4f} por Bishop" in texto
    estatico = run("analyze", {**e, "kh": None})
    assert f"{estatico['fs']:.4f} por Spencer e {estatico['fs_bishop']:.4f} por Bishop" in texto
    for graus, (z0, z1) in ((5, (-2.5, 4.5)), (10, (-5, 9.1)), (15, (-6.9, 14.5))):
        topo = [[-20, round(z0 + 0.3, 2)], [60, round(z1 + 0.3, 2)]]
        caso = {**base, "bedrock": {"top_profile": [[-20, z0], [60, z1]]}, "layers": [e["layers"][0], {**e["layers"][1], "top_profile": topo}]}
        b, s = busca("bishop", caso), busca("spencer", caso)
        assert f"| {graus}° | (-20; {z0}), (60; {z1}) | {b:.3f} | {s:.3f} | {100 * (s / b - 1):+.0f}% |" in texto
    assert f"kh = {b:.3f}, contra {s:.3f} por Spencer" in texto
    arredondado = run("analyze", {**e, "kh": round(c["kh"], 4)})["fs"]
    assert f"Informe `kh = {c['kh']:.4f}`. O FS deve ser {arredondado:.4f}" in texto
    baixo, cima = critico(0.5)["kh"], critico(-0.5)["kh"]
    assert baixo < cima and f"deve ser {baixo:.4f}, com `kv` para baixo" in texto
    sem = {k: v for k, v in base.items() if k != "layers"}
    assert f"kh = {busca('spencer', sem):.3f} por Spencer e kh = {busca('bishop', sem):.3f} por Bishop" in texto


def test_exemplo_24_talude_ingreme():
    e, texto = EXEMPLOS[24]["entradas"], secao(24)
    base = {k: v for k, v in e.items() if k not in ("surface", "grid", "kh", "critical")}

    def superficie(s, kh=None):
        r = run("analyze", {**e, "surface": s, "kh": kh, "critical_kh": True, "kv_ratio": 0})
        return r["fs"], r["critical_seismic"]["kh"]

    def busca(**mudancas):
        return run("search_auto", {**base, **mudancas})["critical"]

    fs, kh = superficie(e["surface"])
    assert f"Sem sismo, FS = {fs:.4f} na mesma superfície. O `kh` crítico dela é {kh:.4f}" in texto
    assert f"| (-4.47; 16.64); 17.23 | {fs:.4f} | {kh:.4f} |" in texto
    na_face = superficie({"type": "sphere", "x0": -1.3, "y0": 0, "z0": 12.31, "radius": 12.31})
    assert f"| (-1.3; 12.31); 12.31 | {na_face[0]:.4f} | {na_face[1]:.4f} |" in texto
    assert f"cerca de {100 * (na_face[1] / kh - 1):.0f}% maior" in texto
    menor_kh = {m: busca(method=m, search={"objective": "kh"})["kh_critical"] for m in ("bishop", "spencer")}
    assert f"kh = {menor_kh['bishop']:.3f}. Clique" in texto and f"crítico: kh = {menor_kh['spencer']:.3f}" in texto
    assert f"FS = {busca(kh=0.2)['fs']:.4f}. Com `kh = 0.15`, FS = {busca(kh=0.15)['fs']:.4f}" in texto
    artigo = {"slope": {**e["slope"], "height": 15, "slope_angle_deg": 45}, "soil": {**e["soil"], "cohesion": 40}, "kh": 0.2}
    assert f"busca do FS: FS = {busca(**artigo)['fs']:.4f}" in texto  # publicado: test_steep_search.py


def test_exemplo_25_largura_da_ruptura():
    """Michalowski e Martel (2011): escavação de 30 m, F = 1,42."""
    e, texto = EXEMPLOS[25]["entradas"], secao(25)
    base = {k: v for k, v in e.items() if k not in ("surface", "grid")}

    def busca(largura=None, **mudancas):
        opcoes = {"max_width": largura, "surface_type": "ellipsoid"} if largura else {}
        return run("search_auto", {**base, **mudancas, "search": opcoes})["critical"]

    for largura, razao in ((15, "1"), (22.5, "1,5"), (30, "2"), (45, "3"), (75, "5")):
        c = busca(largura)
        assert f"| {largura} | {razao} | {c['fs']:.3f} | {c['width']:.1f} |" in texto
        if largura == 30:
            assert c["fs"] == pytest.approx(1.42, rel=0.01)
            assert run("analyze", e)["fs"] == pytest.approx(c["fs"], rel=1e-3)  # a superfície do exemplo é a da busca
    esfera = busca()
    assert f"| Sem limite, com esfera | — | {esfera['fs']:.3f} | {esfera['width']:.1f} |" in texto
    assert f"busque de novo: FS = {esfera['fs']:.4f}" in texto
    assert f"busque com 30 m: FS = {busca(30, kh=None)['fs']:.4f}" in texto
    assert f"`kh = 0.2` e 30 m: FS = {busca(30, method='spencer')['fs']:.4f}" in texto


def test_exemplo_26_ruptura_larga():
    """Michalowski e Martel (2011): 60°, c/(γ·H·tan φ) = 0,4, kh = 0,2 e B = 5·H; F/tan φ = 2,92, lido no ábaco."""
    e, texto = EXEMPLOS[26]["entradas"], secao(26)
    base = {k: v for k, v in e.items() if k not in ("surface", "grid")}

    def busca(largura=None, **mudancas):
        opcoes = {"max_width": largura, "surface_type": "ellipsoid"} if largura else {}
        return run("search_auto", {**base, **mudancas, "search": opcoes})["critical"]

    for largura, razao, abaco in ((20, 2, "1.18"), (30, 3, "1.11"), (50, 5, "1.06"), (100, 10, "—")):
        c = busca(largura)
        assert f"| {largura} | {razao} | {c['fs']:.3f} | {c['center_length']:.1f} | {abaco} |" in texto
        if largura == 50:
            assert c["fs"] == pytest.approx(2.92 * 0.36397, rel=0.02)
            assert run("analyze", e)["fs"] == pytest.approx(c["fs"], rel=1e-3)  # a superfície do exemplo é a da busca
    esfera = busca()
    assert f"dá FS = {esfera['fs']:.4f}, com {esfera['width']:.1f} m" in texto
    assert f"busque com 50 m: FS = {busca(50, method='spencer')['fs']:.4f}" in texto
    cols, vol, wt = discretize_cylinder(SlopeParams(10, 60), SoilParams(26.2, 20, 18), -4.459, 17.149, 17.719, nx=1000, kh=0.2)
    assert f"FS de {solve_bishop_3d_columns(cols, SoilParams(26.2, 20, 18), vol, wt).fs:.2f}" in texto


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
