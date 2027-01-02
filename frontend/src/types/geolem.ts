/** Canto (dois lados retos) ou arco em planta, simétrico em relação a y = 0. */
export interface PlanShape {
  shape: "corner" | "arc";
  curvature: "convex" | "concave";
  /** Ângulo do canto [graus]: do maciço, no convexo, e do vazio, no côncavo. */
  angle_deg?: number;
  /** Raio da crista em planta, no arco [m]. */
  radius?: number;
}

/** Altura e ângulo ou, com prioridade, a face por pontos. */
export interface SlopeParams {
  height?: number;
  slope_angle_deg?: number;
  x_toe?: number;
  z_base?: number;
  /** Pontos (x, z) da face, que sobe ou fica horizontal no sentido +x. */
  profile?: Array<[number, number]> | null;
  /** Forma em planta; ausente = talude reto. */
  plan?: PlanShape | null;
}

/** Envoltória não drenada R, usada só no modo "drawdown_staged"; ausente = solo drenante. */
export interface UndrainedEnvelope {
  /** c_R [kPa] */
  c_r?: number;
  /** φ_R [graus] */
  phi_r_deg?: number;
}

export interface SoilParams extends UndrainedEnvelope {
  cohesion: number;
  phi_deg: number;
  unit_weight: number;
}

export interface SoilLayer extends UndrainedEnvelope {
  name: string;
  /** Cota do topo, se horizontal. */
  z_top?: number | null;
  /** Topo por pontos (x, z); tem prioridade sobre z_top. */
  top_profile?: Array<[number, number]> | null;
  cohesion: number;
  phi_deg: number;
  unit_weight: number;
}

/** Limite inferior da superfície de ruptura: topo rochoso ou base de camada fraca. */
export interface BedrockParams {
  /** Cota, se horizontal. */
  z_top?: number | null;
  /** Por pontos (x, z); tem prioridade sobre z_top. */
  top_profile?: Array<[number, number]> | null;
}

/** Trinca de tração vertical na crista. */
export interface TensionCrackParams {
  /** Profundidade a partir da crista [m]; ausente = calculada com o solo da crista. */
  depth?: number | null;
  /** Altura de água, em fração da profundidade: 0 = seca, 1 = cheia. */
  water: number;
}

export type PorePressureMode = "none" | "ru" | "piezometric" | "drawdown" | "drawdown_staged";

