"""Solver robusto do método de Bishop 3D Simplificado (Mohr-Coulomb, camadas, poropressão e payload didático)."""

from __future__ import annotations

import math
from typing import List, Optional, Sequence

from backend.drawdown import solve_staged, stage_levels, validate_staged
from backend.geometry import discretize_ellipsoid, discretize_sphere, layer_warnings
from backend.models import (
    Bishop3DResult,
    ColumnData,
    EllipsoidSurface,
    GridParams,
    IterationRecord,
    PorePressureParams,
    SlopeParams,
    SoilLayer,
    SoilParams,
    SphereSurface,
    SurchargeParams,
)


class Bishop3DError(ValueError):
    """Erro descritivo durante o cálculo de Bishop 3D."""


def _driving_term(col: ColumnData) -> float:
    """Parcela solicitante da coluna, incluindo água acima do terreno, sobrecarga e sismo."""
    vertical = col.weight + col.water_load + col.surcharge_load
    return vertical * col.sin_alpha_x - col.water_resisting + col.seismic_driving


def surcharge_warnings(columns: Sequence[ColumnData], surcharge: Optional[SurchargeParams]) -> List[str]:
    """Aviso quando a área carregada fica fora da cunha e, portanto, não muda o FS."""
    if surcharge is None or surcharge.q == 0.0 or any(c.surcharge_load > 0.0 for c in columns):
        return []
    return ["A sobrecarga está fora da cunha de ruptura e não altera o FS desta superfície."]


def build_didactic_payload(result: Bishop3DResult) -> dict:
    """Gera payload didático passo a passo que permite reconstruir o FS global manualmente."""
    resisting_sum = sum(col.shear_resistance for col in result.columns)
    driving_sum = sum(col.driving_term for col in result.columns)
    rebuilt_fs = resisting_sum / driving_sum if abs(driving_sum) > 1e-12 else 0.0

    return {
        "equations": {
            "fs_formula": "FS = sum(R_i) / sum(D_i)",
            "resisting_term": "R_i = [c'_i * (A_i * cos(theta_i)) + (W_i + Pw_i + Q_i - u_i * A_i * cos(theta_i)) * tan(phi'_i)] / m_alpha_i",
            "driving_term": "D_i = (W_i + Pw_i + Q_i) * sin(alpha_x_i) - Hw_i + S_i",
            "m_alpha": "m_alpha_i = cos(theta_i) + [sin(alpha_x_i) * tan(phi'_i)] / FS",
            "external_water": "Pw_i = peso da água acima do terreno; Hw_i = empuxo horizontal dessa água (ambos zero sem água externa)",
            "surcharge": "Q_i = sobrecarga da crista sobre a coluna (zero fora da área carregada)",
            "seismic": "S_i = kh * [W_i * (z0 - z_cg_i) + Q_i * (z0 - z_top_i)] / r_i, com r_i = distância do eixo à base da coluna (zero sem sismo)",
        },
        "summary": {
            "fs": result.fs,
            "rebuilt_fs": rebuilt_fs,
            "resisting_sum": resisting_sum,
            "driving_sum": driving_sum,
            "converged": result.converged,
            "status": result.status,
            "surface_type": result.surface_type,
            "iterations": result.iterations,
            "n_active_columns": result.n_active_columns,
            "total_volume": result.total_volume,
            "total_weight": result.total_weight,
        },
        **({"stages": result.stages} if result.stages else {}),
        "iterations": [vars(rec) for rec in result.history],
        "columns": [
            {
                "i": c.i,
                "j": c.j,
                "x": c.x,
                "y": c.y,
                "dx": c.dx,
                "dy": c.dy,
                "area_plan": c.base_area * c.cos_theta,
                "z_top": c.z_top,
                "z_base": c.z_base,
                "height": c.height,
                "volume": c.volume,
                "weight": c.weight,
                "layer_name": c.layer_name,
                "cohesion": c.cohesion,
                "phi_deg": c.phi_deg,
                "pore_pressure": c.pore_pressure,
                "water_load": c.water_load,
                "water_resisting": c.water_resisting,
                "surcharge_load": c.surcharge_load,
                "seismic_driving": c.seismic_driving,
                "z_cg": c.z_cg,
                "base_area": c.base_area,
                "alpha_x_deg": c.alpha_x_deg,
                "alpha_y_deg": c.alpha_y_deg,
                "sin_alpha_x": c.sin_alpha_x,
                "cos_theta": c.cos_theta,
                "m_alpha": c.m_alpha,
                "shear_resistance": c.shear_resistance,
                "driving_term": c.driving_term,
                "is_refined": c.is_refined,
                **({"staged": c.staged} if c.staged else {}),
            }
            for c in result.columns
        ],
    }


