import React from "react";
import type { DidacticColumn, DidacticPayload } from "../types/geoestab";

interface DidacticPanelProps {
  didactic: DidacticPayload | null | undefined;
  selectedColumnIndex: number | null;
}

export const DidacticPanel: React.FC<DidacticPanelProps> = ({
  didactic,
  selectedColumnIndex,
}) => {
  const columns = didactic?.columns ?? [];
  const selected: DidacticColumn | null =
    selectedColumnIndex != null && columns[selectedColumnIndex]
      ? columns[selectedColumnIndex]
      : columns[0] ?? null;

  return (
    <div className="didactic-content">
      <div className="card-block">
        <h4>Equações — {didactic?.method ?? "Bishop 3D Simplificado"}</h4>
        <div className="eq-box">
          <code>
            {didactic?.equations?.fs ??
              "FS = Σ [ (c'·A_i·cosγ + (W_i - u_i·A_p)·tanφ') / m_α,i ] / Σ [ W_i·sinα_x,i ]"}
          </code>
        </div>
        <div className="eq-box">
          <code>
            {didactic?.equations?.m_alpha ?? "m_α,i = cosγ + (sinα_x,i · tanφ') / FS"}
          </code>
        </div>
      </div>

      <div className="card-block">
        <h4>Coluna Selecionada {selectedColumnIndex != null ? `#${selectedColumnIndex}` : "(exemplo)"}</h4>
        {!selected ? (
          <div className="empty-state">Clique em uma coluna na cena 3D para inspecionar seus valores.</div>
        ) : (
          <div className="kv-list">
            <div><span>Coordenadas (x, y)</span><strong>({selected.x.toFixed(2)}, {selected.y.toFixed(2)}) m</strong></div>
            <div><span>Camada na base</span><strong>{selected.layer_name ?? "Homogêneo"}</strong></div>
            <div><span>Peso W</span><strong>{(selected.weight ?? 0).toFixed(2)} kN</strong></div>
            <div><span>Poropressão u</span><strong>{(selected.pore_pressure ?? selected.u ?? 0).toFixed(2)} kPa</strong></div>
            <div><span>Altura h</span><strong>{(selected.height ?? 0).toFixed(2)} m</strong></div>
            <div><span>Inclinação α_x</span><strong>{selected.alpha_x_deg != null ? `${selected.alpha_x_deg.toFixed(2)}°` : "—"}</strong></div>
            <div><span>m_α</span><strong>{selected.m_alpha != null ? selected.m_alpha.toFixed(4) : "—"}</strong></div>
            <div><span>Parcela resistente</span><strong>{selected.resisting_term != null ? `${selected.resisting_term.toFixed(2)} kN` : "—"}</strong></div>
            <div><span>Parcela solicitante</span><strong>{selected.driving_term != null ? `${selected.driving_term.toFixed(2)} kN` : "—"}</strong></div>
          </div>
        )}
      </div>
    </div>
  );
};
