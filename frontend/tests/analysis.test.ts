import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import {
  buildAnalysisFile,
  compareResult,
  fileName,
  normalizeCase,
  parseAnalysisFile,
  sameCase,
} from "../src/analysis/file.ts";
import { automaticDepth, crackDepth, crackFloor } from "../src/analysis/crack.ts";
import { layerBands, orderLayers, profileAt } from "../src/analysis/layers.ts";
import { blockEdges, columnStep, surfaceMesh, wedgeExtent } from "../src/analysis/scene.ts";
import { drawdownLine, planGeometry, slopeShape } from "../src/analysis/slope.ts";
import { assumptions, inputRows } from "../src/analysis/report.ts";
import { analyzeCase, bishopValue, directionText, governingCritical, searchCase, seismicText, widthNotes } from "../src/analysis/run.ts";

const { exemplos } = JSON.parse(readFileSync(new URL("../src/examples/roteiros.json", import.meta.url), "utf8"));
const acads = exemplos.find((e: any) => e.id === 12).entradas;
const cheng = exemplos.find((e: any) => e.id === 14).entradas;
const berma = exemplos.find((e: any) => e.id === 15).entradas;
const pilarcitos = exemplos.find((e: any) => e.id === 16).entradas;
const cone = exemplos.find((e: any) => e.id === 17).entradas;
const identification = { titulo: "Título", autor: "Autor", observacoes: "linha 1\nlinha 2" };
const save = (inputs: any, limits = {}, result: any = { fs: 1.5 }) =>
  JSON.stringify(
    buildAnalysisFile({ version: "0.15.0", date: new Date(0), identification, inputs, limits, result })
  );
const edited = (change: (f: any) => void, inputs = exemplos[0].entradas) => {
  const file = JSON.parse(save(inputs));
  change(file);
  return JSON.stringify(file);
};

for (const ex of exemplos) {
  test(`salvar e abrir preserva o exemplo ${ex.id}`, () => {
    const file = parseAnalysisFile(save(ex.entradas, { z_low_min: -2 }));
    assert.deepEqual(JSON.parse(JSON.stringify(file.entradas)), JSON.parse(JSON.stringify(normalizeCase(ex.entradas))));
    assert.ok(sameCase(file.entradas, ex.entradas));
    assert.deepEqual(file.limites_busca, { z_low_min: -2 });
    assert.deepEqual(file.identificacao, identification);
    assert.deepEqual(file.resultado, { fs: 1.5 });
  });
}

test("preserva o nível d'água por pontos", () => {
  const water_profile = [[0, 2], [20, 7.5]];
  const inputs = {
    ...exemplos[0].entradas,
    pore_pressure: { mode: "piezometric", ru: 0.2, z_water: 6, water_profile, gamma_water: 9.81 },
  };
  assert.deepEqual(parseAnalysisFile(save(inputs)).entradas.pore_pressure?.water_profile, water_profile);
});

test("sameCase ignora campos fora de uso e percebe os que estão em uso", () => {
  const e = exemplos[0].entradas;
  assert.ok(sameCase(e, { ...e, surface: { ...e.surface, rx: 99 }, pore_pressure: { mode: "none", ru: 0.5, gamma_water: 9.81 } }));
  assert.ok(!sameCase(e, { ...e, soil: { ...e.soil, cohesion: 16 } }));
  assert.ok(!sameCase(e, { ...e, grid: { ...e.grid, nx: 48 } }));
});

