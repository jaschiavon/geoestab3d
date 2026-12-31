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

const { exemplos } = JSON.parse(readFileSync(new URL("../src/examples/roteiros.json", import.meta.url), "utf8"));
const identification = { titulo: "Título", autor: "Autor", observacoes: "linha 1\nlinha 2" };
const save = (inputs: any, limits = {}, result: any = { fs: 1.5 }) =>
  JSON.stringify(
    buildAnalysisFile({ version: "0.9.0", date: new Date(0), identification, inputs, limits, result })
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
    [edited((f) => (f.versao_formato = 2)), /versão mais nova/],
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
    [edited((f) => (f.entradas.pore_pressure = { mode: "drawdown", gamma_water: 9.81, z_water: 6 })), /z_drawdown/],
    [
      edited((f) => (f.entradas.pore_pressure = { mode: "piezometric", gamma_water: 9.81, water_profile: [[0, 1], [2]] })),
      /ponto 2/,
    ],
    [edited((f) => (f.limites_busca = { x0_min: "a" })), /limites_busca\.x0_min/],
    [edited((f) => (f.resultado = { fs: null })), /resultado\.fs/],
  ];
  for (const [content, message] of cases) assert.throws(() => parseAnalysisFile(content), message);
});

test("avisa quando o FS recalculado difere do salvo", () => {
  const file = parseAnalysisFile(save(exemplos[0].entradas, {}, { fs: 1.2222, fs_antes: 1.7282 }));
  assert.equal(compareResult(file, { fs: 1.22225, fs_antes: 1.7282 }), null);
  assert.match(compareResult(file, { fs: 1.3, fs_antes: 1.7282 })!, /1\.3000.*1\.2222.*0\.9\.0/);
  assert.match(compareResult(file, { fs: 1.2222, fs_antes: 1.8 })!, /antes do rebaixamento/);
  assert.equal(compareResult({ ...file, resultado: null }, { fs: 9 }), null);
});

test("nome do arquivo", () => {
  assert.equal(fileName("Seção A–A: talude nº 3"), "geolem3d-secao-a-a-talude-n-3.json");
  assert.equal(fileName("  "), "geolem3d-analise.json");
});
