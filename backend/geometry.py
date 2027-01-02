"""Geometria analítica do talude simples, superfícies esférica/elipsoidal, camadas e poropressão."""

from __future__ import annotations

import math
from bisect import bisect_right
from dataclasses import replace
from typing import List, Optional, Sequence, Tuple

import numpy as np

from backend.models import (
    BedrockParams,
    ColumnData,
    EllipsoidSurface,
    GridParams,
    PorePressureParams,
    SlopeParams,
    SoilLayer,
    SoilParams,
    SphereSurface,
    SurchargeParams,
    TensionCrackParams,
    check_drawdown_levels,
)


def section_abscissa(x, y, slope: SlopeParams):
    """Posição de (x, y) na seção perpendicular à face. Sem forma em planta, é o próprio x.

    Aceita números ou arrays do NumPy.
    """
    plan = slope.plan
    if plan is None:
        return x
    u = x - slope.x_crest
    sign = 1.0 if plan.curvature == "convex" else -1.0
    if plan.shape == "corner":
        # Distância ao lado mais próximo (convexo) ou ao mais distante (côncavo)
        half = math.radians(0.5 * plan.angle_deg)
        return slope.x_crest + u * math.sin(half) - sign * abs(y) * math.cos(half)
    r = ((u - sign * plan.radius) ** 2 + y * y) ** 0.5
    return slope.x_crest + sign * (plan.radius - r)


def terrain_elevation(x: float, y: float, slope: SlopeParams) -> float:
    """Cota z do terreno em (x, y)."""
    return slope_elevation(section_abscissa(x, y, slope), slope)


def terrain_grid(x: np.ndarray, y: np.ndarray, slope: SlopeParams) -> np.ndarray:
    """O mesmo que terrain_elevation, para arrays."""
    points = slope.profile or (
        (slope.x_toe, slope.z_base),
        (slope.x_crest, slope.z_base + slope.height),
    )
    return np.interp(section_abscissa(x, y, slope), [p[0] for p in points], [p[1] for p in points])


def slope_elevation(x: float, slope: SlopeParams) -> float:
    """Retorna a cota z da face em x, na seção perpendicular a ela."""
    if slope.profile is not None:
        points = slope.profile  # já em ordem crescente de x
        k = bisect_right(points, (x, math.inf))
        if k == 0:
            return points[0][1]
        if k == len(points):
            return points[-1][1]
        (x1, z1), (x2, z2) = points[k - 1], points[k]
        return z1 + (x - x1) / (x2 - x1) * (z2 - z1)
    tan_beta = math.tan(math.radians(slope.slope_angle_deg))
    x_crest = slope.x_toe + slope.height / tan_beta
    if x <= slope.x_toe:
        return slope.z_base
    if x >= x_crest:
        return slope.z_base + slope.height
    return slope.z_base + (x - slope.x_toe) * tan_beta


def _axis_position(s: float, y: float, slope: SlopeParams) -> float | None:
    """Inverso de section_abscissa: o x em que a seção da face, na posição y, tem abscissa s."""
    plan = slope.plan
    if plan is None:
        return s
    sign = 1.0 if plan.curvature == "convex" else -1.0
    v = s - slope.x_crest
    if plan.shape == "corner":
        half = math.radians(0.5 * plan.angle_deg)
        return slope.x_crest + (v + sign * abs(y) * math.cos(half)) / math.sin(half)
    rem = (plan.radius - sign * v) ** 2 - y * y
    return None if rem < 0.0 else slope.x_crest + sign * (plan.radius - math.sqrt(rem))


NECK_RATIO = 1e-3  # ligação mais fina que isso, em fração de H, conta como massas separadas


def bedrock_elevation(x: float, bedrock: Optional[BedrockParams]) -> float:
    """Cota do limite inferior em x; -inf se não houver."""
    if bedrock is None:
        return -math.inf
    return profile_elevation(x, bedrock.top_profile) if bedrock.top_profile else bedrock.z_top


def bedrock_grade(x: float, bedrock: BedrockParams) -> float:
    """Declividade dz/dx do limite inferior em x; nula além dos extremos."""
    points = bedrock.top_profile
    if points is None or not points[0][0] < x < points[-1][0]:
        return 0.0
    k = bisect_right(points, (x, math.inf))
    (x1, z1), (x2, z2) = points[k - 1], points[min(k, len(points) - 1)]
    return (z2 - z1) / (x2 - x1) if x2 > x1 else 0.0


def validate_bedrock(slope: SlopeParams, bedrock: Optional[BedrockParams]) -> None:
    """Confere o limite inferior com a geometria do talude."""
    if bedrock is not None and bedrock.top_profile is not None and slope.plan is not None:
        raise ValueError("Com canto ou arco em planta, o limite inferior deve ser horizontal.")


def sliding_band(
    slope: SlopeParams, surface: EllipsoidSurface, bedrock: Optional[BedrockParams] = None
) -> Optional[Tuple[float, float]]:
    """Faixa de abscissas (s_min, s_max) da massa analisada, ou None se a superfície só cortar uma.

    A superfície pode aflorar no pé (ou no canto interno de uma berma) e voltar a passar sob o
    terreno adiante. Entre dois cantos internos a espessura é uma função côncava, então cada massa é
    contínua, e duas vizinhas só se ligam se houver solo acima da superfície em algum ponto da linha
    do canto. Sem ligação, são corpos independentes, e vale o de maior momento motor. O limite
    inferior também pode separar massas: nos cantos internos da face e nos pontos altos dele.
    """
    points = slope.profile or ((slope.x_toe, slope.z_base), (slope.x_crest, slope.z_base + slope.height))
    grades = [0.0] + [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(points[:-1], points[1:])] + [0.0]
    tol = NECK_RATIO * slope.height
    # Cantos externos e trechos contínuos da face não separam massas
    necks = [p for p, before, after in zip(points, grades[:-1], grades[1:]) if after > before]
    if bedrock is not None and bedrock.top_profile is not None:
        rock = bedrock.top_profile
        rock_grades = [0.0] + [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(rock[:-1], rock[1:])] + [0.0]
        necks += [
            (x, slope_elevation(x, slope))
            for (x, _), before, after in zip(rock, rock_grades[:-1], rock_grades[1:]) if after < before
        ]
    cuts = []
    for s, z in sorted(set(necks)):
        # Em talude reto, a maior espessura na linha do canto fica no plano central da superfície
        offsets = [0.0] if slope.plan is None else [surface.ry * k / 100 for k in range(100)]
        neck = -math.inf
        for dy in offsets:
            x = _axis_position(s, surface.y0 + dy, slope)
            base = None if x is None else ellipsoid_base_elevation(x, surface.y0 + dy, surface)
            if base is not None:
                neck = max(neck, z - max(base, bedrock_elevation(x, bedrock)))
        if neck <= tol:
            cuts.append(s)
    if not cuts:
        return None

    # Momento motor de cada massa, pela seção central e com peso específico uniforme
    edges = [-math.inf, *cuts, math.inf]
    driving = [0.0] * (len(edges) - 1)
    n_masses = set()
    n = 400
    for k in range(n):
        x = surface.x0 + surface.rx * (2 * (k + 0.5) / n - 1)
        s = section_abscissa(x, surface.y0, slope)
        base, rock = ellipsoid_base_elevation(x, surface.y0, surface), bedrock_elevation(x, bedrock)
        h = slope_elevation(s, slope) - max(base, rock)
        if h > 0.0:
            band = bisect_right(cuts, s)
            n_masses.add(band)
            lever = (x - surface.x0) if base >= rock else (surface.z0 - rock) * bedrock_grade(x, bedrock)
            driving[band] += h * lever
    if len(n_masses) < 2:
        return None
    best = max(n_masses, key=lambda b: driving[b])
    return edges[best], edges[best + 1]


