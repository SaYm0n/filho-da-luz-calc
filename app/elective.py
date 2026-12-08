"""Escolha de data (astrologia eletiva) com regras simples e determinísticas.

Para cada dia do período e cada hora cheia entre 07h e 21h no local do evento,
pontua o céu daquele momento e os trânsitos sobre o mapa natal. Devolve os 3 melhores
dias com a janela de horas de maior pontuação e os motivos em português.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Final

from app.constants import ANGULO, Ponto, TipoAspecto, distancia_angular
from app.ephemeris import calcular_casas, calcular_corpo, julian_day
from app.models import ChartResponse, ElectiveDate, Objetivo
from app.timezones import local_para_utc

MAX_DIAS: Final = 120
HORAS: Final = range(7, 22)
HARMONICOS: Final[tuple[TipoAspecto, ...]] = ("conjuncao", "trigono", "sextil")
TENSOS: Final[tuple[TipoAspecto, ...]] = ("conjuncao", "quadratura", "oposicao")
ORBE_ELETIVA: Final = 3.0

NOME: Final[dict[str, str]] = {
    "venus": "Vênus",
    "jupiter": "Júpiter",
    "marte": "Marte",
    "saturno": "Saturno",
    "lua": "Lua",
    "sol": "Sol",
    "ascendente": "Ascendente",
}
# Nome com artigo/possessivo para frases corretas ("sua Lua", "o Ascendente").
SEU: Final[dict[str, str]] = {"sol": "seu Sol", "lua": "sua Lua", "ascendente": "seu Ascendente"}
DO_MOMENTO: Final[dict[str, str]] = {"lua": "a Lua", "ascendente": "o Ascendente"}
PESO_RETRO: Final[dict[Objetivo, dict[Ponto, int]]] = {
    "casamento": {"mercurio": 1, "venus": 2},
    "negocio": {"mercurio": 2, "marte": 1},
    "contrato": {"mercurio": 2},
    "mudanca": {"mercurio": 1, "marte": 1},
    "viagem": {"mercurio": 2},
    "outro": {"mercurio": 1},
}


@dataclass
class Avaliacao:
    score: float = 0.0
    motivos: list[str] = field(default_factory=list)

    def soma(self, pontos: float, motivo: str) -> None:
        self.score += pontos
        self.motivos.append(motivo)


def _em_aspecto(a: float, b: float, tipos: tuple[TipoAspecto, ...]) -> TipoAspecto | None:
    dist = distancia_angular(a, b)
    for t in tipos:
        if abs(dist - ANGULO[t]) <= ORBE_ELETIVA:
            return t
    return None


def _avaliar_dia(jd: float, natal: dict[Ponto, float], objetivo: Objetivo) -> Avaliacao:
    av = Avaliacao()
    for p, peso in PESO_RETRO[objetivo].items():
        if calcular_corpo(jd, p).velocidade < 0:
            nome = {"mercurio": "Mercúrio", "venus": "Vênus", "marte": "Marte"}[p]
            av.soma(-peso, f"{nome} retrógrado pede revisão antes de fechar compromissos")
    alvos: tuple[Ponto, ...] = ("sol", "lua", "ascendente")
    benignos: tuple[Ponto, ...] = ("venus", "jupiter")
    tensos: tuple[Ponto, ...] = ("marte", "saturno")
    for t in benignos:
        lon_t = calcular_corpo(jd, t).longitude
        for n in alvos:
            if _em_aspecto(lon_t, natal[n], ("trigono", "sextil")):
                av.soma(1, f"{NOME[t]} em trânsito favorece {SEU[n]} natal")
    for t in tensos:
        lon_t = calcular_corpo(jd, t).longitude
        for n in alvos:
            if _em_aspecto(lon_t, natal[n], ("quadratura", "oposicao")):
                av.soma(-1, f"{NOME[t]} em trânsito tensiona {SEU[n]} natal")
    return av


def _avaliar_hora(jd: float, lat: float, lon: float) -> Avaliacao:
    av = Avaliacao()
    sol = calcular_corpo(jd, "sol").longitude
    lua = calcular_corpo(jd, "lua").longitude
    if (lua - sol) % 360 < 180:
        av.soma(1, "Lua crescente, boa para começos")
    _, asc, _, _ = calcular_casas(jd, lat, lon)
    for b in ("venus", "jupiter"):
        lb = calcular_corpo(jd, b).longitude
        for alvo, la in (("ascendente", asc), ("lua", lua)):
            if _em_aspecto(lb, la, HARMONICOS):
                av.soma(1, f"{NOME[b]} em harmonia com {DO_MOMENTO[alvo]} do momento")
    for m in ("marte", "saturno"):
        lm = calcular_corpo(jd, m).longitude
        for alvo, la in (("ascendente", asc), ("lua", lua)):
            if _em_aspecto(lm, la, TENSOS):
                av.soma(-1, f"{NOME[m]} pressiona {DO_MOMENTO[alvo]} do momento")
    return av


def escolher_datas(
    natal: ChartResponse,
    inicio: str,
    fim: str,
    objetivo: Objetivo,
    lat: float,
    lon: float,
    tz: str,
) -> list[ElectiveDate]:
    d0, d1 = date.fromisoformat(inicio), date.fromisoformat(fim)
    dias = (d1 - d0).days + 1
    if dias <= 0 or dias > MAX_DIAS:
        raise ValueError(f"O período deve ter entre 1 e {MAX_DIAS} dias.")
    pontos_natais = {p.ponto: p.longitude for p in natal.positions}

    candidatos: list[ElectiveDate] = []
    for i in range(dias):
        dia = d0 + timedelta(days=i)
        meio_dia = local_para_utc(dia.isoformat(), "12:00", tz).utc
        base = _avaliar_dia(julian_day(meio_dia), pontos_natais, objetivo)
        por_hora: list[tuple[int, Avaliacao]] = []
        for h in HORAS:
            utc = local_para_utc(dia.isoformat(), f"{h:02d}:00", tz).utc
            por_hora.append((h, _avaliar_hora(julian_day(utc), lat, lon)))
        melhor = max(a.score for _, a in por_hora)
        horas_top = [h for h, a in por_hora if a.score == melhor]
        # Janela contínua a partir da primeira hora de pontuação máxima.
        h_ini = horas_top[0]
        h_fim = h_ini
        while h_fim + 1 in horas_top:
            h_fim += 1
        aval_top = dict(por_hora)[h_ini]
        motivos = list(dict.fromkeys(base.motivos + aval_top.motivos))
        candidatos.append(
            ElectiveDate(
                data=dia.isoformat(),
                hora_inicio=f"{h_ini:02d}:00",
                hora_fim=f"{h_fim:02d}:59",
                score=round(base.score + melhor, 2),
                motivos=motivos,
            )
        )
    candidatos.sort(key=lambda c: (-c.score, c.data))
    return candidatos[:3]
