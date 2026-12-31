import React from "react";

type Point = [number, number];

interface PointsEditorProps {
  points: Point[];
  onChange: (points: Point[]) => void;
  /** Rótulo da cota (ex.: "Cota da água (m)"). */
  zLabel: string;
}

/** Perfil por pontos (x, cota), com no mínimo dois pontos. */
export const PointsEditor: React.FC<PointsEditorProps> = ({ points, onChange, zLabel }) => {
  const num = (e: React.ChangeEvent<HTMLInputElement>) => parseFloat(e.target.value) || 0;
  const setPoint = (idx: number, point: Point) => onChange(points.map((p, i) => (i === idx ? point : p)));

  return (
    <>
      {points.map(([x, z], idx) => (
        <div key={idx} className="profile-row">
          <label className="field">
            <span>x (m)</span>
            <input type="number" step="0.5" value={x} onChange={(e) => setPoint(idx, [num(e), z])} />
          </label>
          <label className="field">
            <span>{zLabel}</span>
            <input type="number" step="0.5" value={z} onChange={(e) => setPoint(idx, [x, num(e)])} />
          </label>
          <button
            className="btn-icon"
            disabled={points.length <= 2}
            onClick={() => onChange(points.filter((_, i) => i !== idx))}
            title="Remover ponto"
            aria-label={`Remover ponto ${idx + 1}`}
          >
            ×
          </button>
        </div>
      ))}
      <button
        className="btn-secondary btn-sm"
        onClick={() => {
          const [x, z] = points.reduce((a, b) => (b[0] > a[0] ? b : a));
          onChange([...points, [x + 5, z]]);
        }}
      >
        + Adicionar ponto
      </button>
    </>
  );
};
