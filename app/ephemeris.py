"""Cálculo do mapa: tropical, Placidus, geocêntrico aparente (padrão do Swiss Ephemeris)."""

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Final

import swisseph3 as swe

from app.constants import (
    ANGULO,
    CORPOS,
    LATITUDE_LIMITE_PLACIDUS,
    ORBE,
    PLANETAS,
    REGENTE,
    RULES_VERSION,
    Ponto,
    TipoAspecto,
    distancia_angular,
    elemento_de,
    grau_no_signo,
    modalidade_de,
    normalizar,
    signo_de,
)
from app.models import (
    Aspect,
    ChartResponse,
    Cusp,
    Distribution,
    Elementos,
    HouseRuler,
    Limitation,
    Modalidades,
    Position,
    ResolvedInput,
    Rulers,
)

# Swiss Ephemeris 3 traz as efemérides embutidas (sem arquivos .se1); a velocidade serve
# para retrogradação e aspecto aplicativo.
FLAGS: Final = swe.FLG_SWIEPH | swe.FLG_SPEED

# Pontos que entram nos aspectos (Lilith e nodo ficam de fora, como é usual).
PONTOS_ASPECTO: Final[tuple[Ponto, ...]] = (
    *PLANETAS,
    "quiron",
    "ascendente",
    "meio_do_ceu",
)


def swisseph_version() -> str:
    return str(swe.version)


def julian_day(utc: datetime) -> float:
    horas = utc.hour + utc.minute / 60 + utc.second / 3600 + utc.microsecond / 3.6e9
    jd: float = swe.julday(utc.year, utc.month, utc.day, horas, swe.GREG_CAL)
    return jd


@dataclass(frozen=True)
class Corpo:
    longitude: float
    latitude: float
    velocidade: float


def calcular_corpo(jd: float, ponto: Ponto) -> Corpo:
    resultado, flag_retorno = swe.calc_ut(jd, CORPOS[ponto], FLAGS)
    if not flag_retorno & swe.FLG_SPEED:
        raise RuntimeError(f"Swiss Ephemeris não devolveu a velocidade de {ponto}")
    return Corpo(normalizar(resultado[0]), resultado[1], resultado[3])


def calcular_casas(jd: float, lat: float, lon: float) -> tuple[list[float], float, float, bool]:
    """Retorna (12 cúspides, ascendente, meio do céu, distorcido)."""
    distorcido = abs(lat) >= LATITUDE_LIMITE_PLACIDUS
    sistema = b"O" if distorcido else b"P"  # Porphyry quando Placidus não é definido
    cusps, ascmc = swe.houses_ex(jd, lat, lon, sistema)
    # Swiss Ephemeris 3 devolve 13 posições no estilo C (índice 0 vazio).
    doze = cusps[1:13] if len(cusps) == 13 else cusps[:12]
    if len(doze) != 12:
        raise RuntimeError(f"houses_ex devolveu {len(cusps)} cúspides")
    return (
        [normalizar(c) for c in doze],
        normalizar(ascmc[0]),
        normalizar(ascmc[1]),
        distorcido,
    )


def casa_de(lon: float, cusps: list[float]) -> int:
    for i in range(12):
        inicio = cusps[i]
        fim = cusps[(i + 1) % 12]
        largura = (fim - inicio) % 360.0
        if (lon - inicio) % 360.0 < largura:
            return i + 1
    return 12  # inalcançável com cúspides válidas


def _aspecto_entre(lon_a: float, lon_b: float) -> tuple[TipoAspecto, float] | None:
    dist = distancia_angular(lon_a, lon_b)
    melhor: tuple[TipoAspecto, float] | None = None
    for tipo, angulo in ANGULO.items():
        orbe = abs(dist - angulo)
        if orbe <= ORBE[tipo] and (melhor is None or orbe < melhor[1]):
            melhor = (tipo, orbe)
    return melhor


def _aplicativo(lon_a: float, vel_a: float, lon_b: float, vel_b: float, angulo: float) -> bool:
    """Aplicativo se a orbe diminui nas próximas horas."""
    dt = 1 / 24
    agora = abs(distancia_angular(lon_a, lon_b) - angulo)
    depois = abs(distancia_angular(lon_a + vel_a * dt, lon_b + vel_b * dt) - angulo)
    return depois < agora


def calcular_aspectos(
    pos_a: dict[Ponto, Position], pos_b: dict[Ponto, Position] | None = None
) -> list[Aspect]:
    """Aspectos internos (pos_b ausente) ou cruzados entre dois mapas (sinastria)."""
    aspectos: list[Aspect] = []
    cruzado = pos_b is not None
    destino = pos_b if pos_b is not None else pos_a
    pontos = [p for p in PONTOS_ASPECTO if p in pos_a]
    for i, pa in enumerate(pontos):
        candidatos = [p for p in PONTOS_ASPECTO if p in destino]
        if not cruzado:
            candidatos = pontos[i + 1 :]
        for pb in candidatos:
            if not cruzado and {pa, pb} == {"ascendente", "meio_do_ceu"}:
                continue
            a, b = pos_a[pa], destino[pb]
            achado = _aspecto_entre(a.longitude, b.longitude)
            if achado is None:
                continue
            tipo, orbe = achado
            aspectos.append(
                Aspect(
                    a=pa,
                    b=pb,
                    tipo=tipo,
                    orbe=round(orbe, 4),
                    aplicativo=_aplicativo(
                        a.longitude, a.velocidade, b.longitude, b.velocidade, ANGULO[tipo]
                    ),
                )
            )
    aspectos.sort(key=lambda x: x.orbe)
    return aspectos


