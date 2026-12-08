"""Convenções astrológicas: signos, pontos, aspectos, orbes e regências."""

from typing import Final, Literal

import swisseph3 as swe

# Versão das regras de cálculo. Mudou orbe, ponto ou convenção? Incrementar:
# entra no chart_hash e invalida o cache de conteúdo.
RULES_VERSION: Final = "1"

Signo = Literal[
    "aries",
    "touro",
    "gemeos",
    "cancer",
    "leao",
    "virgem",
    "libra",
    "escorpiao",
    "sagitario",
    "capricornio",
    "aquario",
    "peixes",
]
SIGNOS: Final[tuple[Signo, ...]] = (
    "aries",
    "touro",
    "gemeos",
    "cancer",
    "leao",
    "virgem",
    "libra",
    "escorpiao",
    "sagitario",
    "capricornio",
    "aquario",
    "peixes",
)

Ponto = Literal[
    "sol",
    "lua",
    "mercurio",
    "venus",
    "marte",
    "jupiter",
    "saturno",
    "urano",
    "netuno",
    "plutao",
    "nodo_norte",
    "lilith",
    "quiron",
    "ascendente",
    "meio_do_ceu",
]

# Corpos calculados pelo Swiss Ephemeris. Nodo verdadeiro, Lilith média (apogeu médio).
CORPOS: Final[dict[Ponto, int]] = {
    "sol": swe.SUN,
    "lua": swe.MOON,
    "mercurio": swe.MERCURY,
    "venus": swe.VENUS,
    "marte": swe.MARS,
    "jupiter": swe.JUPITER,
    "saturno": swe.SATURN,
    "urano": swe.URANUS,
    "netuno": swe.NEPTUNE,
    "plutao": swe.PLUTO,
    "nodo_norte": swe.TRUE_NODE,
    "lilith": swe.MEAN_APOG,
    "quiron": swe.CHIRON,
}

PLANETAS: Final[tuple[Ponto, ...]] = (
    "sol",
    "lua",
    "mercurio",
    "venus",
    "marte",
    "jupiter",
    "saturno",
    "urano",
    "netuno",
    "plutao",
)

TipoAspecto = Literal[
    "conjuncao", "oposicao", "trigono", "quadratura", "sextil", "quincuncio", "semissextil"
]
ANGULO: Final[dict[TipoAspecto, float]] = {
    "conjuncao": 0.0,
    "oposicao": 180.0,
    "trigono": 120.0,
    "quadratura": 90.0,
    "sextil": 60.0,
    "quincuncio": 150.0,
    "semissextil": 30.0,
}
# Orbes 8/6/4/3 por categoria de aspecto.
ORBE: Final[dict[TipoAspecto, float]] = {
    "conjuncao": 8.0,
    "oposicao": 8.0,
    "trigono": 6.0,
    "quadratura": 6.0,
    "sextil": 4.0,
    "quincuncio": 3.0,
    "semissextil": 3.0,
}

# Regência moderna (Plutão, Urano e Netuno em Escorpião, Aquário e Peixes).
REGENTE: Final[dict[Signo, Ponto]] = {
    "aries": "marte",
    "touro": "venus",
    "gemeos": "mercurio",
    "cancer": "lua",
    "leao": "sol",
    "virgem": "mercurio",
    "libra": "venus",
    "escorpiao": "plutao",
    "sagitario": "jupiter",
    "capricornio": "saturno",
    "aquario": "urano",
    "peixes": "netuno",
}

ELEMENTOS: Final = ("fogo", "terra", "ar", "agua")
MODALIDADES: Final = ("cardinal", "fixo", "mutavel")

ANO_MIN: Final = 1930
ANO_MAX: Final = 2026
# Acima disso Placidus não é definido para todo o zodíaco (círculo polar).
LATITUDE_LIMITE_PLACIDUS: Final = 66.0


def normalizar(lon: float) -> float:
    n = lon % 360.0
    return 0.0 if n >= 360.0 else n


def signo_de(lon: float) -> Signo:
    return SIGNOS[int(normalizar(lon) // 30)]


def grau_no_signo(lon: float) -> float:
    return normalizar(lon) % 30.0


def elemento_de(signo: Signo) -> str:
    return ELEMENTOS[SIGNOS.index(signo) % 4]


def modalidade_de(signo: Signo) -> str:
    return MODALIDADES[SIGNOS.index(signo) % 3]


def distancia_angular(a: float, b: float) -> float:
    """Menor distância entre duas longitudes, em [0, 180]."""
    d = abs(normalizar(a) - normalizar(b))
    return 360.0 - d if d > 180.0 else d
