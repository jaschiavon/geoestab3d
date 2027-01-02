import type { CaseInputs } from "../examples";
import type {
  BedrockParams,
  Method,
  PlanShape,
  PorePressureParams,
  SearchOptions,
  SlopeParams,
  SoilLayer,
  SoilParams,
  SurchargeParams,
  SurfaceParams,
  TensionCrackParams,
} from "../types/geolem";

/** Arquivo JSON da análise: guarda as entradas; os resultados são recalculados ao abrir. */
export const FILE_FORMAT = "geolem3d-analise";
// 1: até a 0.9.0. 2 (0.10.0): acrescenta "kh", "surcharge" e "fs_sem_sismo", todos opcionais.
// 3 (0.11.0): a camada pode ter "top_profile" no lugar de "z_top".
// 4 (0.12.0): a sobrecarga pode ter "y_center" e "length"; "limites_busca" pode ter "try_ry_ratios".
// 5: o talude pode ter só "profile"; modo "drawdown_staged", com "c_r" e "phi_r_deg" nos solos.
// 6 (0.14.0): o talude pode ter "plan", com a forma em planta.
// 7 (0.15.0): "kv" (módulo), "critical" e "kh_critico", todos opcionais.
// 8 (0.17.0): "bedrock", o limite inferior da superfície, opcional.
// 9 (0.18.0): "tension_crack", a trinca de tração na crista, opcional.
// 10 (0.19.0): "kh_angle_deg" e "sliding_direction", do sismo oblíquo e da direção de deslizamento, opcionais.
// 11 (0.20.0): "method", o método de cálculo, opcional (ausente = Bishop), e "fs_bishop".
// 12 (0.21.0): "kh_critico" segue o método escolhido (antes, sempre Bishop); "kh_bishop", opcional.
// 13 (0.23.0): "limites_busca" pode ter "max_width", a largura máxima da ruptura.
// 14 (0.24.0): a superfície elipsoidal pode ter "center_length", o trecho central de seção constante.
export const FILE_VERSION = 14;
export const MAX_FILE_BYTES = 1_000_000;

// Protege o navegador de um arquivo que pediria um cálculo longo demais.
const MAX_GRID = 500;
const MAX_ITEMS = 200;

export interface Identification {
  titulo: string;
  autor: string;
  observacoes: string;
}

export interface SavedResult {
  fs: number;
  /** FS antes do rebaixamento rápido, quando houver. */
  fs_antes?: number;
  /** FS sem o sismo, quando houver kh. */
  fs_sem_sismo?: number;
  /** kh que leva a superfície a FS = 1, quando pedido e se existir. */
  kh_critico?: number;
  /** FS de Bishop da mesma superfície, no método de Spencer. */
  fs_bishop?: number;
  /** kh crítico de Bishop da mesma superfície, no método de Spencer. */
  kh_bishop?: number;
}

export interface AnalysisFile {
  formato: typeof FILE_FORMAT;
  versao_formato: number;
  versao_programa: string;
  salvo_em: string;
  identificacao: Identification;
  entradas: CaseInputs;
  limites_busca: SearchOptions;
  /** null quando as entradas não tinham sido calculadas ao salvar. */
  resultado: SavedResult | null;
}

export const LIMIT_KEYS = ["x0_min", "x0_max", "z0_min", "z0_max", "z_low_min", "z_low_max"] as const;

