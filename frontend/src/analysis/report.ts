import type { CaseInputs } from "../examples";
import type {
  AnalyzeResponse,
  DrawdownComparison,
  SearchLimits,
  SearchOptions,
  SearchResponse,
  SeismicComparison,
} from "../types/geolem";
import type { Identification } from "./file";
import { hasProfile, orderLayers } from "./layers.ts";

/** Cópia congelada da análise no momento em que o relatório foi pedido. */
export interface ReportData {
  version: string;
  date: Date;
  identification: Identification;
  /** Título do exemplo acadêmico, quando as entradas correspondem a um. */
  exampleTitle?: string;
  inputs: CaseInputs;
  result: AnalyzeResponse;
  drawdown: DrawdownComparison | null;
  seismic: SeismicComparison | null;
  /** Só quando a busca foi feita com as entradas atuais. */
  search: SearchResponse | null;
  limits: SearchOptions;
  /** PNG da cena 3D; null sem WebGL. */
  image: string | null;
}

export type Row = [string, string];

const solo = (c: { cohesion: number; phi_deg: number; unit_weight: number }) =>
  `c' = ${c.cohesion} kPa; φ' = ${c.phi_deg}°; γ = ${c.unit_weight} kN/m³`;

/** Arredonda sem deixar zeros à direita (superfícies vindas da busca têm muitas casas). */
const n = (v: number | null | undefined) => (v == null ? "—" : String(Number(v.toFixed(3))));

const pointsText = (points: Array<[number, number]>) =>
  [...points].sort((a, b) => a[0] - b[0]).map(([x, z]) => `(${x}; ${z})`).join(", ");

export function inputRows(inputs: CaseInputs): Row[] {
  const { slope, soil, layers, pore_pressure: p, kh, surcharge: q, surface: s, grid } = inputs;
  const rows: Row[] = [
    ["Talude", `H = ${slope.height} m; β = ${slope.slope_angle_deg}°; x pé = ${slope.x_toe} m; z base = ${slope.z_base} m`],
  ];
  if (layers?.length) {
    // de cima para baixo
    for (const l of orderLayers(layers)) {
      const top = l.top_profile ? `topo por pontos (x; z), em m: ${pointsText(l.top_profile)}` : `topo em z = ${l.z_top} m`;
      rows.push([`Camada: ${l.name}`, `${top}; ${solo(l)}`]);
    }
  } else {
    rows.push(["Solo", solo(soil)]);
  }

  if (!p || p.mode === "none") rows.push(["Poropressão", "Seco"]);
  else if (p.mode === "ru") rows.push(["Poropressão", `Coeficiente ru = ${p.ru}`]);
  else if (p.mode === "drawdown") {
    rows.push([
      "Poropressão",
      `Rebaixamento rápido: nível inicial = ${p.z_water} m; nível final = ${p.z_drawdown} m; γw = ${p.gamma_water} kN/m³`,
    ]);
  } else if (p.water_profile) {
    rows.push(["Poropressão", `Nível d'água por pontos (x; cota), em m: ${pointsText(p.water_profile)}; γw = ${p.gamma_water} kN/m³`]);
  } else {
    rows.push(["Poropressão", `Nível d'água horizontal em z = ${p.z_water} m; γw = ${p.gamma_water} kN/m³`]);
  }

  if (kh) rows.push(["Sismo", `Pseudoestático: kh = ${kh}`]);
  if (q?.q) {
    const inY = q.length != null ? `; comprimento de ${q.length} m, com centro em y = ${q.y_center ?? 0} m` : "";
    rows.push(["Sobrecarga", `q = ${q.q} kPa na crista, de x = ${q.x_start} m a x = ${q.x_end} m${inY}`]);
  }

  const center = `centro (${n(s.x0)}; ${n(s.y0)}; ${n(s.z0)}) m`;
  rows.push([
    "Superfície",
    s.type === "sphere"
      ? `Esfera: ${center}; R = ${n(s.radius)} m`
      : `Elipsoide: ${center}; rx = ${n(s.rx)} m; ry = ${n(s.ry)} m; rz = ${n(s.rz)} m`,
  ]);
  rows.push(["Malha", `${grid.nx} × ${grid.ny}, ${grid.refine_border ? "com" : "sem"} refino de borda`]);
  return rows;
}

