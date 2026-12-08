"""Trânsitos: aspectos exatos de planetas em trânsito sobre pontos natais."""

from datetime import UTC, datetime, timedelta
from typing import Final

from app.constants import ANGULO, Ponto, TipoAspecto, distancia_angular
from app.ephemeris import calcular_corpo, julian_day
from app.models import ChartResponse, TransitEvent

TRANSITANTES: Final[tuple[Ponto, ...]] = (
    "sol",
    "mercurio",
    "venus",
    "marte",
    "jupiter",
    "saturno",
    "urano",
    "netuno",
    "plutao",
)
NATAIS: Final[tuple[Ponto, ...]] = (
    "sol",
    "lua",
    "mercurio",
    "venus",
    "marte",
    "jupiter",
    "saturno",
    "ascendente",
    "meio_do_ceu",
)
ASPECTOS_TRANSITO: Final[tuple[TipoAspecto, ...]] = (
    "conjuncao",
    "oposicao",
    "trigono",
    "quadratura",
    "sextil",
)
# Janela de influência de um trânsito (entrada e saída da orbe).
ORBE_TRANSITO: Final = 1.0
MAX_DIAS: Final = 400


def _desvio(lon_t: float, lon_n: float, angulo: float) -> float:
    """Desvio com sinal em relação ao aspecto exato, contínuo enquanto o planeta anda."""
    d = (lon_t - lon_n) % 360.0  # 0..360
    candidatos = [d - angulo, d - (360.0 - angulo)]
    return min(candidatos, key=abs)


def _jd_para_iso(jd0: float, inicio: datetime, jd: float) -> str:
    return (inicio + timedelta(days=jd - jd0)).strftime("%Y-%m-%dT%H:%MZ")


def calcular_transitos(natal: ChartResponse, inicio: str, fim: str) -> list[TransitEvent]:
    t0 = datetime.fromisoformat(inicio).replace(tzinfo=UTC)
    t1 = datetime.fromisoformat(fim).replace(tzinfo=UTC) + timedelta(days=1)
    dias = (t1 - t0).days
    if dias <= 0 or dias > MAX_DIAS:
        raise ValueError(f"O período deve ter entre 1 e {MAX_DIAS} dias.")
    jd0 = julian_day(t0)
    natais = {p.ponto: p.longitude for p in natal.positions if p.ponto in NATAIS}

    # Amostragem diária e bisseção no cruzamento do zero.
    amostras: dict[Ponto, list[float]] = {
        p: [calcular_corpo(jd0 + i, p).longitude for i in range(dias + 1)] for p in TRANSITANTES
    }
    eventos: list[TransitEvent] = []
    for pt in TRANSITANTES:
        lons = amostras[pt]
        for pn, lon_n in natais.items():
            for tipo in ASPECTOS_TRANSITO:
                ang = ANGULO[tipo]
                for i in range(dias):
                    d0 = _desvio(lons[i], lon_n, ang)
                    d1 = _desvio(lons[i + 1], lon_n, ang)
                    if abs(d0) > 10 or abs(d1) > 10 or d0 == d1:
                        continue
                    if d0 == 0 or (d0 < 0) != (d1 < 0):
                        exato = _bissecao(pt, lon_n, ang, jd0 + i, jd0 + i + 1)
                        janela = _janela(pt, lon_n, ang, exato)
                        eventos.append(
                            TransitEvent(
                                transitante=pt,
                                natal=pn,
                                tipo=tipo,
                                exato_em=_jd_para_iso(jd0, t0, exato),
                                inicio=_jd_para_iso(jd0, t0, janela[0]),
                                fim=_jd_para_iso(jd0, t0, janela[1]),
                            )
                        )
    eventos.sort(key=lambda e: e.exato_em)
    return eventos


def _bissecao(pt: Ponto, lon_n: float, ang: float, a: float, b: float) -> float:
    da = _desvio(calcular_corpo(a, pt).longitude, lon_n, ang)
    for _ in range(30):
        m = (a + b) / 2
        dm = _desvio(calcular_corpo(m, pt).longitude, lon_n, ang)
        if (dm < 0) == (da < 0):
            a, da = m, dm
        else:
            b = m
    return (a + b) / 2


def _janela(pt: Ponto, lon_n: float, ang: float, exato: float) -> tuple[float, float]:
    """Procura, em passos de 1 dia (máx. 365), quando o trânsito entra e sai da orbe."""

    def dentro(jd: float) -> bool:
        lon = calcular_corpo(jd, pt).longitude
        return abs(distancia_angular(lon, lon_n) - ang) <= ORBE_TRANSITO

    inicio = exato
    while exato - inicio < 365 and dentro(inicio - 1):
        inicio -= 1
    fim = exato
    while fim - exato < 365 and dentro(fim + 1):
        fim += 1
    return inicio, fim
