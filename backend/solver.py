"""Solver robusto do método de Bishop 3D Simplificado (Mohr-Coulomb, camadas, poropressão e payload didático)."""

from __future__ import annotations

import math
from dataclasses import replace
from typing import List, Optional, Sequence

from backend.direction import solve_direction, validate_direction
from backend.drawdown import solve_staged, stage_levels, validate_staged
from backend.geometry import (
    SEPARATE_MASS_WARNING,
    crack_depth,
    crack_warnings,
    discretize_ellipsoid,
    discretize_sphere,
    layer_warnings,
    sliding_band,
    validate_crack,
)
from backend.models import (
    BedrockParams,
    Bishop3DResult,
    ColumnData,
    CriticalSeismic,
    DirectionParams,
    EllipsoidSurface,
    GridParams,
    IterationRecord,
    PorePressureParams,
    SlopeParams,
    SoilLayer,
    SoilParams,
    SphereSurface,
    SurchargeParams,
    TensionCrackParams,
    check_kv_ratio,
)
from backend.spencer import (
    Bishop3DError,
    NoSpencerKhError,
    inclination_warnings,
    solve_spencer,
    spencer_critical_kh,
    validate_method,
)


def _driving_term(col: ColumnData) -> float:
    """Parcela solicitante da coluna (a multiplicar pelo braço), com água externa, sobrecarga, sismo e água na trinca."""
    vertical = col.weight + col.water_load + col.surcharge_load + col.seismic_vertical
    return vertical * col.sin_alpha_x - col.water_resisting + col.seismic_driving + col.crack_driving


def surcharge_warnings(columns: Sequence[ColumnData], surcharge: Optional[SurchargeParams]) -> List[str]:
    """Aviso quando a área carregada fica fora da cunha e, portanto, não muda o FS."""
    if surcharge is None or surcharge.q == 0.0 or any(c.surcharge_load > 0.0 for c in columns):
        return []
    return ["A sobrecarga está fora da cunha de ruptura e não altera o FS desta superfície."]


STEEP_BEDROCK_DEG = 15.0  # até essa inclinação, o FS ficou a até 2% do de Spencer em 2D


def bedrock_warnings(
    columns: Sequence[ColumnData], bedrock: Optional[BedrockParams], method: str = "bishop"
) -> List[str]:
    """Avisos sobre o limite inferior: se não corta a superfície ou se é íngreme."""
    if bedrock is None:
        return []
    cut = [c for c in columns if c.on_bedrock]
    if not cut:
        return ["O limite inferior fica abaixo da superfície e não altera o FS dela."]
    steepest = max(abs(c.alpha_x_deg) for c in cut)
    if method == "bishop" and steepest > STEEP_BEDROCK_DEG:
        return [
            f"O limite inferior tem trecho com {steepest:.0f}° na cunha. Com base íngreme, o método de Bishop "
            "tende a subestimar o FS. Compare com o método de Spencer."
        ]
    return []


