"""Busca da superfície crítica: grade fixa (Etapa 3) e faixa adaptada ao talude (Etapa 7)."""

from __future__ import annotations

import itertools
import math
from dataclasses import replace
from typing import Callable, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np

from backend.direction import validate_direction
from backend.drawdown import UnstableBeforeDrawdownError, validate_staged
from backend.geometry import (
    bedrock_elevation,
    crack_floor,
    crack_warnings,
    discretize_ellipsoid,
    end_divisions,
    half_width_fraction,
    layer_warnings,
    loads_are_symmetric,
    section_abscissa,
    sliding_band,
    slope_elevation,
    surcharge_setback,
    terrain_grid,
    validate_bedrock,
    validate_crack,
    validate_loads,
    validate_plan,
)
from backend.models import (
    AutoSearchConfig,
    BedrockParams,
    Bishop3DResult,
    DirectionParams,
    EllipsoidSurface,
    GridParams,
    GridSearchConfig,
    GridSearchResult,
    PorePressureParams,
    SlopeParams,
    SoilLayer,
    SoilParams,
    SphereSurface,
    SurchargeParams,
    SurfaceCandidateResult,
    TensionCrackParams,
)
from backend.solver import (
    KH_REF,
    NO_CRITICAL_KH,
    NO_STATIC_STABILITY,
    OBLIQUE_CRITICAL_KH,
    UNIT_FS_TOL,
    Bishop3DError,
    bedrock_warnings,
    critical_kh_value,
    solve_bishop_3d,
    solve_surface_columns,
    solve_bishop_3d_ellipsoid,
    surcharge_warnings,
)
from backend.spencer import (
    NoSpencerKhError,
    NoSpencerSolutionError,
    inclination_warnings,
    spencer_critical_kh,
    validate_method,
)


class UnstableWithoutSeismicError(Bishop3DError):
    """FS < 1 já sem sismo: o talude não tem kh crítico."""


def _no_spencer_warning(missing: Sequence[float], fs: float = math.inf, what: str = "FS") -> List[str]:
    """Aviso sobre superfícies sem solução de Spencer e com FS (ou kh crítico) de Bishop menor que o mínimo."""
    lower = [value for value in missing if value < fs]
    if not lower:
        return []
    found = "" if fs == math.inf else f" e {what} de Bishop menor que o mínimo encontrado ({min(lower):.4f}, o menor deles)"
    return [
        f"{len(lower)} superfícies não têm solução de Spencer{found} e ficaram fora da busca. Confira com o método "
        "de Bishop. Em talude íngreme ou solo coesivo, inclua uma trinca de tração."
    ]


def _unstable_warning(count: int) -> List[str]:
    """Aviso sobre superfícies fora da busca por serem instáveis já antes do rebaixamento."""
    if not count:
        return []
    return [
        f"{count} superfícies têm FS menor que 1 antes do rebaixamento e ficaram fora da busca. "
        "Verifique primeiro a estabilidade com o nível inicial."
    ]


def grid_search_critical_surface(
    slope: SlopeParams,
    soil: SoilParams,
    config: GridSearchConfig,
    grid: GridParams = GridParams(nx=20, ny=20),
    layers: Optional[Sequence[SoilLayer]] = None,
    pore_pressure: Optional[PorePressureParams] = None,
    fs_init: float = 1.0,
    tol: float = 1e-4,
    max_iter: int = 100,
    include_didactic_for_critical: bool = False,
    kh: float = 0.0,
    surcharge: Optional[SurchargeParams] = None,
    kv: float = 0.0,
    bedrock: Optional[BedrockParams] = None,
    crack: Optional[TensionCrackParams] = None,
    direction: Optional[DirectionParams] = None,
    method: str = "bishop",
) -> GridSearchResult:
    """Executa Grid Search sobre centros (x0, y0, z0) e raios/semieixos para encontrar menor FS."""
    validate_loads(slope, kh, surcharge, kv)
    validate_method(method, direction, kh, pore_pressure)
    validate_staged(soil, layers, pore_pressure, kh, kv)
    validate_bedrock(slope, bedrock)
    validate_crack(slope, soil, layers, crack, bedrock, pore_pressure)
    equal_axes = config.surface_type == "sphere" or config.rz_ratio == 1.0
    validate_direction(slope, direction, kh, equal_axes, bedrock, crack, pore_pressure)
    for y0 in config.y0_values:
        validate_plan(slope, y0)
    candidates: List[SurfaceCandidateResult] = []
    n_unstable = 0
    no_spencer: List[float] = []
    best_result: Optional[Bishop3DResult] = None
    best_candidate: Optional[SurfaceCandidateResult] = None

    n_total = 0
    n_discarded = 0

    for x0 in config.x0_values:
        for y0 in config.y0_values:
            for z0 in config.z0_values:
                for r in config.radius_values:
                    n_total += 1
                    try:
                        if config.surface_type == "sphere":
                            surface = SphereSurface(x0=x0, y0=y0, z0=z0, radius=r)
                            res = solve_bishop_3d(
                                slope=slope,
                                soil=soil,
                                sphere=surface,
                                grid=grid,
                                fs_init=fs_init,
                                tol=tol,
                                max_iter=max_iter,
                                layers=layers,
                                pore_pressure=pore_pressure,
                                include_didactic=False,
                                kh=kh,
                                surcharge=surcharge,
                                kv=kv,
                                bedrock=bedrock,
                                crack=crack,
                                direction=direction,
                                method=method,
                            )
                            rx, ry, rz = r, r, r
                        else:
                            rx = r
                            ry = r * config.ry_ratio
                            rz = r * config.rz_ratio
                            surface_e = EllipsoidSurface(x0=x0, y0=y0, z0=z0, rx=rx, ry=ry, rz=rz)
                            res = solve_bishop_3d_ellipsoid(
                                slope=slope,
                                soil=soil,
                                ellipsoid=surface_e,
                                grid=grid,
                                fs_init=fs_init,
                                tol=tol,
                                max_iter=max_iter,
                                layers=layers,
                                pore_pressure=pore_pressure,
                                include_didactic=False,
                                kh=kh,
                                surcharge=surcharge,
                                kv=kv,
                                bedrock=bedrock,
                                crack=crack,
                                direction=direction,
                                method=method,
                            )
                    except (Bishop3DError, ValueError) as exc:
                        n_unstable += isinstance(exc, UnstableBeforeDrawdownError)
                        if isinstance(exc, NoSpencerSolutionError):
                            no_spencer.append(exc.fs_bishop)
                        n_discarded += 1
                        continue

                    cand = SurfaceCandidateResult(
                        x0=x0,
                        y0=y0,
                        z0=z0,
                        rx=rx,
                        ry=ry,
                        rz=rz,
                        surface_type=config.surface_type,
                        fs=res.fs,
                        converged=res.converged,
                        status=res.status,
                        iterations=res.iterations,
                        n_active_columns=res.n_active_columns,
                        total_volume=res.total_volume,
                        direction_deg=res.direction_deg,
                        fs_bishop=res.fs_bishop,
                        side_force_deg=res.side_force_deg,
                    )
                    candidates.append(cand)

                    if best_candidate is None or cand.fs < best_candidate.fs:
                        best_candidate = cand
                        best_result = res

    if best_candidate is None or best_result is None:
        raise Bishop3DError(
            " ".join(["Nenhuma superfície válida encontrada na grade informada.", *_unstable_warning(n_unstable), *_no_spencer_warning(no_spencer)])
        )

    candidates.sort(key=lambda c: c.fs)

    if include_didactic_for_critical:
        from backend.solver import build_didactic_payload
        best_result.didactic = build_didactic_payload(best_result)

    return GridSearchResult(
        critical=best_candidate,
        candidates=candidates,
        n_total=n_total,
        n_valid=len(candidates),
        n_discarded=n_discarded,
        critical_result=best_result,
        warnings=_unstable_warning(n_unstable) + _no_spencer_warning(no_spencer, best_candidate.fs),
    )


