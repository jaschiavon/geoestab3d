"""Estruturas de dados da Etapa 3 (GeoLEM3D)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Literal, Optional, Tuple

MIN_CORNER_ANGLE = 30.0  # [graus] cantos mais agudos não são usuais em taludes


@dataclass(frozen=True)
class PlanShape:
    """Forma do talude em planta, simétrica em relação ao plano y = 0.

    - 'corner': dois lados retos que formam o ângulo `angle_deg`, com o vértice da crista em
      (x_crest, 0). O ângulo é o do maciço no canto convexo e o do vazio no côncavo; 180° é reto.
    - 'arc': crista em arco de círculo de raio `radius`, que passa por (x_crest, 0).

    Convexo: o maciço avança no sentido -x (ex.: pilha, aterro). Côncavo: recua (ex.: cava).
    """

    shape: Literal["corner", "arc"]
    curvature: Literal["convex", "concave"] = "convex"
    angle_deg: Optional[float] = None
    radius: Optional[float] = None  # raio da crista em planta [m]

    def __post_init__(self) -> None:
        if self.shape not in ("corner", "arc") or self.curvature not in ("convex", "concave"):
            raise ValueError("Forma em planta desconhecida: use canto ou arco, convexo ou côncavo.")
        if self.shape == "corner":
            if self.angle_deg is None or not (MIN_CORNER_ANGLE <= self.angle_deg <= 180.0):
                raise ValueError(f"O ângulo do canto em planta deve estar entre {MIN_CORNER_ANGLE:g}° e 180°.")
        elif self.radius is None or not (math.isfinite(self.radius) and self.radius > 0.0):
            raise ValueError("O raio da crista em planta deve ser positivo.")

    @property
    def axis_factor(self) -> float:
        """Razão entre a distância perpendicular a um dos lados e a distância ao longo do eixo x."""
        return math.sin(math.radians(0.5 * self.angle_deg)) if self.shape == "corner" else 1.0


@dataclass(frozen=True)
class SlopeParams:
    """Geometria do talude, que sobe no sentido +x.

    Os campos abaixo definem a seção perpendicular à face. Sem `plan`, ela não varia em y. Com
    `plan`, a seção acompanha a forma em planta, e o x da crista no eixo (y = 0) não muda.

    Talude simples, com uma só inclinação:

    - Para x <= x_toe: patamar inferior com cota z = z_base
    - Para x_toe < x < x_toe + H / tan(beta): face inclinada
    - Para x >= x_toe + H / tan(beta): crista com cota z = z_base + H

    Face por pontos (x, z) em `profile`, com trechos retos que sobem ou são horizontais (bermas) e
    cota constante além dos extremos. Nesse caso, os outros campos são calculados pelos pontos, e
    `slope_angle_deg` é a inclinação média, do pé à crista.
    """

    height: Optional[float] = None
    slope_angle_deg: Optional[float] = None
    x_toe: float = 0.0
    z_base: float = 0.0
    profile: Optional[Tuple[Tuple[float, float], ...]] = None
    plan: Optional[PlanShape] = None

    @property
    def x_crest(self) -> float:
        """x do início da crista."""
        return self.x_toe + self.height / math.tan(math.radians(self.slope_angle_deg))

    def _set_from_profile(self) -> None:
        if len(self.profile) < 2:
            raise ValueError("A face do talude deve ter ao menos 2 pontos (x, z).")
        _check_profile(self.profile, "perfil da face do talude")
        points = tuple(sorted((float(x), float(z)) for x, z in self.profile))
        if any(b[1] < a[1] for a, b in zip(points[:-1], points[1:])):
            raise ValueError("A face do talude deve subir ou ficar horizontal no sentido +x.")
        base, top = points[0][1], points[-1][1]
        if top <= base:
            raise ValueError("A crista deve ficar acima do pé do talude.")
        toe = max(x for x, z in points if z == base)
        crest = min(x for x, z in points if z == top)
        values = {
            "profile": points,
            "height": top - base,
            "slope_angle_deg": math.degrees(math.atan2(top - base, crest - toe)),
            "x_toe": toe,
            "z_base": base,
        }
        for name, value in values.items():
            object.__setattr__(self, name, value)

    def __post_init__(self) -> None:
        if self.profile is not None:
            self._set_from_profile()
        if self.height is None or self.slope_angle_deg is None:
            raise ValueError("Informe a altura e o ângulo do talude, ou os pontos da face.")
        if self.height <= 0:
            raise ValueError("A altura do talude deve ser positiva.")
        if not (0.0 < self.slope_angle_deg < 90.0):
            raise ValueError("O ângulo do talude deve estar entre 0° e 90°.")
        if self.plan is not None and self.plan.shape == "arc" and self.plan.curvature == "concave":
            width = self.x_crest - self.x_toe
            if self.plan.radius <= width:
                raise ValueError(
                    f"No arco côncavo, o raio da crista ({self.plan.radius:g} m) deve ser maior que a "
                    f"largura da face em planta ({width:.2f} m)."
                )

    @property
    def x_toe_axis(self) -> float:
        """x do pé do talude no eixo de simetria (y = 0)."""
        if self.plan is None:
            return self.x_toe
        return self.x_crest - (self.x_crest - self.x_toe) / self.plan.axis_factor


def _check_undrained(c_r: Optional[float], phi_r_deg: Optional[float], where: str) -> None:
    """Confere a envoltória não drenada (c_R, phi_R), que é opcional."""
    if c_r is None and phi_r_deg is None:
        return
    if c_r is None or phi_r_deg is None:
        raise ValueError(f"Informe c_R e phi_R {where}, ou deixe os dois em branco (solo drenante).")
    if not (math.isfinite(c_r) and c_r >= 0.0):
        raise ValueError(f"O intercepto c_R {where} não pode ser negativo.")
    if not (0.0 <= phi_r_deg < 90.0):
        raise ValueError(f"O ângulo phi_R {where} deve estar em [0°, 90°).")
    if c_r == 0.0 and phi_r_deg == 0.0:
        raise ValueError(f"c_R e phi_R {where} não podem ser ambos nulos.")


@dataclass(frozen=True)
class SoilParams:
    """Parâmetros de resistência (Mohr-Coulomb) e peso específico de solo homogêneo.

    `c_r` e `phi_r_deg` são a envoltória R (ensaio CU, tensões totais), usada só no rebaixamento
    rápido em três estágios. Sem eles, o solo é drenante.
    """

    cohesion: float  # c' [kPa]
    phi_deg: float  # phi' [graus]
    unit_weight: float  # gamma [kN/m³]
    c_r: Optional[float] = None  # c_R [kPa]
    phi_r_deg: Optional[float] = None  # phi_R [graus]

    def __post_init__(self) -> None:
        if self.cohesion < 0:
            raise ValueError("A coesão c' não pode ser negativa.")
        if not (0.0 <= self.phi_deg < 90.0):
            raise ValueError("O ângulo de atrito phi' deve estar em [0°, 90°).")
        if self.unit_weight <= 0:
            raise ValueError("O peso específico gamma deve ser positivo.")
        _check_undrained(self.c_r, self.phi_r_deg, "do solo")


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
    vale `top_profile`. `c_r` e `phi_r_deg` têm o mesmo sentido que em SoilParams.
    """

    name: str
    z_top: Optional[float]
    cohesion: float
    phi_deg: float
    unit_weight: float
    top_profile: Optional[Tuple[Tuple[float, float], ...]] = None
    c_r: Optional[float] = None
    phi_r_deg: Optional[float] = None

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
        _check_undrained(self.c_r, self.phi_r_deg, f"da camada '{self.name}'")


