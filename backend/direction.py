"""Direção única de deslizamento no Bishop 3D, com equilíbrio de momentos em duas direções.

O método de sempre supõe deslizamento no sentido -x. Com sismo oblíquo ou carga descentrada, a massa
tende a se desviar. Aqui, todas as colunas deslizam na mesma direção em planta, que é uma incógnita
(Huang e Tsai, 2000; Cheng e Yip, 2007; Wan et al., 2018). Com alpha medido nessa direção:

    FS = sum(R * b) / sum(D * b),  b = (z0 - z_base) / cos(alpha)

é a equação de sempre, e a direção é aquela em que o momento transversal se anula:

    sum[(z0 - z_base) * N_z * dz/dp] = sum[M_sismo * sen(theta_e - a) + M_agua * sen(a)]

em que N_z = V - (R / FS) * sen(alpha) é a parcela vertical da normal e dz/dp, a declividade da base
na horizontal perpendicular ao deslizamento. A rotação em torno do eixo vertical não é verificada.
"""

from __future__ import annotations

import math
from typing import List, Optional, Sequence, Tuple

import numpy as np

from backend.models import (
    BedrockParams,
    Bishop3DResult,
    ColumnData,
    DirectionParams,
    IterationRecord,
    PorePressureParams,
    SlopeParams,
    SoilParams,
    TensionCrackParams,
)


def validate_direction(
    slope: SlopeParams,
    direction: Optional[DirectionParams],
    kh: float,
    equal_axes: bool = True,
    bedrock: Optional[BedrockParams] = None,
    crack: Optional[TensionCrackParams] = None,
    pore_pressure: Optional[PorePressureParams] = None,
) -> bool:
    """A direção de deslizamento é incógnita? Recusa as combinações que o método não trata."""
    if direction is None or not direction.is_active(kh):
        return False
    refused = [
        (not equal_axes, "elipsoide com rx diferente de rz"),
        (slope.plan is not None, "canto ou arco em planta"),
        (bedrock is not None, "limite inferior (camada fraca ou topo rochoso)"),
        (crack is not None, "trinca de tração"),
        (pore_pressure is not None and pore_pressure.mode == "drawdown_staged", "rebaixamento em três estágios"),
    ]
    for found, what in refused:
        if found:
            raise ValueError(f"O sismo oblíquo e a direção de deslizamento não podem ser combinados com {what}.")
    return True


class _Columns:
    """Colunas em vetores, com os momentos em relação ao centro da superfície."""

    def __init__(self, columns: Sequence[ColumnData], soil: SoilParams, x0: float, z0: float, theta: float):
        def get(name: str) -> np.ndarray:
            return np.array([getattr(c, name) for c in columns], dtype=float)

        cohesion = np.array([soil.cohesion if c.cohesion is None else c.cohesion for c in columns])
        phi = np.array([soil.phi_deg if c.phi_deg is None else c.phi_deg for c in columns])
        self.cohesion, self.phi_deg, self.theta = cohesion, phi, theta
        self.tan_phi = np.tan(np.radians(phi))
        self.cos_theta = get("cos_theta")
        self.grade_x = np.tan(np.radians(get("alpha_x_deg")))
        self.grade_y = np.tan(np.radians(get("alpha_y_deg")))
        self.depth = z0 - get("z_base")  # distância vertical do centro à base
        area_plan = get("base_area") * self.cos_theta
        self.vertical = get("weight") + get("water_load") + get("surcharge_load") + get("seismic_vertical")
        self.strength = cohesion * area_plan + (self.vertical - get("pore_pressure") * area_plan) * self.tan_phi
        # Sismo e empuxo da água vêm divididos por r (ver _extra_loads e _external_water)
        r = np.hypot(get("x") - x0, self.depth)
        self.seismic_moment = get("seismic_driving") * r
        self.water_moment = get("water_resisting") * r

    def state(self, fs: float, a: float) -> dict:
        """Parcelas das colunas para um FS e uma direção `a`, medida de -x para +y [rad]."""
        grade = self.grade_x * math.cos(a) - self.grade_y * math.sin(a)
        cos_alpha = 1.0 / np.sqrt(1.0 + grade * grade)
        sin_alpha = grade * cos_alpha
        m_alpha = self.cos_theta + sin_alpha * self.tan_phi / fs
        with np.errstate(divide="ignore", invalid="ignore"):
            resistance = self.strength / m_alpha
        arm = self.depth / cos_alpha
        loads = self.seismic_moment * math.cos(self.theta - a) - self.water_moment * math.cos(a)
        driving = self.vertical * sin_alpha + loads / arm
        normal_z = self.vertical - resistance * sin_alpha / fs
        transverse = (
            self.depth * normal_z * (self.grade_x * math.sin(a) + self.grade_y * math.cos(a))
            - self.seismic_moment * math.sin(self.theta - a)
            - self.water_moment * math.sin(a)
        )
        return {
            "alpha": np.degrees(np.arctan(grade)), "m_alpha": m_alpha, "resistance": resistance, "arm": arm,
            "driving": driving, "resisting_sum": float(np.sum(resistance * arm)),
            "driving_sum": float(np.sum(driving * arm)), "transverse_sum": float(np.sum(transverse)),
        }