# --- Busca com faixa adaptada ao talude ---------------------------------------------------------

MIN_DEPTH_RATIO = 0.1  # espessura mínima da cunha, em fração de H: evita deslizamentos "de casca"
MIN_COLUMNS = 40  # com menos colunas, o FS depende mais da malha que da superfície
MAX_DIVISIONS = 80
N_STARTS = 3  # refinos locais a partir das melhores regiões da varredura
N_HALVINGS = 5
SCAN_CELLS, REFINE_CELLS, FINAL_CELLS = 16, 30, 40  # colunas na largura da cunha, por fase
NEAR_TOE_RATIO = 0.1  # distância ao pé, em fração de H, em que as superfícies pelo pé também são testadas

Point = Tuple[float, float, float]  # (x0, z0, z_low)
RY_RATIOS = (0.5, 1.0, 1.5, 2.0, 4.0)  # proporções ry/rx testadas com try_ry_ratios
WIDTH_RANGE = (1.0, 5.0)  # larguras, em fração de H, comparadas com Michalowski e Martel (2011)
WIDTH_STEPS = 9  # larguras testadas com carga de comprimento finito: B, 0,71·B, 0,5·B, ... até B/16

Evaluation = Tuple[SurfaceCandidateResult, Bishop3DResult]


def _divisions(
    slope: SlopeParams,
    s: EllipsoidSurface,
    cells: int,
    bedrock: Optional[BedrockParams] = None,
    max_divisions: int = MAX_DIVISIONS,
) -> Optional[Tuple[int, int]]:
    """Malha (nx, ny) que dá cerca de `cells` colunas na largura da cunha; None se não houver cunha.

    A malha do núcleo cobre a projeção inteira da superfície. Quando a cunha ocupa só uma parte
    dela, uma malha fixa deixaria poucas colunas ativas.
    """
    n = 80
    lo, hi = sliding_band(slope, s, bedrock) or (-math.inf, math.inf)  # só a massa analisada
    xs = []
    half_y = 0.0
    if slope.plan is not None:
        ux, uy = np.meshgrid(2 * (np.arange(n) + 0.5) / n - 1, (np.arange(n) + 0.5) / n, indexing="ij")
        x, y = s.x0 + s.rx * ux, s.ry * uy
        uz = np.maximum(0.0, (s.z0 - terrain_grid(x, y, slope)) / s.rz)
        inside = 1.0 - ux**2 - uy**2 - uz**2 > 0.0
        abscissa = section_abscissa(x, y, slope)
        inside &= (abscissa > lo) & (abscissa < hi)
        where = abscissa[inside]
        if not where.size or where.max() <= slope.x_toe or where.min() >= slope.x_crest:
            return None
        xs = [float(v) for v in x[inside.any(axis=1), 0]]
        half_y = float(y[inside].max()) + 0.5 * s.ry / n
    for k in range(n if slope.plan is None else 0):
        ux = 2 * (k + 0.5) / n - 1
        x = s.x0 + s.rx * ux
        uz = max(0.0, (s.z0 - slope_elevation(x, slope)) / s.rz)
        rem = 1.0 - ux * ux - uz * uz
        if rem > 0.0 and lo < x < hi:
            xs.append(x)
            half_y = max(half_y, s.ry * math.sqrt(rem))
    if len(xs) < 2:
        return None
    if slope.plan is None and (xs[-1] <= slope.x_toe or xs[0] >= slope.x_crest):  # não corta a face
        return None

    def divisions(full: float, part: float) -> int:
        return min(max_divisions if bedrock is None else 2 * max_divisions, max(cells, 2 * math.ceil(0.5 * cells * full / part)))

    ny = divisions(s.ry, half_y)
    if s.center_length > 0.0:  # as divisões calculadas ficam todas nas pontas
        while 2 * end_divisions(ny) < divisions(s.ry, half_y):
            ny += 2
    return divisions(2 * s.rx, xs[-1] - xs[0]), ny


