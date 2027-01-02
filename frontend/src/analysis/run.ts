import type { CaseInputs } from "../examples";
import type {
  AnalyzeRequest,
  AnalyzeResponse,
  CriticalSeismic,
  DrawdownComparison,
  Method,
  SearchRequest,
  SearchResponse,
  SeismicComparison,
} from "../types/geolem";
import { slopeShape } from "./slope.ts";

type Analyze = (req: AnalyzeRequest) => Promise<AnalyzeResponse>;
type Search = (req: SearchRequest) => Promise<SearchResponse>;

export interface CaseRun {
  /** No sentido de kv que dá o menor FS. */
  result: AnalyzeResponse;
  drawdown: DrawdownComparison | null;
  seismic: SeismicComparison | null;
  critical: CriticalSeismic | null;
}

/** O kv da tela é um módulo: calcula-se com ele para baixo (+) e para cima (−). */
const directions = (kv: number | undefined) => (kv ? [kv, -kv] : [0]);

/** O mais desfavorável: menor kh crítico ou, sem nenhum, o motivo. */
export function governingCritical(options: CriticalSeismic[]): CriticalSeismic | null {
  const found = options.filter((c) => c.kh != null).sort((a, b) => a.kh! - b.kh!);
  if (!found.length) return options[0] ?? null;
  // com Spencer, um dos sentidos de kv pode não ter solução e, ainda assim, ser o mais desfavorável
  const unsolved = options.find((c) => c.kh == null && c.kh_bishop != null && c.kh_bishop < 1);
  if (!unsolved) return found[0];
  const note = `Com kv para ${unsolved.kv_ratio > 0 ? "baixo" : "cima"}, não há kh crítico de Spencer (Bishop: ${unsolved.kh_bishop!.toFixed(4)}). O valor mostrado é só do outro sentido.`;
  return { ...found[0], warnings: [...(found[0].warnings ?? []), note] };
}

/** Calcula o caso e as comparações (antes do rebaixamento, sem sismo, kh crítico), na mesma superfície. */
export async function analyzeCase(inputs: CaseInputs, analyze: Analyze): Promise<CaseRun> {
  const { critical: request, ...base } = inputs;
  const notes: string[] = [];
  /** Com Spencer, uma comparação pode não ter solução; o resultado principal continua valendo. */
  const compare = async <T,>(what: string, calc: () => Promise<T>): Promise<T | null> => {
    try {
      return await calc();
    } catch (err) {
      if (base.method !== "spencer") throw err;
      notes.push(`Sem a comparação ${what}: ${err instanceof Error ? err.message : err}`);
      return null;
    }
  };
  const worst = async (req: CaseInputs, include_didactic: boolean) => {
    const all: Array<{ kv: number; res: AnalyzeResponse }> = [];
    for (const kv of directions(req.kv)) {
      all.push({ kv, res: await analyze({ ...req, kv: kv || undefined, include_didactic }) });
    }
    return { all, min: all.reduce((a, b) => (b.res.fs < a.res.fs ? b : a)) };
  };

  const main = await worst(base, true);
  const result = main.min.res;
  const pore = base.pore_pressure;
  const levels = { z_initial: pore?.z_water ?? 0, z_final: pore?.z_drawdown ?? 0 };
  let drawdown: DrawdownComparison | null = null;
  if (pore?.mode === "drawdown") {
    const before = await compare("com a condição antes do rebaixamento", () =>
      worst({ ...base, pore_pressure: { ...pore, mode: "piezometric", water_profile: null } }, false)
    );
    if (before) drawdown = { ...levels, fs_initial: before.min.res.fs };
  } else if (pore?.mode === "drawdown_staged" && result.stages) {
    drawdown = { ...levels, fs_initial: result.stages.fs_before };
  }

  const still: CaseInputs = { ...base, kh: undefined, kv: undefined, kh_angle_deg: undefined };
  let seismic: SeismicComparison | null = null;
  if (base.kh || base.kv) {
    const fs_static = (await compare("com o caso sem sismo", () => analyze({ ...still, include_didactic: false })))?.fs ?? null;
    seismic = { kh: base.kh ?? 0, kv: main.min.kv, fs_static };
    if (base.kv) {
      seismic.fs_down = main.all[0].res.fs;
      seismic.fs_up = main.all[1].res.fs;
    }
    if (base.kh && base.kh_angle_deg) {
      seismic.angle_deg = base.kh_angle_deg;
      seismic.fs_front = (await worst({ ...base, kh_angle_deg: undefined }, false)).min.res.fs;
    }
  }

  let critical: CriticalSeismic | null = null;
  if (request) {
    const options: CriticalSeismic[] = [];
    for (const kv_ratio of directions(request.kv_ratio)) {
      // o kh crítico não depende do sismo informado e supõe o sismo no sentido da descida. Com Spencer, o
      // pedido leva esse sismo porque o FS sem ele pode não ter solução, e o cálculo pararia ali
      const load = base.method === "spencer" ? { ...base, kv: main.min.kv || undefined } : still;
      const res = await analyze({ ...load, sliding_direction: undefined, critical_kh: true, kv_ratio, include_didactic: false });
      if (res.critical_seismic) options.push(res.critical_seismic);
    }
    critical = governingCritical(options);
  }
  return { result: notes.length ? { ...result, warnings: [...result.warnings, ...notes] } : result, drawdown, seismic, critical };
}