export interface PorePressureParams {
  mode: PorePressureMode;
  /** Usado só no modo "ru". */
  ru?: number;
  /** Cota do nível d'água; nos modos de rebaixamento, o nível inicial. */
  z_water?: number | null;
  /** Cota do nível d'água depois do rebaixamento rápido. */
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

/** Ausente = Bishop simplificado. */
export type Method = "bishop" | "spencer";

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
  /** Elipsoide: trecho central de seção constante, em y, entre as duas metades [m]. Ausente ou 0 = sem ele. */
  center_length?: number;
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
  /** Coeficiente sísmico vertical, positivo para baixo. */
  kv?: number;
  /** Ângulo do sismo em planta, da descida do talude (-x) para +y [graus]. */
  kh_angle_deg?: number;
  /** Calcula a direção de deslizamento também sem sismo oblíquo. */
  sliding_direction?: boolean;
  method?: Method;
  /** Pede também o kh que leva a FS = 1, com kv = kv_ratio · kh. */
  critical_kh?: boolean;
  kv_ratio?: number;
  surcharge?: SurchargeParams;
  bedrock?: BedrockParams;
  tension_crack?: TensionCrackParams;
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

/** Tensões de adensamento e resistências de uma coluna, no rebaixamento em três estágios. */
export interface StagedColumn {
  /** Resistência usada no estágio 3; os outros campos faltam em solo drenante. */
  strength: "não drenada" | "drenada" | "drenante";
  sigma_fc?: number;
  tau_fc?: number;
  /** null quando vale a menor envoltória, sem interpolação. */
  kc?: number | null;
  tau_undrained?: number;
  tau_drained?: number;
}

export interface DrawdownStages {
  fs_before: number;
  fs_undrained: number;
  fs_final: number;
  n_undrained: number;
  n_drained: number;
  n_free_draining: number;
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
  seismic_vertical?: number;
  /** Só vem preenchida na análise com sismo horizontal. */
  z_cg?: number | null;
  u?: number;
  cohesion?: number;
  phi_deg?: number;
  layer_name?: string;
  m_alpha?: number;
  resisting_term?: number;
  driving_term?: number;
  /** Braço de momento da coluna [m]. */
  arm?: number;
  /** A base está no limite inferior, e não na esfera ou no elipsoide. */
  on_bedrock?: boolean;
  /** Inclinação da base na direção de deslizamento; só quando ela é calculada. */
  alpha_slide_deg?: number;
  /** A coluna encosta na parede da trinca de tração. */
  at_crack?: boolean;
  /** Parcela do empuxo da água da trinca [kN]. */
  crack_driving?: number;
  /** Nome da parcela resistente no payload do núcleo Python. */
  shear_resistance?: number;
  /** Só no rebaixamento em três estágios. */
  staged?: StagedColumn;
  /** Só no método de Spencer: normal total, parcela horizontal da força entre colunas e força horizontal externa [kN]. */
  spencer?: { normal: number; side_force: number; horizontal_load: number };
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
  /** Direção de deslizamento em planta, de -x para +y [graus]; null se não foi calculada. */
  direction_deg?: number | null;
  method?: Method;
  /** FS de Bishop da mesma superfície; só com Spencer. */
  fs_bishop?: number | null;
  /** Inclinação das forças entre colunas [graus]; só com Spencer. */
  side_force_deg?: number | null;
  /** Só no rebaixamento em três estágios. */
  stages?: DrawdownStages | null;
  /** Só com trinca de tração. */
  tension_crack?: { depth: number; z_bottom: number; automatic: boolean } | null;
  /** Só com critical_kh. */
  critical_seismic?: CriticalSeismic | null;
}

/** Sismo que leva a superfície a FS = 1. */
export interface CriticalSeismic {
  /** null se não houver kh crítico; `message` diz por quê. */
  kh: number | null;
  /** Positivo para baixo. */
  kv: number | null;
  kv_ratio: number;
  message?: string | null;
  method?: Method;
  /** kh crítico de Bishop e inclinação das forças entre colunas, na mesma superfície; só com Spencer. */
  kh_bishop?: number | null;
  side_force_deg?: number | null;
  warnings?: string[];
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
  /** No sentido que dá o menor FS: positivo para baixo, 0 sem sismo vertical. */
  kv: number;
  /** null se o caso sem sismo não tiver solução (só com Spencer). */
  fs_static: number | null;
  /** FS com kv para baixo e para cima. */
  fs_down?: number;
  fs_up?: number;
  /** Ângulo em planta e FS com o mesmo sismo no sentido da descida; só com sismo oblíquo. */
  angle_deg?: number;
  fs_front?: number;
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
  /** Largura máxima da ruptura em y [m]: ry vai até rx = rz, e um trecho central completa a largura. */
  max_width?: number;
}

export interface SearchRequest {
  slope: SlopeParams;
  soil: SoilParams;
  search: SearchOptions & {
    surface_type: SurfaceType;
    ry_ratio?: number;
    rz_ratio?: number;
    y0?: number;
    /** "kh": procura o menor kh crítico (FS = 1) no lugar do menor FS. */
    objective?: "fs" | "kh";
    kv_ratio?: number;
  };
  layers?: SoilLayer[];
  pore_pressure?: PorePressureParams;
  kh?: number;
  kv?: number;
  /** Ângulo do sismo em planta, da descida do talude (-x) para +y [graus]. */
  kh_angle_deg?: number;
  /** Calcula a direção de deslizamento também sem sismo oblíquo. */
  sliding_direction?: boolean;
  method?: Method;
  surcharge?: SurchargeParams;
  bedrock?: BedrockParams;
  tension_crack?: TensionCrackParams;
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
  /** Trecho central de seção constante, em y [m]; 0 sem ele. */
  center_length?: number;
  /** Malha usada na busca. */
  nx?: number | null;
  ny?: number | null;
  /** Só na busca do kh crítico. */
  kh_critical?: number | null;
  kv_critical?: number | null;
  /** kh crítico de Bishop da mesma superfície; só com Spencer. */
  kh_bishop?: number | null;
  /** Direção de deslizamento, de -x para +y [graus], se calculada. */
  direction_deg?: number | null;
  /** FS de Bishop e inclinação das forças entre colunas; só com Spencer. */
  fs_bishop?: number | null;
  side_force_deg?: number | null;
  /** Largura da cunha em y [m]. */
  width?: number | null;
}

export interface SearchResponse {
  critical: SurfaceCandidate;
  n_total: number;
  n_valid: number;
  n_discarded: number;
  candidates: SurfaceCandidate[];
  warnings: string[];
  bounds?: Record<"x0" | "z0" | "z_low", [number, number]> | null;
  /** Mínimo do talude reto de mesma seção; só com canto ou arco em planta. */
  straight?: SurfaceCandidate | null;
  /** kv do sentido mais desfavorável, positivo para baixo (preenchido em analysis/run.ts). */
  kv?: number;
  /** Largura máxima e talude do pedido, para as notas do resultado (preenchidos em analysis/run.ts). */
  max_width?: number;
  slope?: SlopeParams;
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
