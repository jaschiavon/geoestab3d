import React from "react";
import type { DidacticColumn, DidacticPayload, SurfaceParams } from "../types/geolem";

interface DidacticPanelProps {
  didactic: DidacticPayload | null | undefined;
  selectedColumnIndex: number | null;
  surface: SurfaceParams;
}

export const DidacticPanel: React.FC<DidacticPanelProps> = ({
  didactic,
  selectedColumnIndex,
  surface,
}) => {
  const columns = didactic?.columns ?? [];
  const selected: DidacticColumn | null =
    selectedColumnIndex != null && columns[selectedColumnIndex]
      ? columns[selectedColumnIndex]
      : columns[0] ?? null;

  const summary = didactic?.summary;
  const center = surface.type === "ellipsoid" ? surface.center_length ?? 0 : 0;
  const spencer = summary?.method === "spencer";
  const resisting = selected?.shear_resistance ?? selected?.resisting_term;

  return (
    <div className="didactic-content">
      <div className="card-block">
        <h4>Equações — {spencer ? "Spencer 3D" : "Bishop 3D Simplificado"}</h4>
        <div className="eq-box">
          <code>
            {didactic?.equations?.fs_formula ??
              "FS = Σ (R_i·b_i) / Σ (D_i·b_i)"}
          </code>
        </div>
        {didactic?.equations?.moment_arm && (
          <div className="eq-box">
            <code>{didactic.equations.moment_arm}</code>
          </div>
        )}
        {center > 0 && (
          <div className="eq-box">
            <code>
              No trecho central, |y − y0| ≤ {center / 2} m, a seção é a do meio do elipsoide: α_y = 0{spencer ? "" : " e b_i = R"}. Nas
              pontas, a distância em y conta a partir do fim dele.
            </code>
          </div>
        )}
        {spencer &&
          (["normal", "side_force", "horizontal"] as const).map((key) => (
            <div key={key} className="eq-box">
              <code>{didactic?.equations?.[key]}</code>
            </div>
          ))}
        {didactic?.equations?.resisting_term && (
          <div className="eq-box">
            <code>{didactic.equations.resisting_term}</code>
          </div>
        )}
        {didactic?.equations?.driving_term && (
          <div className="eq-box">
            <code>{didactic.equations.driving_term}</code>
          </div>
        )}
        {columns.some((c) => (c.surcharge_load ?? 0) > 0) && (
          <div className="eq-box">
            <code>{didactic?.equations?.surcharge}</code>
          </div>
        )}
        {!spencer && columns.some((c) => c.z_cg != null) && (
          <div className="eq-box">
            <code>{didactic?.equations?.seismic}</code>
          </div>
        )}
        {didactic?.equations?.direction && (
          <div className="eq-box">
            <code>{didactic.equations.direction}</code>
          </div>
        )}
        {columns.some((c) => c.seismic_vertical) && (
          <div className="eq-box">
            <code>{didactic?.equations?.seismic_vertical}</code>
          </div>
        )}
        {!spencer && columns.some((c) => c.crack_driving) && (
          <div className="eq-box">
            <code>{didactic?.equations?.tension_crack}</code>
          </div>
        )}
        {columns.some((c) => c.staged) && (
          <div className="eq-box">
            <code>
              τ_ff = [(K_f − K_c)·τ(K_c=1) + (K_c − 1)·τ(K_c=K_f)] / (K_f − 1); nas colunas não drenadas, c' = τ_ff e φ' = 0
            </code>
          </div>
        )}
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
            {center > 0 && (
              <div><span>Parte da superfície</span><strong>{Math.abs(selected.y - surface.y0) <= center / 2 ? "Trecho central" : "Ponta"}</strong></div>
            )}
            <div><span>Camada na base</span><strong>{selected.layer_name ?? "Homogêneo"}</strong></div>
            {columns.some((c) => c.on_bedrock) && (
              <div><span>Base da coluna</span><strong>{selected.on_bedrock ? "No limite inferior" : "Na esfera ou no elipsoide"}</strong></div>
            )}
            {columns.some((c) => c.at_crack) && (
              <div><span>Parede da trinca de tração</span><strong>{selected.at_crack ? "Encosta na coluna" : "Não"}</strong></div>
            )}
            <div><span>Peso W</span><strong>{(selected.weight ?? 0).toFixed(2)} kN</strong></div>
            <div><span>Poropressão u</span><strong>{(selected.pore_pressure ?? selected.u ?? 0).toFixed(2)} kPa</strong></div>
            {(selected.water_load ?? 0) > 0 && (
              <>
                <div><span>Água externa: peso Pw</span><strong>{selected.water_load!.toFixed(2)} kN</strong></div>
                {!spencer && (
                  <div><span>Água externa: empuxo Hw</span><strong>{(selected.water_resisting ?? 0).toFixed(2)} kN</strong></div>
                )}
              </>
            )}
            {(selected.surcharge_load ?? 0) > 0 && (
              <div><span>Sobrecarga Q</span><strong>{selected.surcharge_load!.toFixed(2)} kN</strong></div>
            )}
            {selected.z_cg != null && (
              <>
                <div><span>Cota do centro de gravidade z_cg</span><strong>{selected.z_cg.toFixed(2)} m</strong></div>
                <div><span>Cotas do topo e da base</span><strong>{(selected.z_top ?? 0).toFixed(2)} e {(selected.z_base ?? 0).toFixed(2)} m</strong></div>
                {selected.alpha_slide_deg == null && !spencer && (
                  <div><span>Parcela do sismo S</span><strong>{(selected.seismic_driving ?? 0).toFixed(2)} kN</strong></div>
                )}
              </>
            )}
            {!!selected.seismic_vertical && (
              <div><span>Sismo vertical V (positivo para baixo)</span><strong>{selected.seismic_vertical.toFixed(2)} kN</strong></div>
            )}
            {!spencer && !!selected.crack_driving && (
              <div><span>Empuxo da água da trinca T</span><strong>{selected.crack_driving.toFixed(2)} kN</strong></div>
            )}
            {selected.staged && (
              <>
                <div><span>Resistência no estágio 3</span><strong>{selected.staged.strength}</strong></div>
                {selected.staged.tau_undrained != null && (
                  <>
                    <div><span>Estágio 1: σ'fc e τfc</span><strong>{selected.staged.sigma_fc!.toFixed(2)} e {selected.staged.tau_fc!.toFixed(2)} kPa</strong></div>
                    <div><span>Razão de adensamento K_c</span><strong>{selected.staged.kc != null ? selected.staged.kc.toFixed(3) : "sem interpolação"}</strong></div>
                    <div><span>Resistência não drenada τ_ff</span><strong>{selected.staged.tau_undrained.toFixed(2)} kPa</strong></div>
                    <div><span>Resistência drenada</span><strong>{selected.staged.tau_drained!.toFixed(2)} kPa</strong></div>
                  </>
                )}
              </>
            )}
            <div><span>Altura h</span><strong>{(selected.height ?? 0).toFixed(2)} m</strong></div>
            <div><span>Área em planta A_p</span><strong>{selected.area_plan != null ? `${selected.area_plan.toFixed(4)} m²` : "—"}</strong></div>
            <div><span>Inclinação α_x</span><strong>{selected.alpha_x_deg != null ? `${selected.alpha_x_deg.toFixed(2)}°` : "—"}</strong></div>
            {selected.alpha_slide_deg != null && (
              <div><span>Inclinação α na direção de deslizamento</span><strong>{selected.alpha_slide_deg.toFixed(2)}°</strong></div>
            )}
            <div><span>cos θ</span><strong>{selected.cos_theta != null ? selected.cos_theta.toFixed(4) : "—"}</strong></div>
            {selected.spencer && (
              <>
                <div><span>Normal total N</span><strong>{selected.spencer.normal.toFixed(2)} kN</strong></div>
                <div><span>Força horizontal externa H</span><strong>{selected.spencer.horizontal_load.toFixed(2)} kN</strong></div>
                <div><span>Força entre colunas X</span><strong>{selected.spencer.side_force.toFixed(2)} kN</strong></div>
              </>
            )}
            <div><span>m_α</span><strong>{selected.m_alpha != null ? selected.m_alpha.toFixed(4) : "—"}</strong></div>
            <div><span>Parcela resistente R</span><strong>{resisting != null ? `${resisting.toFixed(2)} kN` : "—"}</strong></div>
            <div><span>Parcela solicitante D</span><strong>{selected.driving_term != null ? `${selected.driving_term.toFixed(2)} kN` : "—"}</strong></div>
            <div><span>Braço de momento b</span><strong>{selected.arm != null ? `${selected.arm.toFixed(2)} m` : "—"}</strong></div>
          </div>
        )}
      </div>

      {summary && (
        <div className="card-block">
          <h4>Somatórios (todas as colunas)</h4>
          <div className="kv-list">
            {summary.direction_deg != null && (
              <div><span>Direção de deslizamento a</span><strong>{Number(summary.direction_deg).toFixed(2)}°</strong></div>
            )}
            <div><span>Momento resistente Σ (R·b)</span><strong>{Number(summary.resisting_sum).toFixed(0)} kN·m</strong></div>
            <div><span>Momento motor Σ (D·b)</span><strong>{Number(summary.driving_sum).toFixed(0)} kN·m</strong></div>
            <div><span>FS = Σ (R·b) / Σ (D·b)</span><strong>{Number(summary.rebuilt_fs).toFixed(4)}</strong></div>
            {spencer && (
              <>
                <div><span>Forças horizontais resistentes</span><strong>{Number(summary.resisting_force).toFixed(0)} kN</strong></div>
                <div><span>Forças horizontais motoras</span><strong>{Number(summary.driving_force).toFixed(0)} kN</strong></div>
                <div><span>FS pelas forças</span><strong>{(Number(summary.resisting_force) / Number(summary.driving_force)).toFixed(4)}</strong></div>
                <div><span>Inclinação δ das forças entre colunas</span><strong>{Number(summary.side_force_deg).toFixed(2)}°</strong></div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