def _auto_bounds(slope: SlopeParams, cfg: AutoSearchConfig) -> Tuple[List[Point], List[Point]]:
    """Faixa da varredura e limites do refino, ambos como [mínimos, máximos]."""
    h = slope.height
    toe = slope.x_toe_axis
    width = h / math.tan(math.radians(slope.slope_angle_deg))
    if slope.plan is not None:  # seção no eixo de simetria, mais suave que a da face nos cantos
        width /= slope.plan.axis_factor
    face = math.hypot(h, width)
    crest = toe + width
    base, top = slope.z_base, slope.z_base + h

    def pick(user: Optional[float], auto: float) -> float:
        return auto if user is None else user

    # Centro abaixo da crista criaria uma parede vertical no topo da cunha: não é ampliado.
    scan = [
        (pick(cfg.x0_min, toe - 0.5 * face), pick(cfg.z0_min, top), pick(cfg.z_low_min, base - h)),
        (pick(cfg.x0_max, crest), pick(cfg.z0_max, top + 2.0 * face), pick(cfg.z_low_max, base + 0.6 * h)),
    ]
    limits = [
        (pick(cfg.x0_min, toe - 3.0 * face), scan[0][1], pick(cfg.z_low_min, base - 3.0 * h)),
        (pick(cfg.x0_max, crest + 3.0 * face), pick(cfg.z0_max, top + 8.0 * face), pick(cfg.z_low_max, base + 0.9 * h)),
    ]
    for lo, hi, name in zip(scan[0], scan[1], ("x0", "z0", "cota mais baixa")):
        if lo > hi:
            raise ValueError(f"Faixa de busca em {name} incompatível com a geometria do talude.")
    return scan, limits


def _minimize(
    evaluate: Callable[[Point, bool], Optional[float]],
    scan: List[Point],
    limits: List[Point],
    divisions: Tuple[int, int, int] = (6, 6, 7),
) -> List[Point]:
    """Varredura da faixa e refino local por vizinhança, que pode sair da faixa até `limits`.

    `evaluate(ponto, fino)` devolve o FS, ou None se a superfície for inválida.
    Retorna os mínimos locais encontrados, sem repetição, do menor para o maior FS.
    """
    axes = []
    steps = []
    for lo, hi, n in zip(scan[0], scan[1], divisions):
        step = (hi - lo) / (n - 1)
        steps.append(step)
        axes.append([lo + k * step for k in range(n)] if step > 0 else [lo])

    scanned = []
    for idx in itertools.product(*(range(len(a)) for a in axes)):
        point = tuple(axis[i] for axis, i in zip(axes, idx))
        fs = evaluate(point, False)
        if fs is not None:
            scanned.append((fs, idx, point))
    scanned.sort()

    # Partidas em regiões diferentes: nenhuma é vizinha de outra na grade
    starts: List[Tuple[Tuple[int, ...], Point]] = []
    for _, idx, point in scanned:
        if all(max(abs(a - b) for a, b in zip(idx, other)) > 1 for other, _ in starts):
            starts.append((idx, point))
        if len(starts) == N_STARTS:
            break

    moves = [m for m in itertools.product((-1, 0, 1), repeat=3) if any(m)]
    minima: List[Tuple[float, Point]] = []
    for _, point in starts:
        fs = evaluate(point, True)
        fs = math.inf if fs is None else fs
        scale = 1.0
        for _ in range(N_HALVINGS):
            for _ in range(20):
                around = []
                for move in moves:
                    q = tuple(
                        min(max(p + m * scale * s, lo), hi)
                        for p, m, s, lo, hi in zip(point, move, steps, limits[0], limits[1])
                    )
                    value = evaluate(q, True)
                    if value is not None:
                        around.append((value, q))
                if not around or min(around)[0] >= fs:
                    break
                fs, point = min(around)
            scale *= 0.5
        if math.isfinite(fs):
            minima.append((fs, point))

    distinct: List[Point] = []
    for _, point in sorted(minima):
        if all(any(abs(a - b) > 0.25 * s for a, b, s in zip(point, q, steps)) for q in distinct):
            distinct.append(point)
    return distinct


def _objective_value(cand: SurfaceCandidateResult) -> float:
    """Valor minimizado na busca: o kh crítico, se for esse o objetivo, ou o FS."""
    return cand.fs if cand.kh_critical is None else cand.kh_critical


def _objective_name(config: AutoSearchConfig) -> str:
    return "kh crítico" if config.objective == "kh" else "FS"


def _search_ry_ratios(config: AutoSearchConfig, **problem) -> GridSearchResult:
    """Repete a busca com cada proporção de RY_RATIOS e fica com o menor FS (ou kh crítico)."""
    results = []
    error = None
    for ratio in RY_RATIOS:
        try:
            single = replace(config, ry_ratio=ratio, try_ry_ratios=False)
            results.append((ratio, _search_surface(config=single, **problem)))
        except UnstableWithoutSeismicError:
            raise  # basta uma proporção instável para não haver kh crítico
        except Bishop3DError as exc:
            error = exc
    if not results:
        raise error
    ratio, best = min(results, key=lambda r: _objective_value(r[1].critical))
    warnings = list(best.warnings)
    what = _objective_name(config)
    if ratio in (RY_RATIOS[0], RY_RATIOS[-1]):
        side = "menor" if ratio == RY_RATIOS[0] else "maior"
        warnings.append(
            f"O menor {what} ocorreu na {side} proporção ry/rx testada ({ratio:g}). "
            f"Com uma proporção {side}, o {what} pode ser menor."
        )
    return replace(
        best,
        candidates=sorted((c for _, r in results for c in r.candidates), key=_objective_value),
        n_total=sum(r.n_total for _, r in results),
        n_valid=sum(r.n_valid for _, r in results),
        n_discarded=sum(r.n_discarded for _, r in results),
        warnings=warnings,
    )


