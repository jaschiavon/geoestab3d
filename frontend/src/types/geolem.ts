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
  z_top: number;
  cohesion: number;
  phi_deg: number;
  unit_weight: number;
}

export type PorePressureMode = "none" | "ru" | "piezometric";

export interface PorePressureParams {
  mode: PorePressureMode;
  ru: number;
  z_water?: number | null;
  water_profile?: Array<[number, number]> | null;
  gamma_water: number;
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

export interface SearchRequest {
  slope: SlopeParams;
  soil: SoilParams;
  x0_values: number[];
  y0_values: number[];
  z0_values: number[];
  radius_values: number[];
  ry_ratio: number;
  rz_ratio: number;
  surface_type: SurfaceType;
  grid: GridParams;
  layers?: SoilLayer[];
  pore_pressure?: PorePressureParams;
  fs_init?: number;
  tol?: number;
  max_iter?: number;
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
}

export interface SearchResponse {
  critical: SurfaceCandidate;
  n_total: number;
  n_valid: number;
  n_discarded: number;
  candidates: SurfaceCandidate[];
}

export interface SceneVisibility {
  slope: boolean;
  layers: boolean;
  waterTable: boolean;
  surface: boolean;
  columns: boolean;
  forceVectors: boolean;
}
