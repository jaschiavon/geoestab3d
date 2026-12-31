import React, { useCallback, useEffect, useState } from "react";
import {
  analyzeSlope,
  DEFAULT_API_BASE_URL,
  searchCriticalSurface,
} from "./api/client";
import { DidacticPanel } from "./components/DidacticPanel";
import { ParameterPanel } from "./components/ParameterPanel";
import { ResultsPanel } from "./components/ResultsPanel";
import { SlopeScene3D } from "./components/SlopeScene3D";
import { analyzeInBrowser, searchInBrowser } from "./engine";
import { findExample, type CaseInputs, type Example } from "./examples";
import type {
  AnalyzeRequest,
  AnalyzeResponse,
  DrawdownComparison,
  GridParams,
  PorePressureParams,
  SceneVisibility,
  SearchLimits,
  SearchResponse,
  SlopeParams,
  SoilLayer,
  SoilParams,
  SurfaceCandidate,
  SurfaceParams,
} from "./types/geolem";

/** Abaixo desta largura cabe só um painel ao lado da cena; abaixo de 768 px (CSS), ele cobre a cena. */
const NARROW = window.matchMedia("(max-width: 1099px)");
const PHONE = window.matchMedia("(max-width: 767px)");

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

  const [searchLimits, setSearchLimits] = useState<SearchLimits>({});

  const [visibility, setVisibility] = useState<SceneVisibility>({
    slope: true,
    layers: true,
    waterTable: true,
    surface: true,
    columns: true,
    forceVectors: true,
  });

  const [result, setResult] = useState<AnalyzeResponse | null>(null);
  const [drawdown, setDrawdown] = useState<DrawdownComparison | null>(null);
  const [searchResult, setSearchResult] = useState<SearchResponse | null>(null);
  const [selectedColumnIndex, setSelectedColumnIndex] = useState<number | null>(null);

  const inputs: CaseInputs = {
    slope,
    soil,
    surface,
    grid,
    layers: useLayers ? layers : undefined,
    pore_pressure: porePressure.mode === "none" ? undefined : porePressure,
  };

  const runAnalyze = useCallback(
    async (caseInputs: CaseInputs) => {
      setLoading(true);
      setError(null);
      const analyze = (payload: AnalyzeRequest) =>
        useApi ? analyzeSlope(payload, apiUrl) : analyzeInBrowser(payload);
      const pore = caseInputs.pore_pressure;
      try {
        const res = await analyze({ ...caseInputs, include_didactic: true });
        let comparison: DrawdownComparison | null = null;
        if (pore?.mode === "drawdown") {
          const before = await analyze({
            ...caseInputs,
            pore_pressure: { ...pore, mode: "piezometric", water_profile: null },
            include_didactic: false,
          });
          comparison = { z_initial: pore.z_water ?? 0, z_final: pore.z_drawdown ?? 0, fs_initial: before.fs };
        }
        if (!useApi) setEngineReady(true);
        setResult(res);
        setDrawdown(comparison);
        setSelectedColumnIndex(null);
      } catch (err) {
        // sem resultado antigo na tela: ele não corresponde aos parâmetros atuais
        setResult(null);
        setDrawdown(null);
        setSelectedColumnIndex(null);
        setError(err instanceof Error ? err.message : String(err));
      } finally {
        setLoading(false);
      }
    },
    [apiUrl, useApi]
  );

  const runSearch = useCallback(async () => {
    setLoading(true);
    setError(null);
    const payload = {
      slope,
      soil,
      search: {
        ...searchLimits,
        surface_type: surface.type,
        ry_ratio: surface.type === "ellipsoid" && surface.rx ? (surface.ry ?? 15) / surface.rx : 1,
        rz_ratio: surface.type === "ellipsoid" && surface.rx ? (surface.rz ?? 15) / surface.rx : 1,
        y0: surface.y0,
      },
      layers: useLayers ? layers : undefined,
      pore_pressure: porePressure.mode === "none" ? undefined : porePressure,
    };
    try {
      const res = useApi ? await searchCriticalSurface(payload, apiUrl) : await searchInBrowser(payload);
      if (!useApi) setEngineReady(true);
      setSearchResult(res);
    } catch (err) {
      setSearchResult(null);
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, [apiUrl, layers, porePressure, searchLimits, slope, soil, surface, useApi, useLayers]);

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

  const handleLoadExample = ({ entradas }: Example) => {
    setSlope(entradas.slope);
    setSoil(entradas.soil);
    setUseLayers(entradas.layers != null);
    if (entradas.layers) setLayers(entradas.layers);
    setPorePressure((prev) => ({ ...prev, water_profile: null, ...(entradas.pore_pressure ?? { mode: "none" }) }));
    setSurface(entradas.surface);
    setGrid(entradas.grid);
    setSearchLimits({});
    setSearchResult(null); // o ranking anterior era de outro talude
    setRightTab("results");
    void runAnalyze(entradas);
  };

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
          <span>Estabilidade de taludes 3D • Bishop 3D Simplificado</span>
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
          surface={surface}
          onSurfaceChange={setSurface}
          grid={grid}
          onGridChange={setGrid}
          searchLimits={searchLimits}
          onSearchLimitsChange={setSearchLimits}
          loading={loading}
          example={findExample(inputs)}
          onLoadExample={handleLoadExample}
          onAnalyze={() => void runAnalyze(inputs)}
          onSearch={() => void runSearch()}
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
              searchResult={searchResult}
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
    </div>
  );
};

export default App;
