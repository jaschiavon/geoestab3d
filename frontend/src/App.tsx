import React, { useCallback, useEffect, useRef, useState } from "react";
import { version } from "../package.json";
import {
  buildAnalysisFile,
  compareResult,
  fileName,
  MAX_FILE_BYTES,
  normalizeCase,
  parseAnalysisFile,
  sameCase,
  type AnalysisFile,
  type Identification,
  type SavedResult,
} from "./analysis/file";
import { crackFloor } from "./analysis/crack";
import type { ReportData } from "./analysis/report";
import { analyzeCase, searchCase, type CaseRun } from "./analysis/run";
import {
  analyzeSlope,
  DEFAULT_API_BASE_URL,
  searchCriticalSurface,
} from "./api/client";
import { DidacticPanel } from "./components/DidacticPanel";
import { FilePanel, type FileNotice } from "./components/FilePanel";
import { ParameterPanel } from "./components/ParameterPanel";
import { ReportView } from "./components/ReportView";
import { ResultsPanel } from "./components/ResultsPanel";
import { SlopeScene3D } from "./components/SlopeScene3D";
import { analyzeInBrowser, searchInBrowser } from "./engine";
import { findExample, type CaseInputs, type Example } from "./examples";
import type {
  AnalyzeRequest,
  AnalyzeResponse,
  BedrockParams,
  CriticalSeismic,
  DrawdownComparison,
  GridParams,
  Method,
  PorePressureParams,
  SceneVisibility,
  SearchOptions,
  SearchRequest,
  SearchResponse,
  SeismicComparison,
  SlopeParams,
  SoilLayer,
  SoilParams,
  SurchargeParams,
  SurfaceCandidate,
  SurfaceParams,
  TensionCrackParams,
} from "./types/geolem";

/** Abaixo desta largura cabe só um painel ao lado da cena; abaixo de 768 px (CSS), ele cobre a cena. */
const NARROW = window.matchMedia("(max-width: 1099px)");
const PHONE = window.matchMedia("(max-width: 767px)");

/** Identifica a busca; o arredondamento absorve a diferença de rx·(ry/rx) ao aplicar uma superfície. */
const searchKey = (req: SearchRequest) =>
  JSON.stringify(req, (_, v) => (typeof v === "number" ? Number(v.toPrecision(9)) : v));

/** O que vai para o arquivo JSON e é conferido ao abrir. */
const savedResult = ({ result, drawdown, seismic, critical }: CaseRun): SavedResult => ({
  fs: result.fs,
  fs_antes: drawdown?.fs_initial,
  fs_sem_sismo: seismic?.fs_static ?? undefined,
  kh_critico: critical?.kh ?? undefined,
  fs_bishop: result.fs_bishop ?? undefined,
  kh_bishop: critical?.kh_bishop ?? undefined,
});