def _search_widths(config: AutoSearchConfig, **problem) -> GridSearchResult:
    """Com largura máxima e carga de comprimento finito, testa também rupturas mais estreitas.

    Sem essa carga, nada varia em y, e a ruptura mais larga é a crítica. Com ela, uma ruptura mais
    estreita, toda sob a carga, pode ter FS menor. A largura diminui até o FS deixar de cair duas vezes.
    """
    results: List[Tuple[float, GridSearchResult]] = []
    error = None
    worse = 0
    for k in range(WIDTH_STEPS):
        width = round(config.max_width * 2.0 ** (-0.5 * k), 3)
        try:
            found = _search_surface(config=replace(config, max_width=width), fixed_width=True, **problem)
        except UnstableWithoutSeismicError:
            raise
        except Bishop3DError as exc:
            error = exc
            continue
        best = min((_objective_value(r.critical) for _, r in results), default=math.inf)
        worse = worse + 1 if _objective_value(found.critical) >= best else 0
        results.append((width, found))
        if worse == 2:
            break
    if not results:
        raise error
    width, best = min(results, key=lambda r: _objective_value(r[1].critical))
    warnings = list(best.warnings)
    if width < config.max_width:
        warnings.append(
            f"Com a sobrecarga de comprimento finito, a ruptura crítica tem {width:.2f} m de largura, "
            f"menos que o máximo informado ({config.max_width:g} m)."
        )
    return replace(
        best,
        candidates=sorted((c for _, r in results for c in r.candidates), key=_objective_value),
        n_total=sum(r.n_total for _, r in results),
        n_valid=sum(r.n_valid for _, r in results),
        n_discarded=sum(r.n_discarded for _, r in results),
        warnings=warnings,
    )


def _width_warnings(slope: SlopeParams, config: AutoSearchConfig) -> List[str]:
    """Aviso quando a largura máxima sai da faixa comparada com resultados publicados (D056)."""
    if config.max_width is None or WIDTH_RANGE[0] <= config.max_width / slope.height <= WIDTH_RANGE[1]:
        return []
    return [
        f"A largura máxima informada é {config.max_width / slope.height:.2g}·H. O método foi comparado com "
        f"resultados publicados para larguras de {WIDTH_RANGE[0]:g} a {WIDTH_RANGE[1]:g}·H."
    ]


def _straight_surcharge(slope: SlopeParams, surcharge: Optional[SurchargeParams]) -> Optional[SurchargeParams]:
    """A mesma carga no talude reto, à menor distância entre ela e a borda do canto ou do arco."""
    if surcharge is None:
        return None
    x_start = slope.x_crest + max(0.0, surcharge_setback(slope, surcharge))
    return replace(
        surcharge, x_start=x_start, x_end=x_start + surcharge.x_end - surcharge.x_start, y_center=0.0
    )


def auto_search_critical_surface(
    slope: SlopeParams,
    soil: SoilParams,
    config: AutoSearchConfig = AutoSearchConfig(),
    surcharge: Optional[SurchargeParams] = None,
    **problem,
) -> GridSearchResult:
    """Busca o menor FS em uma faixa proporcional ao talude, com refino local em torno do mínimo.

    Com canto ou arco em planta, só testa superfícies centradas no eixo de simetria. Como a ruptura
    em um trecho reto pode ser mais crítica, busca também o mínimo do talude reto de mesma seção
    (`straight`) e avisa qual é o menor. Demais argumentos: ver `_search_surface`.
    """
    result = _search_surface(slope, soil, config, surcharge=surcharge, **problem)
    if slope.plan is None:
        return result
    shape = "canto" if slope.plan.shape == "corner" else "arco"
    try:
        # Os limites de x0 valem para o eixo do canto, e não para a seção do talude reto
        result.straight = _search_surface(
            replace(slope, plan=None),
            soil,
            replace(config, y0=None, x0_min=None, x0_max=None),
            surcharge=_straight_surcharge(slope, surcharge),
            **problem,
        ).critical
    except UnstableWithoutSeismicError:
        result.warnings.append(
            f"O talude reto de mesma seção tem FS menor que 1 sem sismo. Se houver trecho reto junto ao {shape}, "
            "não há kh crítico."
        )
        return result
    except Bishop3DError:
        result.warnings.append("Não foi possível calcular o talude reto de mesma seção para comparação.")
        return result
    what = _objective_name(config)
    fs, fs_straight = _objective_value(result.critical), _objective_value(result.straight)
    if fs_straight < fs:
        result.warnings.append(
            f"O talude reto de mesma seção tem {what} menor ({fs_straight:.4f}) que o do {shape} ({fs:.4f}). "
            f"Se houver trecho reto junto ao {shape}, adote o menor valor."
        )
    else:
        result.warnings.append(
            f"O {what} do {shape} ({fs:.4f}) é menor ou igual ao do talude reto de mesma seção ({fs_straight:.4f})."
        )
    return result


