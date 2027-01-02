import type { DidacticColumn } from "../types/geolem";

/** Região ocupada pelas colunas da cunha, com a largura delas; null sem colunas. */
export interface WedgeExtent {
  xMin: number;
  xMax: number;
  /** Maior |y|. */
  yMax: number;
  zMin: number;
}

type Column = Pick<DidacticColumn, "x" | "y" | "dx" | "dy" | "z_base">;

export function wedgeExtent(columns: Column[]): WedgeExtent | null {
  if (!columns.length) return null;
  const out = { xMin: Infinity, xMax: -Infinity, yMax: 0, zMin: Infinity };
  for (const { x, y, dx = 0, dy = 0, z_base } of columns) {
    out.xMin = Math.min(out.xMin, x - dx / 2);
    out.xMax = Math.max(out.xMax, x + dx / 2);
    out.yMax = Math.max(out.yMax, Math.abs(y) + dy / 2);
    if (z_base != null) out.zMin = Math.min(out.zMin, z_base);
  }
  return out;
}

/**
 * Bordas em x do terreno desenhado: as usuais, ou além delas se a cunha não couber com folga. No cálculo,
 * os patamares do pé e da crista são ilimitados; parar antes da cunha deixaria colunas no vazio.
 */
export function blockEdges(left: number, right: number, wedge: WedgeExtent | null): [number, number] {
  if (!wedge) return [left, right];
  const margin = Math.max(2, 0.05 * (wedge.xMax - wedge.xMin));
  return [Math.min(left, wedge.xMin - margin), Math.max(right, wedge.xMax + margin)];
}

export const MAX_DRAWN_COLUMNS = 20_000;

/** Desenha uma a cada `n` colunas; 1 = todas. */
export const columnStep = (count: number) => Math.max(1, Math.ceil(count / MAX_DRAWN_COLUMNS));
