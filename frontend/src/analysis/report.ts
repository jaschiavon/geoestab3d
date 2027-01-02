import type { CaseInputs } from "../examples";
import type {
  UndrainedEnvelope,
  AnalyzeResponse,
  CriticalSeismic,
  DrawdownComparison,
  SearchLimits,
  SearchOptions,
  SearchResponse,
  SeismicComparison,
} from "../types/geolem";
import type { Identification } from "./file";
import { crackDepth } from "./crack.ts";
import { hasProfile, orderLayers } from "./layers.ts";
import { directionText } from "./run.ts";
import { planName, slopeShape } from "./slope.ts";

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
  critical: CriticalSeismic | null;
  /** Só quando a busca foi feita com as entradas atuais. */
  search: SearchResponse | null;
  /** Busca do kh crítico, nas mesmas condições. */
  khSearch: SearchResponse | null;
  limits: SearchOptions;
  /** PNG da cena 3D; null sem WebGL. */
  image: string | null;
}

export type Row = [string, string];

const solo = (c: { cohesion: number; phi_deg: number; unit_weight: number } & UndrainedEnvelope, staged: boolean) =>
  `c' = ${c.cohesion} kPa; φ' = ${c.phi_deg}°; γ = ${c.unit_weight} kN/m³` +
  (staged ? (c.c_r != null ? `; c_R = ${c.c_r} kPa; φ_R = ${c.phi_r_deg}°` : "; solo drenante") : "");

/** Arredonda sem deixar zeros à direita (superfícies vindas da busca têm muitas casas). */
const n = (v: number | null | undefined) => (v == null ? "—" : String(Number(v.toFixed(3))));

const pointsText = (points: Array<[number, number]>) =>
  [...points].sort((a, b) => a[0] - b[0]).map(([x, z]) => `(${x}; ${z})`).join(", ");

