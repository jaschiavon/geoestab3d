import type { SlopeParams, SoilLayer, SoilParams, TensionCrackParams } from "../types/geolem";
import { orderLayers } from "./layers.ts";
import { slopeShape } from "./slope.ts";

/** Profundidade calculada: 2c'/(γ·√Ka), com o solo da crista (crack_depth, no núcleo). */
export function automaticDepth(soil: SoilParams, layers?: SoilLayer[] | null): number {
  const top = layers?.length ? orderLayers(layers)[0] : soil;
  // √Ka = tan(45° − φ'/2)
  return (2 * top.cohesion) / (top.unit_weight * Math.tan(((45 - top.phi_deg / 2) * Math.PI) / 180));
}

export const crackDepth = (crack: TensionCrackParams, soil: SoilParams, layers?: SoilLayer[] | null): number =>
  crack.depth ?? automaticDepth(soil, layers);

/** Cota do fundo da trinca, em que a superfície de ruptura termina. */
export const crackFloor = (crack: TensionCrackParams, slope: SlopeParams, soil: SoilParams, layers?: SoilLayer[] | null) =>
  slopeShape(slope).zCrest - crackDepth(crack, soil, layers);
