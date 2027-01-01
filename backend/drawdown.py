"""Rebaixamento rápido em três estágios, com resistência não drenada (Duncan, Wright e Wong, 1990).

1. Antes do rebaixamento, com c' e phi': tensões efetivas de adensamento na base das colunas.
2. Logo após o rebaixamento: os solos com envoltória R (c_R, phi_R) usam a resistência não drenada,
   que depende dessas tensões; os demais são drenantes e usam c' e phi' com o nível final.
3. Onde a resistência drenada com o nível final for menor que a não drenada, vale a drenada. O FS
   desse estágio é o da análise.
"""

from __future__ import annotations

import math
from typing import List, Optional, Sequence, Tuple

from backend.geometry import with_water_level
from backend.models import Bishop3DResult, ColumnData, PorePressureParams, SlopeParams, SoilLayer, SoilParams


class UnstableBeforeDrawdownError(ValueError):
    """FS < 1 antes do rebaixamento: as tensões de adensamento ficam acima da envoltória."""


def validate_staged(
    soil: SoilParams,
    layers: Optional[Sequence[SoilLayer]],
    pore_pressure: Optional[PorePressureParams],
    kh: float,
    kv: float = 0.0,
) -> bool:
    """Confere as entradas do método. Retorna False se a análise não for em três estágios."""
    if pore_pressure is None or pore_pressure.mode != "drawdown_staged":
        return False
    if kh != 0.0 or kv != 0.0:
        raise ValueError("O rebaixamento em três estágios não pode ser combinado com sismo.")
    if all(material.c_r is None for material in (layers or [soil])):
        raise ValueError("Para o rebaixamento em três estágios, informe c_R e phi_R de ao menos um solo.")
    return True


def stage_levels(pore_pressure: PorePressureParams) -> Tuple[PorePressureParams, PorePressureParams]:
    """Condições de água antes e depois do rebaixamento, com nível horizontal."""
    before, after = (
        PorePressureParams("piezometric", z_water=z, gamma_water=pore_pressure.gamma_water)
        for z in (pore_pressure.z_water, pore_pressure.z_drawdown)
    )
    return before, after


def isotropic_envelope(c_r: float, phi_r_deg: float, phi_deg: float) -> Tuple[float, float]:
    """Envoltória tau_ff x sigma'_fc para Kc = 1: (intercepto d, tan psi)."""
    phi_r = math.radians(phi_r_deg)
    factor = math.cos(math.radians(phi_deg)) / (1.0 - math.sin(phi_r))
    return c_r * math.cos(phi_r) * factor, math.sin(phi_r) * factor


def undrained_strength(
    sigma_fc: float, tau_fc: float, cohesion: float, phi_deg: float, c_r: float, phi_r_deg: float
) -> Tuple[float, Optional[float]]:
    """Resistência não drenada tau_ff e razão de adensamento Kc (None se não houve interpolação).

    Interpola, conforme Kc, entre as envoltórias de Kc = 1 e de Kc = Kf (a efetiva). Se alguma das
    tensões principais menores não for positiva, vale a menor das duas envoltórias.
    """
    phi = math.radians(phi_deg)
    sin, cos = math.sin(phi), math.cos(phi)
    d, tan_psi = isotropic_envelope(c_r, phi_r_deg, phi_deg)
    tau_iso = d + sigma_fc * tan_psi
    tau_eff = cohesion + sigma_fc * math.tan(phi)

    minor_consolidation = sigma_fc - tau_fc * (1.0 - sin) / cos
    minor_failure = sigma_fc - cohesion * cos  # a menos de um fator positivo
    if minor_consolidation <= 0.0 or minor_failure <= 0.0:
        return max(0.0, min(tau_iso, tau_eff)), None
    kc = (sigma_fc + tau_fc * (1.0 + sin) / cos) / minor_consolidation
    kf = (sigma_fc + cohesion * cos) * (1.0 + sin) / (minor_failure * (1.0 - sin))
    if kf - 1.0 < 1e-12:
        return max(0.0, tau_iso), kc
    weight = (kc - 1.0) / (kf - 1.0)
    return max(0.0, (1.0 - weight) * tau_iso + weight * tau_eff), kc


def effective_normal_stress(col: ColumnData, fs: float) -> float:
    """Tensão normal efetiva na base, pelo equilíbrio vertical do método de Bishop."""
    vertical = col.weight + col.water_load + col.surcharge_load
    area_plan = col.base_area * col.cos_theta
    mobilized = col.cohesion * col.base_area * col.sin_alpha_x / fs
    return (vertical - col.pore_pressure * area_plan - mobilized) / (col.m_alpha * col.base_area)


def solve_staged(
    solve, columns: List[ColumnData], slope: SlopeParams, x0: float, z0: float, pore_pressure: PorePressureParams
) -> Bishop3DResult:
    """Resolve os três estágios. `columns` vem com o nível inicial; `solve(colunas)` devolve o FS."""
    first = solve(columns)
    if first.converged and first.fs < 1.0:
        raise UnstableBeforeDrawdownError(
            f"O FS antes do rebaixamento é {first.fs:.4f}, menor que 1. "
            "O método em três estágios exige talude estável com o nível inicial."
        )

    after = stage_levels(pore_pressure)[1]
    second_columns = with_water_level(columns, slope, x0, z0, after)
    drained = []  # (c', phi') de cada coluna
    for before, col in zip(columns, second_columns):
        drained.append((col.cohesion, col.phi_deg))
        col.staged = {"strength": "drenante"}
        if col.c_r is None:
            continue
        sigma_fc = effective_normal_stress(before, first.fs)
        tau_fc = before.shear_resistance / (first.fs * before.base_area)
        tau_ff, kc = undrained_strength(sigma_fc, tau_fc, col.cohesion, col.phi_deg, col.c_r, col.phi_r_deg)
        col.staged = {
            "strength": "não drenada", "sigma_fc": sigma_fc, "tau_fc": tau_fc, "kc": kc, "tau_undrained": tau_ff,
        }
        col.cohesion, col.phi_deg = tau_ff, 0.0
    second = solve(second_columns)

    switched = 0
    for col, (cohesion, phi_deg) in zip(second_columns, drained):
        if col.c_r is None:
            continue
        # Na base não drenada phi = 0: a normal total não depende da resistência drenada
        sigma = effective_normal_stress(col, second.fs)
        tau_drained = max(0.0, cohesion + sigma * math.tan(math.radians(phi_deg)))
        col.staged["tau_drained"] = tau_drained
        if tau_drained < col.staged["tau_undrained"]:
            col.staged["strength"] = "drenada"
            col.cohesion, col.phi_deg = cohesion, phi_deg
            switched += 1
    final = solve(second_columns) if switched else second

    results = (first, second, final) if switched else (first, second)
    warnings = [f"Estágio {k}: {text}" for k, res in enumerate(results, start=1) for text in res.warnings]
    failed = next((res for res in results if not res.converged), None)
    if failed is not None:
        final.converged, final.status = False, failed.status
    n_undrained = sum(c.staged["strength"] == "não drenada" for c in second_columns)
    if n_undrained + switched == 0:
        warnings.append("A superfície não corta nenhum solo com c_R e phi_R: a análise é toda drenada.")
    final.warnings = warnings
    final.stages = {
        "fs_before": first.fs,
        "fs_undrained": second.fs,
        "fs_final": final.fs,
        "n_undrained": n_undrained,
        "n_drained": switched,
        "n_free_draining": len(second_columns) - n_undrained - switched,
    }
    return final