export function inputRows(inputs: CaseInputs): Row[] {
  const { slope, soil, layers, pore_pressure: p, kh, kv, kh_angle_deg: angle, sliding_direction: slide, critical, surcharge: q, bedrock, tension_crack: crack, method, surface: s, grid } = inputs;
  const staged = p?.mode === "drawdown_staged";
  const rows: Row[] = [
    slope.profile
      ? ["Talude", `Face por pontos (x; z), em m: ${pointsText(slope.profile)}`]
      : ["Talude", `H = ${slope.height} m; β = ${slope.slope_angle_deg}°; x pé = ${slope.x_toe} m; z base = ${slope.z_base} m`],
  ];
  if (slope.plan) {
    const { shape, curvature, angle_deg, radius } = slope.plan;
    const size =
      shape === "corner"
        ? `de ${angle_deg}°, com vértice da crista em (${n(slopeShape(slope).xCrest)}; 0) m`
        : `com raio da crista de ${radius} m`;
    rows.push([
      "Forma em planta",
      `${shape === "corner" ? "Canto" : "Arco"} ${curvature === "convex" ? "convexo" : "côncavo"} ${size}`,
    ]);
  }
  if (layers?.length) {
    // de cima para baixo
    for (const l of orderLayers(layers)) {
      const top = l.top_profile ? `topo por pontos (x; z), em m: ${pointsText(l.top_profile)}` : `topo em z = ${l.z_top} m`;
      rows.push([`Camada: ${l.name}`, `${top}; ${solo(l, staged)}`]);
    }
  } else {
    rows.push(["Solo", solo(soil, staged)]);
  }

  if (bedrock) {
    rows.push([
      "Limite inferior",
      `Topo rochoso ou base de camada fraca, ${
        bedrock.top_profile ? `por pontos (x; z), em m: ${pointsText(bedrock.top_profile)}` : `horizontal em z = ${bedrock.z_top} m`
      }`,
    ]);
  }

  if (crack) {
    const depth = `${n(crackDepth(crack, soil, layers))} m de profundidade, ${crack.depth != null ? "informada" : "calculada com o solo da crista"}`;
    rows.push([
      "Trinca de tração",
      `Vertical, na crista, com ${depth}; ${crack.water ? `água em ${n(100 * crack.water)}% da profundidade` : "seca"}`,
    ]);
  }

  if (!p || p.mode === "none") rows.push(["Poropressão", "Seco"]);
  else if (p.mode === "ru") rows.push(["Poropressão", `Coeficiente ru = ${p.ru}`]);
  else if (p.mode === "drawdown" || staged) {
    rows.push([
      "Poropressão",
      `Rebaixamento rápido${staged ? " em três estágios" : ""}: nível inicial = ${p.z_water} m; nível final = ${p.z_drawdown} m; γw = ${p.gamma_water} kN/m³`,
    ]);
  } else if (p.water_profile) {
    rows.push(["Poropressão", `Nível d'água por pontos (x; cota), em m: ${pointsText(p.water_profile)}; γw = ${p.gamma_water} kN/m³`]);
  } else {
    rows.push(["Poropressão", `Nível d'água horizontal em z = ${p.z_water} m; γw = ${p.gamma_water} kN/m³`]);
  }

  if (kh || kv) {
    rows.push(["Sismo", `Pseudoestático: kh = ${kh ?? 0}${kv ? `; kv = ${kv}, calculado para baixo e para cima` : ""}${kh && angle ? `; ângulo em planta de ${directionText(angle)}` : ""}`]);
  }
  if (slide || (kh && angle)) rows.push(["Direção de deslizamento", "Calculada com o FS"]);
  if (critical) rows.push(["kh crítico", `Calculado com kv/kh = ${critical.kv_ratio}`]);
  if (q?.q) {
    const inY = q.length != null ? `; comprimento de ${q.length} m, com centro em y = ${q.y_center ?? 0} m` : "";
    rows.push(["Sobrecarga", `q = ${q.q} kPa na crista, de x = ${q.x_start} m a x = ${q.x_end} m${inY}`]);
  }

  const center = `centro (${n(s.x0)}; ${n(s.y0)}; ${n(s.z0)}) m`;
  rows.push([
    "Superfície",
    s.type === "sphere"
      ? `Esfera: ${center}; R = ${n(s.radius)} m`
      : `Elipsoide: ${center}; rx = ${n(s.rx)} m; ry = ${n(s.ry)} m; rz = ${n(s.rz)} m${s.center_length ? `; trecho central de ${n(s.center_length)} m em y` : ""}`,
  ]);
  rows.push(["Método", method === "spencer" ? "Spencer 3D" : "Bishop 3D Simplificado"]);
  rows.push([
    "Malha",
    `${grid.nx} × ${grid.ny}, ${bedrock || crack || s.center_length ? "com colunas divididas na linha de corte" : `${grid.refine_border ? "com" : "sem"} refino de borda`}`,
  ]);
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
export function assumptions(inputs: CaseInputs, searched: boolean, maxWidth?: number): string[] {
  const { layers, pore_pressure: p, kh, kv, kh_angle_deg: angle, sliding_direction: slide, critical, surcharge, bedrock, tension_crack: crack, method, soil, surface } = inputs;
  const { plan } = inputs.slope;
  const oblique = !!kh && !!angle;
  const direction = oblique || !!slide;
  const out = [
    method === "spencer"
      ? "Método de Spencer em 3D, com critério de Mohr-Coulomb em termos de c' e φ' informados: equilíbrio global de forças e de momentos, com a mesma inclinação das forças entre colunas em toda a cunha. O equilíbrio na direção transversal não é verificado."
      : "Método de Bishop 3D Simplificado, com critério de Mohr-Coulomb em termos de c' e φ' informados.",
    plan
      ? `Talude em ${planName(plan)} na planta, com a seção informada perpendicular à face. Superfície centrada no eixo de simetria e deslizamento na direção x.`
      : `Talude de face ${inputs.slope.profile ? "em trechos retos" : "plana"}, com seção constante na direção y, e deslizamento ${direction ? "na direção calculada, a mesma para todas as colunas" : "na direção x"}.`,
    `O FS vale para a superfície de ruptura ${surface.type === "sphere" ? "esférica" : "elipsoidal"} informada; outra superfície pode ter FS menor.`,
    "O FS depende da malha de colunas; convém conferir o resultado com uma malha mais fina.",
  ];
  if (direction) {
    out.push(
      "Direção de deslizamento obtida pelo equilíbrio de momentos em duas direções horizontais. A rotação em torno do eixo vertical não é verificada."
    );
  }
  if (plan) {
    out.push(
      `A ruptura em um trecho reto junto ao ${planName(plan)} não é analisada aqui. ` +
        (searched
          ? "Para comparação, a busca calculou o talude reto de mesma seção."
          : "Este relatório não inclui a comparação com o talude reto de mesma seção, que pode ter FS menor: faça a busca antes de gerá-lo.")
    );
    if (p?.water_profile || p?.mode === "drawdown") {
      out.push("O nível d'água acompanha a forma em planta, como a face do talude.");
    }
  }
  if (method !== "spencer" && surface.type === "ellipsoid" && surface.rx !== surface.rz) {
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
  if (bedrock) {
    out.push(
      "A superfície de ruptura não passa abaixo do limite inferior: no corte, ela o acompanha, com a resistência do solo logo acima. O limite não varia na direção y."
    );
    if (method !== "spencer") out.push(
      "Com limite inferior de até 15° de inclinação, o FS de Bishop fica próximo do de equilíbrio completo; acima disso, tende a ser subestimado. Compare com o método de Spencer."
    );
  }
  if (crack) {
    out.push(
      `Trinca de tração vertical: a superfície de ruptura termina na cota do fundo dela, e o solo além da parede não entra no cálculo. ${
        crack.water ? "A água exerce empuxo hidrostático na parede, sem relação com o nível d'água do talude." : "Trinca sem água."
      }`
    );
    if (crack.depth == null) out.push("Profundidade da trinca: 2c'/(γ·√Ka), com o solo da crista.");
  } else if ((layers?.length ? layers : [soil]).some((s) => s.cohesion > 0)) {
    out.push("Sem trinca de tração: em solo coesivo, uma trinca na crista, principalmente com água, pode reduzir o FS.");
  }
  if (p?.mode === "piezometric" || p?.mode === "drawdown" || p?.mode === "drawdown_staged") {
    out.push("Água acima do terreno tratada como água parada (hidrostática).");
  }
  if (p?.mode === "drawdown") {
    out.push(
      "Rebaixamento rápido em tensões efetivas, sem dissipação de poropressão e com nível inicial horizontal. Não inclui análise não drenada em estágios."
    );
  }
  if (p?.mode === "drawdown_staged") {
    out.push(
      "Rebaixamento rápido em três estágios (Duncan, Wright e Wong, 1990), com níveis horizontais antes e depois. Os solos com c_R e φ_R usam a menor entre a resistência não drenada e a drenada; os demais são tratados como drenantes, com a poropressão do nível final."
    );
  }
  if (kh || kv) {
    out.push(
      `Sismo pseudoestático: ${kh ? "força horizontal kh·W" : "só a componente vertical"}, no centro de gravidade de cada coluna${surcharge?.q ? (kh ? " e kh·Q na sobrecarga" : " e na sobrecarga") : ""}${oblique ? `, a ${directionText(angle!)} do sentido de descida do talude` : kh ? ", no sentido do deslizamento" : ""}. ${kv ? "Força vertical kv·W, com a sobrecarga incluída, nos dois sentidos; vale o menor FS" : "Sem componente vertical"}, sem variação da poropressão e sem perda de resistência do solo.`
    );
    if (p?.mode === "piezometric" || p?.mode === "drawdown") {
      out.push("O sismo age no peso total do solo. A pressão hidrodinâmica da água externa não é considerada.");
    }
  }
  if (critical) {
    out.push(
      `kh crítico: valor que leva a superfície a FS = 1 no método de ${method === "spencer" ? "Spencer" : "Bishop"}${critical.kv_ratio ? ", com o sentido de kv mais desfavorável" : ", sem sismo vertical"}${direction ? ", com o sismo no sentido de descida do talude" : ""}. Não indica o deslocamento do talude.`
    );
  }
  if (surcharge?.q) {
    out.push(
      `Sobrecarga vertical uniforme, com comprimento ${surcharge.length != null ? "finito" : "ilimitado"} na direção y e sem efeito na poropressão.`
    );
    if (surcharge.length != null && (surcharge.y_center ?? 0) !== surface.y0) {
      out.push(
        direction
          ? "Sobrecarga fora do centro da cunha: o desvio da direção de deslizamento é considerado; o giro em planta, não."
          : "Sobrecarga fora do centro da cunha: a tendência de giro em planta não é considerada."
      );
    }
  }
  if (searched) {
    out.push(
      `Busca com o centro na cota da crista ou acima e cunha com espessura mínima de 0,1·H${bedrock ? " (ou menor, se o solo sobre a rocha for mais fino)" : ""}. Os valores são mínimos locais encontrados na faixa pesquisada.`
    );
    if (maxWidth != null && !plan) {
      out.push(
        `Ruptura com largura de até ${maxWidth} m na direção y: a busca usa elipsoides com rx = rz e ry de até rx; se for preciso, um trecho central de seção constante completa a largura. O apoio do solo ou da estrutura além dela não é verificado.`
      );
    }
  }
  return out;
}