/** Valor minimizado: o kh crítico, se for esse o objetivo, ou o FS. */
export const searchValue = (c: SearchResponse["critical"]) => c.kh_critical ?? c.fs;

/** Busca nos dois sentidos de kv e fica com a mais desfavorável. `kv` e `kv_ratio` são módulos. */
export async function searchCase(req: SearchRequest, search: Search): Promise<SearchResponse> {
  const byKh = req.search.objective === "kh";
  const options: SearchResponse[] = [];
  const errors: unknown[] = [];
  for (const kv of directions(byKh ? req.search.kv_ratio : req.kv)) {
    try {
      const res = await search(
        byKh ? { ...req, search: { ...req.search, kv_ratio: kv } } : { ...req, kv: kv || undefined }
      );
      options.push({ ...res, kv: byKh ? res.critical.kv_critical ?? 0 : kv });
    } catch (err) {
      errors.push(err);
    }
  }
  if (!options.length) throw errors[0];
  const best = options.reduce((a, b) => (searchValue(b.critical) < searchValue(a.critical) ? b : a));
  // com canto ou arco, o talude reto pode ser mais crítico no outro sentido
  const straight = options
    .map((o) => o.straight)
    .reduce((a, b) => (a && b ? (searchValue(b) < searchValue(a) ? b : a) : a ?? b), null);
  const warnings = [...best.warnings];
  if (straight && straight !== best.straight) {
    warnings.push(`O menor ${byKh ? "kh crítico" : "FS"} do talude reto (${searchValue(straight).toFixed(4)}) é com kv no outro sentido.`);
  }
  if (errors.length) {
    warnings.push(`Um dos sentidos de kv não teve resultado: ${errors[0] instanceof Error ? errors[0].message : errors[0]}`);
  }
  return { ...best, straight, warnings, max_width: req.search.max_width, slope: req.slope };
}

/** Notas sobre a largura da cunha: esfera pode não ser a mais crítica, e faixa em que o FS pode ficar alto (D056). */
export function widthNotes({ critical: c, max_width, slope }: SearchResponse): string[] {
  if (c.width == null || !slope || slope.plan) return [];
  const what = c.kh_critical != null ? "kh crítico" : "FS";
  if (max_width == null) {
    return c.surface_type === "sphere"
      ? [`A cunha tem ${c.width.toFixed(1)} m de largura. Uma ruptura mais larga que a esfera pode ter ${what} menor: em talude longo, compare com uma largura máxima maior.`]
      : [];
  }
  const ratio = c.width / slopeShape(slope).height;
  return ratio > 3
    ? [`A cunha tem ${ratio.toFixed(1)}·H de largura. Acima de 3·H, o FS ficou até 7% maior que o publicado (Michalowski e Martel, 2011), contra a segurança. Quanto mais larga a ruptura, mais ela se aproxima do caso 2D, cujo FS é menor.`]
    : [];
}

export const methodName = (method: Method | undefined) => (method === "spencer" ? "Spencer 3D" : "Bishop 3D");

/** Valor de Bishop da mesma superfície, na grandeza da busca; só com Spencer. */
export const bishopValue = (c: SearchResponse["critical"]) => (c.kh_critical != null ? c.kh_bishop : c.fs_bishop);

/** Ex.: "15.5° para +y", a partir do sentido de descida do talude. */
export function directionText(deg: number): string {
  const value = Math.abs(deg).toFixed(1);
  return value === "0.0" ? "0.0° (sentido da descida)" : `${value}° para ${deg > 0 ? "+y" : "−y"}`;
}

/** Ex.: "kh = 0.1 e kv = 0.05 (para cima)". */
export function seismicText(kh: number, kv = 0, digits?: number): string {
  const f = (v: number) => (digits == null ? String(v) : v.toFixed(digits));
  return `kh = ${f(kh)}${kv ? ` e kv = ${f(Math.abs(kv))} (para ${kv > 0 ? "baixo" : "cima"})` : ""}`;
}
