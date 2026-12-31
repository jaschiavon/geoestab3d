"""Estruturas de dados da Etapa 3 (GeoLEM3D)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Literal, Optional, Tuple


@dataclass(frozen=True)
class SlopeParams:
    """Geometria analítica de um talude simples (sobe no sentido +x).

    - Para x <= x_toe: patamar inferior com cota z = z_base
    - Para x_toe < x < x_toe + H / tan(beta): face inclinada
    - Para x >= x_toe + H / tan(beta): crista com cota z = z_base + H
    """

    height: float
    slope_angle_deg: float
    x_toe: float = 0.0
    z_base: float = 0.0

    def __post_init__(self) -> None:
        if self.height <= 0:
            raise ValueError("A altura do talude deve ser positiva.")
        if not (0.0 < self.slope_angle_deg < 90.0):
            raise ValueError("O ângulo do talude deve estar entre 0° e 90°.")


@dataclass(frozen=True)
class SoilParams:
    """Parâmetros de resistência (Mohr-Coulomb) e peso específico de solo homogêneo."""

    cohesion: float  # c' [kPa]
    phi_deg: float  # phi' [graus]
    unit_weight: float  # gamma [kN/m³]

    def __post_init__(self) -> None:
        if self.cohesion < 0:
            raise ValueError("A coesão c' não pode ser negativa.")
        if not (0.0 <= self.phi_deg < 90.0):
            raise ValueError("O ângulo de atrito phi' deve estar em [0°, 90°).")
        if self.unit_weight <= 0:
            raise ValueError("O peso específico gamma deve ser positivo.")


def _check_profile(points: Tuple[Tuple[float, float], ...], what: str) -> None:
    """Confere um perfil (x, cota) dado por trechos retos. `what` completa as mensagens."""
    if not all(math.isfinite(v) for p in points for v in p):
        raise ValueError(f"Os pontos do {what} devem ser números finitos.")
    if len({p[0] for p in points}) < len(points):
        raise ValueError(f"O {what} tem pontos com o mesmo x. Use valores de x diferentes.")


@dataclass(frozen=True)
class SoilLayer:
    """Camada de solo, que se estende para baixo até o topo da próxima.

    O topo é horizontal (`z_top`) ou dado por pontos (x, z) em `top_profile`, com trechos retos
    entre eles, cota constante além dos extremos e sem variação em y. Se os dois forem informados,
    vale `top_profile`.
    """

    name: str
    z_top: Optional[float]
    cohesion: float
    phi_deg: float
    unit_weight: float
    top_profile: Optional[Tuple[Tuple[float, float], ...]] = None

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("O nome da camada não pode ser vazio.")
        if self.top_profile is not None:
            if len(self.top_profile) < 2:
                raise ValueError(f"O topo da camada '{self.name}' deve ter ao menos 2 pontos (x, z).")
            _check_profile(self.top_profile, f"topo da camada '{self.name}'")
        elif self.z_top is None or math.isnan(self.z_top):
            raise ValueError(f"Informe a cota do topo da camada '{self.name}' ou os pontos do topo.")
        if self.cohesion < 0:
            raise ValueError(f"A coesão c' da camada '{self.name}' não pode ser negativa.")
        if not (0.0 <= self.phi_deg < 90.0):
            raise ValueError(f"O ângulo de atrito phi' da camada '{self.name}' deve estar em [0°, 90°).")
        if self.unit_weight <= 0:
            raise ValueError(f"O peso específico gamma da camada '{self.name}' deve ser positivo.")


@dataclass(frozen=True)
class PorePressureParams:
    """Definição de poropressão para o método de Bishop 3D.

    Modos suportados:
    - 'none': talude seco (u = 0)
    - 'ru': razão de poropressão constante (u = ru * W / A_planta)
    - 'piezometric': superfície piezométrica horizontal (z_water) ou
      perfil linear por trechos [(x1, zw1), (x2, zw2), ...]
    """

    mode: Literal["none", "ru", "piezometric"] = "none"
    ru: float = 0.0
    z_water: Optional[float] = None
    water_profile: Optional[Tuple[Tuple[float, float], ...]] = None
    gamma_water: float = 9.81

    def __post_init__(self) -> None:
        if self.gamma_water <= 0:
            raise ValueError("gamma_water deve ser positivo.")
        if self.mode == "ru":
            if not (0.0 <= self.ru < 1.0):
                raise ValueError("O coeficiente de poropressão ru deve estar em [0, 1).")
        elif self.mode == "piezometric":
            if self.z_water is None and not self.water_profile:
                raise ValueError(
                    "Para mode='piezometric', informe 'z_water' ou 'water_profile'."
                )
            if self.water_profile is not None and len(self.water_profile) < 2:
                raise ValueError("water_profile deve conter ao menos 2 pontos (x, z_w).")
            if self.water_profile is not None:
                _check_profile(self.water_profile, "perfil do nível d'água")


@dataclass(frozen=True)
class SurchargeParams:
    """Sobrecarga vertical uniforme na crista.

    Faixa de x_start a x_end, com comprimento ilimitado em y ou, se `length` for informado,
    limitada a um retângulo centrado em y_center.
    """

    q: float  # [kPa]
    x_start: float
    x_end: float
    y_center: float = 0.0
    length: Optional[float] = None  # comprimento em y [m]; None = ilimitado

    def __post_init__(self) -> None:
        values = (self.q, self.x_start, self.x_end, self.y_center, self.length or 0.0)
        if not all(math.isfinite(v) for v in values):
            raise ValueError("Os dados da sobrecarga devem ser números finitos.")
        if self.q < 0:
            raise ValueError("A sobrecarga q não pode ser negativa.")
        if self.x_end <= self.x_start:
            raise ValueError("Na sobrecarga, o x final deve ser maior que o x inicial.")
        if self.length is not None and self.length <= 0:
            raise ValueError("O comprimento da sobrecarga em y deve ser positivo.")


@dataclass(frozen=True)
class SphereSurface:
    """Superfície de ruptura esférica com centro (x0, y0, z0) e raio R."""

    x0: float
    y0: float
    z0: float
    radius: float

    def __post_init__(self) -> None:
        if self.radius <= 0:
            raise ValueError("O raio da esfera deve ser positivo.")


@dataclass(frozen=True)
class EllipsoidSurface:
    """Superfície de ruptura elipsoidal com centro (x0, y0, z0) e semieixos (rx, ry, rz).

    Quando rx == ry == rz == R, reproduz exatamente SphereSurface(x0, y0, z0, R).
    """

    x0: float
    y0: float
    z0: float
    rx: float
    ry: float
    rz: float

    def __post_init__(self) -> None:
        if self.rx <= 0 or self.ry <= 0 or self.rz <= 0:
            raise ValueError("Os semieixos do elipsoide (rx, ry, rz) devem ser positivos.")

    @classmethod
    def from_sphere(cls, sphere: SphereSurface) -> "EllipsoidSurface":
        """Constrói um elipsoide isotrópico equivalente a uma esfera."""
        return cls(
            x0=sphere.x0,
            y0=sphere.y0,
            z0=sphere.z0,
            rx=sphere.radius,
            ry=sphere.radius,
            rz=sphere.radius,
        )


@dataclass(frozen=True)
class GridParams:
    """Parâmetros da malha regular em planta (x, y) e refino de borda opcional."""

    nx: int = 40
    ny: int = 40
    refine_border: bool = False
    refine_subdiv: int = 2

    def __post_init__(self) -> None:
        if self.nx < 2 or self.ny < 2:
            raise ValueError("A malha deve ter ao menos nx >= 2 e ny >= 2.")
        if self.refine_subdiv < 2:
            raise ValueError("refine_subdiv deve ser >= 2.")


@dataclass
class ColumnData:
    """Dados geométricos e esforços de uma coluna prismática vertical."""

    i: int
    j: int
    x: float
    y: float
    dx: float
    dy: float
    z_top: float
    z_base: float
    height: float
    volume: float
    weight: float
    base_area: float
    alpha_x_deg: float
    alpha_y_deg: float
    sin_alpha_x: float
    cos_theta: float
    m_alpha: float = 0.0
    shear_resistance: float = 0.0
    driving_term: float = 0.0
    is_refined: bool = False
    cohesion: Optional[float] = None
    phi_deg: Optional[float] = None
    pore_pressure: float = 0.0
    layer_name: str = "default"
    water_load: float = 0.0  # peso da água acima do terreno sobre a coluna [kN]
    water_resisting: float = 0.0  # parcela do empuxo horizontal da água contra o movimento [kN]
    surcharge_load: float = 0.0  # sobrecarga da crista sobre a coluna [kN]
    seismic_driving: float = 0.0  # parcela do sismo no momento motor, já dividida por r [kN]
    z_cg: Optional[float] = None  # cota do centro de gravidade (só calculada com sismo)


@dataclass
class IterationRecord:
    """Registro de uma iteração do método de Bishop 3D Simplificado."""

    iteration: int
    fs_prev: float
    fs_new: float
    delta_fs: float
    resisting_sum: float
    driving_sum: float
    min_m_alpha: float
    damping_used: float = 1.0


@dataclass
class Bishop3DResult:
    """Resultado completo da análise Bishop 3D Simplificado."""

    fs: float
    converged: bool
    iterations: int
    total_volume: float
    total_weight: float
    n_active_columns: int
    columns: List[ColumnData] = field(default_factory=list)
    history: List[IterationRecord] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    oscillation_detected: bool = False
    status: str = "converged"
    surface_type: str = "sphere"
    didactic: Optional[dict] = None


@dataclass(frozen=True)
class GridSearchConfig:
    """Configuração da busca em grade (Grid Search) pela superfície crítica."""

    x0_values: Tuple[float, ...]
    y0_values: Tuple[float, ...]
    z0_values: Tuple[float, ...]
    radius_values: Tuple[float, ...]
    ry_ratio: float = 1.0
    rz_ratio: float = 1.0
    surface_type: Literal["sphere", "ellipsoid"] = "sphere"

    def __post_init__(self) -> None:
        if not self.x0_values or not self.y0_values or not self.z0_values or not self.radius_values:
            raise ValueError("As listas de parâmetros da grade não podem ser vazias.")
        if any(r <= 0 for r in self.radius_values):
            raise ValueError("Todos os raios da grade devem ser positivos.")
        if self.ry_ratio <= 0 or self.rz_ratio <= 0:
            raise ValueError("ry_ratio e rz_ratio devem ser positivos.")


@dataclass
class SurfaceCandidateResult:
    """Resumo de uma superfície candidata avaliada no Grid Search."""

    x0: float
    y0: float
    z0: float
    rx: float
    ry: float
    rz: float
    surface_type: str
    fs: float
    converged: bool
    status: str
    iterations: int
    n_active_columns: int
    total_volume: float
    nx: Optional[int] = None  # malha usada (preenchida pela busca automática)
    ny: Optional[int] = None


@dataclass
class GridSearchResult:
    """Resultado consolidado da busca automática pela superfície crítica."""

    critical: SurfaceCandidateResult
    candidates: List[SurfaceCandidateResult]
    n_total: int
    n_valid: int
    n_discarded: int
    critical_result: Bishop3DResult
    warnings: List[str] = field(default_factory=list)
    bounds: Optional[dict] = None  # faixa inicial da busca automática


@dataclass(frozen=True)
class AutoSearchConfig:
    """Busca da superfície crítica com faixa proporcional ao talude.

    A superfície é definida pelo centro (x0, z0) e por z_low, a cota do seu ponto mais baixo
    (rz = z0 - z_low; na esfera, R = rz). Um limite None é calculado pela geometria do talude.
    """

    surface_type: Literal["sphere", "ellipsoid"] = "sphere"
    ry_ratio: float = 1.0  # ry / rx
    rz_ratio: float = 1.0  # rz / rx
    try_ry_ratios: bool = False  # testa as proporções RY_RATIOS (search.py) no lugar de ry_ratio
    y0: Optional[float] = None  # None: centro da sobrecarga de comprimento finito, ou 0
    x0_min: Optional[float] = None
    x0_max: Optional[float] = None
    z0_min: Optional[float] = None
    z0_max: Optional[float] = None
    z_low_min: Optional[float] = None  # ex.: cota do topo rochoso
    z_low_max: Optional[float] = None

    def __post_init__(self) -> None:
        if self.ry_ratio <= 0 or self.rz_ratio <= 0:
            raise ValueError("ry_ratio e rz_ratio devem ser positivos.")
        if self.try_ry_ratios and self.surface_type != "ellipsoid":
            raise ValueError("O teste de proporções ry/rx vale só para a superfície elipsoidal.")
        for name, lo, hi in (
            ("x0", self.x0_min, self.x0_max),
            ("z0", self.z0_min, self.z0_max),
            ("cota mais baixa", self.z_low_min, self.z_low_max),
        ):
            if lo is not None and hi is not None and lo > hi:
                raise ValueError(f"Faixa de busca inválida em {name}: o mínimo é maior que o máximo.")
