"""Método de Spencer em 3D: equilíbrio global de forças e de momentos.

A resultante Q das forças entre colunas tem a mesma inclinação em todas elas, `delta`, que é uma
incógnita junto com o FS (Spencer, 1967; em 3D, Zhang, 1988; Chen et al., 2003). O deslizamento é no
sentido -x. Com lam = tan(delta), P a carga vertical e H a horizontal (positiva em -x) da coluna:

    Nz = [P - lam*H - k*(sen a - lam*cos a)] / m,   k = (c' - u*tan f)*A/FS
    m  = cos t + lam*gx*cos t + (sen a - lam*cos a)*tan f/FS
    Q_x = H + N*gx*cos t - S*cos a,   S = [c'*A + (N - u*A)*tan f]/FS

`a` é a inclinação da base na direção x, `t` a da base com a horizontal, e gx = tan a. Com lam = 0, N é a
normal de Bishop. O FS e lam são os que anulam a soma de Q_x e a soma dos momentos em torno de (x0, z0).
Como há equilíbrio de forças, o resultado não depende desse ponto, e a superfície pode ser qualquer.
"""

from __future__ import annotations

import math
from typing import List, Optional, Sequence, Tuple

import numpy as np

from backend.models import (
    Bishop3DResult,
    ColumnData,
    DirectionParams,
    IterationRecord,
    PorePressureParams,
    SoilParams,
)

METHODS = ("bishop", "spencer")
LAM_STEP, LAM_MAX = 0.1, 2.0  # passo e limite de tan(delta) ao procurar a solução
MAX_JUMP = 0.25  # variação relativa do FS entre passos que indica troca de raiz
DELTA_WARN = -5.0  # [graus] inclinação das forças entre colunas abaixo da qual há aviso
TENSION_WARN = 0.10  # fração da área em planta com normal efetiva negativa que gera aviso


class Bishop3DError(ValueError):
    """Erro descritivo durante o cálculo do FS."""


class NoSpencerSolutionError(Bishop3DError):
    """A superfície tem FS de Bishop, mas não de Spencer."""

    def __init__(self, fs_bishop: float):
        super().__init__(
            f"O método de Spencer não tem solução para esta superfície (Bishop: {fs_bishop:.4f}). Em talude íngreme "
            "ou solo coesivo, a causa costuma ser a tração junto à crista: inclua uma trinca de tração."
        )
        self.fs_bishop = fs_bishop


def validate_method(
    method: str,
    direction: Optional[DirectionParams] = None,
    kh: float = 0.0,
    pore_pressure: Optional[PorePressureParams] = None,
) -> bool:
    """O método é o de Spencer? Recusa as combinações que ele não trata."""
    if method not in METHODS:
        raise ValueError("Método desconhecido: use 'bishop' ou 'spencer'.")
    if method == "bishop":
        return False
    refused = [
        (direction is not None and direction.is_active(kh), "sismo oblíquo nem direção de deslizamento calculada"),
        (pore_pressure is not None and pore_pressure.mode == "drawdown_staged", "rebaixamento em três estágios"),
    ]
    for found, what in refused:
        if found:
            raise ValueError(f"O método de Spencer não pode ser combinado com {what}.")
    return True


class NoSpencerKhError(Bishop3DError):
    """A superfície tem kh crítico de Bishop, mas não de Spencer."""

    def __init__(self, kh_bishop: Optional[float]):
        found = "" if kh_bishop is None else f" (Bishop: {kh_bishop:.4f})"
        super().__init__(
            f"O método de Spencer não tem solução com FS = 1 para esta superfície{found}. Em talude íngreme "
            "ou solo coesivo, a causa costuma ser a tração junto à crista: inclua uma trinca de tração."
        )
        self.kh_bishop = kh_bishop


def inclination_warnings(delta: float, value: float, bishop: Optional[float]) -> List[str]:
    """Aviso se a inclinação `delta` [graus] das forças entre colunas é contrária à usual e muda o resultado.

    `value` e `bishop` são o FS, ou o kh crítico, de cada método. Com phi' = 0 na esfera, por exemplo, os
    dois coincidem, e a inclinação não importa.
    """
    if delta >= DELTA_WARN or (bishop is not None and abs(value - bishop) <= 0.01 * abs(bishop)):
        return []
    return [
        f"As forças entre colunas têm inclinação de {delta:.0f}°, contrária à usual. A solução de Spencer pode não "
        "ter sentido físico; confira com o método de Bishop."
    ]