/** Mantém só os campos em uso, em ordem fixa. */
export function normalizeCase({
  slope,
  soil,
  layers,
  pore_pressure: pore,
  kh,
  kv,
  kh_angle_deg,
  sliding_direction,
  critical,
  surcharge,
  bedrock,
  tension_crack: crack,
  method,
  surface,
  grid,
}: CaseInputs): CaseInputs {
  // a envoltória não drenada só entra no cálculo em três estágios
  const staged = pore?.mode === "drawdown_staged";
  const soilOf = (s: SoilParams): SoilParams => ({
    cohesion: s.cohesion,
    phi_deg: s.phi_deg,
    unit_weight: s.unit_weight,
    ...(staged && s.c_r != null && { c_r: s.c_r }),
    ...(staged && s.phi_r_deg != null && { phi_r_deg: s.phi_r_deg }),
  });
  const out: CaseInputs = {
    slope: normalizeSlope(slope),
    // com camadas, este solo não entra no cálculo; fica guardado para quando elas forem desligadas
    soil: soilOf(soil),
    surface: normalizeSurface(surface),
    grid: {
      nx: grid.nx,
      ny: grid.ny,
      refine_border: grid.refine_border,
      refine_subdiv: grid.refine_subdiv,
    },
  };
  if (layers) {
    out.layers = layers.map((l) => ({
      name: l.name,
      ...(l.top_profile ? { top_profile: l.top_profile } : { z_top: l.z_top }),
      ...soilOf(l),
    }));
  }
  if (pore && pore.mode !== "none") out.pore_pressure = normalizePore(pore);
  if (kh) out.kh = kh;
  if (kv) out.kv = kv;
  if (kh && kh_angle_deg) out.kh_angle_deg = kh_angle_deg; // sem kh, o ângulo não tem efeito
  if (sliding_direction) out.sliding_direction = true;
  if (critical) out.critical = { kv_ratio: critical.kv_ratio };
  if (surcharge?.q) {
    const { q, x_start, x_end, y_center, length } = surcharge;
    out.surcharge = { q, x_start, x_end, ...(length != null && { y_center: y_center ?? 0, length }) };
  }
  if (bedrock) out.bedrock = bedrock.top_profile ? { top_profile: bedrock.top_profile } : { z_top: bedrock.z_top };
  if (crack) out.tension_crack = { ...(crack.depth != null && { depth: crack.depth }), water: crack.water };
  if (method === "spencer") out.method = method;
  return out;
}

function normalizeSlope({ height, slope_angle_deg, x_toe, z_base, profile, plan }: SlopeParams): SlopeParams {
  return {
    ...(profile ? { profile } : { height, slope_angle_deg, x_toe, z_base }),
    ...(plan && { plan: normalizePlan(plan) }),
  };
}

function normalizePlan({ shape, curvature, angle_deg, radius }: PlanShape): PlanShape {
  return shape === "corner" ? { shape, curvature, angle_deg } : { shape, curvature, radius };
}

function normalizeSurface({ type, x0, y0, z0, radius, rx, ry, rz, center_length }: SurfaceParams): SurfaceParams {
  return type === "sphere"
    ? { type, x0, y0, z0, radius }
    : { type, x0, y0, z0, rx, ry, rz, ...(center_length && { center_length }) };
}

function normalizePore(p: PorePressureParams): PorePressureParams {
  const base = { mode: p.mode, gamma_water: p.gamma_water };
  if (p.mode === "ru") return { ...base, ru: p.ru };
  if (p.mode === "drawdown" || p.mode === "drawdown_staged") return { ...base, z_water: p.z_water, z_drawdown: p.z_drawdown };
  return p.water_profile ? { ...base, water_profile: p.water_profile } : { ...base, z_water: p.z_water };
}

export function sameCase(a: CaseInputs, b: CaseInputs): boolean {
  return JSON.stringify(normalizeCase(a)) === JSON.stringify(normalizeCase(b));
}

export function buildAnalysisFile(data: {
  version: string;
  date: Date;
  identification: Identification;
  inputs: CaseInputs;
  limits: SearchOptions;
  result: SavedResult | null;
}): AnalysisFile {
  return {
    formato: FILE_FORMAT,
    versao_formato: FILE_VERSION,
    versao_programa: data.version,
    salvo_em: data.date.toISOString(),
    identificacao: data.identification,
    entradas: normalizeCase(data.inputs),
    limites_busca: data.limits,
    resultado: data.result,
  };
}

/** Nome de arquivo sem acentos nem caracteres especiais. */
export function fileName(title: string): string {
  const slug = title
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 60)
    .replace(/-+$/, "");
  return `geolem3d-${slug || "analise"}.json`;
}

type Dict = Record<string, unknown>;

function dict(value: unknown, path: string): Dict {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new Error(`Arquivo inválido: falta o bloco "${path}" ou ele não é um objeto.`);
  }
  return value as Dict;
}

function num(obj: Dict, key: string, path: string): number {
  const v = obj[key];
  if (typeof v !== "number" || !Number.isFinite(v)) {
    throw new Error(`Arquivo inválido: "${path}.${key}" deve ser um número.`);
  }
  return v;
}

function int(obj: Dict, key: string, path: string, max: number): number {
  const v = num(obj, key, path);
  if (!Number.isInteger(v) || v < 2 || v > max) {
    throw new Error(`Arquivo inválido: "${path}.${key}" deve ser um inteiro de 2 a ${max}.`);
  }
  return v;
}

