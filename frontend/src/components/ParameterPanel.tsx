import React from "react";
import { automaticDepth } from "../analysis/crack";
import { hasProfile, orderLayers } from "../analysis/layers";
import { planGeometry, slopeShape } from "../analysis/slope";
import { EXAMPLES, type Example } from "../examples";
import type {
  BedrockParams,
  GridParams,
  Method,
  PlanShape,
  PorePressureParams,
  SearchLimits,
  SearchOptions,
  SlopeParams,
  SoilLayer,
  SoilParams,
  SurchargeParams,
  SurfaceParams,
  TensionCrackParams,
  UndrainedEnvelope,
} from "../types/geolem";
import { PointsEditor } from "./PointsEditor";

interface ParameterPanelProps {
  /** Seção de arquivo e relatório, logo depois dos exemplos. */
  filePanel: React.ReactNode;
  apiUrl: string;
  onApiUrlChange: (url: string) => void;
  slope: SlopeParams;
  onSlopeChange: (val: SlopeParams) => void;
  soil: SoilParams;
  onSoilChange: (val: SoilParams) => void;
  layers: SoilLayer[];
  onLayersChange: (val: SoilLayer[]) => void;
  useLayers: boolean;
  onUseLayersChange: (val: boolean) => void;
  porePressure: PorePressureParams;
  onPorePressureChange: (val: PorePressureParams) => void;
  /** null = sem sismo. */
  kh: number | null;
  onKhChange: (val: number | null) => void;
  /** Módulo; só vale com o sismo ligado. */
  kv: number;
  onKvChange: (val: number) => void;
  /** Ângulo do sismo em planta, positivo para +y [graus]. */
  khAngle: number;
  onKhAngleChange: (val: number) => void;
  /** Calcular a direção de deslizamento também sem sismo oblíquo. */
  slidingDirection: boolean;
  onSlidingDirectionChange: (val: boolean) => void;
  /** Relação kv/kh do kh crítico, em módulo; null = não calcular. */
  criticalRatio: number | null;
  onCriticalRatioChange: (val: number | null) => void;
  /** null = sem sobrecarga. */
  surcharge: SurchargeParams | null;
  onSurchargeChange: (val: SurchargeParams | null) => void;
  /** null = sem limite inferior. */
  bedrock: BedrockParams | null;
  onBedrockChange: (val: BedrockParams | null) => void;
  /** null = sem trinca de tração. */
  crack: TensionCrackParams | null;
  onCrackChange: (val: TensionCrackParams | null) => void;
  method: Method;
  onMethodChange: (val: Method) => void;
  surface: SurfaceParams;
  onSurfaceChange: (val: SurfaceParams) => void;
  grid: GridParams;
  onGridChange: (val: GridParams) => void;
  searchLimits: SearchOptions;
  onSearchLimitsChange: (val: SearchOptions) => void;
  loading: boolean;
  /** Exemplo que corresponde às entradas atuais, se houver. */
  example: Example | undefined;
  onLoadExample: (example: Example) => void;
  onAnalyze: () => void;
  onSearch: () => void;
  onSearchKh: () => void;
}

/** c_R e φ_R, no rebaixamento em três estágios. Em branco, o solo é drenante. */
const EnvelopeFields: React.FC<{ value: UndrainedEnvelope; onChange: (change: UndrainedEnvelope) => void }> = ({
  value,
  onChange,
}) => {
  const optional = (e: React.ChangeEvent<HTMLInputElement>) =>
    e.target.value === "" ? undefined : Number(e.target.value);
  return (
    <div className="grid-2">
      <label className="field">
        <span>c_R (kPa)</span>
        <input type="number" step="1" min="0" placeholder="Drenante" value={value.c_r ?? ""} onChange={(e) => onChange({ c_r: optional(e) })} />
      </label>
      <label className="field">
        <span>φ_R (°)</span>
        <input type="number" step="1" min="0" placeholder="Drenante" value={value.phi_r_deg ?? ""} onChange={(e) => onChange({ phi_r_deg: optional(e) })} />
      </label>
    </div>
  );
};

const PLAN_OPTIONS: Array<[string, string]> = [
  ["", "Reta"],
  ["corner-convex", "Canto convexo (ex.: aterro, pilha)"],
  ["corner-concave", "Canto côncavo (ex.: escavação)"],
  ["arc-convex", "Arco convexo (ex.: pilha cônica)"],
  ["arc-concave", "Arco côncavo (ex.: cava)"],
];

const LIMIT_FIELDS: Array<[keyof SearchLimits, string]> = [
  ["x0_min", "x0 mín. (m)"],
  ["x0_max", "x0 máx. (m)"],
  ["z0_min", "z0 mín. (m)"],
  ["z0_max", "z0 máx. (m)"],
  ["z_low_min", "Cota mais baixa, mín. (m)"],
  ["z_low_max", "Cota mais baixa, máx. (m)"],
];

