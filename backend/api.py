"""API REST FastAPI documentada para o GeoLEM3D (Etapa 4 - com CORS)."""

from __future__ import annotations

from typing import Dict, List, Literal, Optional, Tuple

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, model_validator

from backend.geometry import drawdown_pore_pressure
from backend.models import (
    AutoSearchConfig,
    BedrockParams,
    DirectionParams,
    EllipsoidSurface,
    GridParams,
    GridSearchConfig,
    GridSearchResult,
    PlanShape,
    PorePressureParams,
    SlopeParams,
    SoilLayer,
    SoilParams,
    SphereSurface,
    SurchargeParams,
    TensionCrackParams,
)
from backend.search import auto_search_critical_surface, grid_search_critical_surface
from backend.solver import OBLIQUE_CRITICAL_KH, Bishop3DError, solve_bishop_3d, solve_bishop_3d_ellipsoid, solve_critical_kh

app = FastAPI(
    title="GeoLEM3D API",
    version="0.20.0",
    description=(
        "API REST para análise de estabilidade de taludes 3D pelos métodos de Bishop 3D "
        "Simplificado e de Spencer 3D (esfera/elipsoide, camadas horizontais ou inclinadas, topo rochoso, trinca de tração, poropressão, sismo pseudoestático, sobrecarga, Grid Search, "
        "payload didático e suporte CORS para frontend web)."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "*",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class PlanRequest(BaseModel):
    shape: Literal["corner", "arc"] = Field(..., description="Canto com dois lados retos ou arco de círculo")
    curvature: Literal["convex", "concave"] = Field("convex", description="Convexo (pilha) ou côncavo (cava)")
    angle_deg: Optional[float] = Field(
        None, ge=30, le=180, description="Ângulo do canto em planta, do maciço (convexo) ou do vazio (côncavo) [graus]"
    )
    radius: Optional[float] = Field(None, gt=0, description="Raio da crista em planta, no arco [m]")


class SlopeRequest(BaseModel):
    height: Optional[float] = Field(None, gt=0, description="Altura do talude H [m]; dispensada com profile")
    slope_angle_deg: Optional[float] = Field(
        None, gt=0, lt=90, description="Ângulo do talude beta [graus]; dispensado com profile"
    )
    x_toe: float = Field(0.0, description="Coordenada x do pé do talude [m]")
    z_base: float = Field(0.0, description="Cota z da base/patamar inferior [m]")
    profile: Optional[List[Tuple[float, float]]] = Field(
        None,
        description="Face por pontos [(x1, z1), (x2, z2), ...], que sobe ou fica horizontal no sentido +x; "
        "prevalece sobre os outros campos",
    )
    plan: Optional[PlanRequest] = Field(None, description="Canto ou arco em planta, simétrico em y = 0; omitido = reto")


class SoilRequest(BaseModel):
    cohesion: float = Field(..., ge=0, description="Coesão efetiva c' [kPa]")
    phi_deg: float = Field(..., ge=0, lt=90, description="Ângulo de atrito efetivo phi' [graus]")
    unit_weight: float = Field(..., gt=0, description="Peso específico gamma [kN/m³]")
    c_r: Optional[float] = Field(None, ge=0, description="Intercepto da envoltória não drenada R [kPa]")
    phi_r_deg: Optional[float] = Field(None, ge=0, lt=90, description="Ângulo da envoltória não drenada R [graus]")


class SoilLayerRequest(BaseModel):
    name: str = Field(..., min_length=1, description="Identificação da camada")
    z_top: Optional[float] = Field(None, description="Cota do topo, se horizontal [m]")
    top_profile: Optional[List[Tuple[float, float]]] = Field(
        None,
        description="Topo por pontos [(x1, z1), (x2, z2), ...]; prevalece sobre z_top. Com alguma camada "
        "assim, a lista deve estar na ordem de cima para baixo",
    )
    cohesion: float = Field(..., ge=0, description="Coesão efetiva c' [kPa]")
    phi_deg: float = Field(..., ge=0, lt=90, description="Ângulo de atrito efetivo phi' [graus]")
    unit_weight: float = Field(..., gt=0, description="Peso específico gamma [kN/m³]")
    c_r: Optional[float] = Field(None, ge=0, description="Intercepto da envoltória não drenada R [kPa]")
    phi_r_deg: Optional[float] = Field(None, ge=0, lt=90, description="Ângulo da envoltória não drenada R [graus]")


class BedrockRequest(BaseModel):
    z_top: Optional[float] = Field(None, description="Cota do limite inferior, se horizontal [m]")
    top_profile: Optional[List[Tuple[float, float]]] = Field(
        None, description="Limite inferior por pontos [(x1, z1), (x2, z2), ...]; prevalece sobre z_top"
    )


BEDROCK_FIELD = Field(
    None,
    description="Topo rochoso ou base de camada fraca: a superfície de ruptura não passa abaixo dele e, no corte, "
    "usa a resistência do solo logo acima",
)


class TensionCrackRequest(BaseModel):
    depth: Optional[float] = Field(
        None, gt=0, description="Profundidade a partir da crista [m]; omitida = 2c'/(gamma*raiz(Ka)) com o solo da crista"
    )
    water: float = Field(0.0, ge=0, le=1, description="Altura de água, em fração da profundidade (0 = seca, 1 = cheia)")
    gamma_water: float = Field(9.81, gt=0, description="Peso específico da água [kN/m³]")


CRACK_FIELD = Field(
    None,
    description="Trinca de tração vertical na crista: a superfície termina no fundo dela, e a água exerce empuxo na parede",
)


class PorePressureRequest(BaseModel):
    mode: Literal["none", "ru", "piezometric", "drawdown", "drawdown_staged"] = Field("none", description="Modelo de poropressão")
    ru: float = Field(0.0, ge=0.0, lt=1.0, description="Coeficiente ru constante")
    z_water: Optional[float] = Field(None, description="Cota do nível d'água [m]; nos modos de rebaixamento, o nível inicial")
    z_drawdown: Optional[float] = Field(None, description="Cota do nível d'água após o rebaixamento rápido [m]")
    water_profile: Optional[List[Tuple[float, float]]] = Field(
        None, description="Perfil piezométrico [(x1, zw1), (x2, zw2), ...]"
    )
    gamma_water: float = Field(9.81, gt=0, description="Peso específico da água [kN/m³]")


class SurchargeRequest(BaseModel):
    q: float = Field(..., ge=0, description="Sobrecarga vertical uniforme [kPa]")
    x_start: float = Field(..., description="Início da faixa carregada, na crista [m]")
    x_end: float = Field(..., description="Fim da faixa carregada [m]")
    y_center: float = Field(0.0, description="Centro da área carregada em y (só com length) [m]")
    length: Optional[float] = Field(None, gt=0, description="Comprimento em y [m]; omitido = ilimitado")


KH_FIELD = Field(0.0, ge=0, lt=1, description="Coeficiente sísmico horizontal (análise pseudoestática)")
KV_FIELD = Field(0.0, gt=-1, lt=1, description="Coeficiente sísmico vertical, positivo para baixo")
KH_ANGLE_FIELD = Field(
    0.0, ge=-90, le=90, description="Ângulo do sismo em planta, da descida do talude (-x) para +y [graus]"
)
DIRECTION_FIELD = Field(
    False, description="Calcula a direção de deslizamento também sem sismo oblíquo (ex.: carga descentrada)"
)
METHOD_FIELD = Field("bishop", description="Bishop simplificado ou Spencer (equilíbrio de forças e de momentos)")
KV_RATIO_FIELD = Field(0.0, ge=-1, le=1, description="Relação kv/kh usada no kh crítico")


class GridRequest(BaseModel):
    nx: int = Field(40, ge=2, description="Número de divisões em x")
    ny: int = Field(40, ge=2, description="Número de divisões em y")
    refine_border: bool = Field(False, description="Ativa subdivisão local nas bordas da cunha")
    refine_subdiv: int = Field(2, ge=2, description="Fator de subdivisão por eixo nas bordas")


class SurfaceRequest(BaseModel):
    type: Literal["sphere", "ellipsoid"] = Field("sphere", description="Tipo de superfície de ruptura")
    x0: float = Field(..., description="Coordenada x0 do centro [m]")
    y0: float = Field(0.0, description="Coordenada y0 do centro [m]")
    z0: float = Field(..., description="Coordenada z0 do centro [m]")
    radius: Optional[float] = Field(None, gt=0, description="Raio R [m] (para esfera)")
    rx: Optional[float] = Field(None, gt=0, description="Semieixo rx [m] (para elipsoide)")
    ry: Optional[float] = Field(None, gt=0, description="Semieixo ry [m] (para elipsoide)")
    rz: Optional[float] = Field(None, gt=0, description="Semieixo rz [m] (para elipsoide)")
    center_length: float = Field(
        0.0, ge=0, description="Trecho central de seção constante, em y, entre as duas metades do elipsoide [m]"
    )

    @model_validator(mode="after")
    def validate_dimensions(self) -> "SurfaceRequest":
        if self.type == "sphere":
            if self.radius is None:
                raise ValueError("Para surface.type='sphere', o campo 'radius' é obrigatório.")
        else:
            if self.rx is None or self.ry is None or self.rz is None:
                raise ValueError("Para surface.type='ellipsoid', os campos 'rx', 'ry' e 'rz' são obrigatórios.")
        return self


class AnalyzeRequest(BaseModel):
    slope: SlopeRequest
    soil: SoilRequest
    surface: SurfaceRequest
    grid: GridRequest = Field(default_factory=GridRequest)
    layers: Optional[List[SoilLayerRequest]] = None
    pore_pressure: Optional[PorePressureRequest] = None
    kh: float = KH_FIELD
    kv: float = KV_FIELD
    kh_angle_deg: float = KH_ANGLE_FIELD
    sliding_direction: bool = DIRECTION_FIELD
    method: Literal["bishop", "spencer"] = METHOD_FIELD
    surcharge: Optional[SurchargeRequest] = None
    bedrock: Optional[BedrockRequest] = BEDROCK_FIELD
    tension_crack: Optional[TensionCrackRequest] = CRACK_FIELD
    critical_kh: bool = Field(False, description="Calcula também o kh que leva esta superfície a FS = 1")
    kv_ratio: float = KV_RATIO_FIELD
    include_didactic: bool = Field(False, description="Retorna payload didático completo por coluna")
    fs_init: float = Field(1.0, gt=0, description="Chute inicial para o Fator de Segurança")
    tol: float = Field(1e-4, gt=0, description="Tolerância de convergência")
    max_iter: int = Field(100, ge=1, description="Número máximo de iterações")
    m_alpha_min: float = Field(1e-4, gt=0, description="Limiar mínimo aceito para m_alpha")
    damping: float = Field(1.0, gt=0, le=1.0, description="Fator de amortecimento inicial")
    auto_damping: bool = Field(True, description="Reduz damping automaticamente se houver oscilação")


class IterationOut(BaseModel):
    iteration: int
    fs_prev: float
    fs_new: float
    delta_fs: float
    resisting_sum: float = Field(..., description="Momento resistente [kN·m]")
    driving_sum: float = Field(..., description="Momento motor [kN·m]")
    min_m_alpha: float
    damping_used: float


class CriticalSeismicOut(BaseModel):
    kh: Optional[float] = Field(None, description="kh crítico; nulo se não houver")
    kv: Optional[float] = None
    kv_ratio: float
    message: Optional[str] = Field(None, description="Motivo, quando kh é nulo")
    method: str = "bishop"
    kh_bishop: Optional[float] = Field(None, description="kh crítico de Bishop da mesma superfície (só com Spencer)")
    side_force_deg: Optional[float] = Field(
        None, description="Inclinação das forças entre colunas, no método de Spencer [graus]"
    )
    warnings: List[str] = Field(default_factory=list)


class AnalyzeResponse(BaseModel):
    fs: float
    converged: bool
    status: str
    surface_type: str
    iterations: int
    total_volume: float
    total_weight: float
    n_active_columns: int
    oscillation_detected: bool
    warnings: List[str]
    history: List[IterationOut]
    didactic: Optional[dict] = None
    direction_deg: Optional[float] = Field(
        None, description="Direção de deslizamento em planta, de -x para +y, se calculada [graus]"
    )
    method: str = "bishop"
    fs_bishop: Optional[float] = Field(None, description="FS de Bishop da mesma superfície (só com Spencer)")
    side_force_deg: Optional[float] = Field(
        None, description="Inclinação das forças entre colunas, no método de Spencer [graus]"
    )
    stages: Optional[dict] = Field(None, description="FS de cada estágio (só em 'drawdown_staged')")
    tension_crack: Optional[dict] = Field(None, description="Profundidade usada e cota do fundo da trinca")
    critical_seismic: Optional[CriticalSeismicOut] = Field(None, description="Só com critical_kh")


class SearchRequest(BaseModel):
    slope: SlopeRequest
    soil: SoilRequest
    x0_values: List[float] = Field(..., min_length=1)
    y0_values: List[float] = Field(..., min_length=1)
    z0_values: List[float] = Field(..., min_length=1)
    radius_values: List[float] = Field(..., min_length=1)
    ry_ratio: float = Field(1.0, gt=0)
    rz_ratio: float = Field(1.0, gt=0)
    surface_type: Literal["sphere", "ellipsoid"] = "sphere"
    grid: GridRequest = Field(default_factory=lambda: GridRequest(nx=20, ny=20))
    layers: Optional[List[SoilLayerRequest]] = None
    pore_pressure: Optional[PorePressureRequest] = None
    kh: float = KH_FIELD
    kv: float = KV_FIELD
    kh_angle_deg: float = KH_ANGLE_FIELD
    sliding_direction: bool = DIRECTION_FIELD
    method: Literal["bishop", "spencer"] = METHOD_FIELD
    surcharge: Optional[SurchargeRequest] = None
    bedrock: Optional[BedrockRequest] = BEDROCK_FIELD
    tension_crack: Optional[TensionCrackRequest] = CRACK_FIELD
    fs_init: float = Field(1.0, gt=0)
    tol: float = Field(1e-4, gt=0)
    max_iter: int = Field(100, ge=1)


class AutoSearchOptions(BaseModel):
    surface_type: Literal["sphere", "ellipsoid"] = "sphere"
    ry_ratio: float = Field(1.0, gt=0, description="Razão ry/rx (elipsoide)")
    rz_ratio: float = Field(1.0, gt=0, description="Razão rz/rx (elipsoide)")
    try_ry_ratios: bool = Field(False, description="Testa ry/rx = 0,5, 1, 1,5, 2 e 4 e fica com o menor FS (elipsoide)")
    y0: Optional[float] = Field(None, description="Centro em y [m]; omitido = centro da sobrecarga finita, ou 0")
    x0_min: Optional[float] = Field(None, description="Limites omitidos são calculados pela geometria do talude")
    x0_max: Optional[float] = None
    z0_min: Optional[float] = None
    z0_max: Optional[float] = None
    z_low_min: Optional[float] = Field(None, description="Cota mínima da superfície (ex.: topo rochoso) [m]")
    z_low_max: Optional[float] = None
    objective: Literal["fs", "kh"] = Field("fs", description="Menor FS ou menor kh crítico (FS = 1)")
    kv_ratio: float = KV_RATIO_FIELD
    max_width: Optional[float] = Field(
        None, gt=0, description="Largura máxima da ruptura em y [m]; substitui ry_ratio"
    )
    flat_center: bool = Field(
        True, description="Com max_width, ry vai só até rx, e um trecho central completa a largura; falso = só elipsoide"
    )


class AutoSearchRequest(BaseModel):
    slope: SlopeRequest
    soil: SoilRequest
    search: AutoSearchOptions = Field(default_factory=AutoSearchOptions)
    layers: Optional[List[SoilLayerRequest]] = None
    pore_pressure: Optional[PorePressureRequest] = None
    kh: float = KH_FIELD
    kv: float = KV_FIELD
    kh_angle_deg: float = KH_ANGLE_FIELD
    sliding_direction: bool = DIRECTION_FIELD
    method: Literal["bishop", "spencer"] = METHOD_FIELD
    surcharge: Optional[SurchargeRequest] = None
    bedrock: Optional[BedrockRequest] = BEDROCK_FIELD
    tension_crack: Optional[TensionCrackRequest] = CRACK_FIELD
    fs_init: float = Field(1.0, gt=0)
    tol: float = Field(1e-4, gt=0)
    max_iter: int = Field(100, ge=1)


class SurfaceCandidateOut(BaseModel):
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
    nx: Optional[int] = None
    ny: Optional[int] = None
    kh_critical: Optional[float] = None
    kv_critical: Optional[float] = None
    kh_bishop: Optional[float] = Field(None, description="kh crítico de Bishop da mesma superfície (só com Spencer)")
    direction_deg: Optional[float] = Field(None, description="Direção de deslizamento em planta [graus]")
    fs_bishop: Optional[float] = Field(None, description="FS de Bishop da mesma superfície (só com Spencer)")
    side_force_deg: Optional[float] = Field(
        None, description="Inclinação das forças entre colunas, no método de Spencer [graus]"
    )
    center_length: float = Field(0.0, description="Trecho central de seção constante, em y [m]")
    width: Optional[float] = Field(None, description="Largura da cunha em y [m] (só na busca automática)")


class SearchResponse(BaseModel):
    critical: SurfaceCandidateOut
    n_total: int
    n_valid: int
    n_discarded: int
    candidates: List[SurfaceCandidateOut]
    warnings: List[str] = []
    bounds: Optional[Dict[str, Tuple[float, float]]] = None
    straight: Optional[SurfaceCandidateOut] = Field(
        None, description="Mínimo do talude reto de mesma seção (só com canto ou arco em planta)"
    )


def _to_domain_slope(slope: SlopeRequest) -> SlopeParams:
    data = slope.model_dump()
    if data["profile"] is not None:
        data["profile"] = tuple(data["profile"])
    try:
        if data["plan"] is not None:
            data["plan"] = PlanShape(**data["plan"])
        return SlopeParams(**data)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _to_domain_soil(soil: SoilRequest) -> SoilParams:
    try:
        return SoilParams(**soil.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _to_domain_pore_pressure(
    pp: Optional[PorePressureRequest], slope: SlopeParams
) -> Optional[PorePressureParams]:
    if pp is None:
        return None
    try:
        if pp.mode == "drawdown_staged":
            return PorePressureParams(
                mode=pp.mode, z_water=pp.z_water, z_drawdown=pp.z_drawdown, gamma_water=pp.gamma_water
            )
        if pp.mode == "drawdown":
            return drawdown_pore_pressure(slope, pp.z_water, pp.z_drawdown, pp.gamma_water)
        return PorePressureParams(
            mode=pp.mode,
            ru=pp.ru,
            z_water=pp.z_water,
            water_profile=tuple((p[0], p[1]) for p in pp.water_profile) if pp.water_profile else None,
            gamma_water=pp.gamma_water,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _to_domain_surcharge(s: Optional[SurchargeRequest]) -> Optional[SurchargeParams]:
    if s is None:
        return None
    try:
        return SurchargeParams(**s.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _to_domain_bedrock(b: Optional[BedrockRequest]) -> Optional[BedrockParams]:
    if b is None:
        return None
    try:
        return BedrockParams(b.z_top, tuple(b.top_profile) if b.top_profile is not None else None)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _to_domain_crack(c: Optional[TensionCrackRequest]) -> Optional[TensionCrackParams]:
    if c is None:
        return None
    try:
        return TensionCrackParams(**c.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _to_domain_layers(layers: Optional[List[SoilLayerRequest]]) -> Optional[List[SoilLayer]]:
    if not layers:
        return None
    try:
        return [
            SoilLayer(**{**lyr.model_dump(), "top_profile": tuple(lyr.top_profile) if lyr.top_profile is not None else None})
            for lyr in layers
        ]
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _search_response(res: GridSearchResult) -> SearchResponse:
    return SearchResponse(
        critical=SurfaceCandidateOut(**vars(res.critical)),
        n_total=res.n_total,
        n_valid=res.n_valid,
        n_discarded=res.n_discarded,
        candidates=[SurfaceCandidateOut(**vars(c)) for c in res.candidates],
        warnings=res.warnings,
        bounds=res.bounds,
        straight=SurfaceCandidateOut(**vars(res.straight)) if res.straight else None,
    )


@app.get("/health", tags=["Sistema"])
def health_check() -> dict:
    """Verifica se a API está ativa."""
    return {"status": "ok", "version": "0.20.0"}


@app.post("/analyze", response_model=AnalyzeResponse, tags=["Análise 3D"])
def analyze(req: AnalyzeRequest) -> AnalyzeResponse:
    """Executa análise de estabilidade Bishop 3D (esfera ou elipsoide)."""
    slope = _to_domain_slope(req.slope)
    soil = _to_domain_soil(req.soil)
    grid = GridParams(**req.grid.model_dump())
    direction = DirectionParams(req.kh_angle_deg, req.sliding_direction)
    layers = _to_domain_layers(req.layers)
    surcharge = _to_domain_surcharge(req.surcharge)
    bedrock = _to_domain_bedrock(req.bedrock)
    crack = _to_domain_crack(req.tension_crack)
    pp = _to_domain_pore_pressure(req.pore_pressure, slope)

    try:
        if req.surface.type == "sphere":
            sphere = SphereSurface(
                x0=req.surface.x0,
                y0=req.surface.y0,
                z0=req.surface.z0,
                radius=req.surface.radius,  # type: ignore[arg-type]
            )
            result = solve_bishop_3d(
                slope=slope,
                soil=soil,
                sphere=sphere,
                grid=grid,
                fs_init=req.fs_init,
                tol=req.tol,
                max_iter=req.max_iter,
                m_alpha_min=req.m_alpha_min,
                damping=req.damping,
                auto_damping=req.auto_damping,
                layers=layers,
                pore_pressure=pp,
                include_didactic=req.include_didactic,
                kh=req.kh,
                surcharge=surcharge,
                kv=req.kv,
                bedrock=bedrock,
                crack=crack,
                direction=direction,
                method=req.method,
            )
        else:
            ellipsoid = EllipsoidSurface(
                x0=req.surface.x0,
                y0=req.surface.y0,
                z0=req.surface.z0,
                rx=req.surface.rx,  # type: ignore[arg-type]
                ry=req.surface.ry,  # type: ignore[arg-type]
                rz=req.surface.rz,  # type: ignore[arg-type]
                center_length=req.surface.center_length,
            )
            result = solve_bishop_3d_ellipsoid(
                slope=slope,
                soil=soil,
                ellipsoid=ellipsoid,
                grid=grid,
                fs_init=req.fs_init,
                tol=req.tol,
                max_iter=req.max_iter,
                m_alpha_min=req.m_alpha_min,
                damping=req.damping,
                auto_damping=req.auto_damping,
                layers=layers,
                pore_pressure=pp,
                include_didactic=req.include_didactic,
                kh=req.kh,
                surcharge=surcharge,
                kv=req.kv,
                bedrock=bedrock,
                crack=crack,
                direction=direction,
                method=req.method,
            )
        critical = None
        if req.critical_kh:
            if direction != DirectionParams():
                raise ValueError(OBLIQUE_CRITICAL_KH)
            critical = solve_critical_kh(
                slope, soil, sphere if req.surface.type == "sphere" else ellipsoid, grid,
                layers=layers, pore_pressure=pp, surcharge=surcharge, kv_ratio=req.kv_ratio,
                bedrock=bedrock,
                crack=crack,
                method=req.method,
            )
    except (Bishop3DError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return AnalyzeResponse(
        fs=result.fs,
        converged=result.converged,
        status=result.status,
        surface_type=result.surface_type,
        iterations=result.iterations,
        total_volume=result.total_volume,
        total_weight=result.total_weight,
        n_active_columns=result.n_active_columns,
        oscillation_detected=result.oscillation_detected,
        warnings=result.warnings,
        history=[IterationOut(**vars(rec)) for rec in result.history],
        didactic=result.didactic,
        stages=result.stages,
        direction_deg=result.direction_deg,
        method=result.method,
        fs_bishop=result.fs_bishop,
        side_force_deg=result.side_force_deg,
        tension_crack=result.tension_crack,
        critical_seismic=CriticalSeismicOut(**vars(critical)) if critical else None,
    )


@app.post("/search", response_model=SearchResponse, tags=["Busca Crítica"])
def search(req: SearchRequest) -> SearchResponse:
    """Executa Grid Search para encontrar a superfície de ruptura crítica."""
    slope = _to_domain_slope(req.slope)
    soil = _to_domain_soil(req.soil)
    grid = GridParams(**req.grid.model_dump())
    direction = DirectionParams(req.kh_angle_deg, req.sliding_direction)
    layers = _to_domain_layers(req.layers)
    surcharge = _to_domain_surcharge(req.surcharge)
    bedrock = _to_domain_bedrock(req.bedrock)
    crack = _to_domain_crack(req.tension_crack)
    pp = _to_domain_pore_pressure(req.pore_pressure, slope)
    config = GridSearchConfig(
        x0_values=tuple(req.x0_values),
        y0_values=tuple(req.y0_values),
        z0_values=tuple(req.z0_values),
        radius_values=tuple(req.radius_values),
        ry_ratio=req.ry_ratio,
        rz_ratio=req.rz_ratio,
        surface_type=req.surface_type,
    )
    try:
        res = grid_search_critical_surface(
            slope=slope,
            soil=soil,
            config=config,
            grid=grid,
            layers=layers,
            pore_pressure=pp,
            fs_init=req.fs_init,
            tol=req.tol,
            max_iter=req.max_iter,
            kh=req.kh,
            surcharge=surcharge,
            kv=req.kv,
            bedrock=bedrock,
            crack=crack,
            direction=direction,
            method=req.method,
        )
    except (Bishop3DError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return _search_response(res)


@app.post("/search/auto", response_model=SearchResponse, tags=["Busca Crítica"])
def search_auto(req: AutoSearchRequest) -> SearchResponse:
    """Busca a superfície crítica com faixa proporcional ao talude e refino local."""
    slope = _to_domain_slope(req.slope)
    try:
        res = auto_search_critical_surface(
            slope=slope,
            soil=_to_domain_soil(req.soil),
            config=AutoSearchConfig(**req.search.model_dump()),
            layers=_to_domain_layers(req.layers),
            pore_pressure=_to_domain_pore_pressure(req.pore_pressure, slope),
            fs_init=req.fs_init,
            tol=req.tol,
            max_iter=req.max_iter,
            kh=req.kh,
            surcharge=_to_domain_surcharge(req.surcharge),
            kv=req.kv,
            bedrock=_to_domain_bedrock(req.bedrock),
            crack=_to_domain_crack(req.tension_crack),
            direction=DirectionParams(req.kh_angle_deg, req.sliding_direction),
            method=req.method,
        )
    except (Bishop3DError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _search_response(res)