function oneOf<T extends string>(obj: Dict, key: string, path: string, options: readonly T[]): T {
  const v = obj[key];
  if (!options.includes(v as T)) {
    throw new Error(`Arquivo inválido: "${path}.${key}" deve ser ${options.map((o) => `"${o}"`).join(" ou ")}.`);
  }
  return v as T;
}

function list(value: unknown, path: string, min: number): unknown[] {
  if (!Array.isArray(value) || value.length < min || value.length > MAX_ITEMS) {
    throw new Error(`Arquivo inválido: "${path}" deve ser uma lista com ${min} a ${MAX_ITEMS} itens.`);
  }
  return value;
}

function points(value: unknown, path: string): Array<[number, number]> {
  return list(value, path, 2).map((pt, i) => {
    if (!Array.isArray(pt) || pt.length !== 2 || !pt.every((v) => typeof v === "number" && Number.isFinite(v))) {
      throw new Error(`Arquivo inválido: o ponto ${i + 1} de "${path}" deve ter x e cota.`);
    }
    return [pt[0], pt[1]];
  });
}

const text = (v: unknown, max: number) => (typeof v === "string" ? v.slice(0, max) : "");

function parseSoil(obj: Dict, path: string): SoilParams {
  return {
    cohesion: num(obj, "cohesion", path),
    phi_deg: num(obj, "phi_deg", path),
    unit_weight: num(obj, "unit_weight", path),
    // os dois ou nenhum
    ...((obj.c_r != null || obj.phi_r_deg != null) && {
      c_r: num(obj, "c_r", path),
      phi_r_deg: num(obj, "phi_r_deg", path),
    }),
  };
}

function parsePore(value: unknown): PorePressureParams | undefined {
  if (value == null) return undefined;
  const path = "entradas.pore_pressure";
  const p = dict(value, path);
  const mode = oneOf(p, "mode", path, ["none", "ru", "piezometric", "drawdown", "drawdown_staged"]);
  if (mode === "none") return undefined;
  const pore: PorePressureParams = { mode, gamma_water: num(p, "gamma_water", path) };
  if (mode === "ru") {
    pore.ru = num(p, "ru", path);
  } else if (mode === "drawdown" || mode === "drawdown_staged") {
    pore.z_water = num(p, "z_water", path);
    pore.z_drawdown = num(p, "z_drawdown", path);
  } else if (p.water_profile != null) {
    pore.water_profile = points(p.water_profile, `${path}.water_profile`);
  } else {
    pore.z_water = num(p, "z_water", path);
  }
  return pore;
}

function parsePlan(value: unknown): { plan?: PlanShape } {
  if (value == null) return {};
  const path = "entradas.slope.plan";
  const p = dict(value, path);
  const shape = oneOf(p, "shape", path, ["corner", "arc"]);
  const curvature = oneOf(p, "curvature", path, ["convex", "concave"]);
  return {
    plan:
      shape === "corner"
        ? { shape, curvature, angle_deg: num(p, "angle_deg", path) }
        : { shape, curvature, radius: num(p, "radius", path) },
  };
}

function parseSurcharge(value: unknown): SurchargeParams | undefined {
  if (value == null) return undefined;
  const path = "entradas.surcharge";
  const s = dict(value, path);
  return {
    q: num(s, "q", path),
    x_start: num(s, "x_start", path),
    x_end: num(s, "x_end", path),
    ...(s.length != null && { y_center: num(s, "y_center", path), length: num(s, "length", path) }),
  };
}

function parseBedrock(value: unknown): BedrockParams | undefined {
  if (value == null) return undefined;
  const path = "entradas.bedrock";
  const b = dict(value, path);
  return b.top_profile != null ? { top_profile: points(b.top_profile, `${path}.top_profile`) } : { z_top: num(b, "z_top", path) };
}

function parseCrack(value: unknown): TensionCrackParams | undefined {
  if (value == null) return undefined;
  const path = "entradas.tension_crack";
  const c = dict(value, path);
  return { ...(c.depth != null && { depth: num(c, "depth", path) }), water: num(c, "water", path) };
}

/** Módulo do sismo vertical: o sentido não é guardado, porque o site calcula os dois. */
function parseKv(value: unknown, path: string): number | undefined {
  if (value == null) return undefined;
  if (typeof value !== "number" || !Number.isFinite(value) || value < 0) {
    throw new Error(`Arquivo inválido: "${path}" deve ser um número maior ou igual a zero.`);
  }
  return value;
}

