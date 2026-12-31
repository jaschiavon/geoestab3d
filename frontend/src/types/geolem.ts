export interface SlopeParams {
  height: number;
  slope_angle_deg: number;
  x_toe: number;
  z_base: number;
}

export interface SoilParams {
  cohesion: number;
  phi_deg: number;
  unit_weight: number;
}

export interface SoilLayer {
  name: string;
  /** Cota do topo, se horizontal. */
  z_top?: number | null;
  /** Topo por pontos (x, z); tem prioridade sobre z_top. */
  top_profile?: Array<[number, number]> | null;
  cohesion: number;
  phi_deg: number;
  unit_weight: number;
}

export type PorePressureMode = "none" | "ru" | "piezometric" | "drawdown";

export interface PorePressureParams {
  mode: PorePressureMode;
  /** Usado só no modo "ru". */
  ru?: number;
  /** Cota do nível d'água; em "drawdown", antes do rebaixamento. */
  z_water?: number | null;
  /** Cota do nível d'água depois do rebaixamento rápido (modo "drawdown"). */
  z_drawdown?: number | null;
  /** Perfil livre (x, cota) no modo "piezometric"; tem prioridade sobre z_water. */
  water_profile?: Array<[number, number]> | null;
  gamma_water: number;
}

/** Sobrecarga vertical uniforme na crista: faixa ilimitada em y ou, com `length`, um retângulo. */
export interface SurchargeParams {
  /** [kPa] */
  q: number;
  x_start: number;
  x_end: number;
  /** Centro em y [m]; só vale com `length`. */
  y_center?: number;
  /** Comprimento em y [m]; ausente = ilimitado. */
  length?: number;
}

export interface GridParams {
  nx: number;
  ny: number;
  refine_border: boolean;
  refine_subdiv: number;
}

export type SurfaceType = "sphere" | "ellipsoid";

export interface SurfaceParams {
  type: SurfaceType;
  x0: number;
  y0: number;
  z0: number;
  radius?: number;
  rx?: number;
  ry?: number;
  rz?: number;
}

export interface AnalyzeRequest {
  slope: SlopeParams;
  soil: SoilParams;
  surface: SurfaceParams;
  grid: GridParams;
  layers?: SoilLayer[];
  pore_pressure?: PorePressureParams;
  /** Coeficiente sísmico horizontal. */
  kh?: number;
  surcharge?: SurchargeParams;
  include_didactic: boolean;
  fs_init?: number;
  tol?: number;
  max_iter?: number;
  m_alpha_min?: number;
  damping?: number;
  auto_damping?: boolean;
}

export interface IterationRecord {
  iteration: number;
  fs_prev: number;
  fs_new: number;
  delta_fs: number;
  resisting_sum: number;
  driving_sum: number;
  min_m_alpha: number;
  damping_used: number;
}

export interface DidacticColumn {
  i?: number;
  j?: number;
  dx?: number;
  dy?: number;
  x: number;
  y: number;
  z_top?: number;
  z_base?: number;
  height?: number;
  area_plan?: number;
  cos_theta?: number;
  area_base?: number;
  volume?: number;
  weight: number;
  alpha_x?: number;
  alpha_y?: number;
  alpha_x_deg?: number;
  alpha_y_deg?: number;
  pore_pressure?: number;
  water_load?: number;
  water_resisting?: number;
  surcharge_load?: number;
  seismic_driving?: number;
  /** Só vem preenchida na análise com sismo. */
  z_cg?: number | null;
  u?: number;
  cohesion?: number;
  phi_deg?: number;
  layer_name?: string;
  m_alpha?: number;
  resisting_term?: number;
  driving_term?: number;
  /** Nome da parcela resistente no payload do núcleo Python. */
  shear_resistance?: number;
}

export interface DidacticPayload {
  method?: string;
  equations?: Record<string, string>;
  summary?: Record<string, number | string>;
  columns: DidacticColumn[];
}

export interface AnalyzeResponse {
  fs: number;
  converged: boolean;
  status: string;
  surface_type: string;
  iterations: number;
  total_volume: number;
  total_weight: number;
  n_active_columns: number;
  oscillation_detected: boolean;
  warnings: string[];
  history: IterationRecord[];
  didactic?: DidacticPayload | null;
}

/** Condição antes do rebaixamento, para a mesma superfície e malha do resultado. */
export interface DrawdownComparison {
  z_initial: number;
  z_final: number;
  fs_initial: number;
}

/** FS sem o sismo, para a mesma superfície e malha do resultado. */
export interface SeismicComparison {
  kh: number;
  fs_static: number;
}

/** Limites opcionais da busca; os omitidos são calculados pela geometria do talude. */
export interface SearchLimits {
  x0_min?: number;
  x0_max?: number;
  z0_min?: number;
  z0_max?: number;
  /** Cota do ponto mais baixo da superfície (ex.: topo rochoso). */
  z_low_min?: number;
  z_low_max?: number;
}

export interface SearchOptions extends SearchLimits {
  /** Testa ry/rx = 0,5, 1, 1,5, 2 e 4 (RY_RATIOS, no núcleo); só com elipsoide. */
  try_ry_ratios?: boolean;
}

export interface SearchRequest {
  slope: SlopeParams;
  soil: SoilParams;
  search: SearchOptions & {
    surface_type: SurfaceType;
    ry_ratio?: number;
    rz_ratio?: number;
    y0?: number;
  };
  layers?: SoilLayer[];
  pore_pressure?: PorePressureParams;
  kh?: number;
  surcharge?: SurchargeParams;
}

export interface SurfaceCandidate {
  x0: number;
  y0: number;
  z0: number;
  rx: number;
  ry: number;
  rz: number;
  surface_type: string;
  fs: number;
  converged: boolean;
  status: string;
  iterations: number;
  n_active_columns: number;
  total_volume: number;
  /** Malha usada na busca. */
  nx?: number | null;
  ny?: number | null;
}

export interface SearchResponse {
  critical: SurfaceCandidate;
  n_total: number;
  n_valid: number;
  n_discarded: number;
  candidates: SurfaceCandidate[];
  warnings: string[];
  bounds?: Record<"x0" | "z0" | "z_low", [number, number]> | null;
}

export interface SceneVisibility {
  slope: boolean;
  layers: boolean;
  waterTable: boolean;
  surface: boolean;
  columns: boolean;
  forceVectors: boolean;
  loads: boolean;
}