export const ParameterPanel: React.FC<ParameterPanelProps> = ({
  filePanel,
  apiUrl,
  onApiUrlChange,
  slope,
  onSlopeChange,
  soil,
  onSoilChange,
  layers,
  onLayersChange,
  useLayers,
  onUseLayersChange,
  porePressure,
  onPorePressureChange,
  kh,
  kv,
  onKvChange,
  khAngle,
  onKhAngleChange,
  slidingDirection,
  onSlidingDirectionChange,
  criticalRatio,
  onCriticalRatioChange,
  onSearchKh,
  onKhChange,
  surcharge,
  onSurchargeChange,
  bedrock,
  onBedrockChange,
  crack,
  onCrackChange,
  method,
  onMethodChange,
  surface,
  onSurfaceChange,
  grid,
  onGridChange,
  searchLimits,
  onSearchLimitsChange,
  loading,
  example,
  onLoadExample,
  onAnalyze,
  onSearch,
}) => {
  const num = (e: React.ChangeEvent<HTMLInputElement>) => parseFloat(e.target.value) || 0;

  // arredondado para cima: o núcleo recusa carga fora da crista
  const shape = slopeShape(slope);
  const xCrest = Math.ceil(shape.xCrest * 100 - 1e-6) / 100;
  const setFace = (byPoints: boolean) => {
    const round = (v: number) => Number(v.toFixed(3));
    onSlopeChange(
      byPoints
        ? { ...slope, profile: shape.points.map(([x, z]) => [round(x), round(z)]) }
        : {
            // a mesma altura, com a inclinação média
            height: round(shape.height),
            slope_angle_deg: round((Math.atan2(shape.height, shape.xCrest - shape.xToe) * 180) / Math.PI),
            x_toe: shape.xToe,
            z_base: shape.zBase,
            profile: null,
            plan: slope.plan,
          }
    );
  };
  const { plan } = slope;
  const setPlan = (option: string) => {
    if (!option) return onSlopeChange({ ...slope, plan: null });
    const [form, curvature] = option.split("-") as [PlanShape["shape"], PlanShape["curvature"]];
    const faceWidth = shape.xCrest - shape.xToe;
    onSlopeChange({
      ...slope,
      plan:
        form === "corner"
          ? { shape: form, curvature, angle_deg: plan?.angle_deg ?? 90 }
          : {
              shape: form,
              curvature,
              // no côncavo, o raio tem de ser maior que a largura da face
              radius: curvature === "concave" ? Math.max(plan?.radius ?? 0, Math.ceil(2 * faceWidth)) : (plan?.radius ?? 20),
            },
    });
    // exigências do núcleo: superfície no eixo de simetria e sem trecho central, limite inferior horizontal e carga de comprimento finito
    if (surface.y0 !== 0 || surface.center_length) onSurfaceChange({ ...surface, y0: 0, center_length: undefined });
    if (bedrock?.top_profile) onBedrockChange({ z_top: Math.min(...bedrock.top_profile.map((p) => p[1])) });
    if (surcharge && surcharge.length == null) {
      onSurchargeChange({ ...surcharge, y_center: 0, length: shape.height });
    }
  };
  const newSurcharge = (): SurchargeParams => {
    const load = { q: 20, x_start: xCrest, x_end: xCrest + shape.height };
    if (!plan) return load;
    // afastada até caber toda na crista, que se estreita no convexo
    const size = plan.shape === "arc" && plan.curvature === "convex" ? Math.min(shape.height, 0.8 * (plan.radius ?? 0)) : shape.height;
    const length = Number(size.toFixed(1));
    const { line } = planGeometry(plan, shape.xCrest);
    const edge = Math.max(xCrest, line(shape.xCrest, length / 2) ?? shape.xCrest + (plan.radius ?? 0));
    const x_start = Math.ceil(edge * 10) / 10;
    return { ...load, x_start, x_end: Number((x_start + length).toFixed(1)), y_center: 0, length };
  };
  const staged = porePressure.mode === "drawdown_staged";

  const profile = porePressure.water_profile ?? [];
  const poreOption =
    porePressure.mode === "piezometric" && porePressure.water_profile ? "profile" : porePressure.mode;
  const setProfile = (points: Array<[number, number]>) =>
    onPorePressureChange({ ...porePressure, water_profile: points });

  const layerPoints = hasProfile(layers);
  const setLayer = (idx: number, change: Partial<SoilLayer>, list = layers) =>
    onLayersChange(list.map((l, i) => (i === idx ? { ...l, ...change } : l)));
  const setLayerTop = (lyr: SoilLayer, byPoints: boolean) => {
    // a lista passa a valer como ordem: parte da ordem das cotas, que valia até aqui
    const list = orderLayers(layers);
    const idx = list.indexOf(lyr);
    if (byPoints) {
      const z = lyr.z_top ?? shape.zBase;
      setLayer(idx, { top_profile: [[shape.xToe, z], [shape.xToe + 2 * shape.height, z]] }, list);
    } else {
      const z = lyr.z_top ?? Math.max(...(lyr.top_profile ?? []).map((p) => p[1]));
      setLayer(idx, { z_top: z, top_profile: null }, list);
    }
  };
  const setBedrockShape = (byPoints: boolean) => {
    if (!bedrock) return;
    const z = bedrock.z_top ?? Math.min(...(bedrock.top_profile ?? [[0, shape.zBase]]).map((p) => p[1]));
    onBedrockChange(
      byPoints ? { z_top: z, top_profile: [[shape.xToe, z], [shape.xToe + 2 * shape.height, z]] } : { z_top: z, top_profile: null }
    );
  };
  const autoDepth = automaticDepth(soil, useLayers ? layers : null);
  const moveLayer = (idx: number, step: 1 | -1) => {
    const next = [...layers];
    [next[idx], next[idx + step]] = [next[idx + step], next[idx]];
    onLayersChange(next);
  };

  return (
    <aside id="painel-dados" className="panel panel-left">
      <div className="panel-section">
        <h3>Exemplos</h3>
        <label className="field">
          <span>Carregar exemplo</span>
          <select
            value={example?.id ?? ""}
            disabled={loading}
            onChange={(e) => {
              const next = EXAMPLES.find((ex) => ex.id === Number(e.target.value));
              if (next) onLoadExample(next);
            }}
          >
            <option value="" disabled>
              Dados próprios
            </option>
            {EXAMPLES.map((ex) => (
              <option key={ex.id} value={ex.id}>
                {ex.id}. {ex.titulo}
              </option>
            ))}
          </select>
        </label>
        {example && (
          <p className="example-note">
            {example.objetivo} <strong>FS esperado: {example.gabarito.fs.toFixed(4)}</strong>
          </p>
        )}
      </div>

      {filePanel}

      <div className="panel-section">
        <h3>Cálculo</h3>
        <label className="field">
          <span>URL de API externa (opcional)</span>
          <input value={apiUrl} placeholder="Vazio: calcula no navegador" onChange={(e) => onApiUrlChange(e.target.value)} />
        </label>
      </div>

      <div className="panel-section">
        <h3>Talude</h3>
        <label className="field">
          <span>Face</span>
          <select value={slope.profile ? "points" : "simple"} onChange={(e) => setFace(e.target.value === "points")}>
            <option value="simple">Altura e ângulo</option>
            <option value="points">Por pontos (bermas)</option>
          </select>
        </label>
        {slope.profile ? (
          <>
            <PointsEditor
              points={slope.profile}
              onChange={(points) => onSlopeChange({ ...slope, profile: points })}
              zLabel="Cota do terreno (m)"
            />
            <p className="example-note">
              Do pé à crista, a face só pode subir ou ficar horizontal, sem trechos verticais. Além dos extremos, a cota é
              constante. Altura total: {Number(shape.height.toFixed(2))} m.
            </p>
          </>
        ) : (
        <div className="grid-2">
          <label className="field">
            <span>Altura H (m)</span>
            <input type="number" step="0.5" value={slope.height} onChange={(e) => onSlopeChange({ ...slope, height: num(e) })} />
          </label>
          <label className="field">
            <span>Ângulo β (°)</span>
            <input type="number" step="1" value={slope.slope_angle_deg} onChange={(e) => onSlopeChange({ ...slope, slope_angle_deg: num(e) })} />
          </label>
          <label className="field">
            <span>x pé (m)</span>
            <input type="number" step="0.5" value={slope.x_toe} onChange={(e) => onSlopeChange({ ...slope, x_toe: num(e) })} />
          </label>
          <label className="field">
            <span>z base (m)</span>
            <input type="number" step="0.5" value={slope.z_base} onChange={(e) => onSlopeChange({ ...slope, z_base: num(e) })} />
          </label>
        </div>
        )}
        <label className="field">
          <span>Forma em planta</span>
          <select value={plan ? `${plan.shape}-${plan.curvature}` : ""} onChange={(e) => setPlan(e.target.value)}>
            {PLAN_OPTIONS.map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </label>
        {plan && (
          <>
            {plan.shape === "corner" ? (
              <label className="field">
                <span>Ângulo do canto (°)</span>
                <input type="number" step="5" min="30" max="180" value={plan.angle_deg ?? 90} onChange={(e) => onSlopeChange({ ...slope, plan: { ...plan, angle_deg: num(e) } })} />
              </label>
            ) : (
              <label className="field">
                <span>Raio da crista (m)</span>
                <input type="number" step="1" min="0" value={plan.radius ?? 20} onChange={(e) => onSlopeChange({ ...slope, plan: { ...plan, radius: num(e) } })} />
              </label>
            )}
            <p className="example-note">
              {plan.shape === "corner" &&
                `O ângulo é o do ${plan.curvature === "convex" ? "maciço" : "vazio"}, em planta. `}
              A seção acima é a perpendicular à face. No eixo (y = 0), a crista fica em x = {xCrest} m, e a superfície de
              ruptura é centrada nele. A busca calcula também o talude reto de mesma seção.
            </p>
          </>
        )}
      </div>

      <div className="panel-section">
        <div className="section-head">
          <h3>Solo / Camadas</h3>
          <label className="toggle-inline">
            <input type="checkbox" checked={useLayers} onChange={(e) => onUseLayersChange(e.target.checked)} />
            <span>Multicamadas</span>
          </label>
        </div>
        {!useLayers ? (
          <>
          <div className="grid-3">
            <label className="field">
              <span>c' (kPa)</span>
              <input type="number" step="1" value={soil.cohesion} onChange={(e) => onSoilChange({ ...soil, cohesion: num(e) })} />
            </label>
            <label className="field">
              <span>φ' (°)</span>
              <input type="number" step="1" value={soil.phi_deg} onChange={(e) => onSoilChange({ ...soil, phi_deg: num(e) })} />
            </label>
            <label className="field">
              <span>γ (kN/m³)</span>
              <input type="number" step="0.5" value={soil.unit_weight} onChange={(e) => onSoilChange({ ...soil, unit_weight: num(e) })} />
            </label>
          </div>
          {staged && <EnvelopeFields value={soil} onChange={(change) => onSoilChange({ ...soil, ...change })} />}
          </>
        ) : (
          <div className="layers-list">
            {layers.map((lyr, idx) => (
              <div key={idx} className="layer-card">
                <div className="layer-title">
                  <input
                    value={lyr.name}
                    aria-label={`Nome da camada ${idx + 1}`}
                    onChange={(e) => setLayer(idx, { name: e.target.value })}
                  />
                  {layerPoints && (
                    <>
                      <button
                        className="btn-icon btn-move"
                        disabled={idx === 0}
                        onClick={() => moveLayer(idx, -1)}
                        title="Mover para cima"
                        aria-label={`Mover ${lyr.name} para cima`}
                      >
                        ↑
                      </button>
                      <button
                        className="btn-icon btn-move"
                        disabled={idx === layers.length - 1}
                        onClick={() => moveLayer(idx, 1)}
                        title="Mover para baixo"
                        aria-label={`Mover ${lyr.name} para baixo`}
                      >
                        ↓
                      </button>
                    </>
                  )}
                  {layers.length > 1 && (
                    <button
                      className="btn-icon"
                      onClick={() => onLayersChange(layers.filter((_, i) => i !== idx))}
                      title="Remover camada"
                      aria-label={`Remover ${lyr.name}`}
                    >
                      ×
                    </button>
                  )}
                </div>
                <div className="grid-2">
                  <label className="field">
                    <span>Topo</span>
                    <select
                      value={lyr.top_profile ? "points" : "flat"}
                      onChange={(e) => setLayerTop(lyr, e.target.value === "points")}
                    >
                      <option value="flat">Horizontal</option>
                      <option value="points">Por pontos</option>
                    </select>
                  </label>
                  {!lyr.top_profile && (
                    <label className="field">
                      <span>z_top (m)</span>
                      <input type="number" step="0.5" value={lyr.z_top ?? 0} onChange={(e) => setLayer(idx, { z_top: num(e) })} />
                    </label>
                  )}
                </div>
                {lyr.top_profile && (
                  <div className="layer-points">
                    <PointsEditor
                      points={lyr.top_profile}
                      onChange={(top_profile) => setLayer(idx, { top_profile })}
                      zLabel="Cota do topo (m)"
                    />
                  </div>
                )}
                <div className="grid-3">
                  <label className="field">
                    <span>c' (kPa)</span>
                    <input type="number" step="1" value={lyr.cohesion} onChange={(e) => setLayer(idx, { cohesion: num(e) })} />
                  </label>
                  <label className="field">
                    <span>φ' (°)</span>
                    <input type="number" step="1" value={lyr.phi_deg} onChange={(e) => setLayer(idx, { phi_deg: num(e) })} />
                  </label>
                  <label className="field">
                    <span>γ (kN/m³)</span>
                    <input type="number" step="0.5" value={lyr.unit_weight} onChange={(e) => setLayer(idx, { unit_weight: num(e) })} />
                  </label>
                </div>
                {staged && <EnvelopeFields value={lyr} onChange={(change) => setLayer(idx, change)} />}
              </div>
            ))}
            {layerPoints && (
              <p className="example-note">
                Informe as camadas de cima para baixo: onde duas se cruzam, prevalece a de cima. Entre os pontos, a cota
                é interpolada; fora deles, permanece constante.
              </p>
            )}
            <button
              className="btn-secondary btn-sm"
              onClick={() =>
                onLayersChange([
                  ...layers,
                  { name: `Camada ${layers.length + 1}`, z_top: 2.0, cohesion: 10, phi_deg: 20, unit_weight: 19 },
                ])
              }
            >
              + Adicionar camada
            </button>
          </div>
        )}
      </div>

      <div className="panel-section">
        <div className="section-head">
          <h3>Topo rochoso ou camada fraca</h3>
          <label className="toggle-inline">
            <input
              type="checkbox"
              checked={bedrock != null}
              onChange={(e) =>
                onBedrockChange(e.target.checked ? { z_top: Number((shape.zBase - 0.1 * shape.height).toFixed(2)) } : null)
              }
            />
            <span>Limitar</span>
          </label>
        </div>
        {bedrock && (
          <>
            <div className="grid-2">
              <label className="field">
                <span>Limite inferior</span>
                <select
                  value={bedrock.top_profile ? "points" : "flat"}
                  onChange={(e) => setBedrockShape(e.target.value === "points")}
                >
                  <option value="flat">Horizontal</option>
                  <option value="points" disabled={!!plan}>Por pontos</option>
                </select>
              </label>
              {!bedrock.top_profile && (
                <label className="field">
                  <span>Cota do limite (m)</span>
                  <input type="number" step="0.5" value={bedrock.z_top ?? 0} onChange={(e) => onBedrockChange({ z_top: num(e) })} />
                </label>
              )}
            </div>
            {bedrock.top_profile && (
              <PointsEditor
                points={bedrock.top_profile}
                onChange={(top_profile) => onBedrockChange({ ...bedrock, top_profile })}
                zLabel="Cota do limite (m)"
              />
            )}
            <p className="example-note">
              A ruptura não passa abaixo deste limite: no corte, ela o acompanha, com a resistência do solo logo acima. Para
              uma camada fraca, informe-a em <strong>Multicamadas</strong> e ponha aqui a cota da base dela.
              {plan && " Com canto ou arco em planta, o limite é horizontal."}
            </p>
          </>
        )}
      </div>

      <div className="panel-section">
        <div className="section-head">
          <h3>Trinca de tração</h3>
          <label className="toggle-inline">
            <input type="checkbox" checked={crack != null} onChange={(e) => onCrackChange(e.target.checked ? { water: 0 } : null)} />
            <span>Incluir</span>
          </label>
        </div>
        {crack && (
          <>
            <div className="grid-2">
              <label className="field">
                <span>Profundidade</span>
                <select
                  value={crack.depth != null ? "given" : "auto"}
                  onChange={(e) =>
                    onCrackChange({
                      ...crack,
                      depth: e.target.value === "given" ? Number((autoDepth || 0.2 * shape.height).toFixed(2)) : undefined,
                    })
                  }
                >
                  <option value="auto">Calculada</option>
                  <option value="given">Informada</option>
                </select>
              </label>
              {crack.depth != null && (
                <label className="field">
                  <span>Profundidade (m)</span>
                  <input type="number" step="0.1" min="0" value={crack.depth} onChange={(e) => onCrackChange({ ...crack, depth: num(e) })} />
                </label>
              )}
              <label className="field">
                <span>Água na trinca (%)</span>
                <input
                  type="number"
                  step="10"
                  min="0"
                  max="100"
                  value={Number((100 * crack.water).toFixed(1))}
                  onChange={(e) => onCrackChange({ ...crack, water: num(e) / 100 })}
                />
              </label>
            </div>
            <p className="example-note">
              {crack.depth == null && `2c'/(γ·√Ka) = ${autoDepth.toFixed(2)} m, com o solo da crista. `}A ruptura termina no
              fundo da trinca, medido a partir da crista: 0% é trinca seca; 100%, cheia até o terreno. A busca mantém a
              profundidade fixa.{staged && " Não combina com o rebaixamento em três estágios."}
            </p>
          </>
        )}
      </div>

      <div className="panel-section">
        <h3>Poropressão</h3>
        <label className="field">
          <span>Modelo</span>
          <select
            value={poreOption}
            onChange={(e) => {
              const option = e.target.value;
              if (option === "profile") {
                const z = porePressure.z_water ?? 6;
                onPorePressureChange({
                  ...porePressure,
                  mode: "piezometric",
                  water_profile: [[shape.xToe, z], [shape.xToe + 2 * shape.height, z]],
                });
              } else {
                onPorePressureChange({
                  ...porePressure,
                  mode: option as PorePressureParams["mode"],
                  water_profile: null,
                });
              }
            }}
          >
            <option value="none">Seco (none)</option>
            <option value="ru">Coeficiente ru</option>
            <option value="piezometric">Nível d'água horizontal</option>
            <option value="profile">Nível d'água por pontos</option>
            <option value="drawdown">Rebaixamento rápido (tensões efetivas)</option>
            <option value="drawdown_staged">Rebaixamento rápido (três estágios)</option>
          </select>
        </label>
        {porePressure.mode === "ru" && (
          <label className="field">
            <span>ru</span>
            <input
              type="number"
              step="0.05"
              min="0"
              max="0.95"
              value={porePressure.ru}
              onChange={(e) => onPorePressureChange({ ...porePressure, ru: num(e) })}
            />
          </label>
        )}
        {poreOption === "piezometric" && (
          <label className="field">
            <span>Cota NA z_water (m)</span>
            <input
              type="number"
              step="0.5"
              value={porePressure.z_water ?? 6.0}
              onChange={(e) => onPorePressureChange({ ...porePressure, z_water: num(e) })}
            />
          </label>
        )}
        {(poreOption === "drawdown" || staged) && (
          <>
            <div className="grid-2">
              <label className="field">
                <span>Nível inicial (m)</span>
                <input
                  type="number"
                  step="0.5"
                  value={porePressure.z_water ?? 6}
                  onChange={(e) => onPorePressureChange({ ...porePressure, z_water: num(e) })}
                />
              </label>
              <label className="field">
                <span>Nível final (m)</span>
                <input
                  type="number"
                  step="0.5"
                  value={porePressure.z_drawdown ?? 0}
                  onChange={(e) => onPorePressureChange({ ...porePressure, z_drawdown: num(e) })}
                />
              </label>
            </div>
            <p className="example-note">
              {staged
                ? "Resistência não drenada (Duncan, Wright e Wong, 1990). Informe c_R e φ_R na seção Solo / Camadas; em branco, o solo é drenante. Não combina com sismo."
                : "Tensões efetivas, sem dissipação: no trecho exposto da face, a poropressão corresponde à água no nível do terreno."}
            </p>
          </>
        )}
        {poreOption === "profile" && (
          <>
            <PointsEditor points={profile} onChange={setProfile} zLabel="Cota da água (m)" />
            <p className="example-note">Entre os pontos, a cota é interpolada; fora deles, permanece constante.</p>
          </>
        )}
      </div>

      <div className="panel-section">
        <h3>Sismo e sobrecarga</h3>
        <label className="toggle-inline">
          <input type="checkbox" checked={kh != null} onChange={(e) => onKhChange(e.target.checked ? 0.1 : null)} />
          <span>Sismo pseudoestático</span>
        </label>
        {kh != null && (
          <>
            <div className="grid-2 mt-6">
              <label className="field">
                <span>Horizontal kh</span>
                <input type="number" step="0.05" min="0" max="0.95" value={kh} onChange={(e) => onKhChange(num(e))} />
              </label>
              <label className="field">
                <span>Vertical kv</span>
                <input type="number" step="0.05" min="0" max="0.95" value={kv} onChange={(e) => onKvChange(Math.abs(num(e)))} />
              </label>
            </div>
            {kv > 0 && <p className="example-note">O kv é calculado para baixo e para cima; vale o menor FS.</p>}
            <div className="grid-2 mt-6">
              <label className="field">
                <span>Ângulo em planta (°)</span>
                <input
                  type="number"
                  step="5"
                  min="0"
                  max="90"
                  value={Math.abs(khAngle)}
                  onChange={(e) => onKhAngleChange((khAngle < 0 ? -1 : 1) * Math.min(90, Math.abs(num(e))))}
                />
              </label>
              {khAngle !== 0 && (
                <label className="field">
                  <span>Para o lado</span>
                  <select value={khAngle < 0 ? "-" : "+"} onChange={(e) => onKhAngleChange((e.target.value === "-" ? -1 : 1) * Math.abs(khAngle))}>
                    <option value="+">+y</option>
                    <option value="-">−y</option>
                  </select>
                </label>
              )}
            </div>
            <p className="example-note">
              {khAngle === 0
                ? "Com 0°, o sismo age no sentido da descida do talude, em geral o mais desfavorável."
                : "Com sismo oblíquo, a direção de deslizamento é calculada com o FS. Não combina com canto ou arco em planta, limite inferior, trinca nem rebaixamento em três estágios, e o elipsoide deve ter rx = rz."}
            </p>
          </>
        )}
        <label className="toggle-inline mt-6">
          <input
            type="checkbox"
            checked={criticalRatio != null}
            onChange={(e) => onCriticalRatioChange(e.target.checked ? 0 : null)}
          />
          <span>Calcular o kh crítico (FS = 1)</span>
        </label>
        {criticalRatio != null && (
          <>
            <label className="field mt-6">
              <span>Relação kv/kh</span>
              <input type="number" step="0.1" min="0" max="1" value={criticalRatio} onChange={(e) => onCriticalRatioChange(Math.abs(num(e)))} />
            </label>
            <p className="example-note">
              Usa o método de {method === "spencer" ? "Spencer, com o valor de Bishop ao lado" : "Bishop"}. Não depende do kh informado acima e supõe o sismo no sentido da descida. Com kv/kh maior que 0, vale o sentido mais desfavorável.
            </p>
          </>
        )}
        <label className="toggle-inline mt-6">
          <input
            type="checkbox"
            checked={surcharge != null}
            onChange={(e) =>
              onSurchargeChange(e.target.checked ? newSurcharge() : null)
            }
          />
          <span>Sobrecarga na crista</span>
        </label>
        {surcharge && (
          <>
            <div className="grid-3 mt-6">
              <label className="field">
                <span>q (kPa)</span>
                <input type="number" step="5" min="0" value={surcharge.q} onChange={(e) => onSurchargeChange({ ...surcharge, q: num(e) })} />
              </label>
              <label className="field">
                <span>x inicial (m)</span>
                <input type="number" step="0.5" value={surcharge.x_start} onChange={(e) => onSurchargeChange({ ...surcharge, x_start: num(e) })} />
              </label>
              <label className="field">
                <span>x final (m)</span>
                <input type="number" step="0.5" value={surcharge.x_end} onChange={(e) => onSurchargeChange({ ...surcharge, x_end: num(e) })} />
              </label>
            </div>
            <p className="example-note">
              A crista começa em x = {xCrest} m{plan && ", no eixo. Toda a área carregada deve ficar na crista"}.
              {surcharge.length == null && " A faixa tem comprimento ilimitado na direção y."}
            </p>
            <label className="toggle-inline mt-6">
              <input
                type="checkbox"
                checked={surcharge.length != null}
                disabled={plan != null && surcharge.length != null}
                onChange={(e) =>
                  onSurchargeChange({
                    ...surcharge,
                    y_center: e.target.checked ? surface.y0 : undefined,
                    length: e.target.checked ? shape.height : undefined,
                  })
                }
              />
              <span>Comprimento limitado em y</span>
            </label>
            {surcharge.length != null && (
              <>
                <div className="grid-2 mt-6">
                  <label className="field">
                    <span>Comprimento (m)</span>
                    <input type="number" step="0.5" min="0" value={surcharge.length} onChange={(e) => onSurchargeChange({ ...surcharge, length: num(e) })} />
                  </label>
                  <label className="field">
                    <span>Centro em y (m)</span>
                    <input type="number" step="0.5" value={surcharge.y_center ?? 0} onChange={(e) => onSurchargeChange({ ...surcharge, y_center: num(e) })} />
                  </label>
                </div>
                <p className="example-note">{plan
                    ? "Com canto ou arco em planta, a superfície fica no eixo, mesmo com a carga fora dele."
                    : "A busca centra a superfície na carga, qualquer que seja o y0 informado."}</p>
                {!plan && (
                  <>
                    <label className="toggle-inline mt-6">
                      <input type="checkbox" checked={slidingDirection} onChange={(e) => onSlidingDirectionChange(e.target.checked)} />
                      <span>Calcular a direção de deslizamento</span>
                    </label>
                    <p className="example-note">
                      Para carga fora do centro da cunha: a massa pode se desviar para o lado. Com sismo oblíquo, a direção é sempre calculada.
                    </p>
                  </>
                )}
              </>
            )}
          </>
        )}
      </div>

      <div className="panel-section">
        <h3>Superfície de Ruptura</h3>
        <label className="field">
          <span>Tipo</span>
          <select
            value={surface.type}
            onChange={(e) => {
              const t = e.target.value as SurfaceParams["type"];
              if (t === "sphere") {
                onSurfaceChange({ ...surface, type: t, radius: surface.radius ?? surface.rx ?? 15 });
              } else {
                const r = surface.radius ?? 15;
                onSurfaceChange({ ...surface, type: t, rx: surface.rx ?? r, ry: surface.ry ?? r, rz: surface.rz ?? r });
              }
            }}
          >
            <option value="sphere">Esfera</option>
            <option value="ellipsoid">Elipsoide</option>
          </select>
        </label>
        <div className="grid-3">
          <label className="field">
            <span>x0 (m)</span>
            <input type="number" step="0.5" value={surface.x0} onChange={(e) => onSurfaceChange({ ...surface, x0: num(e) })} />
          </label>
          <label className="field">
            <span>y0 (m)</span>
            <input type="number" step="0.5" value={surface.y0} disabled={plan != null && surface.y0 === 0} onChange={(e) => onSurfaceChange({ ...surface, y0: num(e) })} />
          </label>
          <label className="field">
            <span>z0 (m)</span>
            <input type="number" step="0.5" value={surface.z0} onChange={(e) => onSurfaceChange({ ...surface, z0: num(e) })} />
          </label>
        </div>
        {surface.type === "sphere" ? (
          <label className="field">
            <span>Raio R (m)</span>
            <input type="number" step="0.5" value={surface.radius ?? 15} onChange={(e) => onSurfaceChange({ ...surface, radius: num(e) })} />
          </label>
        ) : (
          <div className="grid-3">
            <label className="field">
              <span>rx (m)</span>
              <input type="number" step="0.5" value={surface.rx ?? 15} onChange={(e) => onSurfaceChange({ ...surface, rx: num(e) })} />
            </label>
            <label className="field">
              <span>ry (m)</span>
              <input type="number" step="0.5" value={surface.ry ?? 12} onChange={(e) => onSurfaceChange({ ...surface, ry: num(e) })} />
            </label>
            <label className="field">
              <span>rz (m)</span>
              <input type="number" step="0.5" value={surface.rz ?? 15} onChange={(e) => onSurfaceChange({ ...surface, rz: num(e) })} />
            </label>
          </div>
        )}
        {surface.type === "ellipsoid" && !plan && (
          <>
            <label className="field mt-6">
              <span>Trecho central em y (m)</span>
              <input
                type="number"
                step="1"
                min="0"
                value={surface.center_length ?? 0}
                onChange={(e) => onSurfaceChange({ ...surface, center_length: Math.max(0, num(e)) || undefined })}
              />
            </label>
            {!!surface.center_length && (
              <p className="example-note">
                Comprimento, com seção constante, entre as duas metades do elipsoide. Não combina com sismo oblíquo nem
                com a direção de deslizamento calculada. Com ry bem menor que rx, as pontas ficam quase verticais, e o
                FS pode sair baixo demais.
              </p>
            )}
          </>
        )}
      </div>

      <div className="panel-section">
        <h3>Método de cálculo</h3>
        <label className="field">
          <span>Método</span>
          <select value={method} onChange={(e) => onMethodChange(e.target.value as Method)}>
            <option value="bishop">Bishop simplificado</option>
            <option value="spencer">Spencer</option>
          </select>
        </label>
        <p className="example-note">
          {method === "bishop"
            ? "Equilíbrio de momentos. Com camada fraca ou rocha com mais de 15° de inclinação, tende a subestimar o FS: compare com o de Spencer."
            : "Equilíbrio de forças e de momentos, com o FS de Bishop ao lado. Não combina com sismo oblíquo, direção de deslizamento calculada nem três estágios. Em talude íngreme ou solo coesivo, pode não ter solução sem trinca de tração."}
        </p>
      </div>

      <div className="panel-section">
        <h3>Malha de Discretização</h3>
        <div className="grid-2">
          <label className="field">
            <span>nx</span>
            <input type="number" step="2" min="6" max="160" value={grid.nx} onChange={(e) => onGridChange({ ...grid, nx: Math.max(6, Math.round(num(e))) })} />
          </label>
          <label className="field">
            <span>ny</span>
            <input type="number" step="2" min="6" max="160" value={grid.ny} onChange={(e) => onGridChange({ ...grid, ny: Math.max(6, Math.round(num(e))) })} />
          </label>
        </div>
        <label className="toggle-inline mt-6">
          <input type="checkbox" checked={grid.refine_border} onChange={(e) => onGridChange({ ...grid, refine_border: e.target.checked })} />
          <span>Refino adaptativo de borda</span>
        </label>
      </div>

      <div className="panel-section">
        <h3>Busca da Superfície Crítica</h3>
        {slope.plan ? (
          searchLimits.max_width != null && (
            <p className="example-note">Com canto ou arco em planta, a largura máxima da ruptura não é usada.</p>
          )
        ) : (
          <>
            <label className="field">
              <span>Largura máxima da ruptura (m)</span>
              <input
                type="number"
                step="1"
                min="0"
                placeholder="Sem limite"
                value={searchLimits.max_width ?? ""}
                onChange={(e) =>
                  onSearchLimitsChange({
                    ...searchLimits,
                    max_width: Number(e.target.value) > 0 ? Number(e.target.value) : undefined,
                  })
                }
              />
            </label>
            <p className="example-note">
              {searchLimits.max_width == null
                ? "Para escavação confinada ou talude longo. Em branco, a largura é a da própria superfície."
                : `A busca usa rx = rz e ry de até rx. Em rupturas mais largas, um trecho central de seção constante completa a largura.${
                    surcharge?.length != null ? " Com carga de comprimento finito, testa também larguras menores e leva cerca de quatro vezes mais tempo." : ""
                  } Não altera o cálculo de uma só superfície.`}
            </p>
          </>
        )}
        {surface.type === "ellipsoid" && (slope.plan || searchLimits.max_width == null) && (
          <>
            <label className="toggle-inline">
              <input
                type="checkbox"
                checked={searchLimits.try_ry_ratios ?? false}
                onChange={(e) => onSearchLimitsChange({ ...searchLimits, try_ry_ratios: e.target.checked || undefined })}
              />
              <span>Testar proporções do elipsoide</span>
            </label>
            <p className="example-note">
              Testa ry/rx = 0,5; 1; 1,5; 2 e 4 e fica com o menor FS. Leva cerca de cinco vezes mais tempo. Desligada, a
              busca usa a proporção da superfície atual.
            </p>
          </>
        )}
        <details>
          <summary>Limites da busca (opcional)</summary>
          <p className="example-note">
            Em branco: calculado pela geometria do talude. A cota mais baixa mínima pode representar o topo rochoso.
          </p>
          <div className="grid-2">
            {LIMIT_FIELDS.map(([key, label]) => (
              <label key={key} className="field">
                <span>{label}</span>
                <input
                  type="number"
                  step="0.5"
                  placeholder="Automático"
                  value={searchLimits[key] ?? ""}
                  onChange={(e) =>
                    onSearchLimitsChange({
                      ...searchLimits,
                      [key]: e.target.value === "" ? undefined : Number(e.target.value),
                    })
                  }
                />
              </label>
            ))}
          </div>
        </details>
      </div>

      <div className="panel-actions">
        <button className="btn-primary" disabled={loading} onClick={onAnalyze}>
          {loading ? "Calculando..." : "Analisar"}
        </button>
        <button className="btn-secondary" disabled={loading} onClick={onSearch}>
          Buscar superfície crítica
        </button>
        {criticalRatio != null && (
          <button className="btn-secondary" disabled={loading} onClick={onSearchKh}>
            Buscar menor kh crítico
          </button>
        )}
      </div>
    </aside>
  );
};