def _minimize_through_toe(
    evaluate: Callable[[Point, bool], Optional[float]],
    slope: SlopeParams,
    config: AutoSearchConfig,
    start: Point,
    scan: List[Point],
    limits: List[Point],
    divisions: Tuple[int, int] = (6, 6),
) -> Point:
    """Refino entre as superfícies que afloram no pé, variando só o centro (x0, z0).

    Logo abaixo do pé, a superfície se liga à massa à frente dele, e o FS salta. O refino em três
    direções para nesse degrau; seguir o pé permite percorrê-lo.
    """
    def through_toe(x0: float, z0: float) -> Point:
        rz = math.hypot((slope.x_toe_axis - x0) * config.rz_ratio, z0 - slope.z_base)
        return x0, z0, z0 - rz

    def value(point: Point) -> float:
        if not all(lo <= p <= hi for p, lo, hi in zip(point, *limits)):
            return math.inf
        found = evaluate(point, True)
        return math.inf if found is None else found

    steps = [(hi - lo) / (n - 1) for lo, hi, n in zip(scan[0], scan[1], divisions)]
    best = (value(start), start)
    center = through_toe(*start[:2])
    fs = value(center)
    scale = 1.0
    for _ in range(N_HALVINGS):
        for _ in range(20):
            around = [
                (value(q), q)
                for q in (
                    through_toe(center[0] + i * scale * steps[0], center[1] + j * scale * steps[1])
                    for i, j in itertools.product((-1, 0, 1), repeat=2) if i or j
                )
            ]
            if min(around)[0] >= fs:
                break
            fs, center = min(around)
        scale *= 0.5
    return min(best, (fs, center))[1]


def _offset_from_toe(slope: SlopeParams, config: AutoSearchConfig, point: Point) -> float:
    """Cota mais baixa da superfície, em relação à da que tem o mesmo centro e aflora no pé."""
    x0, z0, z_low = point
    return z_low - (z0 - math.hypot((slope.x_toe_axis - x0) * config.rz_ratio, z0 - slope.z_base))


def _toe_to_crest(
    evaluate: Callable[[Point, bool], Optional[float]],
    slope: SlopeParams,
    config: AutoSearchConfig,
    limits: List[Point],
    max_divisions: int = MAX_DIVISIONS,
) -> List[Point]:
    """Mínimos entre as superfícies que vão do pé a um ponto do patamar da crista.

    Em talude íngreme, o mínimo fica em um vale estreito e inclinado no plano (x0, z0), em que os
    passos fixos param cedo. Aqui as variáveis são o recuo da saída na crista e a cota do centro, que
    quase não interferem uma na outra; x0 resulta das duas. Ficam fora as superfícies muito maiores que
    a cunha: a malha cobre toda a projeção delas, e sobrariam poucas colunas ativas, com FS impreciso.
    """
    toe, height, ratio = slope.x_toe_axis, slope.height, config.rz_ratio
    width = (slope.x_crest - toe) * ratio  # no elipsoide, x é escalado para a seção virar um círculo

    def surface(step: Tuple[float, float]) -> Point:
        setback, rise = height * 0.05 * 2.0 ** step[0], height * 0.25 * (2.0 ** step[1] - 1.0)
        chord, above = width + setback * ratio, height + rise
        center = (0.5 * (chord * chord + height * height) - above * height) / chord
        return toe + center / ratio, slope.z_base + above, slope.z_base + above - math.hypot(center, above)

    def value(step: Tuple[float, float], fine: bool) -> float:
        point = surface(step)
        chord, diameter = width + height * 0.05 * 2.0 ** step[0] * ratio, 2.0 * (point[1] - point[2])
        if step[1] < 0.0 or max_divisions * chord < REFINE_CELLS * diameter or not all(lo <= p <= hi for p, lo, hi in zip(point, *limits)):
            return math.inf
        found = evaluate(point, fine)
        return math.inf if found is None else found

    grid = itertools.product(range(7), range(5))  # recuo de 0,05 a 3,2·H; centro de 0 a 3,75·H acima da crista
    scanned = sorted((value(step, False), step) for step in grid)
    starts: List[Tuple[float, float]] = []
    for fs, step in scanned:
        if math.isfinite(fs) and all(max(abs(a - b) for a, b in zip(step, other)) > 1 for other in starts):
            starts.append(step)
        if len(starts) == 2:
            break
    minima = []
    for best in starts:
        fs = value(best, True)
        scale = 0.5
        for _ in range(4):
            for _ in range(20):
                around = [
                    (value(q, True), q)
                    for q in ((best[0] + i * scale, best[1] + j * scale) for i, j in itertools.product((-1, 0, 1), repeat=2) if i or j)
                ]
                if min(around)[0] >= fs:
                    break
                fs, best = min(around)
            scale *= 0.5
        if math.isfinite(fs):
            minima.append(surface(best))
    return minima