def build_didactic_payload(result: Bishop3DResult) -> dict:
    """Gera payload didático passo a passo que permite reconstruir o FS global manualmente."""
    resisting_sum = sum(col.shear_resistance * col.arm for col in result.columns)
    driving_sum = sum(col.driving_term * col.arm for col in result.columns)
    rebuilt_fs = resisting_sum / driving_sum if abs(driving_sum) > 1e-12 else 0.0

    payload = {
        "equations": {
            "fs_formula": "FS = sum(R_i * b_i) / sum(D_i * b_i)",
            "moment_arm": "b_i = raio da seção da superfície na posição y da coluna (braço em relação ao eixo de rotação); no limite inferior, b_i = (z0 - z_base_i) / cos(alpha_x_i)",
            "resisting_term": "R_i = [c'_i * (A_i * cos(theta_i)) + (W_i + Pw_i + Q_i + V_i - u_i * A_i * cos(theta_i)) * tan(phi'_i)] / m_alpha_i",
            "driving_term": "D_i = (W_i + Pw_i + Q_i + V_i) * sin(alpha_x_i) - Hw_i + S_i + T_i",
            "m_alpha": "m_alpha_i = cos(theta_i) + [sin(alpha_x_i) * tan(phi'_i)] / FS",
            "external_water": "Pw_i = peso da água acima do terreno; Hw_i = empuxo horizontal dessa água (ambos zero sem água externa)",
            "surcharge": "Q_i = sobrecarga da crista sobre a coluna (zero fora da área carregada)",
            "seismic": "S_i = kh * [W_i * (z0 - z_cg_i) + Q_i * (z0 - z_top_i)] / r_i, com r_i = distância do eixo à base da coluna (zero sem sismo)",
            "seismic_vertical": "V_i = kv * (W_i + Q_i), positivo para baixo (zero sem sismo vertical)",
            "tension_crack": "T_i = E_i * (z0 - z_E) / r_i, com E_i = empuxo da água da trinca, a 1/3 da altura de água, e r_i = distância do eixo ao fundo da trinca (zero longe dela ou com trinca seca)",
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
                "seismic_vertical": c.seismic_vertical,
                "crack_driving": c.crack_driving,
                "at_crack": c.at_crack,
                "z_cg": c.z_cg,
                "base_area": c.base_area,
                "alpha_x_deg": c.alpha_x_deg,
                "alpha_y_deg": c.alpha_y_deg,
                "sin_alpha_x": c.sin_alpha_x,
                "cos_theta": c.cos_theta,
                "m_alpha": c.m_alpha,
                "shear_resistance": c.shear_resistance,
                "driving_term": c.driving_term,
                "arm": c.arm,
                "on_bedrock": c.on_bedrock,
                **({} if c.alpha_slide_deg is None else {"alpha_slide_deg": c.alpha_slide_deg}),
                "is_refined": c.is_refined,
                **({"staged": c.staged} if c.staged else {}),
                **({"spencer": {**c.spencer, "horizontal_load": c.horizontal_load}} if c.spencer else {}),
            }
            for c in result.columns
        ],
    }
    if result.method == "spencer":
        payload["summary"].update({
            "method": "spencer",
            "fs_bishop": result.fs_bishop,
            "side_force_deg": result.side_force_deg,
            "resisting_force": result.force_sums[0],
            "driving_force": result.force_sums[1],
        })
        payload["equations"].update({
            "fs_formula": "FS = sum(R_i * b_i) / sum(Mm_i), pelos momentos; FS = sum(R_i * cos(alpha_x_i)) / sum(H_i + N_i * cos(theta_i) * tan(alpha_x_i)), pelas forças horizontais",
            "moment_arm": "b_i = (z0 - z_base_i) * cos(alpha_x_i) + (x_i - x0) * sin(alpha_x_i)",
            "resisting_term": "R_i = c'_i * A_i + (N_i - u_i * A_i) * tan(phi'_i)",
            "driving_term": "Mm_i = P_i * (x_i - x0) + Mh_i + N_i * cos(theta_i) * [(z0 - z_base_i) * tan(alpha_x_i) - (x_i - x0)], com P_i = W_i + Pw_i + Q_i + V_i, Mh_i = momento de H_i e D_i = Mm_i / b_i",
            "m_alpha": "m_alpha_i = cos(theta_i) * [1 + tan(delta) * tan(alpha_x_i)] + [sin(alpha_x_i) - tan(delta) * cos(alpha_x_i)] * tan(phi'_i) / FS",
            "normal": "N_i = {P_i - tan(delta) * H_i - (c'_i - u_i * tan(phi'_i)) * A_i * [sin(alpha_x_i) - tan(delta) * cos(alpha_x_i)] / FS} / m_alpha_i",
            "horizontal": "H_i = kh * (W_i + Q_i) + E_i - empuxo da água externa, no sentido do deslizamento",
            "side_force": "X_i = H_i + N_i * cos(theta_i) * tan(alpha_x_i) - R_i * cos(alpha_x_i) / FS = parcela horizontal da resultante das forças entre colunas, que tem a inclinação delta; sum(X_i) = 0",
        })
    if result.direction_deg is not None:
        payload["summary"]["direction_deg"] = result.direction_deg
        payload["equations"].update({
            "moment_arm": "b_i = (z0 - z_base_i) / cos(alpha_i), com alpha_i = inclinação da base na direção de deslizamento",
            "driving_term": "D_i = P_i * sin(alpha_i) + [Ms_i * cos(theta_e - a) - Mw_i * cos(a)] / b_i, com P_i = W_i + Pw_i + Q_i + V_i e Mw_i = momento do empuxo da água externa",
            "m_alpha": "m_alpha_i = cos(theta_i) + [sin(alpha_i) * tan(phi'_i)] / FS",
            "seismic": "Ms_i = kh * [W_i * (z0 - z_cg_i) + Q_i * (z0 - z_top_i)]; theta_e = ângulo do sismo em planta",
            "direction": "a = direção em que se anula o momento transversal: sum[(z0 - z_base_i) * (P_i - R_i * sin(alpha_i) / FS) * dz/dp_i] = sum[Ms_i * sin(theta_e - a) + Mw_i * sin(a)]",
        })
    return payload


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

    driving_sum = sum(_driving_term(col) * col.arm for col in columns)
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
            vertical = col.weight + col.water_load + col.surcharge_load + col.seismic_vertical
            effective_normal_load = vertical - col.pore_pressure * area_plan
            num = c_val * area_plan + effective_normal_load * tan_phi
            contrib = num / m_alpha

            col.cohesion = c_val
            col.phi_deg = phi_val
            col.m_alpha = m_alpha
            col.shear_resistance = contrib
            col.driving_term = _driving_term(col)

            resisting_sum += contrib * col.arm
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
    kv: float = 0.0,
    accept=None,
    include_didactic: bool = False,
    direction: Optional[DirectionParams] = None,
    method: str = "bishop",
    **options,
) -> Optional[Bishop3DResult]:
    """Discretiza a cunha e resolve, em um ou três estágios.

    `discretize(pore_pressure)` devolve (colunas, volume, peso) e `x0`, `z0` são o eixo de rotação.
    Se `accept(colunas)` for falso, a superfície é recusada e o retorno é None.
    """
    spencer = validate_method(method, direction, kh, pore_pressure)
    staged = validate_staged(soil, layers, pore_pressure, kh, kv)
    columns, volume, weight = discretize(stage_levels(pore_pressure)[0] if staged else pore_pressure)
    if accept is not None and not accept(columns):
        return None

    def solve(cols: List[ColumnData]) -> Bishop3DResult:
        if direction is not None and direction.is_active(kh):
            accepted = {k: v for k, v in options.items() if k not in ("damping", "auto_damping")}
            return solve_direction(cols, soil, volume, weight, x0, z0, direction, **accepted)
        bishop = solve_bishop_3d_columns(cols, soil, volume, weight, **options)
        if not spencer:
            return bishop
        names = ("tol", "max_iter", "m_alpha_min", "m_alpha_warn", "surface_type")
        accepted = {k: v for k, v in options.items() if k in names}
        return solve_spencer(cols, soil, volume, weight, x0, z0, bishop.fs, **accepted)

    result = solve_staged(solve, columns, slope, x0, z0, pore_pressure) if staged else solve(columns)
    if include_didactic:
        result.didactic = build_didactic_payload(result)
    return result


