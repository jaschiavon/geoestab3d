import React, { useRef } from "react";
import type { Identification } from "../analysis/file";

export interface FileNotice {
  kind: "ok" | "warn" | "error";
  text: string;
}

interface FilePanelProps {
  identification: Identification;
  onIdentificationChange: (val: Identification) => void;
  loading: boolean;
  /** Motivo para o relatório não estar disponível; null se estiver. */
  reportBlocked: string | null;
  notice: FileNotice | null;
  onSave: () => void;
  onOpen: (file: File) => void;
  onReport: () => void;
}

export const FilePanel: React.FC<FilePanelProps> = ({
  identification,
  onIdentificationChange,
  loading,
  reportBlocked,
  notice,
  onSave,
  onOpen,
  onReport,
}) => {
  const fileRef = useRef<HTMLInputElement>(null);
  const set = (change: Partial<Identification>) => onIdentificationChange({ ...identification, ...change });

  return (
    <div className="panel-section">
      <h3>Arquivo e relatório</h3>
      <details>
        <summary>Identificação (opcional)</summary>
        <label className="field">
          <span>Título</span>
          <input maxLength={200} value={identification.titulo} onChange={(e) => set({ titulo: e.target.value })} />
        </label>
        <label className="field">
          <span>Autor</span>
          <input maxLength={200} value={identification.autor} onChange={(e) => set({ autor: e.target.value })} />
        </label>
        <label className="field">
          <span>Observações</span>
          <textarea
            rows={3}
            maxLength={5000}
            value={identification.observacoes}
            onChange={(e) => set({ observacoes: e.target.value })}
          />
        </label>
      </details>
      <div className="grid-2 mt-6">
        <button className="btn-secondary" onClick={onSave}>
          Salvar análise
        </button>
        <button className="btn-secondary" disabled={loading} onClick={() => fileRef.current?.click()}>
          Abrir análise
        </button>
      </div>
      <input
        ref={fileRef}
        type="file"
        accept=".json,application/json"
        hidden
        onChange={(e) => {
          const file = e.target.files?.[0];
          e.target.value = ""; // permite abrir o mesmo arquivo de novo
          if (file) onOpen(file);
        }}
      />
      <button
        className="btn-secondary btn-block mt-6"
        disabled={reportBlocked != null}
        aria-describedby={reportBlocked ? "relatorio-motivo" : undefined}
        onClick={onReport}
      >
        Gerar relatório
      </button>
      {reportBlocked && (
        <p id="relatorio-motivo" className="example-note mt-6">
          {reportBlocked}
        </p>
      )}
      {notice && (
        <div
          className={`mt-6 ${{ ok: "ok-box", warn: "warning-box", error: "error-box" }[notice.kind]}`}
          role={notice.kind === "ok" ? "status" : "alert"}
        >
          {notice.text}
        </div>
      )}
    </div>
  );
};