def _minimize_simplex(
    evaluate: Callable[[Point, bool], Optional[float]], start: Point, scan: List[Point], limits: List[Point]
) -> Point:
    """Refino por simplex (Nelder e Mead, 1965), usado só com limite inferior ou trinca.

    Com a base cortada ou a cabeça da cunha na trinca, superfícies bem maiores têm FS parecido, desde que entrem e saiam nos mesmos
    lugares. O mínimo fica em um vale estreito e inclinado, em que os passos fixos param cedo.
    """
    lower, upper = np.array(limits[0]), np.array(limits[1])
    steps = 0.15 * (np.array(scan[1]) - np.array(scan[0]))

    def value(p: np.ndarray) -> float:
        if np.any(p < lower) or np.any(p > upper):
            return math.inf
        found = evaluate(tuple(float(v) for v in p), True)
        return math.inf if found is None else found

    best = np.array(start)
    for scale in (1.0, -0.5):  # o segundo simplex parte do mínimo do primeiro, no sentido oposto
        points = [best] + [best + scale * steps[k] * np.eye(3)[k] for k in range(3)]
        simplex = sorted(((value(p), k, p) for k, p in enumerate(points)), key=lambda v: v[:2])
        for n in range(4, 90):
            if max(np.max(np.abs(p - simplex[0][2]) / np.maximum(steps, 1e-9)) for _, _, p in simplex) < 0.01:
                break
            center = sum(p for _, _, p in simplex[:3]) / 3.0
            worst = simplex[3]
            p = 2.0 * center - worst[2]
            fs = value(p)
            if fs < simplex[0][0]:
                far = 3.0 * center - 2.0 * worst[2]
                fs_far = value(far)
                if fs_far < fs:
                    fs, p = fs_far, far
            elif fs >= simplex[2][0]:
                p = 0.5 * (center + (p if fs < worst[0] else worst[2]))
                fs = value(p)
                if fs >= worst[0]:
                    shrunk = [0.5 * (v + simplex[0][2]) for _, _, v in simplex[1:]]
                    simplex = sorted(
                        [simplex[0]] + [(value(v), 10 * n + k, v) for k, v in enumerate(shrunk)], key=lambda v: v[:2]
                    )
                    continue
            simplex = sorted(simplex[:3] + [(fs, 10 * n, p)], key=lambda v: v[:2])
        best = simplex[0][2]
    return tuple(float(v) for v in best)


def _surface_at(config: AutoSearchConfig, y0: float, point: Point) -> EllipsoidSurface:
    x0, z0, z_low = point
    rz = round(z0 - z_low, 6)
    rx = rz / config.rz_ratio if config.surface_type == "ellipsoid" else rz
    ry = rx * config.ry_ratio if config.surface_type == "ellipsoid" else rz
    return EllipsoidSurface(x0=x0, y0=y0, z0=z0, rx=rx, ry=ry, rz=rz)


def _min_depth(slope: SlopeParams, bedrock: Optional[BedrockParams]) -> float:
    """Espessura mínima da cunha: 0,1·H, ou 90% do solo sobre a rocha, se ele for mais fino que isso."""
    depth = MIN_DEPTH_RATIO * slope.height
    if bedrock is None:
        return depth
    xs = np.linspace(slope.x_toe, slope.x_crest, 101)
    soil_depth = max(slope_elevation(float(x), slope) - bedrock_elevation(float(x), bedrock) for x in xs)
    return min(depth, 0.9 * soil_depth) if soil_depth > 0.0 else depth


def _rounded(
    slope: SlopeParams, config: AutoSearchConfig, y0: float, point: Point, bedrock: Optional[BedrockParams] = None
) -> Point:
    """Ponto arredondado ao milímetro, para o usuário poder repetir a superfície à mão.

    Se a superfície crítica aflora no pé, o arredondamento pode ligá-la à massa à frente dele, e o
    FS daria um salto. Nesse caso, ela é elevada alguns milímetros.
    """
    x0, z0, z_low = (round(v, 3) for v in point)
    if sliding_band(slope, _surface_at(config, y0, point), bedrock) is not None:
        for k in range(6):
            raised = (x0, z0, round(z_low + 0.001 * k, 3))
            if sliding_band(slope, _surface_at(config, y0, raised), bedrock) is not None:
                return raised
    return x0, z0, z_low


