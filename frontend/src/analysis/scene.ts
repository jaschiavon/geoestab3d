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

/**
 * Metade de baixo do elipsoide, aberta ao meio, com um trecho central de comprimento `center` em y. Pontos
 * em relação ao centro da superfície; vai até pouco acima dele, como o desenho do elipsoide comum.
 */
export function surfaceMesh(rx: number, ry: number, rz: number, center: number) {
  const half = 14; // divisões de cada ponta, em planta
  const depth = 20;
  const along = Math.max(2, Math.min(24, Math.round(center / Math.max((Math.PI * ry) / half, 0.1))));
  const turn = Array.from({ length: half + 1 }, (_, i) => (Math.PI * i) / half);
  const straight = Array.from({ length: along - 1 }, (_, i) => center * (0.5 - (i + 1) / along));
  // contorno em planta: ponta +y, trecho reto do lado -x, ponta -y, trecho reto do lado +x
  const ring: Array<[number, number]> = [
    ...turn.map((a): [number, number] => [a, center / 2]),
    ...straight.map((y): [number, number] => [Math.PI, y]),
    ...turn.map((a): [number, number] => [Math.PI + a, -center / 2]),
    ...straight.map((y): [number, number] => [0, -y]),
    [0, center / 2],
  ];
  const vertices = ring.flatMap(([a, y]) =>
    Array.from({ length: depth + 1 }, (_, k): [number, number, number] => {
      const t = Math.PI * (0.45 + (0.55 * k) / depth);
      return [rx * Math.cos(a) * Math.sin(t), y + ry * Math.sin(a) * Math.sin(t), rz * Math.cos(t)];
    })
  );
  const index: number[] = [];
  for (let i = 0; i + 1 < ring.length; i++) {
    for (let k = 0; k < depth; k++) {
      const a = i * (depth + 1) + k;
      const b = a + depth + 1;
      index.push(a, a + 1, b, b, a + 1, b + 1);
    }
  }
  return { vertices, index };
}
