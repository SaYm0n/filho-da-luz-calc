"""calc-service: única fonte de verdade para posições, casas, aspectos e regentes.

Copyright (C) 2026 Filho da Luz. Licenciado sob a GNU AGPL v3 ou posterior (ver LICENSE).
Usa o Swiss Ephemeris (Astrodienst AG) sob a AGPL. Código-fonte: GET /source.

Roda só na rede interna do Docker Compose, sem porta pública. Toda rota além de
/health exige o cabeçalho X-Internal-Token.
"""

import hmac
import json
import logging
import sys
import time
from collections.abc import Awaitable, Callable
from functools import lru_cache
from typing import Any

from fastapi import Depends, FastAPI, Request, Response
from fastapi.responses import JSONResponse

from app.elective import escolher_datas
from app.ephemeris import calcular_aspectos, swisseph_version
from app.geocoding import Geocoder, LocalNaoEncontrado
from app.models import (
    BirthInput,
    ChartResponse,
    ElectiveRequest,
    ElectiveResponse,
    MissingTimeError,
    SynastryRequest,
    SynastryResponse,
    TransitsRequest,
    TransitsResponse,
)
from app.service import EntradaInvalida, HoraAusente, mapa_natal, resolver_local
from app.settings import Settings
from app.timezones import FusoInvalido
from app.transits import calcular_transitos


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        base: dict[str, Any] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname.lower(),
            "service": "calc",
            "msg": record.getMessage(),
        }
        extra = getattr(record, "extra", None)
        if isinstance(extra, dict):
            base.update(extra)
        return json.dumps(base, ensure_ascii=False)


_handler = logging.StreamHandler(sys.stdout)
_handler.setFormatter(JsonFormatter())
logger = logging.getLogger("calc")
logger.addHandler(_handler)
logger.setLevel(logging.INFO)
logger.propagate = False

app = FastAPI(title="Filho da Luz — calc-service", version="1.0.0", docs_url=None, redoc_url=None)


ROTAS_PUBLICAS = {"/health", "/source"}


@lru_cache
def get_settings() -> Settings:
    return Settings()


@lru_cache
def get_geocoder() -> Geocoder:
    s = get_settings()
    return Geocoder(s.opencage_api_key, s.nominatim_user_agent)


@app.middleware("http")
async def exigir_token_interno(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    inicio = time.perf_counter()
    if request.url.path not in ROTAS_PUBLICAS:
        recebido = request.headers.get("x-internal-token", "")
        esperado = get_settings().calc_service_token
        if not hmac.compare_digest(recebido.encode(), esperado.encode()):
            return JSONResponse({"erro": "nao_autorizado"}, status_code=401)
    resposta = await call_next(request)
    if request.url.path not in ROTAS_PUBLICAS:
        logger.info(
            "requisicao",
            extra={
                "extra": {
                    "path": request.url.path,
                    "status": resposta.status_code,
                    "ms": round((time.perf_counter() - inicio) * 1000, 1),
                }
            },
        )
    return resposta


@app.exception_handler(HoraAusente)
async def _hora_ausente(_: Request, __: HoraAusente) -> JSONResponse:
    corpo = MissingTimeError(
        mensagem=(
            "A hora de nascimento é necessária para calcular Ascendente e casas. "
            "Você pode consultar a certidão, perguntar a quem estava presente ou fazer a "
            "retificação assistida."
        ),
        retificacao=["certidao", "perguntar_mae", "retificacao_assistida"],
    )
    return JSONResponse(corpo.model_dump(), status_code=422)


@app.exception_handler(EntradaInvalida)
async def _entrada_invalida(_: Request, e: EntradaInvalida) -> JSONResponse:
    return JSONResponse({"erro": e.erro, "mensagem": e.mensagem}, status_code=422)


@app.exception_handler(LocalNaoEncontrado)
async def _local(_: Request, e: LocalNaoEncontrado) -> JSONResponse:
    return JSONResponse({"erro": "local_nao_encontrado", "mensagem": str(e)}, status_code=422)


@app.exception_handler(FusoInvalido)
async def _fuso(_: Request, e: FusoInvalido) -> JSONResponse:
    return JSONResponse({"erro": "fuso_invalido", "mensagem": str(e)}, status_code=422)


@app.exception_handler(ValueError)
async def _valor(_: Request, e: ValueError) -> JSONResponse:
    return JSONResponse({"erro": "parametro_invalido", "mensagem": str(e)}, status_code=422)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "calc", "swisseph": swisseph_version()}


@app.get("/source")
def source() -> dict[str, str]:
    """Oferta de código-fonte exigida pela AGPL §13."""
    s = get_settings()
    return {
        "licenca": "AGPL-3.0-or-later",
        "repositorio": s.calc_source_repo_url,
        "commit": s.git_commit,
        "swisseph": swisseph_version(),
    }


@app.post("/chart", response_model=ChartResponse)
def chart(body: BirthInput, geocoder: Geocoder = Depends(get_geocoder)) -> ChartResponse:
    return mapa_natal(geocoder, body)


@app.post("/synastry", response_model=SynastryResponse)
def synastry(body: SynastryRequest, geocoder: Geocoder = Depends(get_geocoder)) -> SynastryResponse:
    a = mapa_natal(geocoder, body.a)
    b = mapa_natal(geocoder, body.b)
    cruzados = calcular_aspectos(
        {p.ponto: p for p in a.positions}, {p.ponto: p for p in b.positions}
    )
    return SynastryResponse(a=a, b=b, aspects=cruzados)


@app.post("/transits", response_model=TransitsResponse)
def transits(body: TransitsRequest, geocoder: Geocoder = Depends(get_geocoder)) -> TransitsResponse:
    natal = mapa_natal(geocoder, body.natal)
    return TransitsResponse(eventos=calcular_transitos(natal, body.inicio, body.fim))


@app.post("/elective", response_model=ElectiveResponse)
def elective(body: ElectiveRequest, geocoder: Geocoder = Depends(get_geocoder)) -> ElectiveResponse:
    natal = mapa_natal(geocoder, body.natal)
    local = resolver_local(
        geocoder, body.cidade, body.uf, body.pais, body.lat, body.lon, body.tz_iana
    )
    datas = escolher_datas(
        natal, body.inicio, body.fim, body.objetivo, local.lat, local.lon, local.tz_iana
    )
    return ElectiveResponse(datas=datas)
