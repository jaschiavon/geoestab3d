import type { SlopeParams, SoilLayer } from "../types/geolem";
import { slopeShape } from "./slope.ts";

export type Point = [number, number];

/** Cota em x de um perfil de trechos retos, prolongado na horizontal (profile_elevation, no núcleo). */
export function profileAt(x: number, profile: Point[]): number {
  const pts = [...profile].sort((a, b) => a[0] - b[0]);
  if (x <= pts[0][0]) return pts[0][1];
  for (let i = 1; i < pts.length; i++) {
    const [x1, z1] = pts[i - 1];
    const [x2, z2] = pts[i];
    if (x < x2) return z1 + ((x - x1) / (x2 - x1)) * (z2 - z1);
  }
  return pts[pts.length - 1][1];
}

export const hasProfile = (layers: SoilLayer[]) => layers.some((l) => l.top_profile);

/** De cima para baixo, com a regra do núcleo: com algum topo por pontos, vale a ordem da lista. */
export function orderLayers(layers: SoilLayer[]): SoilLayer[] {
  return hasProfile(layers) ? [...layers] : [...layers].sort((a, b) => (b.z_top ?? 0) - (a.z_top ?? 0));
}

/** Trecho de uma camada entre duas abscissas, com topo e fundo retos. */
export interface Band {
  /** Posição da camada, de cima para baixo. */
  layer: number;
  x: Point;
  top: Point;
  bottom: Point;
  /** false onde a camada aflora: o topo é o próprio terreno. */
  buried: boolean;
}

const TOL = 1e-6;

/** Topo de cada camada em x, cortado pelas de cima; a primeira vai até o terreno (Infinity). */
export function layerTops(x: number, ordered: SoilLayer[]): number[] {
  let z = Infinity;
  return ordered.map((l, i) => {
    if (i > 0) z = Math.min(z, l.top_profile ? profileAt(x, l.top_profile) : (l.z_top ?? 0));
    return z;
  });
}

/**
 * Trechos com espessura de cada camada, já cortados pelo terreno e pela camada de cima (D022, D023).
 * O fundo é `zMin` ou, se houver, o limite inferior da superfície de ruptura (`floor`).
 */
export function layerBands(
  slope: SlopeParams,
  layers: SoilLayer[],
  xMin: number,
  xMax: number,
  zMin: number,
  floor?: Point[] | null
): Band[] {
  if (!layers.length) return [];
  const { points: terrain, xToe } = slopeShape(slope);
  const lines: Point[][] = [
    terrain,
    ...orderLayers(layers).slice(1).map((l): Point[] => l.top_profile ?? [[xToe, l.z_top ?? 0]]),
    floor ?? [[xToe, zMin]],
  ];

  // Os cortes só mudam de inclinação nos pontos informados e nos cruzamentos entre as linhas.
  const inside = (x: number) => x > xMin && x < xMax;
  const knots = [...new Set([xMin, ...lines.flat().map((p) => p[0]).filter(inside), xMax])].sort((a, b) => a - b);
  const xs = new Set(knots);
  for (let k = 1; k < knots.length; k++) {
    const [a, b] = [knots[k - 1], knots[k]];
    for (let i = 0; i < lines.length; i++) {
      for (let j = i + 1; j < lines.length; j++) {
        const da = profileAt(a, lines[i]) - profileAt(a, lines[j]);
        const db = profileAt(b, lines[i]) - profileAt(b, lines[j]);
        if (da * db < 0) xs.add(a + ((b - a) * da) / (da - db));
      }
    }
  }

  const strata = (x: number) => {
    let z = Infinity;
    return lines.map((line) => (z = Math.min(z, profileAt(x, line))));
  };
  const sorted = [...xs].sort((a, b) => a - b);
  const bands: Band[] = [];
  for (let k = 1; k < sorted.length; k++) {
    const [a, b] = [strata(sorted[k - 1]), strata(sorted[k])];
    for (let i = 0; i < layers.length; i++) {
      if (a[i] - a[i + 1] < TOL && b[i] - b[i + 1] < TOL) continue; // sem espessura
      bands.push({
        layer: i,
        x: [sorted[k - 1], sorted[k]],
        top: [a[i], b[i]],
        bottom: [a[i + 1], b[i + 1]],
        buried: a[0] - a[i] > TOL || b[0] - b[i] > TOL,
      });
    }
  }
  return bands;
}
