import type { PlanShape, SlopeParams } from "../types/geolem";

type Point = [number, number];

/** Geometria do terreno, para os dois modos de entrada (mesma regra de SlopeParams, no núcleo). */
export interface SlopeShape {
  /** Trechos retos, em ordem de x; além dos extremos, a cota é constante. */
  points: Point[];
  xToe: number;
  xCrest: number;
  zBase: number;
  zCrest: number;
  height: number;
}

export function slopeShape(slope: SlopeParams): SlopeShape {
  if (slope.profile?.length) {
    const points = [...slope.profile].sort((a, b) => a[0] - b[0]);
    const zBase = points[0][1];
    const zCrest = points[points.length - 1][1];
    const xToe = Math.max(...points.filter((p) => p[1] === zBase).map((p) => p[0]));
    const xCrest = Math.min(...points.filter((p) => p[1] === zCrest).map((p) => p[0]));
    return { points, xToe, xCrest, zBase, zCrest, height: zCrest - zBase };
  }
  const { height = 0, slope_angle_deg = 45, x_toe: xToe = 0, z_base: zBase = 0 } = slope;
  const xCrest = xToe + height / Math.tan((slope_angle_deg * Math.PI) / 180);
  const zCrest = zBase + height;
  return { points: [[xToe, zBase], [xCrest, zCrest]], xToe, xCrest, zBase, zCrest, height };
}

/** Nível d'água após o rebaixamento em tensões efetivas (drawdown_pore_pressure, no núcleo). */
export function drawdownLine({ points }: SlopeShape, zInitial: number, zFinal: number): Point[] {
  const level = (z: number) => Math.min(zInitial, Math.max(z, zFinal));
  const line: Point[] = [points[0]];
  for (let i = 1; i < points.length; i++) {
    const [x1, z1] = points[i - 1];
    const [x2, z2] = points[i];
    for (const z of [zFinal, zInitial]) {
      if (z1 < z && z < z2) line.push([x1 + ((z - z1) / (z2 - z1)) * (x2 - x1), z]);
    }
    line.push([x2, z2]);
  }
  return line.map(([x, z]) => [x, level(z)]);
}

/** Nome da forma em planta, para textos: "canto" ou "arco". */
export const planName = (plan: PlanShape) => (plan.shape === "corner" ? "canto" : "arco");

/** Geometria em planta, com as mesmas regras do núcleo (section_abscissa). */
export interface PlanGeometry {
  /** Posição de (x, y) na seção perpendicular à face. */
  section: (x: number, y: number) => number;
  /** x do ponto da seção `s` em cada y; null onde ele não existe (arco, longe do eixo). */
  line: (s: number, y: number) => number | null;
}

export function planGeometry(plan: PlanShape | null | undefined, xCrest: number): PlanGeometry {
  if (!plan) return { section: (x) => x, line: (s) => s };
  const sign = plan.curvature === "convex" ? 1 : -1;
  if (plan.shape === "corner") {
    // limites só para o desenho não degenerar enquanto o valor é digitado
    const half = (Math.min(180, Math.max(10, plan.angle_deg ?? 180)) * Math.PI) / 360;
    const [sin, cos] = [Math.sin(half), Math.cos(half)];
    return {
      section: (x, y) => xCrest + (x - xCrest) * sin - sign * Math.abs(y) * cos,
      line: (s, y) => xCrest + (s - xCrest + sign * Math.abs(y) * cos) / sin,
    };
  }
  const radius = Math.max(0.01, plan.radius ?? 1);
  const center = xCrest + sign * radius;
  return {
    section: (x, y) => xCrest + sign * (radius - Math.hypot(x - center, y)),
    line: (s, y) => {
      const r = radius - sign * (s - xCrest);
      return r > 0 && Math.abs(y) <= r ? center - sign * Math.sqrt(r * r - y * y) : null;
    },
  };
}
