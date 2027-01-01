import React, { useEffect, useRef } from "react";
import { assumptions, inputRows, limitsText, type ReportData } from "../analysis/report";

interface ReportViewProps {
  data: ReportData;
  onClose: () => void;
}

/** Prévia do relatório. Na impressão, só ela aparece (ver @media print em index.css). */
export const ReportView: React.FC<ReportViewProps> = ({ data, onClose }) => {
  const { identification: id, inputs, result, drawdown, seismic, search, limits, image } = data;
  const printRef = useRef<HTMLButtonElement>(null);
  const title = id.titulo.trim() || data.exampleTitle || "Análise de estabilidade de talude";

  useEffect(() => {
    // o título da página vira o nome sugerido para o PDF
    const previous = document.title;
    document.title = `GeoLEM3D - ${title}`;
    printRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      document.title = previous;
      window.removeEventListener("keydown", onKey);
    };
  }, [onClose, title]);

  const userLimits = limitsText(limits);
  const warnings = [...result.warnings, ...(search?.warnings ?? []).map((w) => `Busca: ${w}`)];

  return (
    <div className="report-overlay" role="dialog" aria-modal="true" aria-label="Relatório da análise">
      <div className="report-toolbar">
        <span>Para gerar um PDF, escolha “Salvar como PDF” na janela de impressão.</span>
        <button ref={printRef} className="btn-primary" onClick={() => window.print()}>
          Imprimir ou salvar em PDF
        </button>
        <button className="btn-secondary" onClick={onClose}>
          Fechar
        </button>
      </div>

      <article className="report">
        <header>
          <p className="report-kicker">GeoLEM3D • Relatório de estabilidade de talude em 3D</p>
          <h1>{title}</h1>
          <p>
            {id.autor.trim() && <>Autor: {id.autor.trim()} • </>}
            {data.date.toLocaleString("pt-BR", { dateStyle: "long", timeStyle: "short" })}
          </p>
        </header>

        <section>
          <h2>Resultado</h2>
          <div className="report-fs">
            {drawdown && (
              <div>
                <span>
                  FS antes do rebaixamento (água em z = {drawdown.z_initial} m)
                  {seismic && `, com kh = ${seismic.kh}`}
                </span>
                <strong>{drawdown.fs_initial.toFixed(4)}</strong>
              </div>
            )}
            {result.stages && drawdown && (
              <div>
                <span>FS não drenado (estágio 2, água em z = {drawdown.z_final} m)</span>
                <strong>{result.stages.fs_undrained.toFixed(4)}</strong>
              </div>
            )}
            {seismic && (
              <div>
                <span>{drawdown ? "FS depois do rebaixamento, sem sismo" : "FS sem sismo"}</span>
                <strong>{seismic.fs_static.toFixed(4)}</strong>
              </div>
            )}
            <div>
              <span>
                {result.stages ? "FS da análise (estágio 3)" : drawdown ? `FS depois do rebaixamento (água em z = ${drawdown.z_final} m)` : "Fator de segurança (FS)"}
                {seismic && `, com kh = ${seismic.kh}`}
              </span>
              <strong>{result.fs.toFixed(4)}</strong>
            </div>
          </div>
          <table>
            <tbody>
              <tr>
                <th scope="row">Convergência</th>
                <td>
                  {result.converged ? "Convergiu" : "Não convergiu"} em {result.iterations} iterações
                </td>
              </tr>
              <tr>
                <th scope="row">Colunas ativas</th>
                <td>{result.n_active_columns}</td>
              </tr>
              {result.stages && (
                <tr>
                  <th scope="row">Resistência no estágio 3</th>
                  <td>
                    {result.stages.n_undrained} colunas com a não drenada; {result.stages.n_drained} com a drenada, que é
                    menor; {result.stages.n_free_draining} em solo drenante
                  </td>
                </tr>
              )}
              <tr>
                <th scope="row">Volume da cunha</th>
                <td>{result.total_volume.toFixed(1)} m³</td>
              </tr>
              <tr>
                <th scope="row">Peso da cunha</th>
                <td>{result.total_weight.toFixed(0)} kN</td>
              </tr>
            </tbody>
          </table>
          {warnings.length > 0 && (
            <div className="report-warnings">
              <strong>Avisos do cálculo</strong>
              <ul>
                {warnings.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            </div>
          )}
        </section>

        <section>
          <h2>Dados de entrada</h2>
          <table>
            <tbody>
              {inputRows(inputs).map(([label, value], i) => (
                <tr key={i}>
                  <th scope="row">{label}</th>
                  <td>{value}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        <figure>
          {image ? (
            <>
              <img src={image} alt="Vista 3D do talude e da superfície de ruptura" />
              <figcaption>
                Vista 3D com o ângulo e os itens escolhidos na tela. Vermelho: superfície de ruptura; azul-claro: água e
                peso das colunas; setas verdes: resistência.{inputs.surcharge && " Laranja: sobrecarga."}
                {inputs.kh && " Seta roxa: sentido do sismo."}
                {inputs.layers && " Faixas bege, anil, verde-limão e cinza: camadas, na ordem da tabela."}
              </figcaption>
            </>
          ) : (
            <figcaption>Vista 3D indisponível: o navegador está sem WebGL.</figcaption>
          )}
        </figure>

        {search && (
          <section>
            <h2>Busca da superfície crítica</h2>
            <p>
              Menor FS encontrado: <strong>{search.critical.fs.toFixed(4)}</strong>, em {search.n_total} cálculos.{" "}
              {userLimits ? `Limites informados: ${userLimits}.` : "Limites calculados pela geometria do talude."}
              {limits.try_ry_ratios && inputs.surface.type === "ellipsoid" && " Foram testadas várias proporções ry/rx do elipsoide."}
              {drawdown && " A busca considera a condição após o rebaixamento."}
              {search.straight && (
                <>
                  {" "}Talude reto de mesma seção: <strong>{search.straight.fs.toFixed(4)}</strong>.
                </>
              )}
            </p>
            <table className="report-candidates">
              <thead>
                <tr>
                  {["FS", "x0 (m)", "y0 (m)", "z0 (m)", "rx (m)", "ry (m)", "rz (m)", "Malha"].map((h) => (
                    <th key={h} scope="col">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {search.candidates.map((c, i) => (
                  <tr key={i}>
                    <td>{c.fs.toFixed(4)}</td>
                    {[c.x0, c.y0, c.z0, c.rx, c.ry, c.rz].map((v, k) => (
                      <td key={k}>{v.toFixed(2)}</td>
                    ))}
                    <td>{c.nx && c.ny ? `${c.nx} × ${c.ny}` : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        )}

        {id.observacoes.trim() && (
          <section>
            <h2>Observações</h2>
            <p className="report-notes">{id.observacoes.trim()}</p>
          </section>
        )}

        <section>
          <h2>Hipóteses e limitações</h2>
          <ul>
            {assumptions(inputs, search != null).map((a) => (
              <li key={a}>{a}</li>
            ))}
          </ul>
        </section>

        <footer>
          Gerado pelo GeoLEM3D {data.version}, software didático de código aberto (licença MIT):
          https://jaschiavon.github.io/geolem3d/
        </footer>
      </article>
    </div>
  );
};
