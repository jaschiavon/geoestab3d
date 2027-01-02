import React from "react";
import { bishopValue, directionText, methodName, searchValue, seismicText, widthNotes } from "../analysis/run";
import { planName } from "../analysis/slope";
import type {
  AnalyzeResponse,
  CriticalSeismic,
  DrawdownComparison,
  PlanShape,
  SearchResponse,
  SeismicComparison,
  SurfaceCandidate,
} from "../types/geolem";

/** Mínimos locais de uma busca, pelo FS ou pelo kh crítico. */
const SearchCard: React.FC<{ search: SearchResponse; onApply: (candidate: SurfaceCandidate) => void }> = ({
  search,
  onApply,
}) => {
  const range = ([lo, hi]: [number, number]) => `${lo.toFixed(1)} a ${hi.toFixed(1)} m`;
  const byKh = search.critical.kh_critical != null;
  const name = byKh ? "kh crítico" : "FS";
  // ry só aparece se as superfícies não forem todas esféricas
  const showRy = search.candidates.some((c) => c.ry !== c.rx);
  const showCenter = search.candidates.some((c) => c.center_length);
  const showDirection = search.candidates.some((c) => c.direction_deg != null);
  const spencer = bishopValue(search.critical) != null;
  return (
    <div className="card-block">
      <h4>
        {byKh
          ? `Menor kh crítico (${spencer ? "Spencer" : "Bishop"}): ${seismicText(search.critical.kh_critical!, search.kv, 4)}`
          : `Superfície crítica${spencer ? " (Spencer)" : ""}: FS = ${search.critical.fs.toFixed(4)}`}
      </h4>
      {!byKh && !!search.kv && (
        <p className="example-note">Busca nos dois sentidos de kv. O menor FS é com ele para {search.kv > 0 ? "baixo" : "cima"}; a tabela é desse sentido.</p>
      )}
      {search.straight && (
        <div className="metrics-grid">
          <div className="metric-box">
            <span>{name} no eixo do canto ou arco</span>
            <strong>{searchValue(search.critical).toFixed(4)}</strong>
          </div>
          <div className="metric-box">
            <span>{name} do talude reto de mesma seção</span>
            <strong>{searchValue(search.straight).toFixed(4)}</strong>
          </div>
        </div>
      )}
      {search.warnings.length > 0 && (
        <div className="warning-box">
          {search.warnings.map((w, i) => (
            <div key={i}>⚠ {w}</div>
          ))}
        </div>
      )}
      <div className="table-wrap">
        <table className="data-table search-table">
          <thead>
            <tr>
              <th>{byKh ? "kh" : "FS"}</th>
              {spencer && <th>Bishop</th>}
              <th>Centro</th>
              <th>{showRy ? "Semieixos" : "Raio"}{showCenter && " e trecho"}</th>
              <th>Largura</th>
              {showDirection && <th>Direção</th>}
            </tr>
          </thead>
          <tbody>
            {search.candidates.map((c, idx) => (
              <tr key={idx}>
                <td>
                  <strong>{searchValue(c).toFixed(4)}</strong>
                  <button className="btn-link" onClick={() => onApply(c)}>
                    Aplicar
                  </button>
                </td>
                {spencer && <td>{bishopValue(c)?.toFixed(4) ?? "—"}</td>}
                <td>
                  <span>x0 {c.x0.toFixed(2)}</span>
                  <span>z0 {c.z0.toFixed(2)}</span>
                </td>
                <td>
                  <span>{showRy && "rx "}{c.rx.toFixed(2)}</span>
                  {showRy && <span>ry {c.ry.toFixed(2)}</span>}
                  {showCenter && <span>Lc {(c.center_length ?? 0).toFixed(2)}</span>}
                </td>
                <td>{c.width?.toFixed(1) ?? "—"}</td>
                {showDirection && <td>{c.direction_deg != null ? `${c.direction_deg.toFixed(1)}°` : "—"}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {widthNotes(search).map((note) => <p key={note} className="example-note">{note}</p>)}
      <p className="example-note">
        {showCenter && "Lc: comprimento do trecho central (m). "}
        {search.max_width != null && `Largura máxima da ruptura: ${search.max_width} m. `}
        Mínimos locais encontrados em {search.n_total} cálculos.
        {search.bounds && (
          <>
            {" "}Faixa inicial: x0 de {range(search.bounds.x0)}; z0 de {range(search.bounds.z0)}; cota
            mais baixa de {range(search.bounds.z_low)}.
          </>
        )}
      </p>
    </div>
  );
};

interface ResultsPanelProps {
  result: AnalyzeResponse | null;
  drawdown: DrawdownComparison | null;
  seismic: SeismicComparison | null;
  critical: CriticalSeismic | null;
  /** Forma em planta das entradas que geraram o resultado. */
  plan: PlanShape | null | undefined;
  searchResult: SearchResponse | null;
  khSearchResult: SearchResponse | null;
  onApplyCandidate: (candidate: SurfaceCandidate) => void;
}

export const ResultsPanel: React.FC<ResultsPanelProps> = ({
  result,
  drawdown,
  seismic,
  critical,
  plan,
  searchResult,
  khSearchResult,
  onApplyCandidate,
}) => {
  const searchCards = (
    <>
      {searchResult && <SearchCard search={searchResult} onApply={onApplyCandidate} />}
      {khSearchResult && <SearchCard search={khSearchResult} onApply={onApplyCandidate} />}
    </>
  );

  if (!result) {
    return (
      <div className="results-content">
        <div className="empty-state">
          Execute uma análise para visualizar o Fator de Segurança (FS), convergência e estatísticas da cunha.
        </div>
        {searchCards}
      </div>
    );
  }

  const fsColor = result.fs >= 1.5 ? "#10b981" : result.fs >= 1.0 ? "#f59e0b" : "#f43f5e";
  const history = result.history ?? [];
  const onBedrock = result.didactic?.columns.filter((c) => c.on_bedrock).length ?? 0;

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
        <div className="kpi-label">Fator de Segurança ({methodName(result.method)})</div>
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

      {result.fs_bishop != null && (
        <div className="card-block">
          <h4>Comparação dos métodos</h4>
          <div className="metrics-grid">
            <div className="metric-box">
              <span>FS de Spencer</span>
              <strong>{result.fs.toFixed(4)}</strong>
            </div>
            <div className="metric-box">
              <span>FS de Bishop, na mesma superfície</span>
              <strong>{result.fs_bishop.toFixed(4)}</strong>
            </div>
            <div className="metric-box">
              <span>Inclinação δ das forças entre colunas</span>
              <strong>{result.side_force_deg?.toFixed(1)}°</strong>
            </div>
          </div>
          <p className="example-note">
            O FS de Spencer é {Math.abs((result.fs / result.fs_bishop - 1) * 100).toFixed(1)}%{" "}
            {result.fs >= result.fs_bishop ? "maior" : "menor"} que o de Bishop. A superfície crítica de cada método pode ser
            outra: use a busca.
          </p>
        </div>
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
          <h4>Rebaixamento rápido{seismic && `, com ${seismicText(seismic.kh, seismic.kv)}`}</h4>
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
              <strong>{seismic.fs_static?.toFixed(4) ?? "sem solução"}</strong>
            </div>
            {seismic.fs_down != null && seismic.fs_up != null ? (
              [seismic.kv, -seismic.kv]
                .sort((a, b) => b - a)
                .map((kv) => (
                  <div key={kv} className="metric-box">
                    <span>FS com {seismicText(seismic.kh, kv)}</span>
                    <strong>{(kv > 0 ? seismic.fs_down! : seismic.fs_up!).toFixed(4)}</strong>
                  </div>
                ))
            ) : (
              <div className="metric-box">
                <span>FS com kh = {seismic.kh}{seismic.angle_deg ? ` a ${directionText(seismic.angle_deg)}` : ""}</span>
                <strong>{result.fs.toFixed(4)}</strong>
              </div>
            )}
            {seismic.fs_front != null && (
              <div className="metric-box">
                <span>FS com o mesmo sismo no sentido da descida</span>
                <strong>{seismic.fs_front.toFixed(4)}</strong>
              </div>
            )}
          </div>
          <p className="example-note">
            {seismic.fs_static != null
              ? `Variação de ${((result.fs / seismic.fs_static - 1) * 100).toFixed(1)}% na mesma superfície`
              : "Sem comparação com o caso sem sismo"}
            {seismic.kv ? `, com kv para ${seismic.kv > 0 ? "baixo" : "cima"}, o sentido mais desfavorável` : ""}.
            {seismic.fs_front != null &&
              (seismic.fs_front <= result.fs
                ? " No sentido da descida, o mesmo sismo é mais desfavorável: adote-o em projeto."
                : " Nesta superfície, o sismo oblíquo é mais desfavorável que no sentido da descida.")}{" "}
            Com sismo, a
            superfície crítica pode ser outra: use a busca, que considera o sismo informado.
          </p>
        </div>
      )}

      {critical && (
        <div className="card-block">
          <h4>kh crítico desta superfície ({critical.method === "spencer" ? "Spencer" : "Bishop"})</h4>
          {critical.kh == null ? (
            <p className="example-note">{critical.message}</p>
          ) : (
            <>
              <div className="metrics-grid">
                <div className="metric-box">
                  <span>kh para FS = 1</span>
                  <strong>{critical.kh.toFixed(4)}</strong>
                </div>
                {!!critical.kv && (
                  <div className="metric-box">
                    <span>kv correspondente, para {critical.kv > 0 ? "baixo" : "cima"}</span>
                    <strong>{Math.abs(critical.kv).toFixed(4)}</strong>
                  </div>
                )}
                {critical.kh_bishop != null && (
                  <div className="metric-box">
                    <span>kh por Bishop, na mesma superfície</span>
                    <strong>{critical.kh_bishop.toFixed(4)}</strong>
                  </div>
                )}
                {critical.side_force_deg != null && (
                  <div className="metric-box">
                    <span>Inclinação δ com esse kh</span>
                    <strong>{critical.side_force_deg.toFixed(1)}°</strong>
                  </div>
                )}
              </div>
              {!!critical.warnings?.length && (
                <div className="warning-box">
                  {critical.warnings.map((w) => (
                    <div key={w}>⚠ {w}</div>
                  ))}
                </div>
              )}
              <p className="example-note">
                Outra superfície pode ter kh crítico menor: use <strong>Buscar menor kh crítico</strong>.
              </p>
            </>
          )}
        </div>
      )}

      <div className="metrics-grid">
        {result.direction_deg != null && (
          <div className="metric-box">
            <span>Direção de deslizamento, a partir da descida do talude</span>
            <strong>{directionText(result.direction_deg)}</strong>
          </div>
        )}
        <div className="metric-box">
          <span>Colunas ativas</span>
          <strong>{result.n_active_columns}</strong>
        </div>
        {onBedrock > 0 && (
          <div className="metric-box">
            <span>Colunas no limite inferior</span>
            <strong>{onBedrock}</strong>
          </div>
        )}
        {result.tension_crack && (
          <div className="metric-box">
            <span>Trinca de tração: profundidade e cota do fundo</span>
            <strong>{result.tension_crack.depth.toFixed(2)} m; z = {result.tension_crack.z_bottom.toFixed(2)} m</strong>
          </div>
        )}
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

      {searchCards}
    </div>
  );
};