SEPARATE_MASS_WARNING = (
    "A superfície aflora na face ou no pé e volta a passar sob o terreno, o que forma massas separadas. "
    "O FS é o da massa com maior momento motor; as demais não entram no cálculo."
)


def half_width_fraction(
    slope: SlopeParams,
    surface: EllipsoidSurface,
    bedrock: Optional[BedrockParams] = None,
    floor: float = math.inf,
) -> float:
    """Meia largura da massa analisada, em fração de ry; 0 se não houver cunha. Só para talude reto.

    Em cada x, a cunha vai até onde a superfície encontra o terreno ou o fundo da trinca (`floor`).
    Como nada varia em y, a fração não depende de ry: uma largura B, sem trecho central, pede
    ry = B / (2 * fração).
    """
    lo, hi = sliding_band(slope, surface, bedrock) or (-math.inf, math.inf)
    corners = [p[0] for p in slope.profile or ((slope.x_toe, 0.0), (slope.x_crest, 0.0))]
    x = np.concatenate([surface.x0 + surface.rx * np.linspace(-1.0, 1.0, 801), corners])
    x = x[(x >= lo) & (x <= hi)]
    px, pz = zip(*(slope.profile or ((slope.x_toe, slope.z_base), (slope.x_crest, slope.z_base + slope.height))))
    top = np.minimum(np.interp(x, px, pz), floor)
    rem = 1.0 - ((x - surface.x0) / surface.rx) ** 2 - np.maximum(0.0, (surface.z0 - top) / surface.rz) ** 2
    if bedrock is not None:
        rock = ((0.0, bedrock.z_top),) if bedrock.top_profile is None else sorted(bedrock.top_profile)
        rem = np.where(np.interp(x, *zip(*rock)) < top, rem, 0.0)
    return math.sqrt(max(0.0, float(rem.max()))) if x.size else 0.0


def sphere_base_elevation(x: float, y: float, sphere: SphereSurface) -> float | None:
    """Retorna a cota inferior z_s(x, y) da esfera ou None se fora da projeção."""
    dx = x - sphere.x0
    dy = y - sphere.y0
    rem = sphere.radius * sphere.radius - dx * dx - dy * dy
    if rem <= 0.0:
        return None
    return sphere.z0 - math.sqrt(rem)


def ellipsoid_base_elevation(x: float, y: float, ellipsoid: EllipsoidSurface) -> float | None:
    """Retorna a cota inferior z_s(x, y) do elipsoide ou None se fora da projeção."""
    ux = (x - ellipsoid.x0) / ellipsoid.rx
    uy = ellipsoid.end_offset(y)
    rem = 1.0 - ux * ux - uy * uy
    if rem <= 0.0:
        return None
    return ellipsoid.z0 - ellipsoid.rz * math.sqrt(rem)


def profile_elevation(x: float, profile: Sequence[Tuple[float, float]]) -> float:
    """Cota em x de um perfil de trechos retos, prolongado na horizontal além dos extremos."""
    pts = sorted(profile, key=lambda p: p[0])
    if x <= pts[0][0]:
        return pts[0][1]
    for (x1, z1), (x2, z2) in zip(pts[:-1], pts[1:]):
        if x < x2:
            return z1 + (x - x1) / (x2 - x1) * (z2 - z1)
    return pts[-1][1]


def water_elevation(x: float, pore_pressure: Optional[PorePressureParams]) -> float | None:
    """Retorna a cota do nível d'água em x (apenas para mode='piezometric')."""
    if pore_pressure is not None and pore_pressure.mode == "drawdown_staged":
        raise ValueError("O rebaixamento em três estágios deve ser resolvido estágio a estágio.")
    if pore_pressure is None or pore_pressure.mode != "piezometric":
        return None
    if pore_pressure.water_profile:
        return profile_elevation(x, pore_pressure.water_profile)
    return pore_pressure.z_water


def drawdown_pore_pressure(
    slope: SlopeParams, z_initial: Optional[float], z_final: Optional[float], gamma_water: float = 9.81
) -> PorePressureParams:
    """Nível d'água logo após o rebaixamento rápido de um reservatório, de z_initial para z_final.

    Sem dissipação de poropressão: no trecho exposto da face, o nível acompanha o terreno, ou seja,
    z_w = min(z_initial, max(terreno, z_final)). A água externa acima de z_final desaparece.
    """
    check_drawdown_levels(z_initial, z_final)
    if slope.profile is not None:
        xs = {x for x, _ in slope.profile}
        for (x1, z1), (x2, z2) in zip(slope.profile[:-1], slope.profile[1:]):
            xs |= {x1 + (z - z1) / (z2 - z1) * (x2 - x1) for z in (z_final, z_initial) if z1 < z < z2}
        water = tuple((x, min(z_initial, max(slope_elevation(x, slope), z_final))) for x in sorted(xs))
        return PorePressureParams("piezometric", water_profile=water, gamma_water=gamma_water)
    tan_beta = math.tan(math.radians(slope.slope_angle_deg))
    points = {}
    for level in (z_final, z_initial):
        z = min(max(level, slope.z_base), slope.z_base + slope.height)  # ponto da face nessa cota
        points[slope.x_toe + (z - slope.z_base) / tan_beta] = min(z_initial, max(z, z_final))
    if len(points) < 2:  # os dois níveis acima da crista ou abaixo do pé
        return PorePressureParams("piezometric", z_water=next(iter(points.values())), gamma_water=gamma_water)
    return PorePressureParams("piezometric", water_profile=tuple(points.items()), gamma_water=gamma_water)