def solve_bishop_3d_columns(
    columns: List[ColumnData],
    soil: SoilParams,
    total_volume: float,
    total_weight: float,
    fs_init: float = 1.0,
    tol: float = 1e-4,
    max_iter: int = 100,
    m_alpha_min: float = 1e-4,
    m_alpha_warn: float = 0.2,
    damping: float = 1.0,
    auto_damping: bool = True,
    surface_type: str = "sphere",
    include_didactic: bool = False,
) -> Bishop3DResult:
    """Executa a iteração de ponto fixo do Bishop 3D Simplificado com diagnósticos de robustez."""
    if not columns:
        raise Bishop3DError("Nenhuma coluna ativa encontrada na interseção da superfície com o talude.")
    if not math.isfinite(fs_init) or fs_init <= 0.0:
        raise Bishop3DError("O chute inicial de FS deve ser finito e positivo.")
    if not (0.0 < damping <= 1.0):
        raise Bishop3DError("O fator de amortecimento (damping) deve estar em (0, 1].")
    if max_iter < 1:
        raise Bishop3DError("max_iter deve ser >= 1.")

    driving_sum = sum(_driving_term(col) for col in columns)
    if not math.isfinite(driving_sum) or abs(driving_sum) <= 1e-12:
        raise Bishop3DError("Momento motor nulo ou inválido (divisão por zero evitada).")
    if driving_sum < 0.0:
        raise Bishop3DError(
            f"Momento motor negativo ({driving_sum:.4f}). Verifique a posição do centro (x0, z0)."
        )

    fs = fs_init
    history: List[IterationRecord] = []
    warnings: List[str] = []
    converged = False
    oscillation_detected = False
    warned_low_m_alpha = False
    current_damping = damping
    prev_signed_delta: float | None = None

    for it in range(1, max_iter + 1):
        resisting_sum = 0.0
        min_m_alpha = float("inf")

        for col in columns:
            c_val = soil.cohesion if col.cohesion is None else col.cohesion
            phi_val = soil.phi_deg if col.phi_deg is None else col.phi_deg
            tan_phi = math.tan(math.radians(phi_val))

            m_alpha = col.cos_theta + (col.sin_alpha_x * tan_phi) / fs
            if not math.isfinite(m_alpha) or m_alpha <= m_alpha_min:
                raise Bishop3DError(
                    f"m_alpha inválido ({m_alpha:.6f}) na iteração {it}, "
                    f"coluna ({col.i}, {col.j}) em (x={col.x:.2f}, y={col.y:.2f}). "
                    f"Verifique a inclinação da superfície ou reduza phi'/ajuste o centro."
                )

            # Área projetada em planta: A * cos(theta) = dx * dy (Hungr, 1987)
            area_plan = col.base_area * col.cos_theta
            vertical = col.weight + col.water_load + col.surcharge_load
            effective_normal_load = vertical - col.pore_pressure * area_plan
            num = c_val * area_plan + effective_normal_load * tan_phi
            contrib = num / m_alpha

            col.cohesion = c_val
            col.phi_deg = phi_val
            col.m_alpha = m_alpha
            col.shear_resistance = contrib
            col.driving_term = _driving_term(col)

            resisting_sum += contrib
            if m_alpha < min_m_alpha:
                min_m_alpha = m_alpha

        if min_m_alpha < m_alpha_warn and not warned_low_m_alpha:
            warnings.append(
                f"m_alpha baixo detectado ({min_m_alpha:.4f} < {m_alpha_warn:.2f}) "
                f"na iteração {it}; o resultado pode apresentar sensibilidade numérica."
            )
            warned_low_m_alpha = True

        fs_raw = resisting_sum / driving_sum
        if not math.isfinite(fs_raw) or fs_raw <= 0.0:
            raise Bishop3DError(f"FS inválido ({fs_raw}) obtido na iteração {it}.")

        signed_delta = fs_raw - fs
        if prev_signed_delta is not None and (signed_delta * prev_signed_delta) < 0.0:
            if not oscillation_detected:
                oscillation_detected = True
                warnings.append(
                    f"Oscilação detectada na iteração {it} (delta anterior={prev_signed_delta:.5f}, "
                    f"atual={signed_delta:.5f})."
                )
            if auto_damping and current_damping > 0.25:
                current_damping = max(0.25, current_damping * 0.5)

        fs_next = fs + current_damping * signed_delta
        if not math.isfinite(fs_next) or fs_next <= 0.0:
            raise Bishop3DError(f"FS amortecido inválido ({fs_next}) na iteração {it}.")

        delta_fs = abs(fs_raw - fs)
        history.append(
            IterationRecord(
                iteration=it,
                fs_prev=fs,
                fs_new=fs_next,
                delta_fs=delta_fs,
                resisting_sum=resisting_sum,
                driving_sum=driving_sum,
                min_m_alpha=min_m_alpha,
                damping_used=current_damping,
            )
        )

        prev_signed_delta = signed_delta
        fs = fs_next
        if delta_fs < tol:
            converged = True
            break

    if converged:
        status = "converged"
    elif oscillation_detected:
        status = "oscillating_non_converged"
        warnings.append(
            f"Método não convergiu em {max_iter} iterações (oscilação persistente; delta_fs final={history[-1].delta_fs:.6f})."
        )
    else:
        status = "non_converged"
        warnings.append(
            f"Método não convergiu em {max_iter} iterações (delta_fs final={history[-1].delta_fs:.6f})."
        )

    result = Bishop3DResult(
        fs=fs,
        converged=converged,
        iterations=len(history),
        total_volume=total_volume,
        total_weight=total_weight,
        n_active_columns=len(columns),
        columns=columns,
        history=history,
        warnings=warnings,
        oscillation_detected=oscillation_detected,
        status=status,
        surface_type=surface_type,
    )
    if include_didactic:
        result.didactic = build_didactic_payload(result)
    return result