@dataclass(frozen=True)
class BedrockParams:
    """Limite inferior da superfície de ruptura: topo rochoso ou base de uma camada fraca.

    Horizontal (`z_top`) ou por pontos (x, z) em `top_profile`, como o topo das camadas e sem
    variação em y. Onde a esfera ou o elipsoide passaria abaixo dele, a superfície o acompanha, com
    a resistência da camada de solo logo acima.
    """

    z_top: Optional[float] = None
    top_profile: Optional[Tuple[Tuple[float, float], ...]] = None

    def __post_init__(self) -> None:
        if self.top_profile is not None:
            if len(self.top_profile) < 2:
                raise ValueError("O limite inferior por pontos deve ter ao menos 2 pontos (x, z).")
            _check_profile(self.top_profile, "limite inferior")
            points = tuple(sorted((float(x), float(z)) for x, z in self.top_profile))
            object.__setattr__(self, "top_profile", points)
        elif self.z_top is None or not math.isfinite(self.z_top):
            raise ValueError("Informe a cota do limite inferior ou os pontos dele.")


@dataclass(frozen=True)
class TensionCrackParams:
    """Trinca de tração vertical na crista, seca ou com água.

    A superfície de ruptura termina na cota do fundo da trinca (crista - profundidade), e o solo além
    dela não entra no cálculo. Sem `depth`, a profundidade é 2c'/(gamma * raiz(Ka)), com o solo da
    crista. `water` é a altura de água, em fração da profundidade da trinca em cada ponto.
    """

    depth: Optional[float] = None  # [m]
    water: float = 0.0
    gamma_water: float = 9.81

    def __post_init__(self) -> None:
        if self.depth is not None and not (math.isfinite(self.depth) and self.depth > 0.0):
            raise ValueError("A profundidade da trinca de tração deve ser positiva.")
        if not (0.0 <= self.water <= 1.0):  # também recusa NaN
            raise ValueError("A altura de água na trinca deve estar entre 0 e 100% da profundidade.")
        if not (math.isfinite(self.gamma_water) and self.gamma_water > 0.0):
            raise ValueError("gamma_water deve ser positivo.")