def _external_water(
    x: float,
    y: float,
    z_base: float,
    z_top: float,
    dx: float,
    area_plan: float,
    slope: SlopeParams,
    x0: float,
    z0: float,
    pore_pressure: Optional[PorePressureParams],
    arm: Optional[float] = None,
) -> Tuple[float, float, float]:
    """Ação da água acima do terreno: (peso sobre a coluna, parcela do empuxo horizontal, empuxo) [kN].

    A pressão p = gamma_w * (z_w - z_top) age normal ao terreno. A componente vertical soma-se
    ao peso. A horizontal, na face inclinada, empurra contra o talude (+x) e tem braço
    (z0 - z_top) em relação ao eixo; dividir por r a põe na mesma base de W * sin(alpha_x). Em base
    cortada, r é o braço `arm` da coluna.
    """
    zw = water_elevation(section_abscissa(x, y, slope), pore_pressure)
    if zw is None or zw <= z_top:
        return 0.0, 0.0, 0.0
    load = pore_pressure.gamma_water * (zw - z_top) * area_plan
    # Inclinação média do terreno na célula: trata as que cruzam o pé ou a crista
    rise = terrain_elevation(x + 0.5 * dx, y, slope) - terrain_elevation(x - 0.5 * dx, y, slope)
    if rise == 0.0:  # negativo só em arcos, no lado em que o terreno desce no sentido +x
        return load, 0.0, 0.0
    r = math.hypot(x - x0, z0 - z_base) if arm is None else arm
    return load, load * (rise / dx) * (z0 - z_top) / r, load * (rise / dx)


Strata = List[Tuple[float, SoilLayer]]  # (cota do topo na coluna, camada), de cima para baixo


def _sorted_layers(soil: SoilParams, layers: Optional[Sequence[SoilLayer]]) -> List[SoilLayer]:
    """Camadas de cima para baixo.

    Só com topos horizontais, a ordem é a das cotas. Com algum topo por pontos, a cota não define a
    ordem (as camadas podem se cruzar) e vale a ordem da lista.
    """
    if not layers:
        return [
            SoilLayer(
                name="default",
                z_top=math.inf,
                cohesion=soil.cohesion,
                phi_deg=soil.phi_deg,
                unit_weight=soil.unit_weight,
                c_r=soil.c_r,
                phi_r_deg=soil.phi_r_deg,
            )
        ]
    if any(lyr.top_profile for lyr in layers):
        return list(layers)
    return sorted(layers, key=lambda lyr: lyr.z_top, reverse=True)


def _declared_top(x: float, layer: SoilLayer) -> float:
    """Topo informado da camada em x, sem os cortes."""
    return profile_elevation(x, layer.top_profile) if layer.top_profile else layer.z_top


def _strata_at(x: float, ordered_layers: List[SoilLayer]) -> Strata:
    """Topos em x. A primeira camada vai até o terreno; as demais são cortadas pela de cima."""
    strata: Strata = [(math.inf, ordered_layers[0])]
    for lyr in ordered_layers[1:]:
        strata.append((min(_declared_top(x, lyr), strata[-1][0]), lyr))
    return strata


LAYER_TOL = 1e-6  # [m] diferença de cota tratada como topos coincidentes


def layer_warnings(
    columns: Sequence[ColumnData], soil: SoilParams, layers: Optional[Sequence[SoilLayer]]
) -> List[str]:
    """Avisos sobre topos que o cálculo precisou ajustar dentro da cunha."""
    if not layers:
        return []
    ordered = _sorted_layers(soil, layers)
    warnings = []
    terrain = {}  # maior cota do terreno em cada x: os topos não variam em y
    for c in columns:
        terrain[c.x] = max(c.z_top, terrain.get(c.x, -math.inf))
    if any(_declared_top(x, ordered[0]) < z - LAYER_TOL for x, z in terrain.items()):
        warnings.append(
            f"O topo da primeira camada ('{ordered[0].name}') está abaixo do terreno em parte da cunha. "
            "A camada foi estendida até o terreno."
        )
    crossed = set()
    for x, z in terrain.items():
        strata = _strata_at(x, ordered)
        for k in range(2, len(ordered)):
            if min(_declared_top(x, ordered[k]), z) > strata[k - 1][0] + LAYER_TOL:
                crossed.add(k)
    for k in sorted(crossed):
        warnings.append(
            f"O topo da camada '{ordered[k].name}' passa acima de uma camada superior em parte da cunha. "
            "Nesse trecho, vale a camada superior. Confira a ordem das camadas, de cima para baixo."
        )
    return warnings


def _column_weight_and_base_soil(
    z_base: float, z_top: float, area_plan: float, strata: Strata
) -> Tuple[float, SoilLayer]:
    """Integra o peso da coluna através das camadas e obtém a camada na base."""
    weight = 0.0
    base_layer = strata[-1][1]
    for idx, (layer_top, lyr) in enumerate(strata):
        layer_bottom = strata[idx + 1][0] if idx + 1 < len(strata) else -math.inf
        seg_top = min(z_top, layer_top)
        seg_bot = max(z_base, layer_bottom)
        if seg_top > seg_bot:
            weight += (seg_top - seg_bot) * area_plan * lyr.unit_weight
        if layer_bottom <= z_base <= layer_top:
            base_layer = lyr
    return weight, base_layer


def _column_pore_pressure(
    x: float,
    z_base: float,
    weight: float,
    area_plan: float,
    pore_pressure: Optional[PorePressureParams],
) -> float:
    """Calcula a poropressão u [kPa] na base da coluna. `x` é a posição na seção da face."""
    if pore_pressure is None or pore_pressure.mode == "none":
        return 0.0
    if pore_pressure.mode == "ru":
        return pore_pressure.ru * (weight / area_plan)
    zw = water_elevation(x, pore_pressure)
    if zw is None or zw <= z_base:
        return 0.0
    return pore_pressure.gamma_water * (zw - z_base)


CREST_TOL = 0.01  # [m] folga para cotas da crista que não são números redondos


def validate_loads(
    slope: SlopeParams, kh: float, surcharge: Optional[SurchargeParams], kv: float = 0.0
) -> None:
    """Confere os coeficientes sísmicos e se a faixa da sobrecarga está toda na crista."""
    if not (0.0 <= kh < 1.0):  # também recusa NaN
        raise ValueError("O coeficiente sísmico horizontal kh deve estar em [0, 1).")
    if not (-1.0 < kv < 1.0):
        raise ValueError("O coeficiente sísmico vertical kv deve estar entre -1 e 1.")
    if surcharge is None:
        return
    x_crest = slope.x_crest
    if slope.plan is not None:
        if surcharge.length is None:
            raise ValueError("Com canto ou arco em planta, informe o comprimento da sobrecarga em y.")
        setback = surcharge_setback(slope, surcharge)
        if setback < -CREST_TOL:
            raise ValueError(
                "A sobrecarga deve ficar toda na crista: com o canto ou o arco em planta, a área "
                f"carregada passa {-setback:.2f} m da borda."
            )
        return
    if surcharge.x_start < x_crest - CREST_TOL:
        raise ValueError(
            f"A sobrecarga deve ficar na crista: o x inicial ({surcharge.x_start:g} m) é menor que "
            f"o x da crista ({x_crest:.2f} m)."
        )