const LIMITS: Array<[string, keyof SearchLimits, keyof SearchLimits]> = [
  ["x0", "x0_min", "x0_max"],
  ["z0", "z0_min", "z0_max"],
  ["cota mais baixa", "z_low_min", "z_low_max"],
];

/** Limites que o usuário informou na busca; vazio se todos foram automáticos. */
export function limitsText(limits: SearchLimits): string {
  return LIMITS.flatMap(([label, lo, hi]) => {
    const parts = [
      limits[lo] != null ? `mín. ${limits[lo]} m` : "",
      limits[hi] != null ? `máx. ${limits[hi]} m` : "",
    ].filter(Boolean);
    return parts.length ? [`${label}: ${parts.join(", ")}`] : [];
  }).join("; ");
}

/** Hipóteses e limitações que se aplicam a esta análise (ver docs/DECISOES.md e ESTADO.md). */
export function assumptions(inputs: CaseInputs, searched: boolean): string[] {
  const { layers, pore_pressure: p, kh, surcharge, surface } = inputs;
  const out = [
    "Método de Bishop 3D Simplificado, com critério de Mohr-Coulomb em termos de c' e φ' informados.",
    "Talude de face plana, com seção constante na direção y, e deslizamento na direção x.",
    `O FS vale para a superfície de ruptura ${surface.type === "sphere" ? "esférica" : "elipsoidal"} informada; outra superfície pode ter FS menor.`,
    "O FS depende da malha de colunas; convém conferir o resultado com uma malha mais fina.",
  ];
  if (surface.type === "ellipsoid" && surface.rx !== surface.rz) {
    out.push("Elipsoide com rx ≠ rz: o braço do momento motor e o do empuxo da água externa são aproximados.");
  }
  if (layers?.length) {
    out.push(
      hasProfile(layers)
        ? "Topos das camadas em trechos retos, constantes na direção y. Onde duas camadas se cruzam, prevalece a de cima."
        : "Camadas horizontais.",
      "A primeira camada vai até o terreno. A resistência é a da camada em que está a base de cada coluna."
    );
  }
  if (p?.mode === "piezometric" || p?.mode === "drawdown") {
    out.push("Água acima do terreno tratada como água parada (hidrostática).");
  }
  if (p?.mode === "drawdown") {
    out.push(
      "Rebaixamento rápido em tensões efetivas, sem dissipação de poropressão e com nível inicial horizontal. Não inclui análise não drenada em estágios."
    );
  }
  if (kh) {
    out.push(
      `Sismo pseudoestático: força horizontal kh·W no centro de gravidade de cada coluna${surcharge?.q ? " e kh·Q na sobrecarga" : ""}, no sentido do deslizamento. Sem componente vertical, sem variação da poropressão e sem perda de resistência do solo.`
    );
    if (p?.mode === "piezometric" || p?.mode === "drawdown") {
      out.push("O sismo age no peso total do solo. A pressão hidrodinâmica da água externa não é considerada.");
    }
  }
  if (surcharge?.q) {
    out.push(
      `Sobrecarga vertical uniforme, com comprimento ${surcharge.length != null ? "finito" : "ilimitado"} na direção y e sem efeito na poropressão.`
    );
    if (surcharge.length != null && (surcharge.y_center ?? 0) !== surface.y0) {
      out.push("Sobrecarga fora do centro da cunha: a tendência de giro em planta não é considerada.");
    }
  }
  if (searched) {
    out.push(
      "Busca com o centro na cota da crista ou acima e cunha com espessura mínima de 0,1·H. Os valores são mínimos locais encontrados na faixa pesquisada."
    );
  }
  return out;
}