def solve_surface_columns(
    discretize,
    slope: SlopeParams,
    soil: SoilParams,
    x0: float,
    z0: float,
    layers: Optional[Sequence[SoilLayer]] = None,
    pore_pressure: Optional[PorePressureParams] = None,
    kh: float = 0.0,
    accept=None,
    include_didactic: bool = False,
    **options,
) -> Optional[Bishop3DResult]:
    """Discretiza a cunha e resolve, em um ou três estágios.

    `discretize(pore_pressure)` devolve (colunas, volume, peso) e `x0`, `z0` são o eixo de rotação.
    Se `accept(colunas)` for falso, a superfície é recusada e o retorno é None.
    """
    staged = validate_staged(soil, layers, pore_pressure, kh)
    columns, volume, weight = discretize(stage_levels(pore_pressure)[0] if staged else pore_pressure)
    if accept is not None and not accept(columns):
        return None

    def solve(cols: List[ColumnData]) -> Bishop3DResult:
        return solve_bishop_3d_columns(cols, soil, volume, weight, **options)

    result = solve_staged(solve, columns, slope, x0, z0, pore_pressure) if staged else solve(columns)
    if include_didactic:
        result.didactic = build_didactic_payload(result)
    return result


def solve_bishop_3d(
    slope: SlopeParams,
    soil: SoilParams,
    sphere: SphereSurface,
    grid: GridParams = GridParams(),
    fs_init: float = 1.0,
    tol: float = 1e-4,
    max_iter: int = 100,
    m_alpha_min: float = 1e-4,
    m_alpha_warn: float = 0.2,
    damping: float = 1.0,
    auto_damping: bool = True,
    layers: Optional[Sequence[SoilLayer]] = None,
    pore_pressure: Optional[PorePressureParams] = None,
    include_didactic: bool = False,
    kh: float = 0.0,
    surcharge: Optional[SurchargeParams] = None,
) -> Bishop3DResult:
    """Resolve um talude simples com superfície esférica via Bishop 3D."""
    result = solve_surface_columns(
        lambda pore: discretize_sphere(
            slope, soil, sphere, grid, layers=layers, pore_pressure=pore, kh=kh, surcharge=surcharge
        ),
        slope=slope,
        soil=soil,
        x0=sphere.x0,
        z0=sphere.z0,
        layers=layers,
        pore_pressure=pore_pressure,
        kh=kh,
        include_didactic=include_didactic,
        fs_init=fs_init,
        tol=tol,
        max_iter=max_iter,
        m_alpha_min=m_alpha_min,
        m_alpha_warn=m_alpha_warn,
        damping=damping,
        auto_damping=auto_damping,
        surface_type="sphere",
    )
    columns = result.columns
    result.warnings += layer_warnings(columns, soil, layers) + surcharge_warnings(columns, surcharge)
    return result


def solve_bishop_3d_ellipsoid(
    slope: SlopeParams,
    soil: SoilParams,
    ellipsoid: EllipsoidSurface,
    grid: GridParams = GridParams(),
    fs_init: float = 1.0,
    tol: float = 1e-4,
    max_iter: int = 100,
    m_alpha_min: float = 1e-4,
    m_alpha_warn: float = 0.2,
    damping: float = 1.0,
    auto_damping: bool = True,
    layers: Optional[Sequence[SoilLayer]] = None,
    pore_pressure: Optional[PorePressureParams] = None,
    include_didactic: bool = False,
    kh: float = 0.0,
    surcharge: Optional[SurchargeParams] = None,
) -> Bishop3DResult:
    """Resolve um talude simples com superfície elipsoidal via Bishop 3D."""
    result = solve_surface_columns(
        lambda pore: discretize_ellipsoid(
            slope, soil, ellipsoid, grid, layers=layers, pore_pressure=pore, kh=kh, surcharge=surcharge
        ),
        slope=slope,
        soil=soil,
        x0=ellipsoid.x0,
        z0=ellipsoid.z0,
        layers=layers,
        pore_pressure=pore_pressure,
        kh=kh,
        include_didactic=include_didactic,
        fs_init=fs_init,
        tol=tol,
        max_iter=max_iter,
        m_alpha_min=m_alpha_min,
        m_alpha_warn=m_alpha_warn,
        damping=damping,
        auto_damping=auto_damping,
        surface_type="ellipsoid",
    )
    columns = result.columns
    result.warnings += layer_warnings(columns, soil, layers) + surcharge_warnings(columns, surcharge)
    return result
