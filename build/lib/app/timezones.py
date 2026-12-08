"""Fuso horário histórico.

O IANA tzdata (via `zoneinfo` + pacote `tzdata`) traz todo o histórico do horário de verão
brasileiro, inclusive as variações por estado e o fim em 2019. O fuso vem, nesta ordem:
`tz_iana` informado → coordenadas (timezonefinder) → UF (mapa abaixo).
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from timezonefinder import TimezoneFinder

from app.models import Limitation

# Fallback quando não há coordenadas. Estados com mais de um fuso usam o da capital.
TZ_POR_UF: dict[str, str] = {
    "AC": "America/Rio_Branco",
    "AL": "America/Maceio",
    "AM": "America/Manaus",
    "AP": "America/Belem",
    "BA": "America/Bahia",
    "CE": "America/Fortaleza",
    "DF": "America/Sao_Paulo",
    "ES": "America/Sao_Paulo",
    "GO": "America/Sao_Paulo",
    "MA": "America/Fortaleza",
    "MG": "America/Sao_Paulo",
    "MS": "America/Campo_Grande",
    "MT": "America/Cuiaba",
    "PA": "America/Belem",
    "PB": "America/Fortaleza",
    "PE": "America/Recife",
    "PI": "America/Fortaleza",
    "PR": "America/Sao_Paulo",
    "RJ": "America/Sao_Paulo",
    "RN": "America/Fortaleza",
    "RO": "America/Porto_Velho",
    "RR": "America/Boa_Vista",
    "RS": "America/Sao_Paulo",
    "SC": "America/Sao_Paulo",
    "SE": "America/Maceio",
    "SP": "America/Sao_Paulo",
    "TO": "America/Araguaina",
}


class FusoInvalido(ValueError):
    pass


@lru_cache(maxsize=1)
def _finder() -> TimezoneFinder:
    return TimezoneFinder(in_memory=True)


def resolver_tz(
    lat: float | None, lon: float | None, uf: str | None, pais: str, tz_iana: str | None
) -> str:
    candidato: str | None = tz_iana
    if candidato is None and lat is not None and lon is not None:
        candidato = _finder().timezone_at(lat=lat, lng=lon)
    if candidato is None and pais.upper() == "BR" and uf:
        candidato = TZ_POR_UF.get(uf.upper())
    if candidato is None:
        raise FusoInvalido("Não foi possível determinar o fuso horário do local de nascimento.")
    try:
        ZoneInfo(candidato)
    except (ZoneInfoNotFoundError, ValueError) as e:
        raise FusoInvalido(f"Fuso horário desconhecido: {candidato}") from e
    return candidato


@dataclass
class HoraUTC:
    utc: datetime
    offset_min: int
    limitations: list[Limitation] = field(default_factory=list)


def local_para_utc(data: str, hora: str, tz: str) -> HoraUTC:
    """Converte data/hora civil local em UTC, sinalizando horas ambíguas ou inexistentes."""
    zona = ZoneInfo(tz)
    ingenua = datetime.fromisoformat(f"{data}T{hora}:00")
    cedo = ingenua.replace(tzinfo=zona, fold=0)
    tarde = ingenua.replace(tzinfo=zona, fold=1)
    limitations: list[Limitation] = []

    off_cedo = cedo.utcoffset() or timedelta(0)
    off_tarde = tarde.utcoffset() or timedelta(0)
    if off_cedo != off_tarde:
        volta = cedo.astimezone(UTC).astimezone(zona).replace(tzinfo=None)
        if volta == ingenua:
            msg = (
                "Esta hora aconteceu duas vezes no fim do horário de verão. Usamos a primeira "
                "ocorrência (ainda no horário de verão)."
            )
        else:
            msg = (
                "Esta hora não existiu no relógio oficial (início do horário de verão). Usamos o "
                "fuso anterior à mudança; confira a hora na certidão."
            )
        limitations.append(Limitation(codigo="fuso_incerto", mensagem=msg))

    return HoraUTC(
        utc=cedo.astimezone(UTC),
        offset_min=int(off_cedo.total_seconds() // 60),
        limitations=limitations,
    )
