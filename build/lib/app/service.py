"""Resolve a entrada (validação, geocoding, fuso) e monta o mapa."""

from dataclasses import dataclass
from datetime import date

from app.constants import ANO_MAX, ANO_MIN
from app.ephemeris import calcular_mapa
from app.geocoding import Geocoder
from app.models import BirthInput, ChartResponse, Limitation, ResolvedInput
from app.timezones import HoraUTC, local_para_utc, resolver_tz


class HoraAusente(ValueError):
    pass


class EntradaInvalida(ValueError):
    def __init__(self, erro: str, mensagem: str) -> None:
        super().__init__(mensagem)
        self.erro = erro
        self.mensagem = mensagem


@dataclass
class Local:
    lat: float
    lon: float
    tz_iana: str
    limitations: list[Limitation]


def resolver_local(
    geocoder: Geocoder,
    cidade: str,
    uf: str | None,
    pais: str,
    lat: float | None,
    lon: float | None,
    tz_iana: str | None,
) -> Local:
    limitations: list[Limitation] = []
    tz_hint = tz_iana
    if lat is None or lon is None:
        geo = geocoder.geocode(cidade, uf, pais)
        lat, lon = geo.lat, geo.lon
        tz_hint = tz_hint or geo.tz_iana
        if geo.aproximado:
            limitations.append(
                Limitation(
                    codigo="coordenadas_aproximadas",
                    mensagem=(
                        f"Não localizamos {cidade} com precisão; usamos uma coordenada aproximada "
                        "da região. Casas e Ascendente podem variar."
                    ),
                )
            )
    tz = resolver_tz(lat, lon, uf, pais, tz_hint)
    return Local(lat=lat, lon=lon, tz_iana=tz, limitations=limitations)


def validar_data(data: str) -> None:
    try:
        d = date.fromisoformat(data)
    except ValueError as e:
        raise EntradaInvalida("data_invalida", "Data de nascimento inválida.") from e
    if not ANO_MIN <= d.year <= ANO_MAX:
        raise EntradaInvalida(
            "fora_da_faixa", f"Calculamos mapas de nascimentos entre {ANO_MIN} e {ANO_MAX}."
        )


def resolver_nascimento(geocoder: Geocoder, b: BirthInput) -> tuple[ResolvedInput, HoraUTC]:
    if not b.hora:
        raise HoraAusente
    validar_data(b.data)
    local = resolver_local(geocoder, b.cidade, b.uf, b.pais, b.lat, b.lon, b.tz_iana)
    hora = local_para_utc(b.data, b.hora, local.tz_iana)
    hora.limitations = local.limitations + hora.limitations
    entrada = ResolvedInput(
        nome=b.nome,
        data=b.data,
        hora=b.hora,
        cidade=b.cidade,
        uf=b.uf,
        pais=b.pais,
        lat=local.lat,
        lon=local.lon,
        tz_iana=local.tz_iana,
    )
    return entrada, hora


def mapa_natal(geocoder: Geocoder, b: BirthInput) -> ChartResponse:
    entrada, hora = resolver_nascimento(geocoder, b)
    return calcular_mapa(entrada, hora.utc, hora.offset_min, hora.limitations)