export const App: React.FC = () => {
  const [leftOpen, setLeftOpen] = useState(!NARROW.matches);
  const [rightOpen, setRightOpen] = useState(!PHONE.matches);

  useEffect(() => {
    const adapt = () => {
      setLeftOpen(!NARROW.matches);
      setRightOpen(!PHONE.matches);
    };
    NARROW.addEventListener("change", adapt);
    PHONE.addEventListener("change", adapt);
    return () => {
      NARROW.removeEventListener("change", adapt);
      PHONE.removeEventListener("change", adapt);
    };
  }, []);

  const toggleLeft = () => {
    if (!leftOpen && NARROW.matches) setRightOpen(false);
    setLeftOpen(!leftOpen);
  };
  const openRight = () => {
    if (NARROW.matches) setLeftOpen(false);
    setRightOpen(true);
  };

  const [apiUrl, setApiUrl] = useState(DEFAULT_API_BASE_URL);
  const useApi = apiUrl.trim() !== "";
  const [engineReady, setEngineReady] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [rightTab, setRightTab] = useState<"results" | "didactic">("results");

  const [slope, setSlope] = useState<SlopeParams>({
    height: 10,
    slope_angle_deg: 45,
    x_toe: 0,
    z_base: 0,
  });

  const [soil, setSoil] = useState<SoilParams>({
    cohesion: 15,
    phi_deg: 25,
    unit_weight: 18,
  });

  const [useLayers, setUseLayers] = useState(false);
  const [layers, setLayers] = useState<SoilLayer[]>([
    { name: "Topo", z_top: 10, cohesion: 15, phi_deg: 25, unit_weight: 18 },
    { name: "Base fraca", z_top: 4, cohesion: 8, phi_deg: 18, unit_weight: 19 },
  ]);

  const [porePressure, setPorePressure] = useState<PorePressureParams>({
    mode: "none",
    ru: 0.2,
    z_water: 6,
    z_drawdown: 0,
    gamma_water: 9.81,
  });

  const [kh, setKh] = useState<number | null>(null);
  const [kv, setKv] = useState(0);
  const [khAngle, setKhAngle] = useState(0);
  const [slidingDirection, setSlidingDirection] = useState(false);
  /** Relação kv/kh do kh crítico; null = não calcular. */
  const [criticalRatio, setCriticalRatio] = useState<number | null>(null);
  const [surcharge, setSurcharge] = useState<SurchargeParams | null>(null);
  const [bedrock, setBedrock] = useState<BedrockParams | null>(null);
  const [crack, setCrack] = useState<TensionCrackParams | null>(null);

  const [method, setMethod] = useState<Method>("bishop");

  const [surface, setSurface] = useState<SurfaceParams>({
    type: "sphere",
    x0: 2,
    y0: 0,
    z0: 14,
    radius: 15,
    rx: 15,
    ry: 15,
    rz: 15,
  });

  const [grid, setGrid] = useState<GridParams>({
    nx: 24,
    ny: 24,
    refine_border: false,
    refine_subdiv: 2,
  });

  const [searchLimits, setSearchLimits] = useState<SearchOptions>({});

  const [visibility, setVisibility] = useState<SceneVisibility>({
    slope: true,
    layers: true,
    waterTable: true,
    surface: true,
    columns: true,
    forceVectors: true,
    loads: true,
  });

  const [result, setResult] = useState<AnalyzeResponse | null>(null);
  /** Entradas que geraram o resultado na tela. */
  const [resultInputs, setResultInputs] = useState<CaseInputs | null>(null);
  const [drawdown, setDrawdown] = useState<DrawdownComparison | null>(null);
  const [seismic, setSeismic] = useState<SeismicComparison | null>(null);
  const [critical, setCritical] = useState<CriticalSeismic | null>(null);
  const [searchResult, setSearchResult] = useState<SearchResponse | null>(null);
  const [searchResultKey, setSearchResultKey] = useState("");
  const [khSearchResult, setKhSearchResult] = useState<SearchResponse | null>(null);
  const [khSearchResultKey, setKhSearchResultKey] = useState("");
  const [selectedColumnIndex, setSelectedColumnIndex] = useState<number | null>(null);

  const [identification, setIdentification] = useState<Identification>({ titulo: "", autor: "", observacoes: "" });
  const [notice, setNotice] = useState<FileNotice | null>(null);
  const [report, setReport] = useState<ReportData | null>(null);
  const captureRef = useRef<(() => string) | null>(null);

  const inputs: CaseInputs = normalizeCase({
    slope,
    soil,
    surface,
    grid,
    layers: useLayers ? layers : undefined,
    pore_pressure: porePressure.mode === "none" ? undefined : porePressure,
    kh: kh ?? undefined,
    kv: kh == null ? undefined : kv,
    kh_angle_deg: khAngle,
    // a opção fica junto da carga de comprimento finito, o caso em que ela faz diferença
    sliding_direction: slidingDirection && surcharge?.length != null && !slope.plan,
    critical: criticalRatio == null ? undefined : { kv_ratio: criticalRatio },
    surcharge: surcharge ?? undefined,
    bedrock: bedrock ?? undefined,
    tension_crack: crack ?? undefined,
    method,
  });
  const example = findExample(inputs);
  /** O resultado na tela corresponde às entradas atuais? */
  const upToDate = result != null && resultInputs != null && sameCase(inputs, resultInputs);

  const runAnalyze = useCallback(
    async (caseInputs: CaseInputs) => {
      setLoading(true);
      setError(null);
      const analyze = (payload: AnalyzeRequest) =>
        useApi ? analyzeSlope(payload, apiUrl) : analyzeInBrowser(payload);
      try {
        const run = await analyzeCase(caseInputs, analyze);
        if (!useApi) setEngineReady(true);
        setResult(run.result);
        setResultInputs(caseInputs);
        setDrawdown(run.drawdown);
        setSeismic(run.seismic);
        setCritical(run.critical);
        setSelectedColumnIndex(null);
        return savedResult(run);
      } catch (err) {
        // sem resultado antigo na tela: ele não corresponde aos parâmetros atuais
        setResult(null);
        setResultInputs(null);
        setDrawdown(null);
        setSeismic(null);
        setCritical(null);
        setSelectedColumnIndex(null);
        setError(err instanceof Error ? err.message : String(err));
        return null;
      } finally {
        setLoading(false);
      }
    },
    [apiUrl, useApi]
  );

  const { surface: _surface, grid: _grid, critical: _critical, ...ground } = normalizeCase(inputs);
  // com canto ou arco em planta, o núcleo não aceita a largura máxima
  const maxWidth = ground.slope.plan ? undefined : searchLimits.max_width;
  const tryRatios = maxWidth == null && surface.type === "ellipsoid" && searchLimits.try_ry_ratios === true;
  const searchPayload: SearchRequest = {
    ...ground,
    search: {
      ...searchLimits,
      max_width: maxWidth,
      // o site ainda não mostra o trecho central da ruptura: pede a busca só com o elipsoide
      flat_center: maxWidth != null ? false : undefined,
      // com largura máxima, a busca usa sempre o elipsoide com rx = rz, qualquer que seja a superfície atual
      surface_type: maxWidth != null ? "ellipsoid" : surface.type,
      try_ry_ratios: tryRatios || undefined,
      // com várias proporções, a da superfície atual não influi na busca
      ry_ratio: tryRatios || maxWidth != null ? 1 : surface.type === "ellipsoid" && surface.rx ? (surface.ry ?? 15) / surface.rx : 1,
      rz_ratio: maxWidth == null && surface.type === "ellipsoid" && surface.rx ? (surface.rz ?? 15) / surface.rx : 1,
      // sem y0, o núcleo centra a cunha na carga de comprimento finito
      // com canto ou arco em planta, a cunha fica no eixo de simetria
      y0: ground.slope.plan || ground.surcharge?.length != null ? undefined : surface.y0,
    },
  };

  const khSearchPayload: SearchRequest = {
    ...searchPayload,
    kh: undefined,
    kv: undefined,
    kh_angle_deg: undefined,
    sliding_direction: undefined,
    search: { ...searchPayload.search, objective: "kh", kv_ratio: criticalRatio ?? 0 },
  };

  const runSearch = async (payload: SearchRequest) => {
    const byKh = payload.search.objective === "kh";
    const store = byKh ? setKhSearchResult : setSearchResult;
    setLoading(true);
    setError(null);
    try {
      const res = await searchCase(payload, (req) =>
        useApi ? searchCriticalSurface(req, apiUrl) : searchInBrowser(req)
      );
      if (!useApi) setEngineReady(true);
      store(res);
      (byKh ? setKhSearchResultKey : setSearchResultKey)(searchKey(payload));
    } catch (err) {
      store(null);
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  };

  const handleApplyCandidate = (c: SurfaceCandidate) => {
    const nextSurface: SurfaceParams =
      c.surface_type === "sphere"
        ? { type: "sphere", x0: c.x0, y0: c.y0, z0: c.z0, radius: c.rx }
        : { type: "ellipsoid", x0: c.x0, y0: c.y0, z0: c.z0, rx: c.rx, ry: c.ry, rz: c.rz };
    // mesma malha da busca, para o FS da análise ser igual ao da tabela
    const nextGrid: GridParams =
      c.nx && c.ny ? { ...grid, nx: c.nx, ny: c.ny, refine_border: false } : grid;
    setSurface(nextSurface);
    setGrid(nextGrid);
    void runAnalyze({ ...inputs, surface: nextSurface, grid: nextGrid });
  };

  const loadCase = (entradas: CaseInputs, limits: SearchOptions) => {
    setSlope((prev) => ({ ...prev, profile: null, plan: null, ...entradas.slope }));
    setSoil(entradas.soil);
    setUseLayers(entradas.layers != null);
    if (entradas.layers) setLayers(entradas.layers);
    setPorePressure((prev) => ({ ...prev, water_profile: null, ...(entradas.pore_pressure ?? { mode: "none" }) }));
    setKh(entradas.kh ?? (entradas.kv ? 0 : null));
    setKv(entradas.kv ?? 0);
    setKhAngle(entradas.kh_angle_deg ?? 0);
    setSlidingDirection(entradas.sliding_direction ?? false);
    setCriticalRatio(entradas.critical?.kv_ratio ?? null);
    setSurcharge(entradas.surcharge ?? null);
    setBedrock(entradas.bedrock ?? null);
    setCrack(entradas.tension_crack ?? null);
    setMethod(entradas.method ?? "bishop");
    setSurface(entradas.surface);
    setGrid(entradas.grid);
    setSearchLimits(limits);
    setKhSearchResult(null);
    setSearchResult(null); // o ranking anterior era de outro talude
    setRightTab("results");
    return runAnalyze(entradas);
  };

  const handleLoadExample = ({ entradas, busca }: Example) => {
    setNotice(null);
    // o título e as observações eram do caso anterior
    setIdentification((prev) => ({ ...prev, titulo: "", observacoes: "" }));
    void loadCase(entradas, { ...busca });
  };

  const handleSave = () => {
    const file = buildAnalysisFile({
      version,
      date: new Date(),
      identification,
      inputs,
      limits: searchLimits,
      result: upToDate ? savedResult({ result, drawdown, seismic, critical }) : null,
    });
    const url = URL.createObjectURL(new Blob([JSON.stringify(file, null, 2)], { type: "application/json" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = fileName(identification.titulo);
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
    setNotice({
      kind: "ok",
      text: upToDate
        ? `Análise salva em ${link.download}.`
        : `Entradas salvas em ${link.download}, sem o FS: elas ainda não foram calculadas.`,
    });
  };

  const handleOpen = async (file: File) => {
    setNotice(null);
    let data: AnalysisFile;
    try {
      if (file.size > MAX_FILE_BYTES) throw new Error("O arquivo é grande demais para ser uma análise do GeoLEM3D.");
      data = parseAnalysisFile(await file.text());
    } catch (err) {
      // as entradas na tela não mudam
      setNotice({ kind: "error", text: err instanceof Error ? err.message : String(err) });
      return;
    }
    setIdentification(data.identificacao);
    const now = await loadCase(data.entradas, data.limites_busca);
    if (!now) {
      setNotice({ kind: "error", text: `${file.name} foi aberto, mas o cálculo falhou. Veja a mensagem em Resultados.` });
      return;
    }
    const difference = compareResult(data, now);
    setNotice(
      difference
        ? { kind: "warn", text: `⚠ ${difference}` }
        : {
            kind: "ok",
            text: `${file.name} aberto e recalculado${data.resultado ? ": o FS confere com o salvo" : ""}.`,
          }
    );
  };

  const handleReport = () => {
    if (!upToDate) return;
    setReport({
      version,
      date: new Date(),
      identification,
      exampleTitle: example?.titulo,
      inputs: normalizeCase(inputs),
      result,
      drawdown,
      seismic,
      critical,
      khSearch:
        criticalRatio != null && khSearchResult && khSearchResultKey === searchKey(khSearchPayload) ? khSearchResult : null,
      search: searchResult && searchResultKey === searchKey(searchPayload) ? searchResult : null,
      limits: searchLimits,
      image: captureRef.current?.() ?? null,
    });
  };
  const closeReport = useCallback(() => setReport(null), []);

  const reportBlocked = loading
    ? "Aguarde o fim do cálculo."
    : upToDate
      ? null
      : result
        ? "As entradas mudaram depois do último cálculo. Clique em Analisar para atualizar o resultado."
        : "O relatório precisa de um cálculo concluído.";

  useEffect(() => {
    void runAnalyze(inputs);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const status = error
    ? { cls: "error", text: "● Erro no cálculo" }
    : useApi
      ? { cls: "live", text: "● API FastAPI" }
      : engineReady
        ? { cls: "live", text: "● Cálculo no navegador" }
        : { cls: "loading", text: "● Carregando o Python no navegador…" };

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <strong>GeoLEM3D</strong>
          <span>Estabilidade de taludes 3D • Bishop e Spencer</span>
        </div>
        <div className={`status-pill ${status.cls}`}>{status.text}</div>
        <nav className="panel-toggles" aria-label="Painéis">
          <button aria-expanded={leftOpen} aria-controls="painel-dados" onClick={toggleLeft}>
            Dados
          </button>
          <button
            aria-expanded={rightOpen}
            aria-controls="painel-resultados"
            onClick={() => (rightOpen ? setRightOpen(false) : openRight())}
          >
            Resultados{rightOpen ? "" : error ? " • erro" : result ? ` • FS ${result.fs.toFixed(4)}` : ""}
          </button>
        </nav>
      </header>

      <main className={`workspace${leftOpen ? " left-open" : ""}${rightOpen ? " right-open" : ""}`}>
        <ParameterPanel
          filePanel={
            <FilePanel
              identification={identification}
              onIdentificationChange={setIdentification}
              loading={loading}
              reportBlocked={reportBlocked}
              notice={notice}
              onSave={handleSave}
              onOpen={(file) => void handleOpen(file)}
              onReport={handleReport}
            />
          }
          apiUrl={apiUrl}
          onApiUrlChange={setApiUrl}
          slope={slope}
          onSlopeChange={setSlope}
          soil={soil}
          onSoilChange={setSoil}
          layers={layers}
          onLayersChange={setLayers}
          useLayers={useLayers}
          onUseLayersChange={setUseLayers}
          porePressure={porePressure}
          onPorePressureChange={setPorePressure}
          kh={kh}
          onKhChange={setKh}
          kv={kv}
          onKvChange={setKv}
          khAngle={khAngle}
          onKhAngleChange={setKhAngle}
          slidingDirection={slidingDirection}
          onSlidingDirectionChange={setSlidingDirection}
          criticalRatio={criticalRatio}
          onCriticalRatioChange={setCriticalRatio}
          surcharge={surcharge}
          onSurchargeChange={setSurcharge}
          bedrock={bedrock}
          onBedrockChange={setBedrock}
          crack={crack}
          onCrackChange={setCrack}
          method={method}
          onMethodChange={setMethod}
          surface={surface}
          onSurfaceChange={setSurface}
          grid={grid}
          onGridChange={setGrid}
          searchLimits={searchLimits}
          onSearchLimitsChange={setSearchLimits}
          loading={loading}
          example={example}
          onLoadExample={handleLoadExample}
          onAnalyze={() => void runAnalyze(inputs)}
          onSearch={() => void runSearch(searchPayload)}
          onSearchKh={() => void runSearch(khSearchPayload)}
        />

        <section className="viewport-col">
          <div className="visibility-bar">
            {(
              [
                ["slope", "Talude"],
                ["layers", "Camadas"],
                ["waterTable", "Nível d'água"],
                ["surface", "Superfície"],
                ["columns", "Colunas"],
                ["forceVectors", "Vetores"],
                ["loads", "Cargas"],
              ] as Array<[keyof SceneVisibility, string]>
            ).map(([key, label]) => (
              <label key={key} className="toggle-chip">
                <input
                  type="checkbox"
                  checked={visibility[key]}
                  onChange={(e) => setVisibility({ ...visibility, [key]: e.target.checked })}
                />
                <span>{label}</span>
              </label>
            ))}
          </div>

          <SlopeScene3D
            slope={slope}
            surface={surface}
            layers={useLayers ? layers : []}
            porePressure={porePressure}
            kh={kh}
            kv={upToDate ? seismic?.kv ?? 0 : 0}
            khAngle={khAngle}
            directionDeg={upToDate ? result.direction_deg ?? null : null}
            surcharge={surcharge}
            bedrock={bedrock}
            crack={crack}
            crackBottom={crack ? crackFloor(crack, slope, soil, useLayers ? layers : null) : null}
            columns={result?.didactic?.columns ?? []}
            selectedColumnIndex={selectedColumnIndex}
            onSelectColumn={(idx) => {
              setSelectedColumnIndex(idx);
              if (idx != null) {
                setRightTab("didactic");
                openRight();
              }
            }}
            visibility={visibility}
            captureRef={captureRef}
          />
        </section>

        <aside id="painel-resultados" className="panel panel-right">
          <div className="tabs">
            <button
              className={rightTab === "results" ? "active" : ""}
              onClick={() => setRightTab("results")}
            >
              Resultados
            </button>
            <button
              className={rightTab === "didactic" ? "active" : ""}
              onClick={() => setRightTab("didactic")}
            >
              Didático
            </button>
          </div>
          {error && <div className="error-box" role="alert">{error}</div>}
          {rightTab === "results" ? (
            <ResultsPanel
              result={result}
              drawdown={drawdown}
              seismic={seismic}
              critical={critical}
              plan={resultInputs?.slope.plan}
              searchResult={searchResult}
              khSearchResult={khSearchResult}
              onApplyCandidate={handleApplyCandidate}
            />
          ) : (
            <DidacticPanel
              didactic={result?.didactic}
              selectedColumnIndex={selectedColumnIndex}
            />
          )}
        </aside>
      </main>
      {report && <ReportView data={report} onClose={closeReport} />}
    </div>
  );
};

export default App;