def check_drawdown_levels(z_initial: Optional[float], z_final: Optional[float]) -> None:
    """Confere os níveis d'água antes e depois do rebaixamento rápido."""
    if z_initial is None or z_final is None:
        raise ValueError("Para o rebaixamento rápido, informe os níveis inicial (z_water) e final (z_drawdown).")
    if not (math.isfinite(z_initial) and math.isfinite(z_final)):
        raise ValueError("Os níveis d'água inicial e final devem ser números finitos.")
    if z_final > z_initial:
        raise ValueError("No rebaixamento, o nível d'água final não pode ser maior que o inicial.")


@dataclass(frozen=True)
class PorePressureParams:
    """Definição de poropressão para o método de Bishop 3D.

    Modos suportados:
    - 'none': talude seco (u = 0)
    - 'ru': razão de poropressão constante (u = ru * W / A_planta)
    - 'piezometric': superfície piezométrica horizontal (z_water) ou
      perfil linear por trechos [(x1, zw1), (x2, zw2), ...]
    - 'drawdown_staged': rebaixamento rápido em três estágios (Duncan, Wright e Wong, 1990), com
      nível horizontal de z_water (antes) a z_drawdown (depois)
    """

    mode: Literal["none", "ru", "piezometric", "drawdown_staged"] = "none"
    ru: float = 0.0
    z_water: Optional[float] = None
    water_profile: Optional[Tuple[Tuple[float, float], ...]] = None
    gamma_water: float = 9.81
    z_drawdown: Optional[float] = None

    def __post_init__(self) -> None:
        if self.gamma_water <= 0:
            raise ValueError("gamma_water deve ser positivo.")
        if self.mode == "drawdown_staged":
            check_drawdown_levels(self.z_water, self.z_drawdown)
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


def check_kv_ratio(kv_ratio: float) -> None:
    """Confere a relação kv/kh usada no kh crítico."""
    if not (-1.0 <= kv_ratio <= 1.0):  # também recusa NaN
        raise ValueError("A relação kv/kh deve estar entre -1 e 1.")