def _search_surface(
    slope: SlopeParams,
    soil: SoilParams,
    config: AutoSearchConfig = AutoSearchConfig(),
    layers: Optional[Sequence[SoilLayer]] = None,
    pore_pressure: Optional[PorePressureParams] = None,
    fs_init: float = 1.0,
    tol: float = 1e-4,
    max_iter: int = 100,
    kh: float = 0.0,
    surcharge: Optional[SurchargeParams] = None,
    kv: float = 0.0,
    bedrock: Optional[BedrockParams] = None,
    crack: Optional[TensionCrackParams] = None,
    direction: Optional[DirectionParams] = None,
    method: str = "bishop",
    fixed_width: bool = False,
) -> GridSearchResult:
    """Busca com uma só geometria do talude.

    Com `config.max_width`, todas as superfícies têm essa largura; com carga de comprimento finito, as
    menores também são testadas, salvo se `fixed_width` for verdadeiro.

    Com `config.objective = "kh"`, minimiza o kh crítico (FS = 1) no lugar do FS. Nas fases de
    varredura e refino, `solve` devolve só esse número; na final, resolve a superfície com ele.

    Com `method = "spencer"`, a varredura usa Bishop, mais rápido, só para escolher as regiões; o refino e
    a comparação final usam Spencer.
    """
    validate_loads(slope, kh, surcharge, kv)
    validate_bedrock(slope, bedrock)
    validate_crack(slope, soil, layers, crack, bedrock, pore_pressure)
    validate_staged(soil, layers, pore_pressure, kh, kv)
    critical_kh = config.objective == "kh"
    spencer = validate_method(method, direction, kh, pore_pressure)
    equal_axes = config.surface_type == "sphere" or config.rz_ratio == 1.0
    oblique = validate_direction(slope, direction, kh, equal_axes, bedrock, crack, pore_pressure)
    if critical_kh and direction is not None and (direction.find or direction.kh_angle_deg != 0.0):
        raise ValueError(OBLIQUE_CRITICAL_KH)
    if critical_kh:
        if kh != 0.0 or kv != 0.0:
            raise ValueError("Na busca do kh crítico, não informe kh nem kv: use a relação kv/kh.")
        validate_staged(soil, layers, pore_pressure, KH_REF)
    if config.try_ry_ratios:
        return _search_ry_ratios(
            config, slope=slope, soil=soil, layers=layers, pore_pressure=pore_pressure,
            fs_init=fs_init, tol=tol, max_iter=max_iter, kh=kh, surcharge=surcharge, kv=kv, bedrock=bedrock,
            crack=crack, direction=direction, method=method,
        )
    if config.max_width is not None:
        if slope.plan is not None:
            raise ValueError("A largura máxima da ruptura não se aplica a talude em canto ou arco em planta.")
        if not fixed_width and surcharge is not None and surcharge.q > 0.0 and surcharge.length is not None:
            result = _search_widths(
                config, slope=slope, soil=soil, layers=layers, pore_pressure=pore_pressure,
                fs_init=fs_init, tol=tol, max_iter=max_iter, kh=kh, surcharge=surcharge, kv=kv, bedrock=bedrock,
                crack=crack, direction=direction, method=method,
            )
            result.warnings += _width_warnings(slope, config)
            return result
    y0 = config.y0
    if y0 is None:
        # Em talude reto, só a carga de comprimento finito define onde a cunha se centra
        y0 = 0.0 if slope.plan is not None or surcharge is None or surcharge.length is None else surcharge.y_center
    validate_plan(slope, y0)
    # Com o sismo fora do plano da seção, as duas metades da cunha não são iguais
    symmetric = not oblique and loads_are_symmetric(surcharge, y0)
    min_depth = _min_depth(slope, bedrock)
    scan, limits = _auto_bounds(slope, config)
    cache: Dict[Tuple[Point, int], Union[Evaluation, float, None]] = {}
    # O kh crítico varia mais com a malha: o dobro de colunas na conferência e do limite de divisões
    final_cells, max_divisions = (2 * FINAL_CELLS, 2 * MAX_DIVISIONS) if critical_kh else (FINAL_CELLS, MAX_DIVISIONS)
    unstable = set()
    no_spencer: Dict[Point, float] = {}  # FS (ou kh crítico) de Bishop das superfícies sem solução
    floor = crack_floor(slope, soil, layers, crack)
    surface_type = config.surface_type if config.max_width is None else "ellipsoid"
    flat_center = config.flat_center and not oblique

    def surface_at(point: Point) -> Optional[EllipsoidSurface]:
        """Superfície do ponto, com a largura máxima, se houver; None se não houver cunha.

        As pontas crescem até ry = rx; daí em diante, o trecho central completa a largura. Pontas mais
        curtas ficariam quase verticais, e o método de Bishop deixaria de contar a resistência delas.
        """
        surface = _surface_at(config, y0, point)
        if config.max_width is None:
            return surface
        half = half_width_fraction(slope, surface, bedrock, floor)
        if half < 1e-3:
            return None
        # Arredondado ao milímetro, como o centro, para o usuário poder repetir a superfície à mão
        surface = replace(surface, rx=surface.rz)
        ry = max(0.001, round(0.5 * config.max_width / half, 3))
        if flat_center and ry > surface.rx:
            center = round(config.max_width - 2.0 * surface.rx * half, 3)
            return replace(surface, ry=surface.rx, center_length=max(0.0, center))
        return replace(surface, ry=ry)

    def wedge_width(surface: EllipsoidSurface, columns) -> float:
        """Largura da cunha em y. Com canto ou arco em planta, a das colunas da malha."""
        if slope.plan is None:
            return surface.center_length + 2.0 * surface.ry * half_width_fraction(slope, surface, bedrock, floor)
        return 2.0 * max(abs(c.y - y0) + 0.5 * c.dy for c in columns)

    def solve(point: Point, cells: int) -> Union[Evaluation, float, None]:
        x0, z0, z_low = point
        if round(z0 - z_low, 6) <= 0.0:
            return None
        surface = surface_at(point)
        if surface is None:
            return None
        mesh = _divisions(slope, surface, cells, bedrock, max_divisions)
        half = symmetric and cells != final_cells
        if mesh is None:
            return None

        def accept(cols) -> bool:
            return (
                len(cols) * (2 if half else 1) >= MIN_COLUMNS
                and max(c.height for c in cols) >= min_depth
            )

        load_kh, load_kv = kh, kv
        kh_critical = kh_bishop = None
        if critical_kh:
            columns, _, _ = discretize_ellipsoid(
                slope, soil, surface, GridParams(nx=mesh[0], ny=mesh[1]),
                layers=layers, pore_pressure=pore_pressure, half=half, kh=KH_REF, surcharge=surcharge,
                bedrock=bedrock, crack=crack,
            )
            if not accept(columns):
                return None
            try:
                kh_critical = critical_kh_value(columns, soil, config.kv_ratio)
            except Bishop3DError:
                return None
            if kh_critical is None:
                return None
            if spencer and cells != SCAN_CELLS:
                kh_bishop = kh_critical
                try:
                    kh_critical, lam = spencer_critical_kh(columns, soil, x0, z0, KH_REF, config.kv_ratio, kh_bishop)
                    if inclination_warnings(math.degrees(math.atan(lam)), kh_critical, kh_bishop):
                        raise NoSpencerKhError(kh_bishop)  # sem sentido físico: não pode definir o mínimo
                except NoSpencerKhError:
                    no_spencer[point] = kh_bishop
                    return None
            if cells != final_cells:
                return kh_critical
            if kh_critical < 0.0:
                raise UnstableWithoutSeismicError(NO_STATIC_STABILITY)
            if kh_critical >= 1.0:
                raise Bishop3DError(NO_CRITICAL_KH)
            load_kh, load_kv = kh_critical, config.kv_ratio * kh_critical
        try:
            res = solve_surface_columns(
                lambda pore: discretize_ellipsoid(
                    slope, soil, surface, GridParams(nx=mesh[0], ny=mesh[1]),
                    layers=layers, pore_pressure=pore, half=half, kh=load_kh, surcharge=surcharge, kv=load_kv,
                    bedrock=bedrock, crack=crack,
                ),
                slope=slope, soil=soil, x0=x0, z0=z0, layers=layers, pore_pressure=pore_pressure,
                kh=load_kh, kv=load_kv, accept=accept, direction=direction,
                method="bishop" if cells == SCAN_CELLS else method,
                fs_init=fs_init, tol=tol, max_iter=max_iter,
            )
        except UnstableBeforeDrawdownError:
            unstable.add(point)
            return None
        except NoSpencerSolutionError as exc:
            no_spencer[point] = exc.fs_bishop if kh_bishop is None else kh_bishop
            return None
        except Bishop3DError:
            return None
        if res is None or not res.converged:
            return None
        if kh_bishop is not None and abs(res.fs - 1.0) > UNIT_FS_TOL:  # outra raiz do equilíbrio
            no_spencer[point] = kh_bishop
            return None
        res.surface_type = surface_type
        cand = SurfaceCandidateResult(
            x0=x0, y0=y0, z0=z0, rx=surface.rx, ry=surface.ry, rz=surface.rz,
            surface_type=surface_type,
            fs=res.fs,
            converged=res.converged,
            status=res.status,
            iterations=res.iterations,
            n_active_columns=res.n_active_columns,
            total_volume=res.total_volume,
            center_length=surface.center_length,
            width=wedge_width(surface, res.columns) if cells == final_cells else None,
            nx=mesh[0],
            ny=mesh[1],
            kh_critical=kh_critical,
            kv_critical=None if kh_critical is None else load_kv,
            kh_bishop=kh_bishop,
            direction_deg=res.direction_deg,
            fs_bishop=res.fs_bishop,
            side_force_deg=res.side_force_deg,
        )
        return cand, res

    def cached(point: Point, cells: int) -> Union[Evaluation, float, None]:
        key = (point, cells)
        if key not in cache:
            cache[key] = solve(point, cells)
        return cache[key]

    def evaluate(point: Point, fine: bool) -> Optional[float]:
        found = cached(point, REFINE_CELLS if fine else SCAN_CELLS)
        return found if found is None or isinstance(found, float) else found[0].fs

    # Os mínimos locais são recalculados com malha mais fina antes da comparação final
    finals = []
    minima = _minimize(evaluate, scan, limits)
    if any(abs(_offset_from_toe(slope, config, p)) <= NEAR_TOE_RATIO * slope.height for p in minima):
        minima += _toe_to_crest(evaluate, slope, config, limits, max_divisions)
    for point in minima:
        if sliding_band(slope, _surface_at(config, y0, point), bedrock) is not None:
            point = _minimize_through_toe(evaluate, slope, config, point, scan, limits)
        if bedrock is not None or crack is not None:
            point = _minimize_simplex(evaluate, point, scan, limits)
        found = cached(_rounded(slope, config, y0, point, bedrock), final_cells)
        if found is not None and all(found is not other for other, _ in finals):  # dois refinos podem chegar à mesma superfície
            finals.append((found, point))
    if not finals:
        raise Bishop3DError(
            " ".join(_unstable_warning(len(unstable)) + _no_spencer_warning(list(no_spencer.values()), what=_objective_name(config)))
            or "Nenhuma superfície válida encontrada na faixa de busca. Amplie os limites."
        )
    finals.sort(key=lambda f: _objective_value(f[0][0]))
    found, best = finals[0]

    warnings = []
    eps = 1e-6 * slope.height
    names = ("x0", "z0", "cota mais baixa da superfície")
    for k, name in enumerate(names):
        at_min = best[k] - limits[0][k] <= eps
        at_max = limits[1][k] - best[k] <= eps
        if k == 1 and config.z0_min is None:
            at_min = False  # limite físico (cota da crista), não da faixa
        if at_min or at_max:
            side = "inferior" if at_min else "superior"
            warnings.append(
                f"O mínimo está no limite {side} da busca em {name} ({best[k]:.2f} m). "
                f"Sem esse limite, o {_objective_name(config)} pode ser menor."
            )
    if min_depth == MIN_DEPTH_RATIO * slope.height and max(c.height for c in found[1].columns) < 1.2 * min_depth:
        warnings.append(
            "O mínimo é uma ruptura superficial, limitada pela espessura mínima da busca "
            f"({MIN_DEPTH_RATIO:g}·H)."
        )

    warnings += layer_warnings(found[1].columns, soil, layers)
    warnings += surcharge_warnings(found[1].columns, surcharge)
    warnings += bedrock_warnings(found[1].columns, bedrock, method)
    warnings += crack_warnings(found[1].columns, slope, soil, layers, crack)
    warnings += _unstable_warning(len(unstable))
    warnings += _no_spencer_warning(
        list(no_spencer.values()), _objective_value(found[0]), _objective_name(config)
    )
    if spencer and not critical_kh:
        warnings += inclination_warnings(found[0].side_force_deg, found[0].fs, found[0].fs_bishop)

    if config.max_width is not None and config.flat_center and oblique and found[0].ry > found[0].rx:
        warnings.append(
            "Com sismo oblíquo ou direção calculada, a largura é obtida só alongando o elipsoide. Em rupturas "
            "de mais de 3·H, o FS pode ficar até 7% acima do publicado."
        )
    if not fixed_width:
        warnings += _width_warnings(slope, config)

    n_valid = sum(v is not None for v in cache.values())
    return GridSearchResult(
        critical=found[0],
        candidates=[f[0][0] for f in finals],
        n_total=len(cache),
        n_valid=n_valid,
        n_discarded=len(cache) - n_valid,
        critical_result=found[1],
        warnings=warnings,
        bounds={
            name: [scan[0][k], scan[1][k]] for k, name in enumerate(("x0", "z0", "z_low"))
        },
    )