def surcharge_setback(slope: SlopeParams, surcharge: SurchargeParams) -> float:
    """Menor distância [m] da área carregada à borda da crista; negativa se passar da borda."""
    half = 0.5 * surcharge.length
    xs = [surcharge.x_start, surcharge.x_end]
    ys = [surcharge.y_center - half, surcharge.y_center + half]
    # O mínimo fica em um vértice ou, no côncavo, no ponto mais próximo do eixo ou do centro do arco
    xs.append(min(max(slope.x_crest - (slope.plan.radius or 0.0), xs[0]), xs[1]))
    ys.append(min(max(0.0, ys[0]), ys[1]))
    return min(section_abscissa(x, y, slope) for x in xs for y in ys) - slope.x_crest


def validate_plan(slope: SlopeParams, y0: float) -> None:
    """Com forma em planta, a superfície deve ser simétrica: o método só trata o deslizamento em x."""
    if slope.plan is not None and y0 != 0.0:
        raise ValueError("Com canto ou arco em planta, a superfície deve ficar no eixo de simetria (y0 = 0).")


def loads_are_symmetric(surcharge: Optional[SurchargeParams], y0: float) -> bool:
    """A sobrecarga é simétrica em relação ao plano y = y0?"""
    return surcharge is None or surcharge.length is None or surcharge.y_center == y0


def _column_centroid(z_base: float, z_top: float, strata: Strata) -> float:
    """Cota do centro de gravidade da coluna, ponderada pelo peso das camadas."""
    weight = moment = 0.0
    for idx, (top, lyr) in enumerate(strata):
        seg_top = min(z_top, top)
        seg_bot = max(z_base, strata[idx + 1][0] if idx + 1 < len(strata) else -math.inf)
        if seg_top > seg_bot:
            part = (seg_top - seg_bot) * lyr.unit_weight
            weight += part
            moment += part * 0.5 * (seg_top + seg_bot)
    return moment / weight


def with_water_level(
    columns: Sequence[ColumnData], slope: SlopeParams, x0: float, z0: float, pore_pressure: PorePressureParams
) -> List[ColumnData]:
    """Cópia das colunas com outra condição de água, sem refazer a geometria da cunha."""
    changed = []
    for c in columns:
        area_plan = c.dx * c.dy
        load, resisting, _ = _external_water(
            c.x, c.y, c.z_base, c.z_top, c.dx, area_plan, slope, x0, z0, pore_pressure, c.arm if c.on_bedrock else None
        )
        u = _column_pore_pressure(section_abscissa(c.x, c.y, slope), c.z_base, c.weight, area_plan, pore_pressure)
        changed.append(replace(c, pore_pressure=u, water_load=load, water_resisting=resisting))
    return changed


def crack_depth(
    slope: SlopeParams, soil: SoilParams, layers: Optional[Sequence[SoilLayer]], crack: TensionCrackParams
) -> float:
    """Profundidade da trinca: a informada ou a de tração nula no estado ativo, com o solo da crista."""
    if crack.depth is not None:
        return crack.depth
    top = _sorted_layers(soil, layers)[0]
    # raiz(Ka) = tan(45° - phi/2)
    return 2.0 * top.cohesion / (top.unit_weight * math.tan(math.radians(45.0 - 0.5 * top.phi_deg)))


def crack_floor(
    slope: SlopeParams,
    soil: SoilParams,
    layers: Optional[Sequence[SoilLayer]],
    crack: Optional[TensionCrackParams],
) -> float:
    """Cota do fundo da trinca, em que a superfície termina; +inf se não houver trinca."""
    if crack is None:
        return math.inf
    return slope.z_base + slope.height - crack_depth(slope, soil, layers, crack)


def validate_crack(
    slope: SlopeParams,
    soil: SoilParams,
    layers: Optional[Sequence[SoilLayer]],
    crack: Optional[TensionCrackParams],
    bedrock: Optional[BedrockParams] = None,
    pore_pressure: Optional[PorePressureParams] = None,
) -> None:
    """Confere a trinca com o talude, o solo da crista, o limite inferior e a condição de água."""
    if crack is None:
        return
    if pore_pressure is not None and pore_pressure.mode == "drawdown_staged":
        raise ValueError("A trinca de tração não pode ser combinada com o rebaixamento em três estágios.")
    depth = crack_depth(slope, soil, layers, crack)
    if depth <= 0.0:
        raise ValueError("O solo da crista não tem coesão: a profundidade calculada da trinca é nula. Informe um valor.")
    if depth >= slope.height:
        raise ValueError(
            f"A trinca de tração ({depth:.2f} m) deve ser mais rasa que a altura do talude ({slope.height:g} m)."
        )
    if bedrock_elevation(slope.x_crest, bedrock) >= slope.z_base + slope.height - depth:
        raise ValueError(f"A trinca de tração ({depth:.2f} m) atinge o limite inferior sob a crista. Reduza a profundidade.")


def crack_warnings(
    columns: Sequence[ColumnData],
    slope: SlopeParams,
    soil: SoilParams,
    layers: Optional[Sequence[SoilLayer]],
    crack: Optional[TensionCrackParams],
) -> List[str]:
    """Avisos sobre a trinca: se não corta a superfície ou se atravessa mais de uma camada."""
    if crack is None:
        return []
    walls = [c for c in columns if c.at_crack]
    if not walls:
        return ["A trinca de tração não corta esta superfície e não altera o FS dela."]
    floor = crack_floor(slope, soil, layers, crack)
    ordered = _sorted_layers(soil, layers)
    if len(ordered) > 1 and any(_strata_at(c.x, ordered)[1][0] > floor + LAYER_TOL for c in walls):
        return [
            "A trinca de tração atravessa mais de uma camada. A profundidade calculada usa só o solo da crista; "
            "confira se ela vale para as camadas de baixo."
        ]
    return []