test("recusa arquivos inválidos com mensagem clara", () => {
  const cases: Array<[string, RegExp]> = [
    ["{", /JSON válido/],
    ["null", /não é uma análise/],
    ['{"a": 1}', /não é uma análise/],
    [edited((f) => (f.versao_formato = 15)), /versão mais nova/],
    [edited((f) => (f.versao_formato = "1")), /versao_formato/],
    [edited((f) => delete f.entradas), /"entradas"/],
    [edited((f) => delete f.entradas.slope), /"entradas\.slope"/],
    [edited((f) => (f.entradas.slope.height = "10")), /"entradas\.slope\.height" deve ser um número/],
    [edited((f) => (f.entradas.surface.type = "plano")), /"entradas\.surface\.type"/],
    [edited((f) => delete f.entradas.surface.radius), /"entradas\.surface\.radius"/],
    [edited((f) => (f.entradas.grid.nx = 1e6)), /inteiro de 2 a 500/],
    [edited((f) => (f.entradas.grid.ny = 10.5)), /inteiro de 2 a 500/],
    [edited((f) => (f.entradas.layers = [])), /"entradas\.layers"/],
    [edited((f) => (f.entradas.layers = [null])), /entradas\.layers\[1\]/],
    [edited((f) => delete f.entradas.layers[1].top_profile, acads), /layers\[2\]\.z_top/],
    [edited((f) => (f.entradas.layers[1].top_profile = [[30, 25]]), acads), /layers\[2\]\.top_profile" deve ser uma lista com 2/],
    [edited((f) => (f.entradas.layers[2].top_profile[1] = [40, "27"]), acads), /ponto 2.*layers\[3\]\.top_profile/],
    [edited((f) => (f.entradas.pore_pressure = { mode: "drawdown", gamma_water: 9.81, z_water: 6 })), /z_drawdown/],
    [
      edited((f) => (f.entradas.pore_pressure = { mode: "piezometric", gamma_water: 9.81, water_profile: [[0, 1], [2]] })),
      /ponto 2/,
    ],
    [edited((f) => (f.entradas.slope.profile = [[0, 0]]), berma), /"entradas\.slope\.profile" deve ser uma lista com 2/],
    [edited((f) => (f.entradas.slope.profile[1] = [5]), berma), /ponto 2.*slope\.profile/],
    [edited((f) => (f.entradas.slope.plan = "arco"), cone), /"entradas\.slope\.plan"/],
    [edited((f) => (f.entradas.slope.plan.shape = "oval"), cone), /slope\.plan\.shape" deve ser "corner" ou "arc"/],
    [edited((f) => delete f.entradas.slope.plan.radius, cone), /slope\.plan\.radius/],
    [edited((f) => (f.entradas.slope.plan = { shape: "corner", curvature: "convex" }), cone), /slope\.plan\.angle_deg/],
    [edited((f) => delete f.entradas.soil.phi_r_deg, pilarcitos), /"entradas\.soil\.phi_r_deg"/],
    [edited((f) => delete f.entradas.pore_pressure.z_drawdown, pilarcitos), /z_drawdown/],
    [edited((f) => (f.entradas.kh = "0.1")), /"entradas\.kh"/],
    [edited((f) => (f.entradas.kv = -0.1)), /"entradas\.kv" deve ser um número maior ou igual a zero/],
    [edited((f) => (f.entradas.kh_angle_deg = "45")), /"entradas\.kh_angle_deg"/],
    [edited((f) => (f.entradas.sliding_direction = 1)), /sliding_direction" deve ser true ou false/],
    [edited((f) => (f.entradas.critical = { kv_ratio: "1" })), /critical\.kv_ratio/],
    [edited((f) => (f.entradas.surcharge = { q: 20, x_start: 10 })), /"entradas\.surcharge\.x_end"/],
    [edited((f) => delete f.entradas.surcharge.y_center, cheng), /"entradas\.surcharge\.y_center"/],
    [edited((f) => (f.entradas.surcharge.length = "4"), cheng), /"entradas\.surcharge\.length"/],
    [edited((f) => (f.limites_busca = { try_ry_ratios: 1 })), /try_ry_ratios/],
    [edited((f) => (f.limites_busca = { max_width: "30" })), /limites_busca\.max_width/],
    [edited((f) => (f.limites_busca = { max_width: 0 })), /maior que zero/],
    [edited((f) => (f.limites_busca = { x0_min: "a" })), /limites_busca\.x0_min/],
    [edited((f) => (f.resultado = { fs: null })), /resultado\.fs/],
  ];
  for (const [content, message] of cases) assert.throws(() => parseAnalysisFile(content), message);
});

const fixture = (version: string) =>
  JSON.parse(readFileSync(new URL(`../../tests/fixtures/analises-${version}.json`, import.meta.url), "utf8"));

test("abre os arquivos salvos na versão 0.13.0", () => {
  const files = fixture("0.13.0");
  assert.equal(files.length, 14);
  for (const old of files) {
    const file = parseAnalysisFile(JSON.stringify(old));
    assert.equal(old.versao_formato, 5);
    assert.deepEqual(JSON.parse(JSON.stringify(file.entradas)), old.entradas);
    assert.deepEqual(file.resultado, old.resultado);
  }
});

test("canto e arco em planta: salva, compara, relatório e geometria da cena", () => {
  const withPlan = (plan: any, base = cone) => ({ ...base, slope: { ...base.slope, plan } });
  const corner = { shape: "corner", curvature: "concave", angle_deg: 90 };
  // a medida da outra forma, que ficou na tela, não é salva nem comparada
  assert.deepEqual(parseAnalysisFile(save(withPlan({ ...corner, radius: 5 }))).entradas.slope.plan, corner);
  assert.ok(sameCase(withPlan(corner), withPlan({ ...corner, radius: 5 })));
  assert.ok(!sameCase(cone, withPlan(null)));
  assert.ok(!sameCase(withPlan(corner), withPlan({ ...corner, curvature: "convex" })));
  assert.ok(!sameCase(withPlan(corner), withPlan({ ...corner, angle_deg: 100 })));
  const bermed = parseAnalysisFile(save(withPlan(corner, berma))).entradas.slope;
  assert.deepEqual(bermed, { profile: berma.slope.profile, plan: corner });

  const row = (inputs: any) => Object.fromEntries(inputRows(inputs))["Forma em planta"];
  assert.equal(row(cone), "Arco convexo com raio da crista de 7.5 m");
  assert.match(row(withPlan(corner)), /Canto côncavo de 90°, com vértice da crista em \(12; 0\) m/);
  assert.equal(row(withPlan(null)), undefined);
  const has = (searched: boolean, text: string) => assumptions(cone, searched).some((a) => a.includes(text));
  assert.ok(has(true, "a busca calculou o talude reto") && has(false, "não inclui a comparação"));
  assert.ok(!has(true, "seção constante"));

  // mesma regra do núcleo: distância perpendicular aos lados, ou ao centro do arco
  const h = Math.SQRT1_2;
  const convex = planGeometry({ shape: "corner", curvature: "convex", angle_deg: 90 }, 12);
  const concave = planGeometry(corner as any, 12);
  const pile = planGeometry({ shape: "arc", curvature: "convex", radius: 7.5 }, 12);
  const pit = planGeometry({ shape: "arc", curvature: "concave", radius: 20 }, 12);
  for (const [x, y] of [[3, 0], [8, 5], [15, -7]]) {
    const u = x - 12;
    assert.ok(Math.abs(convex.section(x, y) - (12 + Math.min(u * h + y * h, u * h - y * h))) < 1e-9);
    assert.ok(Math.abs(concave.section(x, y) - (12 + Math.max(u * h + y * h, u * h - y * h))) < 1e-9);
    assert.ok(Math.abs(pile.section(x, y) - (19.5 - Math.hypot(x - 19.5, y))) < 1e-9);
    assert.ok(Math.abs(pit.section(x, y) - (-8 + Math.hypot(x + 8, y))) < 1e-9);
  }
  // as linhas do pé e da crista ficam na cota certa
  for (const g of [convex, concave, pile, pit]) {
    for (const s of [0, 12]) for (const y of [0, 3, -6]) assert.ok(Math.abs(g.section(g.line(s, y)!, y) - s) < 1e-9);
  }
  assert.equal(pile.line(12, 8), null);
});

test("abre os arquivos salvos na versão 0.12.0", () => {
  const files = fixture("0.12.0");
  assert.equal(files.length, 14);
  for (const old of files) {
    const file = parseAnalysisFile(JSON.stringify(old));
    assert.equal(old.versao_formato, 4);
    assert.deepEqual(JSON.parse(JSON.stringify(file.entradas)), old.entradas);
    assert.deepEqual(file.resultado, old.resultado);
    assert.deepEqual(file.limites_busca, old.limites_busca);
  }
});

test("face por pontos: salva, compara, relatório e geometria da cena", () => {
  // a altura e o ângulo que ficaram na tela não entram no cálculo nem no arquivo
  const screen = { ...berma, slope: { height: 99, slope_angle_deg: 10, x_toe: 1, z_base: 1, ...berma.slope } };
  assert.deepEqual(parseAnalysisFile(save(screen)).entradas.slope, berma.slope);
  assert.ok(sameCase(screen, berma));
  assert.ok(!sameCase(berma, { ...berma, slope: { profile: [[0, 0], [5, 5], [8, 5], [14, 10]] } }));
  assert.match(inputRows(berma)[0][1], /Face por pontos .*\(0; 0\), \(5; 5\), \(9; 5\), \(14; 10\)/);
  assert.ok(assumptions(berma, false).some((a) => a.includes("trechos retos")));

  // fora de ordem e com patamares nos extremos
  const s = slopeShape({ profile: [[30, 11], [-5, 1], [2, 1], [12, 6], [22, 11]] });
  assert.deepEqual([s.xToe, s.xCrest, s.zBase, s.zCrest, s.height], [2, 22, 1, 11, 10]);
  const simple = slopeShape({ height: 10, slope_angle_deg: 45, x_toe: 3, z_base: 1 });
  assert.ok(Math.abs(simple.xCrest - 13) < 1e-9 && simple.zCrest === 11);

  const shape = slopeShape(berma.slope);
  for (const [z0, z1] of [[8, 2], [5, 0], [12, 11], [9, 5]]) {
    const line = drawdownLine(shape, z0, z1);
    for (let x = -3; x < 20; x += 0.25) {
      const expected = Math.min(z0, Math.max(profileAt(x, shape.points), z1));
      assert.ok(Math.abs(profileAt(x, line) - expected) < 1e-9);
    }
  }
  const layers = [{ name: "A", z_top: 10 }, { name: "B", z_top: 5 }] as any;
  const bands = layerBands(berma.slope, layers, -5, 20, -4);
  assert.ok(bands.filter((b) => b.layer === 0).every((b) => b.x[0] >= 9)); // A aflora acima da berma
});

test("três estágios: salva, compara e entra no relatório", () => {
  const file = parseAnalysisFile(save(pilarcitos, {}, { fs: 1.07, fs_antes: 2.83 }));
  assert.deepEqual(file.entradas.soil, pilarcitos.soil);
  assert.deepEqual(file.entradas.pore_pressure, pilarcitos.pore_pressure);
  assert.ok(!sameCase(pilarcitos, { ...pilarcitos, soil: { ...pilarcitos.soil, c_r: 3 } }));
  // nos outros modos, a envoltória não drenada não é usada nem salva
  const effective = { ...pilarcitos, pore_pressure: { ...pilarcitos.pore_pressure, mode: "drawdown" } };
  assert.equal(normalizeCase(effective).soil.c_r, undefined);
  assert.ok(!sameCase(pilarcitos, effective));

  const rows = Object.fromEntries(inputRows(pilarcitos));
  assert.match(rows["Solo"], /c_R = 2\.87 kPa; φ_R = 23°/);
  assert.match(rows["Poropressão"], /três estágios: nível inicial = 22 m/);
  const { c_r, phi_r_deg, ...drained } = pilarcitos.soil;
  assert.match(Object.fromEntries(inputRows({ ...pilarcitos, soil: drained }))["Solo"], /solo drenante/);
  const has = (inputs: any, text: string) => assumptions(inputs, false).some((a) => a.includes(text));
  assert.ok(has(pilarcitos, "Duncan, Wright e Wong") && !has(pilarcitos, "sem dissipação"));
  assert.ok(has(effective, "sem dissipação") && !has(effective, "Duncan"));
});

test("abre os arquivos salvos na versão 0.11.0", () => {
  const files = fixture("0.11.0");
  assert.equal(files.length, 14);
  for (const old of files) {
    const file = parseAnalysisFile(JSON.stringify(old));
    assert.equal(old.versao_formato, 3);
    assert.deepEqual(JSON.parse(JSON.stringify(file.entradas)), old.entradas);
    assert.deepEqual(file.resultado, old.resultado);
    assert.deepEqual(file.limites_busca, old.limites_busca);
  }
});

test("sobrecarga de comprimento finito: salva, compara e entra no relatório", () => {
  const file = parseAnalysisFile(save(cheng, { try_ry_ratios: true }));
  assert.deepEqual(file.entradas.surcharge, cheng.surcharge);
  assert.deepEqual(file.limites_busca, { try_ry_ratios: true });
  const other = (change: any) => ({ ...cheng, surcharge: { ...cheng.surcharge, ...change } });
  assert.ok(!sameCase(cheng, other({ length: 5 })));
  assert.ok(!sameCase(cheng, other({ y_center: 1 })));
  assert.ok(!sameCase(cheng, other({ length: undefined })));
  // sem comprimento, o centro em y não vale
  assert.ok(sameCase(other({ length: undefined }), other({ length: undefined, y_center: 3 })));

  assert.match(Object.fromEntries(inputRows(cheng))["Sobrecarga"], /comprimento de 4 m, com centro em y = 0 m/);
  const has = (inputs: any, text: string) => assumptions(inputs, false).some((a) => a.includes(text));
  assert.ok(has(cheng, "comprimento finito") && !has(cheng, "giro em planta"));
  assert.ok(has(other({ y_center: 1 }), "giro em planta"));
  assert.ok(has(other({ length: undefined }), "comprimento ilimitado"));
});

test("abre os arquivos salvos na versão 0.10.0", () => {
  const files = fixture("0.10.0");
  assert.equal(files.length, 13);
  for (const old of files) {
    const file = parseAnalysisFile(JSON.stringify(old));
    assert.equal(old.versao_formato, 2);
    assert.deepEqual(JSON.parse(JSON.stringify(file.entradas)), old.entradas);
    assert.deepEqual(file.resultado, old.resultado);
    assert.deepEqual(file.limites_busca, old.limites_busca);
  }
});

test("camadas por pontos: salva, compara e entra no relatório", () => {
  const file = parseAnalysisFile(save({ ...acads, layers: acads.layers.map((l: any) => ({ z_top: 7, ...l })) }));
  assert.equal(file.versao_formato, 14);
  assert.deepEqual(JSON.parse(JSON.stringify(file.entradas.layers)), acads.layers); // z_top fora de uso não é salvo
  const [s1, s2, s3] = acads.layers;
  assert.ok(!sameCase(acads, { ...acads, layers: [s1, s3, s2] }));
  assert.ok(!sameCase(acads, { ...acads, layers: [s1, { ...s2, top_profile: [[30, 25], [40, 27.5]] }, s3] }));

  const names = (layers: any[]) => inputRows({ ...acads, layers }).map((r) => r[0]).filter((r) => r.startsWith("Camada"));
  assert.deepEqual(names([s1, s3, s2]), ["Camada: Solo 1", "Camada: Solo 3", "Camada: Solo 2"]);
  assert.match(inputRows(acads)[2][1], /\(30; 25\), \(40; 27\), .*c' = 5\.3 kPa/);
  assert.ok(assumptions(acads, false).some((a) => a.includes("prevalece a de cima")));

  // só com topos horizontais, a ordem é a das cotas, e a primeira camada vai até o terreno
  const flat = [{ ...s3, top_profile: null, z_top: 4 }, { ...s1, z_top: 8 }];
  const base = { ...exemplos[0].entradas, layers: flat };
  assert.deepEqual(inputRows(base).slice(1, 3).map((r) => r[0]), ["Camada: Solo 1", "Camada: Solo 3"]);
  assert.ok(!inputRows(base).some(([label]) => label.startsWith("Acima")));
  assert.ok(assumptions(base, false).some((a) => a.includes("vai até o terreno")));
});

test("faixas das camadas na cena: cortes, afloramento e cruzamento", () => {
  const layer = (name: string, top: any) => ({
    name, cohesion: 1, phi_deg: 1, unit_weight: 1, ...(Array.isArray(top) ? { top_profile: top } : { z_top: top }),
  });
  const check = (slope: any, layers: any[], x1: number, x2: number, zMin: number) => {
    const bands = layerBands(slope, layers, x1, x2, zMin);
    const run = slope.height / Math.tan((slope.slope_angle_deg * Math.PI) / 180);
    const ground = (x: number) =>
      slope.z_base + slope.height * Math.min(1, Math.max(0, (x - slope.x_toe) / run));
    // em cada x, as faixas reproduzem a regra do núcleo: min(topo, camada de cima, terreno)
    for (let x = x1 + 0.0137; x < x2; x += 0.0731) {
      let z = ground(x);
      const tops = orderLayers(layers).map((l, i) =>
        i === 0 ? z : (z = Math.min(z, l.top_profile ? profileAt(x, l.top_profile) : l.z_top!))
      );
      tops.push(Math.min(z, zMin));
      layers.forEach((_, i) => {
        const at = bands.filter((b) => b.layer === i && b.x[0] <= x && x < b.x[1]);
        const thick = tops[i] - tops[i + 1];
        if (thick < 1e-3) return;
        assert.equal(at.length, 1);
        const t = (x - at[0].x[0]) / (at[0].x[1] - at[0].x[0]);
        const lerp = ([a, b]: [number, number]) => a + t * (b - a);
        assert.ok(Math.abs(lerp(at[0].top) - tops[i]) < 1e-9);
        assert.ok(Math.abs(lerp(at[0].bottom) - tops[i + 1]) < 1e-9);
        assert.equal(at[0].buried, tops[i] < ground(x) - 1e-6);
      });
    }
    return bands;
  };
  const bands = check(acads.slope, acads.layers, 16, 66, 19);
  assert.ok(bands.filter((b) => b.layer === 1).every((b) => b.x[0] >= 40)); // o solo 2 termina em x = 40
  // mergulho: B aflora na face e C cruza B em (50; 31)
  const dip = [layer("A", 35), layer("B", [[34, 27], [50, 31]]), layer("C", [[54, 33], [30, 21]])];
  check(acads.slope, dip, 16, 66, 19);
  assert.ok(!layerBands(acads.slope, dip, 16, 66, 19).some((b) => b.layer === 1 && b.x[0] >= 50));
  // horizontais fora de ordem, com uma camada acima do terreno no pé
  check(exemplos[0].entradas.slope, [layer("B", 4), layer("A", 8), layer("C", -3)], -14, 26, -6);
  assert.deepEqual(layerBands(acads.slope, [], 0, 1, 0), []);
});

test("abre os arquivos salvos na versão 0.9.0", () => {
  const files = fixture("0.9.0");
  assert.equal(files.length, 8);
  for (const old of files) {
    const file = parseAnalysisFile(JSON.stringify(old));
    assert.equal(old.versao_formato, 1);
    assert.deepEqual(JSON.parse(JSON.stringify(file.entradas)), old.entradas);
    assert.deepEqual(file.resultado, old.resultado);
    assert.deepEqual(file.limites_busca, old.limites_busca);
    assert.equal(file.entradas.kh, undefined);
    assert.equal(file.entradas.surcharge, undefined);
  }
});

test("sismo e sobrecarga: salva, compara e entra no relatório", () => {
  const surcharge = { q: 30, x_start: 10, x_end: 15 };
  const inputs = { ...exemplos[3].entradas, kh: 0.15, surcharge, pore_pressure: { mode: "ru", ru: 0.2, gamma_water: 9.81 } };
  const file = parseAnalysisFile(save(inputs, {}, { fs: 1, fs_sem_sismo: 1.3 }));
  assert.equal(file.entradas.kh, 0.15);
  assert.deepEqual(file.entradas.surcharge, surcharge);
  assert.equal(file.entradas.layers?.length, 2);
  assert.match(compareResult(file, { fs: 1, fs_sem_sismo: 1.2 })!, /FS sem sismo/);
  assert.ok(!sameCase(inputs, { ...inputs, kh: undefined }));
  assert.ok(!sameCase(inputs, { ...inputs, surcharge: { ...surcharge, x_end: 16 } }));
  // desligado e zerado são a mesma análise
  const base = exemplos[0].entradas;
  assert.ok(sameCase(base, { ...base, kh: 0, surcharge: { ...surcharge, q: 0 } }));

  const rows = Object.fromEntries(inputRows(inputs));
  assert.match(rows["Sismo"], /0\.15/);
  assert.match(rows["Sobrecarga"], /30 kPa.*10 m.*15 m/);
  assert.equal(inputRows(base).length, 6);
  assert.ok(assumptions(inputs, false).some((a) => a.includes("kh·Q")));
  assert.ok(!assumptions(base, false).some((a) => /sismo|Sobrecarga/i.test(a)));
});

const fraca = exemplos.find((e: any) => e.id === 19).entradas;

test("limite inferior: salva, abre, compara e entra no relatório", () => {
  const top_profile = [[0, -1], [20, 2.5]];
  const porPontos = { ...fraca, bedrock: { z_top: -5, top_profile } };
  // só o modo em uso vai para o arquivo
  assert.deepEqual(parseAnalysisFile(save(porPontos)).entradas.bedrock, { top_profile });
  assert.deepEqual(parseAnalysisFile(save(fraca)).entradas.bedrock, { z_top: -0.91 });
  assert.ok(!sameCase(fraca, { ...fraca, bedrock: undefined }));
  assert.ok(!sameCase(fraca, { ...fraca, bedrock: { z_top: -1 } }));
  assert.ok(sameCase(porPontos, { ...porPontos, bedrock: { top_profile } }));

  const rows = Object.fromEntries(inputRows(fraca));
  assert.match(rows["Limite inferior"], /horizontal em z = -0\.91 m/);
  assert.match(rows["Malha"], /linha de corte/);
  assert.match(Object.fromEntries(inputRows(porPontos))["Limite inferior"], /\(0; -1\), \(20; 2\.5\)/);
  assert.ok(assumptions(fraca, true).some((a) => a.includes("limite inferior")));
  assert.ok(assumptions(fraca, true).some((a) => a.includes("mais fino)")));
  const sem = exemplos[0].entradas;
  assert.ok(!("Limite inferior" in Object.fromEntries(inputRows(sem))));
  assert.ok(!assumptions(sem, true).some((a) => /limite inferior|rocha/.test(a)));
  assert.match(assumptions(sem, true).at(-1)!, /mínima de 0,1·H\. Os valores/);
});

test("as faixas das camadas terminam no limite inferior", () => {
  const bands = layerBands(fraca.slope, fraca.layers, -10, 40, -8, [[0, fraca.bedrock.z_top]]);
  const weak = bands.filter((b) => b.layer === 1);
  assert.ok(weak.length > 0 && weak.every((b) => b.top[0] === -0.61 && b.bottom[0] === -0.91));
  // sem ele, a última camada vai até o fundo do desenho
  assert.ok(layerBands(fraca.slope, fraca.layers, -10, 40, -8).some((b) => b.layer === 1 && b.bottom[0] === -8));
});

test("recusa limite inferior inválido", () => {
  for (const bedrock of [{}, { z_top: "1" }, { top_profile: [[0, 1]] }, { top_profile: [[0, 1], [2]] }, [1]]) {
    assert.throws(() => parseAnalysisFile(edited((f) => (f.entradas.bedrock = bedrock), fraca)), /entradas\.bedrock/);
  }
});

test("abre os arquivos salvos na versão 0.16.0", () => {
  const files = fixture("0.16.0");
  assert.equal(files.length, 14);
  for (const raw of files) {
    const file = parseAnalysisFile(JSON.stringify(raw));
    assert.equal(file.versao_formato, 7);
    assert.equal(file.entradas.bedrock, undefined);
    assert.deepEqual(JSON.parse(JSON.stringify(file.entradas)), raw.entradas);
  }
});

const trinca = exemplos.find((e: any) => e.id === 20).entradas;

test("trinca de tração: salva, abre, compara e entra no relatório", () => {
  const auto = { ...trinca, tension_crack: { depth: undefined, water: 0 } };
  assert.deepEqual(parseAnalysisFile(save(trinca)).entradas.tension_crack, { depth: 3.64, water: 1 });
  assert.deepEqual(parseAnalysisFile(save(auto)).entradas.tension_crack, { water: 0 });
  assert.ok(!sameCase(trinca, { ...trinca, tension_crack: undefined }));
  assert.ok(!sameCase(trinca, { ...trinca, tension_crack: { depth: 3.64, water: 0.5 } }));
  assert.ok(!sameCase(trinca, auto));

  assert.match(Object.fromEntries(inputRows(trinca))["Trinca de tração"], /3\.64 m de profundidade, informada; água em 100%/);
  assert.match(Object.fromEntries(inputRows(trinca))["Malha"], /linha de corte/);
  assert.match(Object.fromEntries(inputRows(auto))["Trinca de tração"], /3\.814 m de profundidade, calculada.*; seca/);
  assert.ok(assumptions(trinca, false).some((a) => a.includes("empuxo hidrostático")));
  assert.ok(assumptions(auto, false).some((a) => a.includes("√Ka")));
  const sem = exemplos[0].entradas;
  assert.ok(assumptions(sem, false).some((a) => a.startsWith("Sem trinca de tração")));
  assert.ok(!assumptions({ ...sem, soil: { ...sem.soil, cohesion: 0 } }, false).some((a) => /trinca/i.test(a)));
});

test("profundidade calculada da trinca usa o solo da crista", () => {
  const camadas = [
    { name: "Base", z_top: 4, cohesion: 99, phi_deg: 0, unit_weight: 20 },
    { name: "Topo", z_top: 10, cohesion: 15, phi_deg: 25, unit_weight: 18 },
  ];
  assert.ok(Math.abs(automaticDepth(trinca.soil) - 3.8136) < 1e-3);
  assert.ok(Math.abs(automaticDepth(trinca.soil, camadas) - 2.6163) < 1e-3);
  assert.equal(crackDepth(trinca.tension_crack, trinca.soil), 3.64);
  assert.ok(Math.abs(crackFloor(trinca.tension_crack, { ...trinca.slope, z_base: 5 }, trinca.soil) - 11.36) < 1e-9);
});

test("recusa trinca inválida e abre os arquivos da versão 0.17.0", () => {
  for (const crack of [{}, { water: "1" }, { water: 1, depth: "3" }, [1]]) {
    assert.throws(() => parseAnalysisFile(edited((f) => (f.entradas.tension_crack = crack), trinca)), /entradas\.tension_crack/);
  }
  const files = fixture("0.17.0");
  assert.equal(files.length, 14);
  for (const raw of files) {
    const file = parseAnalysisFile(JSON.stringify(raw));
    assert.equal(file.versao_formato, 8);
    assert.equal(file.entradas.tension_crack, undefined);
    assert.deepEqual(JSON.parse(JSON.stringify(file.entradas)), raw.entradas);
  }
});

test("avisa quando o FS recalculado difere do salvo", () => {
  const file = parseAnalysisFile(save(exemplos[0].entradas, {}, { fs: 1.2222, fs_antes: 1.7282 }));
  assert.equal(compareResult(file, { fs: 1.22225, fs_antes: 1.7282 }), null);
  assert.match(compareResult(file, { fs: 1.3, fs_antes: 1.7282 })!, /1\.3000.*1\.2222.*0\.15\.0/);
  assert.match(compareResult(file, { fs: 1.2222, fs_antes: 1.8 })!, /antes do rebaixamento/);
  assert.match(compareResult(file, { fs: 1.3 })!, /braço de momento/);
  assert.doesNotMatch(compareResult({ ...file, versao_programa: "0.16.0" }, { fs: 1.3 })!, /braço de momento/);
  assert.equal(compareResult({ ...file, resultado: null }, { fs: 9 }), null);
});

test("nome do arquivo", () => {
  assert.equal(fileName("Seção A–A: talude nº 3"), "geolem3d-secao-a-a-talude-n-3.json");
  assert.equal(fileName("  "), "geolem3d-analise.json");
});

test("abre os arquivos salvos na versão 0.14.0", () => {
  const files = fixture("0.14.0");
  assert.equal(files.length, 14);
  for (const old of files) {
    const file = parseAnalysisFile(JSON.stringify(old));
    assert.equal(old.versao_formato, 6);
    assert.deepEqual(JSON.parse(JSON.stringify(file.entradas)), old.entradas);
    assert.deepEqual(file.resultado, old.resultado);
    assert.deepEqual(file.limites_busca, old.limites_busca);
  }
});

test("sismo vertical e kh crítico: salva, compara e entra no relatório", () => {
  const base = exemplos[0].entradas;
  const inputs = { ...base, kh: 0.1, kv: 0.05, critical: { kv_ratio: 0.5 } };
  const file = parseAnalysisFile(save(inputs, {}, { fs: 1, fs_sem_sismo: 1.3, kh_critico: 0.3 }));
  assert.equal(file.entradas.kv, 0.05);
  assert.deepEqual(file.entradas.critical, { kv_ratio: 0.5 });
  assert.match(compareResult(file, { fs: 1, fs_sem_sismo: 1.3, kh_critico: 0.31 })!, /kh crítico/);
  assert.ok(!sameCase(inputs, { ...inputs, kv: undefined }));
  assert.ok(!sameCase(inputs, { ...inputs, critical: undefined }));
  assert.ok(sameCase(base, { ...base, kv: 0 }));

  const rows = Object.fromEntries(inputRows(inputs));
  assert.match(rows["Sismo"], /kh = 0\.1; kv = 0\.05, calculado para baixo e para cima/);
  assert.match(rows["kh crítico"], /kv\/kh = 0\.5/);
  const all = (i: any) => assumptions(i, false).join(" ");
  assert.match(all(inputs), /vale o menor FS/);
  assert.match(all({ ...base, kh: 0.1 }), /Sem componente vertical/);
  assert.equal(seismicText(0.1, -0.05), "kh = 0.1 e kv = 0.05 (para cima)");
  assert.equal(seismicText(0.1), "kh = 0.1");
});

test("análise com kv: calcula os dois sentidos e fica com o menor FS", async () => {
  const calls: any[] = [];
  const analyze = async (req: any) => {
    calls.push(req);
    assert.equal(req.critical, undefined);
    const fs = req.kh ? 1.2 + (req.kv ?? 0) : 1.5; // menor com kv para cima
    const critical_seismic = req.critical_kh
      ? { kh: 0.3 + 0.1 * req.kv_ratio, kv: req.kv_ratio * (0.3 + 0.1 * req.kv_ratio), kv_ratio: req.kv_ratio }
      : null;
    return { fs, critical_seismic } as any;
  };
  const base = exemplos[0].entradas;
  const run = await analyzeCase({ ...base, kh: 0.1, kv: 0.05, critical: { kv_ratio: 0.5 } }, analyze);
  assert.equal(run.result.fs, 1.15);
  assert.deepEqual(run.seismic, { kh: 0.1, kv: -0.05, fs_static: 1.5, fs_down: 1.25, fs_up: 1.15 });
  assert.equal(run.critical!.kv_ratio, -0.5);
  // o kh crítico não usa o sismo informado
  assert.ok(calls.filter((c) => c.critical_kh).every((c) => c.kh === undefined && c.kv === undefined));

  calls.length = 0;
  const plain = await analyzeCase(base, analyze);
  assert.equal(calls.length, 1);
  assert.deepEqual([plain.seismic, plain.critical, plain.drawdown], [null, null, null]);

  const none = { kh: null, kv: null, kv_ratio: 0.5, message: "motivo" };
  assert.equal(governingCritical([none, none])!.message, "motivo");
  assert.equal(governingCritical([none, { kh: 0.4, kv: -0.2, kv_ratio: -0.5 }])!.kh, 0.4);
});

test("abre os arquivos salvos na versão 0.18.0", () => {
  const files = fixture("0.18.0");
  assert.equal(files.length, 14);
  for (const raw of files) {
    const file = parseAnalysisFile(JSON.stringify(raw));
    assert.equal(file.versao_formato, 9);
    assert.equal(file.entradas.kh_angle_deg, undefined);
    assert.equal(file.entradas.sliding_direction, undefined);
    assert.deepEqual(JSON.parse(JSON.stringify(file.entradas)), raw.entradas);
  }
});

const obliquo = exemplos.find((e: any) => e.id === 21).entradas;

test("sismo oblíquo e direção de deslizamento: salva, compara e entra no relatório", () => {
  assert.equal(parseAnalysisFile(save({ ...obliquo, kh_angle_deg: -30 })).entradas.kh_angle_deg, -30);
  assert.ok(!sameCase(obliquo, { ...obliquo, kh_angle_deg: -45 }));
  // sem kh, o ângulo que ficou na tela não conta
  assert.ok(sameCase({ ...obliquo, kh: undefined }, { ...obliquo, kh: undefined, kh_angle_deg: undefined }));
  const carga = { ...cheng, sliding_direction: true };
  assert.equal(parseAnalysisFile(save(carga)).entradas.sliding_direction, true);
  assert.ok(!sameCase(carga, cheng));
  assert.ok(sameCase(cheng, { ...cheng, sliding_direction: false }));

  assert.match(Object.fromEntries(inputRows(obliquo))["Sismo"], /kh = 0\.2; ângulo em planta de 45\.0° para \+y/);
  assert.equal(Object.fromEntries(inputRows(obliquo))["Direção de deslizamento"], "Calculada com o FS");
  assert.equal(Object.fromEntries(inputRows(cheng))["Direção de deslizamento"], undefined);
  const all = (i: any) => assumptions(i, false).join(" ");
  assert.match(all(obliquo), /na direção calculada.*eixo vertical não é verificada.*a 45\.0° para \+y do sentido de descida/);
  assert.match(all({ ...carga, surcharge: { ...cheng.surcharge, y_center: 2 } }), /desvio da direção de deslizamento é considerado/);
  assert.match(all({ ...cheng, surcharge: { ...cheng.surcharge, y_center: 2 } }), /tendência de giro em planta não é considerada/);
  assert.doesNotMatch(all({ ...obliquo, kh_angle_deg: undefined }), /eixo vertical/);
  assert.deepEqual([12.34, -5, 0.01].map(directionText), ["12.3° para +y", "5.0° para −y", "0.0° (sentido da descida)"]);
});

test("análise com sismo oblíquo: compara com o sentido da descida, e o kh crítico não usa o ângulo", async () => {
  const calls: any[] = [];
  const analyze = async (req: any) => {
    calls.push(req);
    const critical_seismic = req.critical_kh ? { kh: 0.3, kv: 0, kv_ratio: 0 } : null;
    return { fs: !req.kh ? 1.9 : (req.kh_angle_deg ? 1.6 : 1.4) + (req.kv ?? 0), critical_seismic } as any;
  };
  const run = await analyzeCase({ ...obliquo, kv: 0.1, sliding_direction: true, critical: { kv_ratio: 0 } }, analyze);
  assert.equal(run.result.fs, 1.5);
  assert.equal(run.seismic!.angle_deg, 45);
  assert.ok(Math.abs(run.seismic!.fs_front! - 1.3) < 1e-9);
  assert.equal(run.seismic!.fs_static, 1.9);
  const critical = calls.find((c) => c.critical_kh);
  assert.deepEqual([critical.kh_angle_deg, critical.sliding_direction], [undefined, undefined]);
  const front = await analyzeCase({ ...obliquo, kh_angle_deg: undefined }, analyze);
  assert.equal(front.seismic!.fs_front, undefined);
});

test("busca com kv: fica com o sentido mais desfavorável", async () => {
  const req: any = { slope: {}, soil: {}, kh: 0.1, kv: 0.05, search: { surface_type: "sphere" } };
  const answer = (fs: number, straight: number, extra = {}) =>
    ({ critical: { fs, ...extra }, straight: { fs: straight }, candidates: [], warnings: [] }) as any;
  const found = await searchCase(req, async (r) => (r.kv! > 0 ? answer(1.1, 1.3) : answer(1.2, 1.05)));
  assert.deepEqual([found.critical.fs, found.kv, found.straight!.fs], [1.1, 0.05, 1.05]);
  assert.match(found.warnings[0], /talude reto.*outro sentido/);

  const byKh = { ...req, kh: undefined, kv: undefined, search: { ...req.search, objective: "kh", kv_ratio: 0.5 } };
  const kh = await searchCase(byKh, async (r) => {
    if (r.search.kv_ratio! > 0) throw new Error("sem kh crítico");
    return { ...answer(1, 1, { kh_critical: 0.3, kv_critical: -0.15 }), straight: null };
  });
  assert.equal(kh.kv, -0.15);
  assert.match(kh.warnings[0], /sem kh crítico/);
  await assert.rejects(searchCase(byKh, async () => Promise.reject(new Error("instável"))), /instável/);
});

test("abre os arquivos salvos na versão 0.19.0", () => {
  const files = fixture("0.19.0");
  assert.equal(files.length, 14);
  for (const raw of files) {
    const file = parseAnalysisFile(JSON.stringify(raw));
    assert.equal(file.versao_formato, 10);
    assert.equal(file.entradas.method, undefined);
    assert.deepEqual(JSON.parse(JSON.stringify(file.entradas)), raw.entradas);
  }
});

const ingreme = exemplos.find((e: any) => e.id === 22).entradas;

test("método de Spencer: salva, compara e entra no relatório", () => {
  const file = parseAnalysisFile(save(ingreme, {}, { fs: 0.97, fs_bishop: 0.92 }));
  assert.equal(file.entradas.method, "spencer");
  assert.equal(compareResult(file, { fs: 0.97, fs_bishop: 0.92 }), null);
  assert.match(compareResult(file, { fs: 0.97, fs_bishop: 0.93 })!, /FS de Bishop recalculado/);
  const bishop = { ...ingreme, method: "bishop" };
  assert.ok(!sameCase(ingreme, bishop));
  assert.ok(sameCase(bishop, { ...ingreme, method: undefined })); // Bishop é o padrão e não vai para o arquivo
  assert.equal(JSON.parse(save(bishop)).entradas.method, undefined);
  assert.throws(() => parseAnalysisFile(edited((f) => (f.entradas.method = "janbu"))), /"entradas\.method"/);

  assert.equal(Object.fromEntries(inputRows(ingreme))["Método"], "Spencer 3D");
  assert.equal(Object.fromEntries(inputRows(bishop))["Método"], "Bishop 3D Simplificado");
  const all = (i: any) => assumptions(i, false).join(" ");
  assert.match(all(ingreme), /Método de Spencer.*transversal não é verificado/);
  assert.doesNotMatch(all(ingreme), /tende a ser subestimado/);
  assert.match(all(bishop), /tende a ser subestimado/);
});

test("análise com Spencer: kh crítico pelo mesmo método e comparação sem solução", async () => {
  const calls: any[] = [];
  const analyze = async (req: any) => {
    calls.push(req);
    if (!req.kh && req.method === "spencer") throw new Error("sem solução de Spencer");
    return { fs: 1.1, fs_bishop: 1, warnings: ["aviso"], critical_seismic: req.critical_kh ? { kh: 0.2, kv: 0, kv_ratio: 0 } : null } as any;
  };
  const run = await analyzeCase({ ...ingreme, kh: 0.1, critical: { kv_ratio: 0 } }, analyze);
  assert.equal(run.result.fs, 1.1);
  assert.equal(run.seismic!.fs_static, null);
  assert.match(run.result.warnings.join(" "), /aviso Sem a comparação com o caso sem sismo: sem solução de Spencer/);
  assert.equal(run.critical!.kh, 0.2);
  const critical = calls.find((c) => c.critical_kh);
  assert.deepEqual([critical.method, critical.kh], ["spencer", 0.1]); // sem sismo, o FS não tem solução e pararia o cálculo
  await assert.rejects(analyzeCase(ingreme, analyze), /sem solução/); // no cálculo principal, o erro aparece
});

test("kh crítico por Spencer: sentido de kv sem solução gera aviso", () => {
  const up = { kh: 0.3, kv: -0.15, kv_ratio: -0.5, method: "spencer", kh_bishop: 0.28, warnings: [] } as const;
  const down = { kh: null, kv: null, kv_ratio: 0.5, method: "spencer", message: "não tem solução", kh_bishop: 0.25 } as const;
  const found = governingCritical([down, { ...up, warnings: [] }])!;
  assert.equal(found.kh, 0.3);
  assert.match(found.warnings![0], /kv para baixo.*Bishop: 0\.2500/);
  assert.deepEqual(governingCritical([{ ...down, kh_bishop: null }, { ...up, warnings: [] }])!.warnings, []);
  assert.equal(bishopValue({ fs: 1, fs_bishop: 0.9, kh_critical: 0.3, kh_bishop: 0.28 } as any), 0.28);
  assert.equal(bishopValue({ fs: 1, fs_bishop: 0.9 } as any), 0.9);
});

test("abre os arquivos salvos na versão 0.20.0 e explica a mudança do kh crítico", () => {
  const files = fixture("0.20.0");
  assert.equal(files.length, 14);
  for (const raw of files) {
    const file = parseAnalysisFile(JSON.stringify(raw));
    assert.equal(file.versao_formato, 11);
    assert.deepEqual(JSON.parse(JSON.stringify(file.entradas)), raw.entradas);
  }
  const raw = files.find((f: any) => f.entradas.method === "spencer" && f.resultado.kh_critico);
  const file = parseAnalysisFile(JSON.stringify(raw));
  const { kh_critico, ...rest } = file.resultado!;
  const text = compareResult(file, { ...rest, kh_critico: 0.3, kh_bishop: kh_critico })!;
  assert.match(text, /^O kh crítico salvo .* é de Bishop.*por Spencer, é 0\.3000\.$/);
  assert.match(compareResult(file, { ...rest, kh_bishop: kh_critico })!, /não há valor/);
  const atual = { ...file, versao_formato: 12, resultado: { ...rest, kh_critico: 0.3, kh_bishop: kh_critico } };
  assert.equal(compareResult(atual, { ...rest, kh_critico: 0.3, kh_bishop: kh_critico }), null);
  assert.match(compareResult(atual, { ...rest, kh_critico: 0.31, kh_bishop: kh_critico })!, /^kh crítico recalculado/);
});

test("cena: o terreno desenhado contém a cunha em todos os exemplos", () => {
  const extended: number[] = [];
  for (const { id, entradas } of exemplos) {
    const { slope, surface: s, grid, bedrock } = entradas;
    const { points, xToe, xCrest } = slopeShape(slope);
    const { section, line } = planGeometry(slope.plan, xCrest);
    const [rx, ry, rz] = s.type === "sphere" ? [s.radius, s.radius, s.radius] : [s.rx, s.ry, s.rz];
    const half = (s.center_length ?? 0) / 2;
    const [dx, dy] = [(2 * rx) / grid.nx, (2 * (ry + half)) / grid.ny];
    const columns = [];
    for (let i = 0; i < grid.nx; i++) {
      for (let j = 0; j < grid.ny; j++) {
        const [x, y] = [s.x0 - rx + (i + 0.5) * dx, s.y0 - ry - half + (j + 0.5) * dy];
        const rem = 1 - ((x - s.x0) / rx) ** 2 - (Math.max(0, Math.abs(y - s.y0) - half) / ry) ** 2;
        const rock = bedrock ? (bedrock.top_profile ? profileAt(x, bedrock.top_profile) : bedrock.z_top) : -Infinity;
        const z_base = Math.max(s.z0 - rz * Math.sqrt(Math.max(rem, 0)), rock);
        if (rem > 0 && z_base < profileAt(section(x, y), points)) columns.push({ x, y, dx, dy, z_base });
      }
    }
    const wedge = wedgeExtent(columns)!;
    const usual = [(line(xToe, 0) ?? xToe) - 14, xCrest + 16] as const;
    const [left, right] = blockEdges(...usual, wedge);
    assert.ok(left < wedge.xMin && right > wedge.xMax, `exemplo ${id}`);
    if (left !== usual[0] || right !== usual[1]) extended.push(id);
  }
  assert.deepEqual(extended, [18, 23]); // nos demais, a cunha já cabia, e a cena não muda
});

test("cena: bordas e quantidade de colunas", () => {
  assert.equal(wedgeExtent([]), null);
  assert.deepEqual(blockEdges(-14, 26, null), [-14, 26]);
  const wedge = wedgeExtent([{ x: -20, y: -3, dx: 2, dy: 1, z_base: 1 }, { x: 79, y: 2, dx: 2, dy: 1, z_base: -4 }])!;
  assert.deepEqual(wedge, { xMin: -21, xMax: 80, yMax: 3.5, zMin: -4 });
  assert.deepEqual(blockEdges(-14, 26, wedge).map((v) => Number(v.toFixed(2))), [-26.05, 85.05]);
  assert.deepEqual([0, 20_000, 20_001, 250_000].map(columnStep), [1, 1, 2, 13]);
});

test("abre os arquivos salvos na versão 0.22.0", () => {
  const files = fixture("0.22.0");
  assert.equal(files.length, 14);
  for (const raw of files) {
    const file = parseAnalysisFile(JSON.stringify(raw));
    assert.equal(file.versao_formato, 12);
    assert.deepEqual(JSON.parse(JSON.stringify(file.entradas)), raw.entradas);
    assert.deepEqual(file.limites_busca, raw.limites_busca);
    assert.equal(compareResult(file, file.resultado!), null);
  }
});

test("largura máxima da ruptura: arquivo, notas e relatório", async () => {
  const { entradas, busca } = exemplos.find((e: any) => e.id === 25);
  assert.deepEqual(parseAnalysisFile(save(entradas, busca)).limites_busca, { max_width: 30 });
  const answer = (critical: any) => async () => ({ critical: { fs: 1.4, ...critical }, candidates: [], warnings: [] }) as any;
  const notes = async (critical: any, search: any = {}, slope: any = entradas.slope) =>
    widthNotes(await searchCase({ ...entradas, slope, search: { surface_type: "sphere", ...search } }, answer(critical))).join(" ");
  assert.match(await notes({ surface_type: "sphere", width: 42.9 }), /42\.9 m de largura.*pode ter FS menor/);
  assert.match(await notes({ surface_type: "sphere", width: 42.9, kh_critical: 0.3 }), /pode ter kh crítico menor/);
  assert.equal(await notes({ surface_type: "ellipsoid", width: 20, center_length: 0 }, { max_width: 20 }), "");
  assert.match(await notes({ surface_type: "ellipsoid", width: 75, center_length: 39.14 }, { max_width: 75 }), /trecho central de 39\.1 m.*caso 2D/);
  assert.equal(await notes({ surface_type: "sphere", width: 20 }, {}, cone.slope), ""); // em planta, a busca já compara com o talude reto
  assert.match(assumptions(entradas, true, 30).join(" "), /largura de até 30 m/);
  assert.doesNotMatch(assumptions(entradas, true).join(" "), /largura de até/);
});

test("abre os arquivos salvos na versão 0.23.0", () => {
  const files = fixture("0.23.0");
  assert.equal(files.length, 14);
  for (const raw of files) {
    const file = parseAnalysisFile(JSON.stringify(raw));
    assert.equal(file.versao_formato, 13);
    assert.deepEqual(JSON.parse(JSON.stringify(file.entradas)), raw.entradas);
    assert.deepEqual(file.limites_busca, raw.limites_busca);
    assert.equal(compareResult(file, file.resultado!), null);
  }
});

test("trecho central: arquivo, exemplo e relatório", () => {
  const { entradas, busca } = exemplos.find((e: any) => e.id === 26);
  const file = parseAnalysisFile(save(entradas, busca));
  assert.equal(file.versao_formato, 14);
  assert.equal(file.entradas.surface.center_length, 28.4);
  const sem = { ...entradas, surface: { ...entradas.surface, center_length: 0 } };
  assert.ok(!sameCase(entradas, sem));
  assert.equal(JSON.parse(save(sem)).entradas.surface.center_length, undefined); // zero não vai para o arquivo
  assert.match(Object.fromEntries(inputRows(entradas))["Superfície"], /rz = 14\.62 m; trecho central de 28\.4 m em y/);
  assert.match(Object.fromEntries(inputRows(entradas))["Malha"], /divididas na linha de corte/);
  assert.doesNotMatch(Object.fromEntries(inputRows(sem))["Superfície"], /trecho central/);
  const raw = JSON.parse(save(entradas));
  raw.entradas.surface.center_length = "28";
  assert.throws(() => parseAnalysisFile(JSON.stringify(raw)), /"entradas\.surface\.center_length"/);
});

test("cena: malha da superfície com trecho central", () => {
  const [rx, ry, rz, center] = [10, 8, 10, 30];
  const { vertices, index } = surfaceMesh(rx, ry, rz, center);
  for (const [x, y, z] of vertices) {
    const v = Math.max(0, Math.abs(y) - center / 2) / ry;
    assert.ok(Math.abs((x / rx) ** 2 + v ** 2 + (z / rz) ** 2 - 1) < 1e-9); // todos na superfície do núcleo
  }
  const ys = vertices.map((p) => p[1]);
  assert.ok(Math.abs(Math.max(...ys) - center / 2 - ry) < 0.01 * ry && Math.abs(Math.min(...ys) + center / 2 + ry) < 0.01 * ry);
  assert.ok(Math.max(...index) < vertices.length && index.length % 3 === 0);
  for (let i = 0; i < index.length; i += 3) {
    const y = [0, 1, 2].map((k) => vertices[index[i + k]][1]);
    assert.ok(Math.max(...y) - Math.min(...y) < 3, "sem triângulos que atravessem o trecho central");
  }
});