@dataclass(frozen=True)
class DirectionParams:
    """Direção do sismo horizontal e cálculo da direção de deslizamento.

    `kh_angle_deg` é o ângulo em planta entre a força sísmica e o sentido de descida do talude (-x),
    positivo para +y. Com ele diferente de zero e kh > 0, a direção de deslizamento é sempre calculada;
    `find` pede o cálculo nos demais casos, como o de carga descentrada.
    """

    kh_angle_deg: float = 0.0
    find: bool = False

    def __post_init__(self) -> None:
        if not (-90.0 <= self.kh_angle_deg <= 90.0):  # também recusa NaN
            raise ValueError("O ângulo do sismo em planta deve estar entre -90° e 90°.")

    def is_active(self, kh: float) -> bool:
        """A direção de deslizamento é uma incógnita do cálculo?"""
        return self.find or (kh != 0.0 and self.kh_angle_deg != 0.0)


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

    Com center_length, a superfície é aberta ao meio em y0, e um trecho central com esse comprimento,
    de seção constante em y, separa as duas metades do elipsoide (D059).
    """

    x0: float
    y0: float
    z0: float
    rx: float
    ry: float
    rz: float
    center_length: float = 0.0  # comprimento do trecho central, em y [m]

    def __post_init__(self) -> None:
        if self.rx <= 0 or self.ry <= 0 or self.rz <= 0:
            raise ValueError("Os semieixos do elipsoide (rx, ry, rz) devem ser positivos.")
        if not math.isfinite(self.center_length) or self.center_length < 0:
            raise ValueError("O comprimento do trecho central não pode ser negativo.")

    @property
    def half_length(self) -> float:
        """Meia extensão da superfície em y, com a metade do trecho central."""
        return 0.5 * self.center_length + self.ry

    def end_offset(self, y: float) -> float:
        """Posição de y na ponta, em fração de ry, com sinal: 0 em todo o trecho central."""
        if self.center_length == 0.0:
            return (y - self.y0) / self.ry
        return math.copysign(max(0.0, abs(y - self.y0) - 0.5 * self.center_length) / self.ry, y - self.y0)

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
    arm: float = 1.0  # braço de momento da coluna em relação ao eixo de rotação [m]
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
    seismic_driving: float = 0.0  # parcela do sismo horizontal no momento motor, já dividida por r [kN]
    seismic_vertical: float = 0.0  # força sísmica vertical, kv * (W + Q), positiva para baixo [kN]
    z_cg: Optional[float] = None  # cota do centro de gravidade (só calculada com sismo horizontal)
    c_r: Optional[float] = None  # envoltória não drenada do solo na base; None = drenante
    phi_r_deg: Optional[float] = None
    on_bedrock: bool = False  # base no limite inferior, e não na esfera ou no elipsoide
    at_crack: bool = False  # coluna encostada na parede da trinca de tração
    crack_driving: float = 0.0  # empuxo da água da trinca no momento motor, já dividido pelo braço [kN]
    horizontal_load: float = 0.0  # sismo e água da trinca menos a água externa, no sentido -x [kN]
    horizontal_moment: float = 0.0  # momento motor dessas forças em relação ao centro da superfície [kN·m]
    spencer: Optional[dict] = None  # normal, força entre colunas e momentos, no método de Spencer
    alpha_slide_deg: Optional[float] = None  # inclinação da base na direção de deslizamento, se calculada
    staged: Optional[dict] = None  # tensões e resistências do rebaixamento em três estágios


@dataclass
class IterationRecord:
    """Registro de uma iteração do método de Bishop 3D Simplificado."""

    iteration: int
    fs_prev: float
    fs_new: float
    delta_fs: float
    resisting_sum: float  # momento resistente [kN·m]
    driving_sum: float  # momento motor [kN·m]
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
    tension_crack: Optional[dict] = None  # profundidade e cota do fundo usadas no cálculo
    direction_deg: Optional[float] = None  # direção de deslizamento em planta, de -x para +y, se calculada
    stages: Optional[dict] = None  # FS e contagem de colunas do rebaixamento em três estágios
    method: str = "bishop"
    fs_bishop: Optional[float] = None  # FS de Bishop da mesma superfície, no método de Spencer
    side_force_deg: Optional[float] = None  # inclinação das forças entre colunas, no método de Spencer
    force_sums: Optional[Tuple[float, float]] = None  # forças horizontais (resistente, motora), em Spencer [kN]


@dataclass(frozen=True)
class CriticalSeismic:
    """Coeficiente sísmico que leva uma superfície a FS = 1, com kv = kv_ratio * kh."""

    kh: Optional[float]  # None se não houver kh crítico em [0, 1)
    kv: Optional[float]
    kv_ratio: float
    message: Optional[str] = None  # motivo, quando kh é None
    method: str = "bishop"
    kh_bishop: Optional[float] = None  # kh crítico de Bishop da mesma superfície, no método de Spencer
    side_force_deg: Optional[float] = None  # inclinação das forças entre colunas, no método de Spencer
    warnings: List[str] = field(default_factory=list)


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
    kh_critical: Optional[float] = None  # só na busca do kh crítico; nesse caso, fs é o FS com esse kh
    kv_critical: Optional[float] = None
    kh_bishop: Optional[float] = None  # kh crítico de Bishop da mesma superfície, no método de Spencer
    direction_deg: Optional[float] = None  # direção de deslizamento, se calculada
    fs_bishop: Optional[float] = None  # só no método de Spencer
    side_force_deg: Optional[float] = None
    center_length: float = 0.0  # trecho central de seção constante, em y [m]
    width: Optional[float] = None  # largura da cunha em y [m] (preenchida pela busca automática)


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
    straight: Optional[SurfaceCandidateResult] = None  # mínimo do talude reto de mesma seção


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
    y0: Optional[float] = None  # None: centro da sobrecarga de comprimento finito, ou 0 (sempre 0 com forma em planta)
    x0_min: Optional[float] = None
    x0_max: Optional[float] = None
    z0_min: Optional[float] = None
    z0_max: Optional[float] = None
    z_low_min: Optional[float] = None  # ex.: cota do topo rochoso
    z_low_max: Optional[float] = None
    objective: Literal["fs", "kh"] = "fs"  # menor FS ou menor kh crítico (FS = 1)
    kv_ratio: float = 0.0  # kv / kh, só com objective="kh"
    # Largura máxima da ruptura [m]: ry é ajustado em cada superfície, com rx = rz, no lugar de ry_ratio
    max_width: Optional[float] = None
    # Com largura máxima, ry vai só até rx, e um trecho central de seção constante completa a largura
    flat_center: bool = True

    def __post_init__(self) -> None:
        if self.objective not in ("fs", "kh"):
            raise ValueError("O objetivo da busca deve ser 'fs' (menor FS) ou 'kh' (kh crítico).")
        check_kv_ratio(self.kv_ratio)
        if self.ry_ratio <= 0 or self.rz_ratio <= 0:
            raise ValueError("ry_ratio e rz_ratio devem ser positivos.")
        if self.try_ry_ratios and self.surface_type != "ellipsoid":
            raise ValueError("O teste de proporções ry/rx vale só para a superfície elipsoidal.")
        if self.max_width is not None:
            if not math.isfinite(self.max_width) or self.max_width <= 0:
                raise ValueError("A largura máxima da ruptura deve ser um número positivo.")
            if self.try_ry_ratios:
                raise ValueError("A largura máxima da ruptura já define ry: desligue o teste de proporções ry/rx.")
            if self.rz_ratio != 1.0:
                raise ValueError("Com largura máxima da ruptura, os semieixos rx e rz devem ser iguais.")
        for name, lo, hi in (
            ("x0", self.x0_min, self.x0_max),
            ("z0", self.z0_min, self.z0_max),
            ("cota mais baixa", self.z_low_min, self.z_low_max),
        ):
            if lo is not None and hi is not None and lo > hi:
                raise ValueError(f"Faixa de busca inválida em {name}: o mínimo é maior que o máximo.")