def _add_crack_walls(
    columns: List[ColumnData],
    slope: SlopeParams,
    surface: EllipsoidSurface,
    bedrock: Optional[BedrockParams],
    crack: TensionCrackParams,
    floor: float,
) -> None:
    """Marca as colunas junto à trinca e soma a elas o empuxo da água, `0,5·gamma_w·h²` por metro em y.

    A parede da trinca é a curva de nível da superfície na cota do fundo. A força é normal a ela, e a
    componente em x, por metro de y, não depende da direção da parede em planta. A água age sobre a
    cunha no sentido -x se a parede estiver do lado +x. As colunas devem ter bordas na parede.
    """
    rows = {}
    for c in columns:
        rows.setdefault(c.j, []).append(c)
    tol = 1e-4 * slope.height
    for row in rows.values():
        row.sort(key=lambda c: c.x)
        for k, c in enumerate(row):
            for side, other in ((1.0, row[k + 1] if k + 1 < len(row) else None), (-1.0, row[k - 1] if k else None)):
                edge = c.x + 0.5 * side * c.dx
                if other is not None and abs(other.x - 0.5 * side * other.dx - edge) < 1e-3 * (c.dx + other.dx):
                    continue  # há solo do outro lado
                base = ellipsoid_base_elevation(edge, c.y, surface)
                wall = terrain_elevation(edge, c.y, slope) - floor
                if base is None or wall <= tol or abs(max(base, bedrock_elevation(edge, bedrock)) - floor) > tol:
                    continue
                c.at_crack = True
                head = crack.water * wall
                thrust = 0.5 * crack.gamma_water * head * head * c.dy
                c.horizontal_load += side * thrust
                c.horizontal_moment += side * thrust * (surface.z0 - floor - head / 3.0)
                # Mesma base das outras parcelas: momento dividido pela distância do eixo à base
                arm = c.arm if c.on_bedrock else math.hypot(edge - surface.x0, surface.z0 - floor)
                c.crack_driving += side * thrust * (surface.z0 - floor - head / 3.0) / arm


def _extra_loads(
    x: float,
    y: float,
    z_base: float,
    z_top: float,
    dx: float,
    dy: float,
    weight: float,
    x0: float,
    z0: float,
    kh: float,
    surcharge: Optional[SurchargeParams],
    strata: Strata,
    kv: float = 0.0,
    arm: Optional[float] = None,
    water_thrust: float = 0.0,
) -> dict:
    """Sobrecarga e sismo pseudoestático da coluna, como campos de ColumnData.

    A sobrecarga conta só na parte da coluna coberta pela área carregada. O sismo age no sentido do
    deslizamento (-x): kh*W no centro de gravidade e kh*Q no topo. O momento em relação ao eixo é
    dividido por r, como o empuxo da água, para ficar na mesma base de W * sin(alpha_x). O sismo
    vertical, kv*(W + Q), positivo para baixo, age na vertical da coluna, como o peso.
    """
    load = 0.0
    if surcharge is not None:
        covered = min(x + 0.5 * dx, surcharge.x_end) - max(x - 0.5 * dx, surcharge.x_start)
        covered_y = dy
        if surcharge.length is not None:
            y1 = surcharge.y_center - 0.5 * surcharge.length
            covered_y = max(0.0, min(y + 0.5 * dy, y1 + surcharge.length) - max(y - 0.5 * dy, y1))
        load = surcharge.q * max(0.0, covered) * covered_y
    vertical = {
        "surcharge_load": load,
        "seismic_vertical": kv * (weight + load),
        "horizontal_load": kh * (weight + load) - water_thrust,
        "horizontal_moment": -water_thrust * (z0 - z_top),
    }
    if kh == 0.0:
        return vertical
    z_cg = _column_centroid(z_base, z_top, strata)
    moment = kh * (weight * (z0 - z_cg) + load * (z0 - z_top))
    return {
        **vertical,
        "horizontal_moment": vertical["horizontal_moment"] + moment,
        "seismic_driving": moment / (math.hypot(x - x0, z0 - z_base) if arm is None else arm),
        "z_cg": z_cg,
    }


def _section_arm(uy: float, radius: float) -> float:
    """Braço de momento das colunas da seção y, em relação ao eixo horizontal que passa pelo centro.

    Com rx = rz, a seção é um círculo de raio R * sqrt(1 - uy^2), menor longe do plano central, e esse
    é o braço exato da resistência. Com rx != rz não há eixo de rotação; o mesmo fator pondera as
    seções, e dentro de cada uma a soma é a de sempre.
    """
    return radius * math.sqrt(1.0 - uy * uy)


def _cut_base(x: float, z_base: float, z0: float, bedrock: Optional[BedrockParams]):
    """Base da coluna no limite inferior: (cota, declividade, braço), ou None se ele não a corta.

    O método de Bishop obtém a normal N pelo equilíbrio vertical. Com isso, o momento de N, que só é
    nulo em superfície de revolução, se cancela com o da parcela vertical, e qualquer trecho de base
    entra em FS = sum(R * b) / sum(D * b) com b = (z0 - z_base) / cos(alpha_x). No círculo, b é o raio.
    """
    rock = bedrock_elevation(x, bedrock)
    if rock <= z_base:
        return None
    grade = bedrock_grade(x, bedrock)
    return rock, grade, (z0 - rock) * math.sqrt(1.0 + grade * grade)


def _soil_above_cut(z_base: float, strata: Strata) -> SoilLayer:
    """Camada logo acima do limite inferior, mesmo se o topo de outra coincidir com ele."""
    return _column_weight_and_base_soil(z_base + LAYER_TOL, z_base + LAYER_TOL, 1.0, strata)[1]