function parseCase(value: unknown): CaseInputs {
  const e = dict(value, "entradas");
  const slope = dict(e.slope, "entradas.slope");
  const s = dict(e.surface, "entradas.surface");
  const g = dict(e.grid, "entradas.grid");
  const sp = "entradas.surface";
  const type = oneOf(s, "type", sp, ["sphere", "ellipsoid"]);
  if (typeof g.refine_border !== "boolean") {
    throw new Error('Arquivo inválido: "entradas.grid.refine_border" deve ser true ou false.');
  }
  if (e.sliding_direction != null && typeof e.sliding_direction !== "boolean") {
    throw new Error('Arquivo inválido: "entradas.sliding_direction" deve ser true ou false.');
  }
  const layers =
    e.layers == null
      ? undefined
      : list(e.layers, "entradas.layers", 1).map((item, i): SoilLayer => {
          const path = `entradas.layers[${i + 1}]`;
          const l = dict(item, path);
          const top =
            l.top_profile != null
              ? { top_profile: points(l.top_profile, `${path}.top_profile`) }
              : { z_top: num(l, "z_top", path) };
          return { name: text(l.name, 100), ...top, ...parseSoil(l, path) };
        });
  return normalizeCase({
    slope: {
      ...parsePlan(slope.plan),
      ...(slope.profile != null
        ? { profile: points(slope.profile, "entradas.slope.profile") }
        : {
            height: num(slope, "height", "entradas.slope"),
            slope_angle_deg: num(slope, "slope_angle_deg", "entradas.slope"),
            x_toe: num(slope, "x_toe", "entradas.slope"),
            z_base: num(slope, "z_base", "entradas.slope"),
          }),
    },
    soil: parseSoil(dict(e.soil, "entradas.soil"), "entradas.soil"),
    layers,
    pore_pressure: parsePore(e.pore_pressure),
    kh: e.kh == null ? undefined : num(e, "kh", "entradas"),
    kv: parseKv(e.kv, "entradas.kv"),
    kh_angle_deg: e.kh_angle_deg == null ? undefined : num(e, "kh_angle_deg", "entradas"),
    sliding_direction: e.sliding_direction ?? undefined,
    critical:
      e.critical == null
        ? undefined
        : { kv_ratio: parseKv(dict(e.critical, "entradas.critical").kv_ratio, "entradas.critical.kv_ratio") ?? 0 },
    surcharge: parseSurcharge(e.surcharge),
    bedrock: parseBedrock(e.bedrock),
    tension_crack: parseCrack(e.tension_crack),
    method: e.method == null ? undefined : oneOf<Method>(e, "method", "entradas", ["bishop", "spencer"]),
    surface: {
      type,
      x0: num(s, "x0", sp),
      y0: num(s, "y0", sp),
      z0: num(s, "z0", sp),
      ...(type === "sphere"
        ? { radius: num(s, "radius", sp) }
        : {
            rx: num(s, "rx", sp),
            ry: num(s, "ry", sp),
            rz: num(s, "rz", sp),
            ...(s.center_length != null && { center_length: num(s, "center_length", sp) }),
          }),
    },
    grid: {
      nx: int(g, "nx", "entradas.grid", MAX_GRID),
      ny: int(g, "ny", "entradas.grid", MAX_GRID),
      refine_border: g.refine_border,
      refine_subdiv: int(g, "refine_subdiv", "entradas.grid", 10),
    },
  });
}

/**
 * Confere a estrutura do arquivo. Os limites físicos (ex.: altura positiva) ficam com o núcleo
 * Python, que já mostra a mensagem ao recalcular.
 */
