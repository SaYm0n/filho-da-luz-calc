"""Geocoding: OpenCage com fallback para Nominatim (OpenStreetMap)."""

from dataclasses import dataclass
from typing import Any

import httpx

# Tipos de resultado que representam a própria cidade. Fora disso (estado, região,
# país) a coordenada é aproximada e entra em `limitations`.
TIPOS_LOCALIDADE = {
    "city",
    "town",
    "village",
    "municipality",
    "hamlet",
    "suburb",
    "neighbourhood",
    "quarter",
    "city_district",
    "borough",
    "locality",
}


@dataclass(frozen=True)
class GeoResult:
    lat: float
    lon: float
    aproximado: bool
    fonte: str
    tz_iana: str | None = None


UF_NOME = {
    "AC": "Acre",
    "AL": "Alagoas",
    "AM": "Amazonas",
    "AP": "Amapá",
    "BA": "Bahia",
    "CE": "Ceará",
    "DF": "Distrito Federal",
    "ES": "Espírito Santo",
    "GO": "Goiás",
    "MA": "Maranhão",
    "MG": "Minas Gerais",
    "MS": "Mato Grosso do Sul",
    "MT": "Mato Grosso",
    "PA": "Pará",
    "PB": "Paraíba",
    "PE": "Pernambuco",
    "PI": "Piauí",
    "PR": "Paraná",
    "RJ": "Rio de Janeiro",
    "RN": "Rio Grande do Norte",
    "RO": "Rondônia",
    "RR": "Roraima",
    "RS": "Rio Grande do Sul",
    "SC": "Santa Catarina",
    "SE": "Sergipe",
    "SP": "São Paulo",
    "TO": "Tocantins",
}


class LocalNaoEncontrado(LookupError):
    pass


class Geocoder:
    def __init__(
        self,
        opencage_key: str,
        nominatim_user_agent: str,
        client: httpx.Client | None = None,
    ) -> None:
        self._key = opencage_key
        self._ua = nominatim_user_agent
        self._client = client or httpx.Client(timeout=8.0)
        self._cache: dict[tuple[str, str, str], GeoResult] = {}

    def geocode(self, cidade: str, uf: str | None, pais: str) -> GeoResult:
        chave = (cidade.strip().lower(), (uf or "").strip().upper(), pais.strip().upper())
        if chave in self._cache:
            return self._cache[chave]
        resultado = None
        if self._key:
            try:
                resultado = self._opencage(cidade, uf, pais)
            except httpx.HTTPError:
                resultado = None
        if resultado is None:
            try:
                resultado = self._nominatim(cidade, uf, pais)
            except httpx.HTTPError as e:
                raise LocalNaoEncontrado("Serviço de geocoding indisponível.") from e
        if resultado is None:
            raise LocalNaoEncontrado(f"Não encontramos a cidade {cidade}.")
        self._cache[chave] = resultado
        return resultado

    def _opencage(self, cidade: str, uf: str | None, pais: str) -> GeoResult | None:
        estado = UF_NOME.get(uf.upper(), uf) if uf and pais.upper() == "BR" else uf
        q = ", ".join(p for p in (cidade, estado, pais) if p)
        r = self._client.get(
            "https://api.opencagedata.com/geocode/v1/json",
            params={
                "q": q,
                "key": self._key,
                "countrycode": pais.lower(),
                "language": "pt",
                "limit": 1,
            },
        )
        r.raise_for_status()
        resultados: list[dict[str, Any]] = r.json().get("results", [])
        if not resultados:
            return None
        top = resultados[0]
        tipo = top.get("components", {}).get("_type", "")
        tz = top.get("annotations", {}).get("timezone", {}).get("name")
        return GeoResult(
            lat=float(top["geometry"]["lat"]),
            lon=float(top["geometry"]["lng"]),
            aproximado=tipo not in TIPOS_LOCALIDADE,
            fonte="opencage",
            tz_iana=tz,
        )

    def _nominatim(self, cidade: str, uf: str | None, pais: str) -> GeoResult | None:
        params: dict[str, str | int] = {
            "city": cidade,
            "countrycodes": pais.lower(),
            "format": "jsonv2",
            "limit": 1,
            "accept-language": "pt-BR",
        }
        if uf:
            params["state"] = UF_NOME.get(uf.upper(), uf) if pais.upper() == "BR" else uf
        r = self._client.get(
            "https://nominatim.openstreetmap.org/search",
            params=params,
            headers={"User-Agent": self._ua},
        )
        r.raise_for_status()
        resultados: list[dict[str, Any]] = r.json()
        if not resultados:
            return None
        top = resultados[0]
        tipo = top.get("addresstype") or top.get("type", "")
        return GeoResult(
            lat=float(top["lat"]),
            lon=float(top["lon"]),
            aproximado=tipo not in TIPOS_LOCALIDADE,
            fonte="nominatim",
        )