def _eval_ellipsoid_column(
    i: int,
    j: int,
    x: float,
    y: float,
    dx: float,
    dy: float,
    slope: SlopeParams,
    ellipsoid: EllipsoidSurface,
    strata: Strata,
    pore_pressure: Optional[PorePressureParams] = None,
    is_refined: bool = False,
    kh: float = 0.0,
    surcharge: Optional[SurchargeParams] = None,
    kv: float = 0.0,
    bedrock: Optional[BedrockParams] = None,
) -> ColumnData | None:
    """Avalia uma única coluna prismática vertical para superfície elipsoidal."""
    ux = (x - ellipsoid.x0) / ellipsoid.rx
    uy = ellipsoid.end_offset(y)
    rem = 1.0 - ux * ux - uy * uy
    if rem <= 0.0:
        return None

    uz = math.sqrt(rem)
    z_base = ellipsoid.z0 - ellipsoid.rz * uz
    cut = _cut_base(x, z_base, ellipsoid.z0, bedrock)
    if cut is not None:
        z_base = cut[0]
    s = section_abscissa(x, y, slope)
    z_top = slope_elevation(s, slope)
    h = z_top - z_base
    if h <= 0.0:
        return None

    area_plan = dx * dy
    volume = h * area_plan
    weight, base_layer = _column_weight_and_base_soil(
        z_base=z_base,
        z_top=z_top,
        area_plan=area_plan,
        strata=strata,
    )
    if cut is not None:
        base_layer = _soil_above_cut(z_base, strata)
    cut_arm = None if cut is None else cut[2]
    u = _column_pore_pressure(s, z_base, weight, area_plan, pore_pressure)
    water_load, water_resisting, water_thrust = _external_water(
        x, y, z_base, z_top, dx, area_plan, slope, ellipsoid.x0, ellipsoid.z0, pore_pressure, cut_arm
    )

    # Gradiente de z_base(x, y) = z0 - rz * sqrt(1 - ux^2 - uy^2)
    dz_dx = (ellipsoid.rz / ellipsoid.rx) * (ux / uz) if cut is None else cut[1]
    dz_dy = (ellipsoid.rz / ellipsoid.ry) * (uy / uz) if cut is None else 0.0

    norm = math.sqrt(1.0 + dz_dx * dz_dx + dz_dy * dz_dy)
    cos_theta = 1.0 / norm
    if cos_theta <= 1e-12:
        return None

    base_area = area_plan / cos_theta
    # Direção de escorregamento no plano xz: sin(alpha_x) = dz_dx / sqrt(1 + dz_dx^2)
    sin_alpha_x = dz_dx / math.sqrt(1.0 + dz_dx * dz_dx)
    alpha_x_deg = math.degrees(math.atan(dz_dx))
    alpha_y_deg = math.degrees(math.atan(dz_dy))

    return ColumnData(
        i=i,
        j=j,
        x=x,
        y=y,
        dx=dx,
        dy=dy,
        z_top=z_top,
        z_base=z_base,
        height=h,
        volume=volume,
        weight=weight,
        base_area=base_area,
        alpha_x_deg=alpha_x_deg,
        alpha_y_deg=alpha_y_deg,
        sin_alpha_x=sin_alpha_x,
        cos_theta=cos_theta,
        arm=_section_arm(uy, ellipsoid.rz) if cut is None else cut_arm,
        on_bedrock=cut is not None,
        is_refined=is_refined,
        cohesion=base_layer.cohesion,
        phi_deg=base_layer.phi_deg,
        pore_pressure=u,
        layer_name=base_layer.name,
        c_r=base_layer.c_r,
        phi_r_deg=base_layer.phi_r_deg,
        water_load=water_load,
        water_resisting=water_resisting,
        **_extra_loads(
            x, y, z_base, z_top, dx, dy, weight, ellipsoid.x0, ellipsoid.z0, kh, surcharge, strata, kv, cut_arm,
            water_thrust,
        ),
    )


def _cell_is_partially_cut(
    x_center: float,
    y_center: float,
    dx: float,
    dy: float,
    slope: SlopeParams,
    ellipsoid: EllipsoidSurface,
) -> bool:
    """Verifica se os 4 cantos da célula cruzam a borda da cunha de ruptura."""
    hx = 0.5 * dx
    hy = 0.5 * dy
    active_count = 0
    for sx in (-hx, hx):
        for sy in (-hy, hy):
            cx = x_center + sx
            cy = y_center + sy
            zb = ellipsoid_base_elevation(cx, cy, ellipsoid)
            if zb is not None and (terrain_elevation(cx, cy, slope) - zb) > 0.0:
                active_count += 1
    return 0 < active_count < 4


def _base_state(
    x: float, y: float, slope: SlopeParams, ellipsoid: EllipsoidSurface, bedrock: Optional[BedrockParams],
    band: Optional[Tuple[float, float]], ordered_layers: List[SoilLayer], floor: float = math.inf,
) -> int:
    """0: fora da cunha ou além da trinca; -1: base no limite inferior; 1, 2...: base na superfície, nessa camada."""
    base = ellipsoid_base_elevation(x, y, ellipsoid)
    if base is None or not _in_band(x, y, slope, band):
        return 0
    rock = bedrock_elevation(x, bedrock)
    if terrain_elevation(x, y, slope) <= max(base, rock) or max(base, rock) >= floor:
        return 0
    if rock > base:
        return -1
    return max(k for k, (top, _) in enumerate(_strata_at(x, ordered_layers), start=1) if base <= top)


def _split_at_transitions(x1: float, x2: float, state1: int, state2: int, state) -> List[Tuple[float, float]]:
    """Trechos (centro, largura) da célula, divididos onde ela sai da cunha, passa ao limite
    inferior ou muda de camada na base.

    Na linha de corte, a inclinação da base dá um salto. Atribuir a célula inteira a um dos lados
    deixaria o FS oscilar com a malha em até 5%.
    """
    if state1 == state2:
        return [(0.5 * (x1 + x2), x2 - x1)]
    left, right = x1, x2
    for _ in range(30):
        mid = 0.5 * (left + right)
        if state(mid) == state1:
            left = mid
        else:
            right = mid
    parts = [(0.5 * (x1 + left), left - x1)]
    if state(right) == state2:
        parts.append((0.5 * (right + x2), x2 - right))
    else:  # duas transições na mesma célula
        parts += _split_at_transitions(right, x2, state(right), state2, state)
    return [(x, width) for x, width in parts if width > 1e-6 * (x2 - x1)]


def _in_band(x: float, y: float, slope: SlopeParams, band: Optional[Tuple[float, float]]) -> bool:
    return band is None or band[0] < section_abscissa(x, y, slope) < band[1]