def crack_summary(
    slope: SlopeParams,
    soil: SoilParams,
    layers: Optional[Sequence[SoilLayer]],
    crack: Optional[TensionCrackParams],
) -> Optional[dict]:
    """Profundidade usada e cota do fundo da trinca."""
    if crack is None:
        return None
    depth = crack_depth(slope, soil, layers, crack)
    return {"depth": depth, "z_bottom": slope.z_base + slope.height - depth, "automatic": crack.depth is None}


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
    kv: float = 0.0,
    bedrock: Optional[BedrockParams] = None,
    crack: Optional[TensionCrackParams] = None,
    direction: Optional[DirectionParams] = None,
    method: str = "bishop",
) -> Bishop3DResult:
    """Resolve um talude simples com superfície esférica, por Bishop 3D ou Spencer 3D."""
    validate_method(method, direction, kh, pore_pressure)
    validate_direction(slope, direction, kh, True, bedrock, crack, pore_pressure)
    validate_crack(slope, soil, layers, crack, bedrock, pore_pressure)
    result = solve_surface_columns(
        lambda pore: discretize_sphere(
            slope, soil, sphere, grid, layers=layers, pore_pressure=pore, kh=kh, surcharge=surcharge, kv=kv,
            bedrock=bedrock, crack=crack,
        ),
        slope=slope,
        soil=soil,
        x0=sphere.x0,
        z0=sphere.z0,
        layers=layers,
        pore_pressure=pore_pressure,
        kh=kh,
        kv=kv,
        include_didactic=include_didactic,
        direction=direction,
        method=method,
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
    result.warnings += bedrock_warnings(columns, bedrock, method)
    result.warnings += crack_warnings(columns, slope, soil, layers, crack)
    result.tension_crack = crack_summary(slope, soil, layers, crack)
    if sliding_band(slope, EllipsoidSurface.from_sphere(sphere), bedrock) is not None:
        result.warnings.append(SEPARATE_MASS_WARNING)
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
    kv: float = 0.0,
    bedrock: Optional[BedrockParams] = None,
    crack: Optional[TensionCrackParams] = None,
    direction: Optional[DirectionParams] = None,
    method: str = "bishop",
) -> Bishop3DResult:
    """Resolve um talude simples com superfície elipsoidal, por Bishop 3D ou Spencer 3D."""
    validate_method(method, direction, kh, pore_pressure)
    oblique = validate_direction(slope, direction, kh, ellipsoid.rx == ellipsoid.rz, bedrock, crack, pore_pressure)
    if oblique and ellipsoid.center_length > 0.0:
        raise ValueError("O sismo oblíquo e a direção de deslizamento não podem ser combinados com o trecho central da superfície.")
    validate_crack(slope, soil, layers, crack, bedrock, pore_pressure)
    result = solve_surface_columns(
        lambda pore: discretize_ellipsoid(
            slope, soil, ellipsoid, grid, layers=layers, pore_pressure=pore, kh=kh, surcharge=surcharge, kv=kv,
            bedrock=bedrock, crack=crack,
        ),
        slope=slope,
        soil=soil,
        x0=ellipsoid.x0,
        z0=ellipsoid.z0,
        layers=layers,
        pore_pressure=pore_pressure,
        kh=kh,
        kv=kv,
        include_didactic=include_didactic,
        direction=direction,
        method=method,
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
    result.warnings += bedrock_warnings(columns, bedrock, method)
    result.warnings += crack_warnings(columns, slope, soil, layers, crack)
    result.tension_crack = crack_summary(slope, soil, layers, crack)
    if sliding_band(slope, ellipsoid, bedrock) is not None:
        result.warnings.append(SEPARATE_MASS_WARNING)
    return result


# --- kh crítico ----------------------------------------------------------------------------------

KH_REF = 0.1  # kh usado só para obter o momento unitário do sismo em cada coluna


def critical_kh_value(
    columns: Sequence[ColumnData], soil: SoilParams, kv_ratio: float = 0.0, m_alpha_min: float = 1e-4
) -> Optional[float]:
    """kh que leva a FS = 1, com kv = kv_ratio * kh, para colunas discretizadas com kh = KH_REF e kv = 0.

    Com FS = 1, m_alpha não depende do sismo, e as somas resistente e motora são lineares em kh:
    a solução é direta. O valor é negativo se o FS sem sismo for menor que 1, e None se o sismo
    não aproximar a superfície da ruptura.
    """
    resisting = driving = rate = 0.0
    for col in columns:
        tan_phi = math.tan(math.radians(soil.phi_deg if col.phi_deg is None else col.phi_deg))
        cohesion = soil.cohesion if col.cohesion is None else col.cohesion
        m_alpha = col.cos_theta + col.sin_alpha_x * tan_phi
        if m_alpha <= m_alpha_min:
            raise Bishop3DError("m_alpha inválido para FS = 1: a superfície é íngreme demais junto ao pé.")
        area_plan = col.base_area * col.cos_theta
        vertical = col.weight + col.water_load + col.surcharge_load
        resisting += col.arm * (cohesion * area_plan + (vertical - col.pore_pressure * area_plan) * tan_phi) / m_alpha
        driving += col.arm * (vertical * col.sin_alpha_x - col.water_resisting + col.crack_driving)
        inertia = kv_ratio * (col.weight + col.surcharge_load)
        rate += col.arm * (col.seismic_driving / KH_REF + inertia * (col.sin_alpha_x - tan_phi / m_alpha))
    if driving <= 0.0 or rate <= 0.0:
        return None
    return (resisting - driving) / rate


NO_STATIC_STABILITY = "O FS sem sismo é menor que 1: não há kh crítico."
OBLIQUE_CRITICAL_KH = "O kh crítico só é calculado com o sismo no sentido de descida do talude."
NO_CRITICAL_KH = "O FS não chega a 1 com kh menor que 1: não há kh crítico nessa faixa."


def solve_critical_kh(
    slope: SlopeParams,
    soil: SoilParams,
    surface: SphereSurface | EllipsoidSurface,
    grid: GridParams = GridParams(),
    layers: Optional[Sequence[SoilLayer]] = None,
    pore_pressure: Optional[PorePressureParams] = None,
    surcharge: Optional[SurchargeParams] = None,
    kv_ratio: float = 0.0,
    bedrock: Optional[BedrockParams] = None,
    crack: Optional[TensionCrackParams] = None,
    method: str = "bishop",
) -> CriticalSeismic:
    """Coeficiente sísmico horizontal crítico de uma superfície (FS = 1), por Bishop 3D ou Spencer 3D.

    No método de Spencer, traz também o valor de Bishop. Se não houver solução, `message` diz o motivo.
    """
    check_kv_ratio(kv_ratio)
    spencer = validate_method(method, pore_pressure=pore_pressure)
    validate_staged(soil, layers, pore_pressure, KH_REF)
    ellipsoid = EllipsoidSurface.from_sphere(surface) if isinstance(surface, SphereSurface) else surface
    columns, _, _ = discretize_ellipsoid(
        slope, soil, ellipsoid, grid, layers=layers, pore_pressure=pore_pressure, kh=KH_REF, surcharge=surcharge,
        bedrock=bedrock, crack=crack,
    )
    if not columns:
        raise Bishop3DError("Nenhuma coluna ativa encontrada na interseção da superfície com o talude.")

    def outcome(kh: Optional[float], **extra) -> CriticalSeismic:
        if kh is None or kh >= 1.0:
            return CriticalSeismic(None, None, kv_ratio, NO_CRITICAL_KH, **extra)
        if kh < 0.0:
            return CriticalSeismic(None, None, kv_ratio, NO_STATIC_STABILITY, **extra)
        return CriticalSeismic(kh, kv_ratio * kh, kv_ratio, **extra)

    if not spencer:
        return outcome(critical_kh_value(columns, soil, kv_ratio))
    try:
        bishop = outcome(critical_kh_value(columns, soil, kv_ratio)).kh
    except Bishop3DError:
        bishop = None
    extra = {"method": "spencer", "kh_bishop": bishop}
    try:
        kh, lam = spencer_critical_kh(columns, soil, ellipsoid.x0, ellipsoid.z0, KH_REF, kv_ratio, bishop)
    except NoSpencerKhError as exc:
        return CriticalSeismic(None, None, kv_ratio, str(exc), **extra)
    found = outcome(kh, **extra)
    if found.kh is None:
        return found
    # O equilíbrio com FS = 1 pode ter mais de uma raiz: vale só a que o cálculo do FS também encontra
    if not _has_unit_fs(
        discretize_ellipsoid(
            slope, soil, ellipsoid, grid, layers=layers, pore_pressure=pore_pressure, kh=found.kh, kv=found.kv,
            surcharge=surcharge, bedrock=bedrock, crack=crack,
        ), soil, ellipsoid,
    ):
        return CriticalSeismic(None, None, kv_ratio, str(NoSpencerKhError(bishop)), **extra)
    delta = math.degrees(math.atan(lam))
    return replace(found, side_force_deg=delta, warnings=inclination_warnings(delta, kh, bishop))


UNIT_FS_TOL = 1e-3


def _has_unit_fs(discretized, soil: SoilParams, surface: EllipsoidSurface) -> bool:
    """O FS de Spencer destas colunas, já com o sismo crítico, é 1?"""
    columns, volume, weight = discretized
    try:
        bishop = solve_bishop_3d_columns(columns, soil, volume, weight)
        fs = solve_spencer(columns, soil, volume, weight, surface.x0, surface.z0, bishop.fs).fs
    except Bishop3DError:
        return False
    return abs(fs - 1.0) < UNIT_FS_TOL