export function parseAnalysisFile(content: string): AnalysisFile {
  let raw: unknown;
  try {
    raw = JSON.parse(content.replace(/^\uFEFF/, ""));
  } catch {
    throw new Error("O arquivo não é um JSON válido.");
  }
  if (typeof raw !== "object" || raw === null || (raw as Dict).formato !== FILE_FORMAT) {
    throw new Error("Este arquivo não é uma análise do GeoLEM3D.");
  }
  const file = raw as Dict;
  const version = file.versao_formato;
  if (typeof version !== "number" || !Number.isInteger(version) || version < 1) {
    throw new Error('Arquivo inválido: "versao_formato" deve ser um inteiro positivo.');
  }
  if (version > FILE_VERSION) {
    throw new Error("O arquivo foi salvo em uma versão mais nova do GeoLEM3D. Recarregue a página e tente de novo.");
  }

  const id = file.identificacao == null ? {} : dict(file.identificacao, "identificacao");
  const rawLimits = file.limites_busca == null ? {} : dict(file.limites_busca, "limites_busca");
  const limits: SearchOptions = {};
  for (const key of LIMIT_KEYS) {
    if (rawLimits[key] != null) limits[key] = num(rawLimits, key, "limites_busca");
  }
  if (rawLimits.try_ry_ratios != null) {
    if (typeof rawLimits.try_ry_ratios !== "boolean") {
      throw new Error('Arquivo inválido: "limites_busca.try_ry_ratios" deve ser true ou false.');
    }
    if (rawLimits.try_ry_ratios) limits.try_ry_ratios = true;
  }
  if (rawLimits.max_width != null) {
    limits.max_width = num(rawLimits, "max_width", "limites_busca");
    if (limits.max_width <= 0) throw new Error('Arquivo inválido: "limites_busca.max_width" deve ser maior que zero.');
  }
  let result: SavedResult | null = null;
  if (file.resultado != null) {
    const r = dict(file.resultado, "resultado");
    result = { fs: num(r, "fs", "resultado") };
    if (r.fs_antes != null) result.fs_antes = num(r, "fs_antes", "resultado");
    if (r.fs_sem_sismo != null) result.fs_sem_sismo = num(r, "fs_sem_sismo", "resultado");
    if (r.kh_critico != null) result.kh_critico = num(r, "kh_critico", "resultado");
    if (r.fs_bishop != null) result.fs_bishop = num(r, "fs_bishop", "resultado");
    if (r.kh_bishop != null) result.kh_bishop = num(r, "kh_bishop", "resultado");
  }
  return {
    formato: FILE_FORMAT,
    versao_formato: version,
    versao_programa: text(file.versao_programa, 20) || "desconhecida",
    salvo_em: text(file.salvo_em, 40),
    identificacao: {
      titulo: text(id.titulo, 200),
      autor: text(id.autor, 200),
      observacoes: text(id.observacoes, 5000),
    },
    entradas: parseCase(file.entradas),
    limites_busca: limits,
    resultado: result,
  };
}

/** Aviso quando o FS recalculado não é o que estava no arquivo; null se conferir. */
export function compareResult(
  saved: AnalysisFile,
  now: SavedResult
): string | null {
  if (!saved.resultado) return null;
  // até o formato 11, o kh crítico era sempre o de Bishop
  const oldKh = saved.versao_formato < 12 && saved.entradas.method === "spencer" ? saved.resultado.kh_critico : undefined;
  const pairs: Array<[string, number | undefined, number | undefined]> = [
    ["FS", saved.resultado.fs, now.fs],
    ["FS antes do rebaixamento", saved.resultado.fs_antes, now.fs_antes],
    ["FS sem sismo", saved.resultado.fs_sem_sismo, now.fs_sem_sismo],
    ["kh crítico", oldKh == null ? saved.resultado.kh_critico : undefined, now.kh_critico],
    ["kh crítico de Bishop", oldKh ?? saved.resultado.kh_bishop, now.kh_bishop],
    ["FS de Bishop", saved.resultado.fs_bishop, now.fs_bishop],
  ];
  const diffs = pairs
    .filter(([, a, b]) => a != null && b != null && Math.abs(a - b) > 1e-4)
    .map(([label, a, b]) => `${label} recalculado (${b!.toFixed(4)}) difere do salvo (${a!.toFixed(4)})`);
  const moved =
    oldKh == null
      ? ""
      : `O kh crítico salvo (${oldKh.toFixed(4)}) é de Bishop. Desde a versão 0.21.0, ele segue o método da análise: por Spencer, ${now.kh_critico == null ? "não há valor para esta superfície" : `é ${now.kh_critico.toFixed(4)}`}.`;
  if (!diffs.length) return moved || null;
  const [major, minor] = saved.versao_programa.split(".").map(Number);
  const cause = major === 0 && minor < 16
    ? " Desde a versão 0.16.0, o FS 3D considera o braço de momento de cada seção e é um pouco menor."
    : "";
  return `${diffs.join("; ")}. O arquivo foi salvo na versão ${saved.versao_programa} ou foi editado.${cause}${moved && ` ${moved}`}`;
}
