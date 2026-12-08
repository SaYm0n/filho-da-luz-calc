"""Contrato HTTP do serviço (JSON de entrada e saída)."""

from typing import Literal

from pydantic import BaseModel, Field

from app.constants import Ponto, Signo, TipoAspecto

DATA_RE = r"^\d{4}-\d{2}-\d{2}$"
HORA_RE = r"^([01]\d|2[0-3]):[0-5]\d$"


class BirthInput(BaseModel):
    nome: str = Field(min_length=1, max_length=120)
    data: str = Field(pattern=DATA_RE)
    # Opcional no schema só para respondermos o 422 próprio de retificação (regra 5).
    hora: str | None = None
    cidade: str = Field(min_length=1)
    uf: str | None = Field(default=None, min_length=2, max_length=2)
    pais: str = Field(default="BR", min_length=2, max_length=2)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    tz_iana: str | None = None


class ResolvedInput(BaseModel):
    nome: str
    data: str
    hora: str
    cidade: str
    uf: str | None
    pais: str
    lat: float
    lon: float
    tz_iana: str


class Position(BaseModel):
    ponto: Ponto
    longitude: float
    latitude: float
    signo: Signo
    grau: float
    casa: int | None
    retrogrado: bool
    velocidade: float


class Cusp(BaseModel):
    casa: int
    longitude: float
    signo: Signo
    grau: float


class Aspect(BaseModel):
    a: Ponto
    b: Ponto
    tipo: TipoAspecto
    orbe: float
    aplicativo: bool


class HouseRuler(BaseModel):
    casa: int
    signo: Signo
    regente: Ponto


class Rulers(BaseModel):
    regente_mapa: Ponto
    casas: list[HouseRuler]


class Elementos(BaseModel):
    fogo: float
    terra: float
    ar: float
    agua: float


class Modalidades(BaseModel):
    cardinal: float
    fixo: float
    mutavel: float


class Distribution(BaseModel):
    elementos: Elementos
    modalidades: Modalidades


LimitationCode = Literal[
    "coordenadas_aproximadas",
    "fuso_incerto",
    "hora_arredondada",
    "latitude_alta_casas_distorcidas",
]


class Limitation(BaseModel):
    codigo: LimitationCode
    mensagem: str


class ChartResponse(BaseModel):
    input: ResolvedInput
    utc: str
    utc_offset_min: int
    julian_day: float
    house_system: Literal["placidus"] = "placidus"
    zodiac: Literal["tropical"] = "tropical"
    positions: list[Position]
    cusps: list[Cusp]
    aspects: list[Aspect]
    rulers: Rulers
    distribution: Distribution
    limitations: list[Limitation]
    swisseph_version: str
    chart_hash: str


class SynastryRequest(BaseModel):
    a: BirthInput
    b: BirthInput


class SynastryResponse(BaseModel):
    a: ChartResponse
    b: ChartResponse
    # Aspectos cruzados: `a` é ponto do mapa A, `b` é ponto do mapa B.
    aspects: list[Aspect]


class TransitsRequest(BaseModel):
    natal: BirthInput
    inicio: str = Field(pattern=DATA_RE)
    fim: str = Field(pattern=DATA_RE)


class TransitEvent(BaseModel):
    transitante: Ponto
    natal: Ponto
    tipo: TipoAspecto
    exato_em: str
    inicio: str
    fim: str


class TransitsResponse(BaseModel):
    eventos: list[TransitEvent]


Objetivo = Literal["casamento", "negocio", "mudanca", "contrato", "viagem", "outro"]


class ElectiveRequest(BaseModel):
    natal: BirthInput
    inicio: str = Field(pattern=DATA_RE)
    fim: str = Field(pattern=DATA_RE)
    objetivo: Objetivo
    cidade: str = Field(min_length=1)
    uf: str | None = Field(default=None, min_length=2, max_length=2)
    pais: str = Field(default="BR", min_length=2, max_length=2)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    tz_iana: str | None = None


class ElectiveDate(BaseModel):
    data: str
    hora_inicio: str
    hora_fim: str
    score: float
    motivos: list[str]


class ElectiveResponse(BaseModel):
    datas: list[ElectiveDate]


class MissingTimeError(BaseModel):
    erro: Literal["hora_obrigatoria"] = "hora_obrigatoria"
    mensagem: str
    retificacao: list[Literal["certidao", "perguntar_mae", "retificacao_assistida"]]