class _Columns:
    """Colunas em vetores, com forças e momentos em relação a (x0, z0)."""

    def __init__(self, columns: Sequence[ColumnData], soil: SoilParams, x0: float, z0: float):
        def get(name: str) -> np.ndarray:
            return np.array([getattr(c, name) for c in columns], dtype=float)

        self.cohesion = np.array([soil.cohesion if c.cohesion is None else c.cohesion for c in columns])
        self.phi_deg = np.array([soil.phi_deg if c.phi_deg is None else c.phi_deg for c in columns])
        self.tan_phi = np.tan(np.radians(self.phi_deg))
        self.area = get("base_area")
        self.pore = get("pore_pressure")
        self.cos_theta = get("cos_theta")
        self.grade = np.tan(np.radians(get("alpha_x_deg")))
        self.cos_alpha = 1.0 / np.sqrt(1.0 + self.grade**2)
        self.sin_alpha = self.grade * self.cos_alpha
        self.dx, self.depth = get("x") - x0, z0 - get("z_base")
        self.vertical = get("weight") + get("water_load") + get("surcharge_load") + get("seismic_vertical")
        self.horizontal = get("horizontal_load")
        # Braços: da resistência e da componente da normal no plano xz
        self.arm = self.cos_alpha * self.depth + self.sin_alpha * self.dx
        self.normal_arm = self.cos_theta * (self.grade * self.depth - self.dx)
        self.load_moment = self.vertical * self.dx + get("horizontal_moment")

    def forces(self, fs: float, lam: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """(normal total N, resistência R = S*FS, denominador m) de cada coluna."""
        tilt = self.sin_alpha - lam * self.cos_alpha
        m = self.cos_theta * (1.0 + lam * self.grade) + tilt * self.tan_phi / fs
        k = (self.cohesion - self.pore * self.tan_phi) * self.area / fs
        with np.errstate(divide="ignore", invalid="ignore"):
            normal = (self.vertical - lam * self.horizontal - k * tilt) / m
        return normal, self.cohesion * self.area + (normal - self.pore * self.area) * self.tan_phi, m

    def sums(self, normal: np.ndarray, strength: np.ndarray, moment: bool) -> Tuple[float, float]:
        """(parcela resistente, parcela motora) do equilíbrio de momentos ou de forças em x."""
        if moment:
            return float(np.sum(strength * self.arm)), float(np.sum(self.load_moment + normal * self.normal_arm))
        return (
            float(np.sum(strength * self.cos_alpha)),
            float(np.sum(self.horizontal + normal * self.cos_theta * self.grade)),
        )


def _moment_fs(data: _Columns, lam: float, fs: float, m_min: float) -> Optional[Tuple[float, float]]:
    """(FS que equilibra os momentos com lam fixo, força horizontal não equilibrada), a partir de `fs`.

    A força vem dividida pela resistência. Newton com uma incógnita; None se não houver FS válido por perto.
    """
    def residual(value: float) -> Optional[float]:
        normal, strength, m = data.forces(value, lam)
        if value <= 0.0 or m.min() <= m_min:
            return None
        resisting, driving = data.sums(normal, strength, True)
        return driving - resisting / value

    g = residual(fs)
    for _ in range(50):
        near = None if g is None else residual(fs * (1.0 + 1e-6))
        if near is None or near == g:
            return None
        change = -g * fs * 1e-6 / (near - g)
        change = max(-0.5 * fs, min(change, fs))
        factor, trial = 1.0, None
        while factor > 1e-3:  # passo reduzido enquanto o resíduo não diminuir
            trial = residual(fs + factor * change)
            if trial is not None and (abs(trial) < abs(g) or abs(change) < 1e-9 * fs):
                break
            trial, factor = None, 0.5 * factor
        if trial is None:
            return None
        fs, g = fs + factor * change, trial
        if abs(change) < 1e-9 * fs:
            normal, strength, _ = data.forces(fs, lam)
            resisting, driving = data.sums(normal, strength, False)
            return fs, (driving - resisting / fs) / float(np.sum(np.abs(strength)) / fs)
    return None


def solve_spencer(
    columns: List[ColumnData],
    soil: SoilParams,
    total_volume: float,
    total_weight: float,
    x0: float,
    z0: float,
    fs_bishop: float,
    tol: float = 1e-4,
    max_iter: int = 100,
    m_alpha_min: float = 1e-4,
    m_alpha_warn: float = 0.2,
    surface_type: str = "sphere",
) -> Bishop3DResult:
    """FS de Spencer de colunas já discretizadas, a partir do FS de Bishop da mesma superfície.

    Para cada lam, calcula-se o FS que equilibra os momentos; a solução é o lam em que as forças também se
    equilibram. O sistema pode ter outras raízes, sem sentido físico. Por isso, lam parte de zero, em
    passos, e cada FS parte do valor do passo anterior: vale a primeira solução que se liga, sem salto, à
    de Bishop. Em alguns casos não há solução, em geral por tração na base junto à crista de talude
    íngreme em solo coesivo; uma trinca de tração costuma resolver.
    """
    data = _Columns(columns, soil, x0, z0)
    history: List[IterationRecord] = []

    def record(lam: float, before: float, pair: Tuple[float, float]) -> None:
        normal, strength, m = data.forces(pair[0], lam)
        resisting, driving = data.sums(normal, strength, True)
        history.append(
            IterationRecord(
                iteration=len(history) + 1, fs_prev=before, fs_new=pair[0], delta_fs=abs(pair[0] - before),
                resisting_sum=resisting, driving_sum=driving, min_m_alpha=float(m.min()),
            )
        )

    failure = NoSpencerSolutionError(fs_bishop)
    start = _moment_fs(data, 0.0, fs_bishop, m_alpha_min)
    if start is None:
        raise failure
    record(0.0, fs_bishop, start)

    # Procura a troca de sinal da força. Forças entre colunas que descem para o pé (lam > 0) são o caso
    # usual: os valores negativos só entram depois de lam = 1, em ordem crescente de módulo.
    bracket = None
    paths = {1.0: (0.0, start, LAM_STEP), -1.0: (0.0, start, LAM_STEP)}
    while paths and bracket is None:
        sign = min(paths, key=lambda s: abs(paths[s][0]) + (1.0 if s < 0 else 0.0))
        lam, pair, step = paths.pop(sign)
        trial = lam + sign * step
        found = _moment_fs(data, trial, pair[0], m_alpha_min)
        # Um salto do FS entre passos vizinhos indica mudança de raiz
        if found is None or abs(found[0] / pair[0] - 1.0) > MAX_JUMP:
            if step > LAM_STEP / 20.0:
                paths[sign] = (lam, pair, 0.5 * step)
        elif found[1] * pair[1] <= 0.0:
            bracket = (lam, pair, trial, found)
        elif abs(trial) < LAM_MAX:
            paths[sign] = (trial, found, step)
    if bracket is None:
        raise failure

    # Falsa posição (Illinois) entre os dois passos
    lam_a, pair_a, lam_b, pair_b = bracket
    d_a, d_b = pair_a[1], pair_b[1]
    lam, pair, side = lam_b, pair_b, 0
    for _ in range(max_iter):
        if abs(pair[1]) < 1e-3 * tol:
            break
        lam = (lam_a * d_b - lam_b * d_a) / (d_b - d_a)
        before, found = pair[0], _moment_fs(data, lam, pair_a[0], m_alpha_min)
        if found is None:
            raise failure
        pair = found
        record(lam, before, pair)
        if pair[1] * d_b > 0.0:
            lam_b, d_b = lam, pair[1]
            d_a *= 0.5 if side == -1 else 1.0
            side = -1
        else:
            lam_a, d_a, pair_a = lam, pair[1], pair
            d_b *= 0.5 if side == 1 else 1.0
            side = 1
    else:
        raise failure

    fs = pair[0]
    normal, strength, m = data.forces(fs, lam)
    shear = strength / fs
    side_force = data.horizontal + normal * data.cos_theta * data.grade - shear * data.cos_alpha
    driving = data.load_moment + normal * data.normal_arm
    resisting_force, driving_force = data.sums(normal, strength, False)
    for k, col in enumerate(columns):
        col.cohesion, col.phi_deg = float(data.cohesion[k]), float(data.phi_deg[k])
        col.m_alpha = float(m[k])
        col.shear_resistance = float(strength[k])
        col.arm = float(data.arm[k])
        col.driving_term = float(driving[k] / data.arm[k]) if abs(data.arm[k]) > 1e-9 else 0.0
        col.spencer = {
            "normal": float(normal[k]),
            "side_force": float(side_force[k]),
            "driving_moment": float(driving[k]),
            "resisting_moment": float(strength[k] * data.arm[k]),
        }

    warnings: List[str] = []
    if m.min() < m_alpha_warn:
        warnings.append(
            f"m_alpha baixo detectado ({m.min():.4f} < {m_alpha_warn:.2f}); "
            "o resultado pode apresentar sensibilidade numérica."
        )
    warnings += inclination_warnings(math.degrees(math.atan(lam)), fs, fs_bishop)
    plan_area = data.area * data.cos_theta
    tension = float(plan_area[normal < data.pore * data.area].sum() / plan_area.sum())
    if tension > TENSION_WARN:
        warnings.append(
            f"A normal efetiva é negativa em {100.0 * tension:.0f}% da área da cunha (tração na base). "
            "O FS pode ficar contra a segurança; considere uma trinca de tração."
        )
    return Bishop3DResult(
        fs=fs,
        converged=True,
        iterations=len(history),
        total_volume=total_volume,
        total_weight=total_weight,
        n_active_columns=len(columns),
        columns=columns,
        history=history,
        warnings=warnings,
        surface_type=surface_type,
        method="spencer",
        fs_bishop=fs_bishop,
        side_force_deg=math.degrees(math.atan(lam)),
        force_sums=(resisting_force, driving_force),
    )


def spencer_critical_kh(
    columns: Sequence[ColumnData],
    soil: SoilParams,
    x0: float,
    z0: float,
    kh_ref: float,
    kv_ratio: float = 0.0,
    kh_bishop: Optional[float] = None,
    m_alpha_min: float = 1e-4,
) -> Tuple[float, float]:
    """(kh que leva a FS = 1, tan(delta)), com kv = kv_ratio * kh, para colunas com kh = kh_ref e kv = 0.

    Com FS = 1 e lam fixo, `m` não depende do sismo, e as somas de forças e de momentos são lineares em
    kh: o equilíbrio de momentos dá kh sem iteração. Resta uma incógnita, lam, que anula a soma das
    forças e é procurada na mesma ordem de `solve_spencer`. O kh é negativo se o FS sem sismo for menor
    que 1.
    """
    calm = _Columns(columns, soil, x0, z0)  # sem sismo
    unit = _Columns(columns, soil, x0, z0)  # com kh = 1
    for k, c in enumerate(columns):
        mass = c.weight + c.surcharge_load
        moment = c.weight * (z0 - c.z_cg) + c.surcharge_load * (z0 - c.z_top)
        for data, kh in ((calm, 0.0), (unit, 1.0)):
            data.horizontal[k] += (kh - kh_ref) * mass
            data.vertical[k] += kh * kv_ratio * mass
            data.load_moment[k] += (kh - kh_ref) * moment + kh * kv_ratio * mass * data.dx[k]

    def balance(lam: float) -> Optional[Tuple[float, float]]:
        """(kh do equilíbrio de momentos, força horizontal não equilibrada)."""
        totals = []
        for data in (calm, unit):
            normal, strength, m = data.forces(1.0, lam)
            if m.min() <= m_alpha_min:
                return None
            sums = [data.sums(normal, strength, moment) for moment in (True, False)]
            totals.append([driving - resisting for resisting, driving in sums])
        (moment_0, force_0), (moment_1, force_1) = totals
        rate = moment_1 - moment_0
        if rate <= 0.0:  # o sismo não aproxima a superfície da ruptura
            return None
        kh = -moment_0 / rate
        return kh, (force_0 + kh * (force_1 - force_0)) / scale

    scale = float(np.sum(np.abs(calm.vertical)))
    start = balance(0.0)
    bracket = None
    paths = {} if start is None else {1.0: (0.0, start, LAM_STEP), -1.0: (0.0, start, LAM_STEP)}
    while paths and bracket is None:
        sign = min(paths, key=lambda s: abs(paths[s][0]) + (1.0 if s < 0 else 0.0))
        lam, pair, step = paths.pop(sign)
        trial = lam + sign * step
        found = balance(trial)
        if found is None:
            if step > LAM_STEP / 20.0:
                paths[sign] = (lam, pair, 0.5 * step)
        elif found[1] * pair[1] <= 0.0:
            bracket = (lam, pair[1], trial, found[1])
        elif abs(trial) < LAM_MAX:
            paths[sign] = (trial, found, step)
    if bracket is None:
        raise NoSpencerKhError(kh_bishop)

    lam_a, d_a, lam_b, d_b = bracket
    side = 0
    for _ in range(100):  # falsa posição (Illinois)
        lam = lam_b if d_b == d_a else (lam_a * d_b - lam_b * d_a) / (d_b - d_a)
        pair = balance(lam)
        if pair is None:
            break
        if abs(pair[1]) < 1e-10:
            return pair[0], lam
        if pair[1] * d_b > 0.0:
            lam_b, d_b = lam, pair[1]
            d_a *= 0.5 if side == -1 else 1.0
            side = -1
        else:
            lam_a, d_a = lam, pair[1]
            d_b *= 0.5 if side == 1 else 1.0
            side = 1
    raise NoSpencerKhError(kh_bishop)
