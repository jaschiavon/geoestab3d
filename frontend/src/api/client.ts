import type {
  AnalyzeRequest,
  AnalyzeResponse,
  DidacticColumn,
  IterationRecord,
  SearchRequest,
  SearchResponse,
  SurfaceCandidate,
} from "../types/geolem";

// `||` (e não `??`): no GitHub Actions, uma variável não definida chega como string vazia.
export const DEFAULT_API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

function cleanUrl(baseUrl: string): string {
  return baseUrl.trim().replace(/\/+$/, "");
}

export async function healthCheck(
  baseUrl = DEFAULT_API_BASE_URL
): Promise<{ status: string; version?: string }> {
  const res = await fetch(`${cleanUrl(baseUrl)}/health`, {
    method: "GET",
  });
  if (!res.ok) {
    throw new Error(`API retornou HTTP ${res.status}`);
  }
  return res.json();
}

export async function analyzeSlope(
  req: AnalyzeRequest,
  baseUrl = DEFAULT_API_BASE_URL
): Promise<AnalyzeResponse> {
  const res = await fetch(`${cleanUrl(baseUrl)}/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(errText || `Erro HTTP ${res.status} em /analyze`);
  }
  return res.json();
}

export async function searchCriticalSurface(
  req: SearchRequest,
  baseUrl = DEFAULT_API_BASE_URL
): Promise<SearchResponse> {
  const res = await fetch(`${cleanUrl(baseUrl)}/search`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(errText || `Erro HTTP ${res.status} em /search`);
  }
  return res.json();
}

/**
 * Avalia a cota da superfície do talude simples analítico em uma coordenada x.
 */
export function slopeGroundZ(
  x: number,
  height: number,
  slopeAngleDeg: number,
  xToe: number,
  zBase: number
): number {
  const rad = (slopeAngleDeg * Math.PI) / 180;
  const run = height / Math.tan(rad);
  if (x <= xToe) return zBase;
  if (x >= xToe + run) return zBase + height;
  return zBase + (x - xToe) * Math.tan(rad);
}

/**
 * Simulação local de fallback para visualização imediata quando a API FastAPI não está ativa.
 */
export function simulateAnalyzeLocal(req: AnalyzeRequest): AnalyzeResponse {
  const { slope, soil, surface, grid, pore_pressure, layers } = req;
  const rx = surface.type === "sphere" ? surface.radius ?? 15 : surface.rx ?? 15;
  const ry = surface.type === "sphere" ? surface.radius ?? 15 : surface.ry ?? 15;
  const rz = surface.type === "sphere" ? surface.radius ?? 15 : surface.rz ?? 15;

  const nx = Math.min(Math.max(grid.nx, 8), 28);
  const ny = Math.min(Math.max(grid.ny, 8), 28);
  const xMin = surface.x0 - rx;
  const xMax = surface.x0 + rx;
  const yMin = surface.y0 - ry;
  const yMax = surface.y0 + ry;
  const dx = (xMax - xMin) / nx;
  const dy = (yMax - yMin) / ny;
  const areaPlan = dx * dy;

  const rawCols: DidacticColumn[] = [];
  let totalVolume = 0;
  let totalWeight = 0;

  for (let i = 0; i < nx; i++) {
    const x = xMin + (i + 0.5) * dx;
    const zTop = slopeGroundZ(x, slope.height, slope.slope_angle_deg, slope.x_toe, slope.z_base);
    for (let j = 0; j < ny; j++) {
      const y = yMin + (j + 0.5) * dy;
      const uNorm = ((x - surface.x0) / rx) ** 2 + ((y - surface.y0) / ry) ** 2;
      if (uNorm >= 1.0) continue;

      const zSlip = surface.z0 - rz * Math.sqrt(1.0 - uNorm);
      if (zSlip >= zTop) continue;

      const height = zTop - zSlip;
      const vol = height * areaPlan;
      const denom = Math.max(Math.sqrt(1.0 - uNorm), 1e-4);
      const dzdx = (rz * (x - surface.x0)) / (rx * rx * denom);
      const dzdy = (rz * (y - surface.y0)) / (ry * ry * denom);
      const alphaX = Math.atan(dzdx);
      const alphaY = Math.atan(dzdy);
      const cosGamma = 1.0 / Math.sqrt(1.0 + dzdx * dzdx + dzdy * dzdy);
      const areaBase = areaPlan / cosGamma;

      let c = soil.cohesion;
      let phiDeg = soil.phi_deg;
      let gamma = soil.unit_weight;
      let layerName = "Homogêneo";

      if (layers && layers.length > 0) {
        const sorted = [...layers].sort((a, b) => a.z_top - b.z_top);
        const found = sorted.find((lyr) => zSlip <= lyr.z_top) ?? sorted[sorted.length - 1];
        c = found.cohesion;
        phiDeg = found.phi_deg;
        gamma = found.unit_weight;
        layerName = found.name;
      }

      const weight = vol * gamma;
      let u = 0;
      if (pore_pressure?.mode === "ru") {
        u = (pore_pressure.ru * weight) / areaPlan;
      } else if (pore_pressure?.mode === "piezometric" && pore_pressure.z_water != null) {
        const hw = Math.max(0, pore_pressure.z_water - zSlip);
        u = hw * pore_pressure.gamma_water;
      }

      totalVolume += vol;
      totalWeight += weight;

      rawCols.push({
        i,
        j,
        x,
        y,
        z_top: zTop,
        z_base: zSlip,
        height,
        area_plan: areaPlan,
        area_base: areaBase,
        volume: vol,
        weight,
        alpha_x: alphaX,
        alpha_y: alphaY,
        alpha_x_deg: (alphaX * 180) / Math.PI,
        alpha_y_deg: (alphaY * 180) / Math.PI,
        pore_pressure: u,
        u,
        cohesion: c,
        phi_deg: phiDeg,
        layer_name: layerName,
      });
    }
  }

  let fs = req.fs_init ?? 1.2;
  const history: IterationRecord[] = [];
  const tol = req.tol ?? 1e-4;
  const maxIter = req.max_iter ?? 50;
  let converged = false;

  for (let iter = 1; iter <= maxIter; iter++) {
    let resisting = 0;
    let driving = 0;
    let minMAlpha = Number.POSITIVE_INFINITY;

    for (const col of rawCols) {
      const phi = ((col.phi_deg ?? soil.phi_deg) * Math.PI) / 180;
      const tanPhi = Math.tan(phi);
      const ax = col.alpha_x ?? 0;
      const ay = col.alpha_y ?? 0;
      const cosGamma = 1.0 / Math.sqrt(1 + Math.tan(ax) ** 2 + Math.tan(ay) ** 2);
      const mAlpha = Math.max(cosGamma + (Math.sin(ax) * tanPhi) / fs, 0.05);
      minMAlpha = Math.min(minMAlpha, mAlpha);

      const effW = Math.max(col.weight - (col.pore_pressure ?? 0) * (col.area_plan ?? 1), 0);
      const num = (col.cohesion ?? soil.cohesion) * (col.area_base ?? 1) * cosGamma + effW * tanPhi;
      const rTerm = num / mAlpha;
      const dTerm = col.weight * Math.sin(ax);

      resisting += rTerm;
      driving += dTerm;
      col.m_alpha = mAlpha;
      col.resisting_term = rTerm;
      col.driving_term = dTerm;
    }

    const fsNew = driving > 1e-6 ? Math.max(resisting / driving, 0.01) : 1.0;
    const delta = Math.abs(fsNew - fs);
    history.push({
      iteration: iter,
      fs_prev: fs,
      fs_new: fsNew,
      delta_fs: delta,
      resisting_sum: resisting,
      driving_sum: driving,
      min_m_alpha: Number.isFinite(minMAlpha) ? minMAlpha : 0,
      damping_used: 1.0,
    });
    fs = fsNew;
    if (delta < tol) {
      converged = true;
      break;
    }
  }

  return {
    fs,
    converged,
    status: converged ? "converged_mock" : "max_iter_mock",
    surface_type: surface.type,
    iterations: history.length,
    total_volume: totalVolume,
    total_weight: totalWeight,
    n_active_columns: rawCols.length,
    oscillation_detected: false,
    warnings: [
      "Modo demonstração local (API FastAPI não conectada). Conecte ao backend v0.3.1 para resultados oficiais validados.",
    ],
    history,
    didactic: {
      method: "Bishop 3D Simplificado (Mohr-Coulomb)",
      equations: {
        fs: "FS = Σ [ (c'·A_i·cosγ + (W_i - u_i·A_p)·tanφ') / m_α,i ] / Σ [ W_i·sinα_x,i ]",
        m_alpha: "m_α,i = cosγ + (sinα_x,i · tanφ') / FS",
        effective_weight: "N'_i = (W_i - u_i·A_p) / m_α,i",
      },
      summary: {
        n_active_columns: rawCols.length,
        total_volume_m3: Number(totalVolume.toFixed(2)),
        total_weight_kN: Number(totalWeight.toFixed(2)),
        fs_final: Number(fs.toFixed(6)),
      },
      columns: rawCols,
    },
  };
}

export function simulateSearchLocal(req: SearchRequest): SearchResponse {
  const candidates: SurfaceCandidate[] = [];
  for (const x0 of req.x0_values) {
    for (const y0 of req.y0_values) {
      for (const z0 of req.z0_values) {
        for (const r of req.radius_values) {
          const sim = simulateAnalyzeLocal({
            slope: req.slope,
            soil: req.soil,
            surface:
              req.surface_type === "sphere"
                ? { type: "sphere", x0, y0, z0, radius: r }
                : { type: "ellipsoid", x0, y0, z0, rx: r, ry: r * req.ry_ratio, rz: r * req.rz_ratio },
            grid: req.grid,
            layers: req.layers,
            pore_pressure: req.pore_pressure,
            include_didactic: false,
          });
          if (sim.n_active_columns > 5 && Number.isFinite(sim.fs)) {
            candidates.push({
              x0,
              y0,
              z0,
              rx: r,
              ry: req.surface_type === "sphere" ? r : r * req.ry_ratio,
              rz: req.surface_type === "sphere" ? r : r * req.rz_ratio,
              surface_type: req.surface_type,
              fs: sim.fs,
              converged: sim.converged,
              status: sim.status,
              iterations: sim.iterations,
              n_active_columns: sim.n_active_columns,
              total_volume: sim.total_volume,
            });
          }
        }
      }
    }
  }
  candidates.sort((a, b) => a.fs - b.fs);
  const critical = candidates[0] ?? {
    x0: req.x0_values[0],
    y0: req.y0_values[0],
    z0: req.z0_values[0],
    rx: req.radius_values[0],
    ry: req.radius_values[0],
    rz: req.radius_values[0],
    surface_type: req.surface_type,
    fs: 0,
    converged: false,
    status: "no_valid_surface",
    iterations: 0,
    n_active_columns: 0,
    total_volume: 0,
  };
  return {
    critical,
    n_total:
      req.x0_values.length * req.y0_values.length * req.z0_values.length * req.radius_values.length,
    n_valid: candidates.length,
    n_discarded:
      req.x0_values.length * req.y0_values.length * req.z0_values.length * req.radius_values.length -
      candidates.length,
    candidates,
  };
}