def solve_direction(
    columns: List[ColumnData],
    soil: SoilParams,
    total_volume: float,
    total_weight: float,
    x0: float,
    z0: float,
    direction: DirectionParams,
    fs_init: float = 1.0,
    tol: float = 1e-4,
    max_iter: int = 100,
    m_alpha_min: float = 1e-4,
    m_alpha_warn: float = 0.2,
    surface_type: str = "sphere",
) -> Bishop3DResult:
    """FS e direção de deslizamento de colunas já discretizadas, pelo método de Newton em duas incógnitas."""
    from backend.solver import Bishop3DError  # o solver importa este módulo

    if not columns:
        raise Bishop3DError("Nenhuma coluna ativa encontrada na interseção da superfície com o talude.")
    if not math.isfinite(fs_init) or fs_init <= 0.0:
        raise Bishop3DError("O chute inicial de FS deve ser finito e positivo.")
    if max_iter < 1:
        raise Bishop3DError("max_iter deve ser >= 1.")
    data = _Columns(columns, soil, x0, z0, math.radians(direction.kh_angle_deg))
    scale = float(np.sum(np.abs(data.vertical) * data.depth))

    def residual(fs: float, a: float) -> Optional[Tuple[np.ndarray, dict]]:
        if fs <= 0.0 or abs(a) >= 0.5 * math.pi:
            return None
        s = data.state(fs, a)
        if s["m_alpha"].min() <= m_alpha_min or s["driving_sum"] <= 0.0:
            return None
        return np.array([s["resisting_sum"] / fs - s["driving_sum"], s["transverse_sum"]]) / scale, s

    def newton(fs: float, a: float):
        """Iterações a partir de (fs, a): (fs, a, última avaliação, histórico, convergiu), ou None se a partida não servir."""
        found = residual(fs, a)
        if found is None:
            return None
        history: List[IterationRecord] = []
        for it in range(1, max_iter + 1):
            value = found[0]
            error = float(np.linalg.norm(value))
            slopes = []
            for dfs, da in ((1e-6 * fs, 0.0), (0.0, 1e-6)):
                near = residual(fs + dfs, a + da)
                if near is None:
                    return fs, a, found, history, False
                slopes.append((near[0] - value) / (dfs + da))
            jacobian = np.column_stack(slopes)
            if np.linalg.det(jacobian) == 0.0:
                return fs, a, found, history, False
            delta = -np.linalg.solve(jacobian, value)
            factor, trial = 1.0, None
            while factor > 1e-3:  # passo reduzido enquanto o erro não diminuir
                trial = residual(fs + factor * delta[0], a + factor * delta[1])
                if trial is not None and (error < 1e-13 or np.linalg.norm(trial[0]) < error):
                    break
                trial, factor = None, 0.5 * factor
            if trial is None:
                return fs, a, found, history, error < 1e-12
            previous, found = fs, trial
            fs, a = float(fs + factor * delta[0]), float(a + factor * delta[1])
            history.append(
                IterationRecord(
                    iteration=it, fs_prev=previous, fs_new=fs, delta_fs=abs(fs - previous),
                    resisting_sum=found[1]["resisting_sum"], driving_sum=found[1]["driving_sum"],
                    min_m_alpha=float(found[1]["m_alpha"].min()), damping_used=factor,
                )
            )
            if factor == 1.0 and abs(delta[0]) < tol and abs(delta[1]) < tol:
                return fs, a, found, history, True
        return fs, a, found, history, False

    # Com FS alto e sismo quase transversal, a primeira partida pode não levar à solução
    best = None
    for a in (0.0, 0.5 * data.theta, 0.9 * data.theta):
        for fs in (fs_init, 3.0 * fs_init, 10.0 * fs_init):
            attempt = newton(fs, a)
            if attempt is not None and (best is None or attempt[4]):
                best = attempt
            if best is not None and best[4]:
                break
        if best is not None and best[4]:
            break
    if best is None:
        raise Bishop3DError(
            "Momento motor nulo ou negativo, ou m_alpha inválido. Verifique a posição do centro (x0, z0)."
        )
    fs, a, found, history, converged = best

    state = found[1]
    for k, col in enumerate(columns):
        col.cohesion, col.phi_deg = float(data.cohesion[k]), float(data.phi_deg[k])
        col.m_alpha = float(state["m_alpha"][k])
        col.shear_resistance = float(state["resistance"][k])
        col.driving_term = float(state["driving"][k])
        col.arm = float(state["arm"][k])
        col.alpha_slide_deg = float(state["alpha"][k])

    warnings: List[str] = []
    if state["m_alpha"].min() < m_alpha_warn:
        warnings.append(
            f"m_alpha baixo detectado ({state['m_alpha'].min():.4f} < {m_alpha_warn:.2f}); "
            "o resultado pode apresentar sensibilidade numérica."
        )
    if not converged:
        warnings.append("O cálculo do FS e da direção de deslizamento não convergiu.")
    return Bishop3DResult(
        fs=fs,
        converged=converged,
        iterations=len(history),
        total_volume=total_volume,
        total_weight=total_weight,
        n_active_columns=len(columns),
        columns=columns,
        history=history,
        warnings=warnings,
        status="converged" if converged else "non_converged",
        surface_type=surface_type,
        direction_deg=math.degrees(a),
    )
