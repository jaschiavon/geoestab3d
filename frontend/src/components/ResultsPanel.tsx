import React from "react";
import { planName } from "../analysis/slope";
import type {
  AnalyzeResponse,
  DrawdownComparison,
  PlanShape,
  SearchResponse,
  SeismicComparison,
  SurfaceCandidate,
} from "../types/geolem";

interface ResultsPanelProps {
  result: AnalyzeResponse | null;
  drawdown: DrawdownComparison | null;
  seismic: SeismicComparison | null;
  /** Forma em planta das entradas que geraram o resultado. */
  plan: PlanShape | null | undefined;
  searchResult: SearchResponse | null;
  onApplyCandidate: (candidate: SurfaceCandidate) => void;
}

export const ResultsPanel: React.FC<ResultsPanelProps> = ({
  result,
  drawdown,
  seismic,
  plan,
  searchResult,
  onApplyCandidate,
}) => {
  const range = ([lo, hi]: [number, number]) => `${lo.toFixed(1)} a ${hi.toFixed(1)} m`;
  // ry só aparece se as superfícies não forem todas esféricas
  const showRy = searchResult?.candidates.some((c) => c.ry !== c.rx) ?? false;
  const searchCard = searchResult && (
    <div className="card-block">
      <h4>Superfície crítica: FS = {searchResult.critical.fs.toFixed(4)}</h4>
      {searchResult.straight && (
        <div className="metrics-grid">
          <div className="metric-box">
            <span>FS no eixo do canto ou arco</span>
            <strong>{searchResult.critical.fs.toFixed(4)}</strong>
          </div>
          <div className="metric-box">
            <span>FS do talude reto de mesma seção</span>
            <strong>{searchResult.straight.fs.toFixed(4)}</strong>
          </div>
        </div>
      )}
      {searchResult.warnings.length > 0 && (
        <div className="warning-box">
          {searchResult.warnings.map((w, i) => (
            <div key={i}>⚠ {w}</div>
          ))}
        </div>
      )}
      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              <th>FS</th>
              <th>x0</th>
              <th>z0</th>
              <th>R/rx</th>
              {showRy && <th>ry</th>}
              <th></th>
            </tr>
          </thead>
          <tbody>
            {searchResult.candidates.map((c, idx) => (
              <tr key={idx}>
                <td><strong>{c.fs.toFixed(4)}</strong></td>
                <td>{c.x0.toFixed(2)}</td>
                <td>{c.z0.toFixed(2)}</td>
                <td>{c.rx.toFixed(2)}</td>
                {showRy && <td>{c.ry.toFixed(2)}</td>}
                <td>
                  <button className="btn-link" onClick={() => onApplyCandidate(c)}>
                    Aplicar
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="example-note">
        Mínimos locais encontrados em {searchResult.n_total} cálculos.
        {searchResult.bounds && (
          <>
            {" "}Faixa inicial: x0 de {range(searchResult.bounds.x0)}; z0 de {range(searchResult.bounds.z0)}; cota
            mais baixa de {range(searchResult.bounds.z_low)}.
          </>
        )}
      </p>
    </div>
  );

  if (!result) {
    return (
      <div className="results-content">
        <div className="empty-state">
          Execute uma análise para visualizar o Fator de Segurança (FS), convergência e estatísticas da cunha.
        </div>
        {searchCard}
      </div>
    );
  }

  const fsColor = result.fs >= 1.5 ? "#10b981" : result.fs >= 1.0 ? "#f59e0b" : "#f43f5e";
  const history = result.history ?? [];

  // SVG chart bounds
  const svgW = 320;
  const svgH = 120;
  const pad = 22;
  const vals = history.map((h) => h.fs_new);
  const minVal = vals.length ? Math.min(...vals) * 0.96 : 0.8;
  const maxVal = vals.length ? Math.max(...vals) * 1.04 : 2.0;
  const span = Math.max(maxVal - minVal, 0.05);

  const points = history
    .map((h, i) => {
      const x = history.length === 1 ? svgW / 2 : pad + (i / (history.length - 1)) * (svgW - pad * 2);
      const y = svgH - pad - ((h.fs_new - minVal) / span) * (svgH - pad * 2);
      return `${x},${y}`;
    })
    .join(" ");

  return (
    <div className="results-content">
      <div className="kpi-card" style={{ borderColor: fsColor }}>
        <div className="kpi-label">Fator de Segurança (Bishop 3D)</div>
        <div className="kpi-value" style={{ color: fsColor }}>
          {result.fs.toFixed(4)}
        </div>
        <div className="kpi-sub">
          {result.converged ? "Convergido" : "Não convergido"} • {result.iterations} iterações •{" "}
          {result.surface_type}
        </div>
      </div>

      {plan && (
        <p className="example-note">
          Este FS vale para a ruptura no eixo do {planName(plan)}. Um trecho reto ao lado pode ter FS menor: use a busca,
          que calcula os dois.
        </p>
      )}

      {result.stages && drawdown && (
        <div className="card-block">
          <h4>Rebaixamento rápido em três estágios</h4>
          <div className="metrics-grid">
            <div className="metric-box">
              <span>1. FS antes (água em z = {drawdown.z_initial} m)</span>
              <strong>{result.stages.fs_before.toFixed(4)}</strong>
            </div>
            <div className="metric-box">
              <span>2. FS não drenado (água em z = {drawdown.z_final} m)</span>
              <strong>{result.stages.fs_undrained.toFixed(4)}</strong>
            </div>
            <div className="metric-box">
              <span>3. FS da análise</span>
              <strong>{result.stages.fs_final.toFixed(4)}</strong>
            </div>
          </div>
          <p className="example-note">
            No estágio 3, {result.stages.n_undrained} colunas usam a resistência não drenada e{" "}
            {result.stages.n_drained}, a drenada, por ser menor.
            {result.stages.n_free_draining > 0 && ` Outras ${result.stages.n_free_draining} estão em solo drenante.`} A
            superfície crítica pode ser outra: use a busca, que considera os três estágios.
          </p>
        </div>
      )}

      {drawdown && !result.stages && (
        <div className="card-block">
          <h4>Rebaixamento rápido{seismic && `, com kh = ${seismic.kh}`}</h4>
          <div className="metrics-grid">
            <div className="metric-box">
              <span>FS antes (água em z = {drawdown.z_initial} m)</span>
              <strong>{drawdown.fs_initial.toFixed(4)}</strong>
            </div>
            <div className="metric-box">
              <span>FS depois (água em z = {drawdown.z_final} m)</span>
              <strong>{result.fs.toFixed(4)}</strong>
            </div>
          </div>
          <p className="example-note">
            Variação de {((result.fs / drawdown.fs_initial - 1) * 100).toFixed(1)}% na mesma superfície. A superfície
            crítica pode ser outra: use a busca, que considera a condição após o rebaixamento.
          </p>
        </div>
      )}

      {seismic && (
        <div className="card-block">
          <h4>Sismo pseudoestático</h4>
          <div className="metrics-grid">
            <div className="metric-box">
              <span>FS sem sismo{drawdown && " (após o rebaixamento)"}</span>
              <strong>{seismic.fs_static.toFixed(4)}</strong>
            </div>
            <div className="metric-box">
              <span>FS com kh = {seismic.kh}</span>
              <strong>{result.fs.toFixed(4)}</strong>
            </div>
          </div>
          <p className="example-note">
            Variação de {((result.fs / seismic.fs_static - 1) * 100).toFixed(1)}% na mesma superfície. Com sismo, a
            superfície crítica pode ser outra: use a busca, que considera o kh informado.
          </p>
        </div>
      )}

      <div className="metrics-grid">
        <div className="metric-box">
          <span>Colunas ativas</span>
          <strong>{result.n_active_columns}</strong>
        </div>
        <div className="metric-box">
          <span>Volume</span>
          <strong>{result.total_volume.toFixed(1)} m³</strong>
        </div>
        <div className="metric-box">
          <span>Peso total</span>
          <strong>{result.total_weight.toFixed(0)} kN</strong>
        </div>
        <div className="metric-box">
          <span>Status</span>
          <strong>{result.status}</strong>
        </div>
      </div>

      {result.warnings.length > 0 && (
        <div className="warning-box">
          {result.warnings.map((w, i) => (
            <div key={i}>⚠ {w}</div>
          ))}
        </div>
      )}

      {history.length > 0 && (
        <div className="card-block">
          <h4>Convergência de FS</h4>
          <svg viewBox={`0 0 ${svgW} ${svgH}`} className="conv-chart">
            <line x1={pad} y1={svgH - pad} x2={svgW - pad} y2={svgH - pad} stroke="#334155" />
            <line x1={pad} y1={pad} x2={pad} y2={svgH - pad} stroke="#334155" />
            <polyline fill="none" stroke="#38bdf8" strokeWidth="2.2" points={points} />
            {history.map((h, i) => {
              const x = history.length === 1 ? svgW / 2 : pad + (i / (history.length - 1)) * (svgW - pad * 2);
              const y = svgH - pad - ((h.fs_new - minVal) / span) * (svgH - pad * 2);
              return <circle key={i} cx={x} cy={y} r="3" fill="#facc15" />;
            })}
            <text x={pad} y={14} fill="#94a3b8" fontSize="10">
              {maxVal.toFixed(3)}
            </text>
            <text x={pad} y={svgH - 6} fill="#94a3b8" fontSize="10">
              {minVal.toFixed(3)}
            </text>
          </svg>
        </div>
      )}

      {searchCard}
    </div>
  );
};
