import data from "./roteiros.json";
import type {
  BedrockParams,
  GridParams,
  Method,
  PorePressureParams,
  SearchOptions,
  SlopeParams,
  SoilLayer,
  SoilParams,
  SurchargeParams,
  SurfaceParams,
  TensionCrackParams,
} from "../types/geolem";

/** Entradas de um cálculo, no mesmo formato enviado ao núcleo Python. */
export interface CaseInputs {
  slope: SlopeParams;
  soil: SoilParams;
  layers?: SoilLayer[];
  pore_pressure?: PorePressureParams;
  /** Coeficiente sísmico horizontal; ausente ou 0 = sem sismo. */
  kh?: number;
  /** Módulo do coeficiente sísmico vertical: o site calcula nos dois sentidos. */
  kv?: number;
  /** Ângulo do sismo em planta, da descida do talude (-x) para +y [graus]. */
  kh_angle_deg?: number;
  /** Calcula a direção de deslizamento também sem sismo oblíquo. */
  sliding_direction?: boolean;
  /** Pede também o kh crítico, com a relação kv/kh em módulo. */
  critical?: { kv_ratio: number };
  surcharge?: SurchargeParams;
  /** Topo rochoso ou base de camada fraca; ausente = sem limite inferior. */
  bedrock?: BedrockParams;
  /** Ausente = a superfície vai até o terreno. */
  tension_crack?: TensionCrackParams;
  /** Ausente = Bishop simplificado. */
  method?: Method;
  surface: SurfaceParams;
  grid: GridParams;
}

export interface Example {
  id: number;
  titulo: string;
  objetivo: string;
  entradas: CaseInputs;
  /** Opções de busca do roteiro, quando ele depende delas. */
  busca?: SearchOptions;
  gabarito: { fs: number; iterations: number; n_active_columns: number; total_volume: number };
}

// roteiros.json é a fonte única: alimenta o site, os testes e docs/EXEMPLOS_ACADEMICOS.md.
export const EXAMPLES = data.exemplos as Example[];

/** Só o que influencia o FS, para reconhecer se a tela ainda corresponde a um exemplo. */
function fingerprint({ slope, soil, layers, pore_pressure: pore, kh, kv, kh_angle_deg, sliding_direction, surcharge: q, bedrock, tension_crack: crack, method, surface, grid }: CaseInputs): string {
  const { x0, y0, z0 } = surface;
  const staged = pore?.mode === "drawdown_staged";
  const envelope = (s: SoilParams | SoilLayer) => (staged && s.c_r != null ? [s.c_r, s.phi_r_deg] : null);
  return JSON.stringify([
    slope.plan ? [slope.plan.shape, slope.plan.curvature, slope.plan.angle_deg ?? slope.plan.radius] : null,
    slope.profile ?? [slope.height, slope.slope_angle_deg, slope.x_toe, slope.z_base],
    [soil.cohesion, soil.phi_deg, soil.unit_weight, envelope(soil)],
    layers?.map((l) => [l.top_profile ?? l.z_top, l.cohesion, l.phi_deg, l.unit_weight, envelope(l)]) ?? null,
    !pore || pore.mode === "none"
      ? null
      : pore.mode === "ru"
        ? ["ru", pore.ru]
        : pore.mode === "drawdown" || staged
          ? [pore.mode, pore.z_water, pore.z_drawdown, pore.gamma_water]
          : ["piezometric", pore.water_profile ?? pore.z_water, pore.gamma_water],
    [kh || 0, kv || 0, (kh && kh_angle_deg) || 0, sliding_direction ?? false],
    q?.q ? [q.q, q.x_start, q.x_end, q.length != null ? [q.y_center ?? 0, q.length] : null] : null,
    bedrock ? (bedrock.top_profile ?? bedrock.z_top) : null,
    crack ? [crack.depth ?? null, crack.water] : null,
    method ?? "bishop",
    surface.type === "sphere"
      ? [x0, y0, z0, surface.radius]
      : [x0, y0, z0, surface.rx, surface.ry, surface.rz, surface.center_length || 0],
    [grid.nx, grid.ny, grid.refine_border],
  ]);
}

export function findExample(inputs: CaseInputs): Example | undefined {
  const key = fingerprint(inputs);
  return EXAMPLES.find((ex) => fingerprint(ex.entradas) === key);
}