def _distribuicao(posicoes: dict[Ponto, Position]) -> Distribution:
    """Contagem simples: 10 planetas + Ascendente, peso 1 cada."""
    elementos = {"fogo": 0.0, "terra": 0.0, "ar": 0.0, "agua": 0.0}
    modalidades = {"cardinal": 0.0, "fixo": 0.0, "mutavel": 0.0}
    for ponto in (*PLANETAS, "ascendente"):
        signo = posicoes[ponto].signo
        elementos[elemento_de(signo)] += 1
        modalidades[modalidade_de(signo)] += 1
    return Distribution(elementos=Elementos(**elementos), modalidades=Modalidades(**modalidades))


def chart_hash(entrada: ResolvedInput, utc: datetime) -> str:
    canonico = {
        "utc": utc.strftime("%Y-%m-%dT%H:%M"),
        "lat": round(entrada.lat, 4),
        "lon": round(entrada.lon, 4),
        "house_system": "placidus",
        "zodiac": "tropical",
        "rules": RULES_VERSION,
        "swisseph": swisseph_version(),
    }
    return hashlib.sha256(json.dumps(canonico, sort_keys=True).encode()).hexdigest()


def _posicao(ponto: Ponto, corpo: Corpo, casa: int | None) -> Position:
    return Position(
        ponto=ponto,
        longitude=round(corpo.longitude, 6),
        latitude=round(corpo.latitude, 6),
        signo=signo_de(corpo.longitude),
        grau=round(grau_no_signo(corpo.longitude), 6),
        casa=casa,
        retrogrado=corpo.velocidade < 0,
        velocidade=round(corpo.velocidade, 6),
    )


def calcular_mapa(
    entrada: ResolvedInput,
    utc: datetime,
    offset_min: int,
    limitations: list[Limitation],
) -> ChartResponse:
    jd = julian_day(utc)
    cusps, asc, mc, distorcido = calcular_casas(jd, entrada.lat, entrada.lon)
    limitacoes = list(limitations)
    if distorcido:
        limitacoes.append(
            Limitation(
                codigo="latitude_alta_casas_distorcidas",
                mensagem=(
                    "Acima de 66° de latitude o sistema Placidus não é definido. As casas foram "
                    "calculadas por Porfírio e devem ser lidas com cautela."
                ),
            )
        )

    posicoes: dict[Ponto, Position] = {}
    for ponto in CORPOS:
        corpo = calcular_corpo(jd, ponto)
        posicoes[ponto] = _posicao(ponto, corpo, casa_de(corpo.longitude, cusps))

    # Velocidade dos ângulos por diferença finita (usada só no aspecto aplicativo).
    jd2 = jd + 1 / 1440
    _, asc2, mc2, _ = calcular_casas(jd2, entrada.lat, entrada.lon)
    vel_asc = ((asc2 - asc + 180) % 360 - 180) * 1440
    vel_mc = ((mc2 - mc + 180) % 360 - 180) * 1440
    posicoes["ascendente"] = _posicao("ascendente", Corpo(asc, 0.0, vel_asc), 1)
    posicoes["meio_do_ceu"] = _posicao("meio_do_ceu", Corpo(mc, 0.0, vel_mc), 10)
    # Ascendente e MC não "retrogradam"; o campo existe só para manter o formato.
    posicoes["ascendente"].retrogrado = False
    posicoes["meio_do_ceu"].retrogrado = False

    lista_cusps = [
        Cusp(casa=i + 1, longitude=round(c, 6), signo=signo_de(c), grau=round(grau_no_signo(c), 6))
        for i, c in enumerate(cusps)
    ]
    signo_asc = posicoes["ascendente"].signo
    rulers = Rulers(
        regente_mapa=REGENTE[signo_asc],
        casas=[
            HouseRuler(casa=c.casa, signo=c.signo, regente=REGENTE[c.signo]) for c in lista_cusps
        ],
    )

    return ChartResponse(
        input=entrada,
        utc=utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        utc_offset_min=offset_min,
        julian_day=round(jd, 8),
        positions=list(posicoes.values()),
        cusps=lista_cusps,
        aspects=calcular_aspectos(posicoes),
        rulers=rulers,
        distribution=_distribuicao(posicoes),
        limitations=limitacoes,
        swisseph_version=swisseph_version(),
        chart_hash=chart_hash(entrada, utc),
    )