def end_divisions(ny: int) -> int:
    """Divisões de cada ponta, de um total de ny: 3/4 delas ficam nas duas pontas."""
    return max(1, 3 * ny // 8)


def _rows(ellipsoid: EllipsoidSurface, ny: int, half_y: float) -> List[Tuple[float, float]]:
    """Linhas da malha em y, como (centro, largura).

    No trecho central, a seção é constante: a largura das colunas não muda o FS, e a maior parte das
    divisões vai para as pontas. Sem ele, a malha é uniforme.
    """
    center = 0.5 * ellipsoid.center_length
    if center == 0.0 or half_y <= center or ny < 4:
        y_min = ellipsoid.y0 - half_y
        dy = (ellipsoid.y0 + half_y - y_min) / ny
        return [(y_min + (j + 0.5) * dy, dy) for j in range(ny)]
    n_end = end_divisions(ny)
    n_center = ny - 2 * n_end
    d_end, d_center = (half_y - center) / n_end, 2.0 * center / n_center
    left = [(ellipsoid.y0 - half_y + (j + 0.5) * d_end, d_end) for j in range(n_end)]
    middle = [(ellipsoid.y0 - center + (j + 0.5) * d_center, d_center) for j in range(n_center)]
    right = [(2.0 * ellipsoid.y0 - y, d) for y, d in reversed(left)]
    return left + middle + right


def discretize_ellipsoid(
    slope: SlopeParams,
    soil: SoilParams,
    ellipsoid: EllipsoidSurface,
    grid: GridParams,
    y_half_width: float | None = None,
    layers: Optional[Sequence[SoilLayer]] = None,
    pore_pressure: Optional[PorePressureParams] = None,
    half: bool = False,
    kh: float = 0.0,
    surcharge: Optional[SurchargeParams] = None,
    kv: float = 0.0,
    bedrock: Optional[BedrockParams] = None,
    crack: Optional[TensionCrackParams] = None,
) -> Tuple[List[ColumnData], float, float]:
    """Discretiza uma cunha de ruptura elipsoidal em colunas prismáticas verticais.

    Com half=True (ny par), gera só a metade y < y0. Se o problema for simétrico em relação a
    y0, o FS é o mesmo, com metade do custo; volume e peso são os da metade. Uma sobrecarga de
    comprimento finito centrada fora de y0 quebra a simetria.

    Com limite inferior, as colunas são divididas nas linhas de corte, de saída da cunha e de
    mudança de camada na base, o que dispensa o refino de borda. O mesmo vale com trecho central e com
    trinca de tração, nesta com a divisão também na parede dela.
    """
    if half and grid.ny % 2:
        raise ValueError("half=True exige ny par.")
    if half and not loads_are_symmetric(surcharge, ellipsoid.y0):
        raise ValueError("half=True exige sobrecarga centrada em y0.")
    validate_plan(slope, ellipsoid.y0)
    if slope.plan is not None and ellipsoid.center_length > 0.0:
        raise ValueError("O trecho central da superfície não se aplica a talude em canto ou arco em planta.")
    validate_bedrock(slope, bedrock)
    validate_loads(slope, kh, surcharge, kv)
    validate_crack(slope, soil, layers, crack, bedrock, pore_pressure)
    floor = crack_floor(slope, soil, layers, crack)
    ordered_layers = _sorted_layers(soil, layers)
    x_min = ellipsoid.x0 - ellipsoid.rx
    x_max = ellipsoid.x0 + ellipsoid.rx

    half_y = ellipsoid.half_length if y_half_width is None else min(ellipsoid.half_length, abs(y_half_width))
    rows = _rows(ellipsoid, grid.ny, half_y)
    if half:
        rows = rows[: grid.ny // 2]

    dx = (x_max - x_min) / grid.nx
    band = sliding_band(slope, ellipsoid, bedrock)

    columns: List[ColumnData] = []
    total_volume = 0.0
    total_weight = 0.0

    if bedrock is not None:
        # A seção central é a mais funda: se ela não é cortada, o cálculo é o de sempre
        centers = (x_min + (i + 0.5) * dx for i in range(grid.nx))
        sections = ((x, ellipsoid_base_elevation(x, ellipsoid.y0, ellipsoid)) for x in centers)
        if all(base is None or bedrock_elevation(x, bedrock) <= base for x, base in sections):
            bedrock = None

    # No trecho central, as linhas são iguais: o erro das colunas cortadas na borda não se compensaria
    split = bedrock is not None or crack is not None or ellipsoid.center_length > 0.0
    states = [0] * len(rows)  # estado da base na borda esquerda da célula, em cada linha

    for i in range(grid.nx if split else 0):
        x1, x2 = x_min + i * dx, x_min + (i + 1) * dx
        strata_at = {}
        for j, (y, dy) in enumerate(rows):

            def state(x: float) -> int:
                return _base_state(x, y, slope, ellipsoid, bedrock, band, ordered_layers, floor)

            if j > 0 and ellipsoid.center_length > 0.0 and ellipsoid.end_offset(y) == ellipsoid.end_offset(rows[j - 1][0]) == 0.0:
                states[j] = states[j - 1]  # linhas do trecho central são iguais
            else:
                state1, states[j] = states[j], state(x2)
                parts = _split_at_transitions(x1, x2, state1, states[j], state)
            for x, width in parts:
                if (crack is not None or state1 == states[j] == 0) and state(x) == 0:
                    continue
                if x not in strata_at:
                    strata_at[x] = _strata_at(x, ordered_layers)
                col = _eval_ellipsoid_column(
                    i, j, x, y, width, dy, slope, ellipsoid, strata_at[x], pore_pressure, len(parts) > 1,
                    kh, surcharge, kv, bedrock,
                )
                if col is not None and _in_band(col.x, col.y, slope, band):
                    columns.append(col)
                    total_volume += col.volume
                    total_weight += col.weight

    if crack is not None:
        _add_crack_walls(columns, slope, ellipsoid, bedrock, crack, floor)

    for i in range(0 if split else grid.nx):
        x = x_min + (i + 0.5) * dx
        column_strata = _strata_at(x, ordered_layers)  # não varia em y
        for j, (y, dy) in enumerate(rows):
            if grid.refine_border and _cell_is_partially_cut(x, y, dx, dy, slope, ellipsoid):
                n_sub = grid.refine_subdiv
                sub_dx = dx / n_sub
                sub_dy = dy / n_sub
                x0_cell = x - 0.5 * dx
                y0_cell = y - 0.5 * dy
                for si in range(n_sub):
                    sx = x0_cell + (si + 0.5) * sub_dx
                    strata = _strata_at(sx, ordered_layers)
                    for sj in range(n_sub):
                        sy = y0_cell + (sj + 0.5) * sub_dy
                        col = _eval_ellipsoid_column(
                            i=i,
                            j=j,
                            x=sx,
                            y=sy,
                            dx=sub_dx,
                            dy=sub_dy,
                            slope=slope,
                            ellipsoid=ellipsoid,
                            strata=strata,
                            pore_pressure=pore_pressure,
                            is_refined=True,
                            kh=kh,
                            surcharge=surcharge,
                            kv=kv,
                        )
                        if col is not None and _in_band(col.x, col.y, slope, band):
                            columns.append(col)
                            total_volume += col.volume
                            total_weight += col.weight
                continue

            col = _eval_ellipsoid_column(
                i=i,
                j=j,
                x=x,
                y=y,
                dx=dx,
                dy=dy,
                slope=slope,
                ellipsoid=ellipsoid,
                strata=column_strata,
                pore_pressure=pore_pressure,
                is_refined=False,
                kh=kh,
                surcharge=surcharge,
                kv=kv,
            )
            if col is not None and _in_band(col.x, col.y, slope, band):
                columns.append(col)
                total_volume += col.volume
                total_weight += col.weight

    return columns, total_volume, total_weight


def discretize_sphere(
    slope: SlopeParams,
    soil: SoilParams,
    sphere: SphereSurface,
    grid: GridParams,
    y_half_width: float | None = None,
    layers: Optional[Sequence[SoilLayer]] = None,
    pore_pressure: Optional[PorePressureParams] = None,
    kh: float = 0.0,
    surcharge: Optional[SurchargeParams] = None,
    kv: float = 0.0,
    bedrock: Optional[BedrockParams] = None,
    crack: Optional[TensionCrackParams] = None,
) -> Tuple[List[ColumnData], float, float]:
    """Discretiza a cunha de ruptura esférica em colunas prismáticas verticais."""
    return discretize_ellipsoid(
        slope=slope,
        soil=soil,
        ellipsoid=EllipsoidSurface.from_sphere(sphere),
        grid=grid,
        y_half_width=y_half_width,
        layers=layers,
        pore_pressure=pore_pressure,
        kh=kh,
        surcharge=surcharge,
        kv=kv,
        bedrock=bedrock,
        crack=crack,
    )


def discretize_cylinder(
    slope: SlopeParams,
    soil: SoilParams,
    x0: float,
    z0: float,
    radius: float,
    nx: int = 80,
    width_y: float = 1.0,
    layers: Optional[Sequence[SoilLayer]] = None,
    pore_pressure: Optional[PorePressureParams] = None,
    kh: float = 0.0,
    surcharge: Optional[SurchargeParams] = None,
    kv: float = 0.0,
    bedrock: Optional[BedrockParams] = None,
    crack: Optional[TensionCrackParams] = None,
) -> Tuple[List[ColumnData], float, float]:
    """Discretiza uma superfície cilíndrica (caso 2D equivalente) para benchmark."""
    if slope.plan is not None:
        raise ValueError("O caso 2D não aceita canto nem arco em planta.")
    validate_loads(slope, kh, surcharge, kv)
    if surcharge is not None and surcharge.length is not None:
        raise ValueError("No caso 2D, a sobrecarga tem comprimento ilimitado em y.")
    validate_crack(slope, soil, layers, crack, bedrock, pore_pressure)
    floor = crack_floor(slope, soil, layers, crack)
    ordered_layers = _sorted_layers(soil, layers)
    x_min = x0 - radius
    x_max = x0 + radius
    dx = (x_max - x_min) / nx
    surface = EllipsoidSurface(x0, 0.0, z0, radius, radius, radius)
    band = sliding_band(slope, surface, bedrock)

    columns: List[ColumnData] = []
    total_volume = 0.0
    total_weight = 0.0

    cells = [(i, x_min + (i + 0.5) * dx, dx) for i in range(nx)]
    if crack is not None:

        def state(x: float) -> int:
            return _base_state(x, 0.0, slope, surface, bedrock, band, ordered_layers, floor)

        cells = [
            (i, x, width)
            for i, center, _ in cells
            for x, width in _split_at_transitions(
                center - 0.5 * dx, center + 0.5 * dx, state(center - 0.5 * dx), state(center + 0.5 * dx), state
            )
            if state(x) != 0
        ]

    for i, x, dx in cells:
        area_plan = dx * width_y
        z_top = slope_elevation(x, slope)
        rx = x - x0
        rem = radius * radius - rx * rx
        if rem <= 0.0:
            continue

        rz = math.sqrt(rem)
        z_base = z0 - rz
        cut = _cut_base(x, z_base, z0, bedrock)
        if cut is not None:
            z_base = cut[0]
        h = z_top - z_base
        if h <= 0.0 or not _in_band(x, 0.0, slope, band):
            continue

        volume = h * area_plan
        strata = _strata_at(x, ordered_layers)
        weight, base_layer = _column_weight_and_base_soil(
            z_base=z_base,
            z_top=z_top,
            area_plan=area_plan,
            strata=strata,
        )
        if cut is not None:
            base_layer = _soil_above_cut(z_base, strata)
        cut_arm = None if cut is None else cut[2]
        u = _column_pore_pressure(x, z_base, weight, area_plan, pore_pressure)
        water_load, water_resisting, water_thrust = _external_water(
            x, 0.0, z_base, z_top, dx, area_plan, slope, x0, z0, pore_pressure, cut_arm
        )

        cos_alpha = rz / radius if cut is None else 1.0 / math.sqrt(1.0 + cut[1] * cut[1])
        if cos_alpha <= 1e-12:
            continue

        sin_alpha = rx / radius if cut is None else cut[1] * cos_alpha
        base_area = area_plan / cos_alpha
        alpha_x_deg = math.degrees(math.atan(rx / rz if cut is None else cut[1]))

        col = ColumnData(
            i=i,
            j=0,
            x=x,
            y=0.0,
            dx=dx,
            dy=width_y,
            z_top=z_top,
            z_base=z_base,
            height=h,
            volume=volume,
            weight=weight,
            base_area=base_area,
            alpha_x_deg=alpha_x_deg,
            alpha_y_deg=0.0,
            sin_alpha_x=sin_alpha,
            cos_theta=cos_alpha,
            arm=_section_arm(0.0, radius) if cut is None else cut_arm,
            on_bedrock=cut is not None,
            cohesion=base_layer.cohesion,
            phi_deg=base_layer.phi_deg,
            pore_pressure=u,
            layer_name=base_layer.name,
            c_r=base_layer.c_r,
            phi_r_deg=base_layer.phi_r_deg,
            water_load=water_load,
            water_resisting=water_resisting,
            **_extra_loads(
                x, 0.0, z_base, z_top, dx, width_y, weight, x0, z0, kh, surcharge, strata, kv, cut_arm,
                water_thrust,
            ),
        )
        columns.append(col)
        total_volume += volume
        total_weight += weight

    if crack is not None:
        _add_crack_walls(columns, slope, surface, bedrock, crack, floor)
    return columns, total_volume, total_weight


def reference_wedge_volume_mc(
    slope: SlopeParams,
    sphere: SphereSurface,
    n_samples: int = 200_000,
    seed: int = 42,
) -> float:
    """Estima o volume de referência da cunha por integração numérica de alta resolução."""
    rng = np.random.default_rng(seed)
    r = sphere.radius
    u = rng.uniform(-r, r, n_samples)
    v = rng.uniform(-r, r, n_samples)
    rem = r * r - u * u - v * v
    inside = rem > 0.0
    x = sphere.x0 + u[inside]
    z_base = sphere.z0 - np.sqrt(rem[inside])

    z_top = terrain_grid(x, sphere.y0 + v[inside], slope)
    heights = np.maximum(0.0, z_top - z_base)
    box_area = (2.0 * r) ** 2
    return float(box_area * (heights.sum() / n_samples))
