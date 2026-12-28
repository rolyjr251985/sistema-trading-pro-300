"""Lista de activos que revisa el radar, separados por grupo."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import pandas as pd

DATOS = Path(__file__).resolve().parent.parent / "data"
ACCIONES = "Acciones"
CRIPTOS = "Criptomonedas"
OPCIONES_ACCIONES = {
    "Las 500 más grandes": "500",
    "Solo el S&P 500": "sp500",
    "Todas (unas 1,000)": "todas",
}

SECTORES = {
    "Technology": "Tecnología", "Finance": "Finanzas", "Health Care": "Salud",
    "Consumer Discretionary": "Consumo", "Industrials": "Industria", "Energy": "Energía",
    "Utilities": "Servicios públicos", "Real Estate": "Bienes raíces",
    "Consumer Staples": "Consumo básico", "Basic Materials": "Materiales",
    "Telecommunications": "Telecomunicaciones", "Financials": "Finanzas",
}

PAISES = {
    "United States": "Estados Unidos", "Canada": "Canadá", "United Kingdom": "Reino Unido",
    "Netherlands": "Países Bajos", "Ireland": "Irlanda", "Switzerland": "Suiza", "Japan": "Japón",
    "South Korea": "Corea del Sur", "Brazil": "Brasil", "Germany": "Alemania", "France": "Francia",
    "Spain": "España", "Mexico": "México", "Taiwan": "Taiwán", "Belgium": "Bélgica",
    "Denmark": "Dinamarca", "Singapore": "Singapur", "Italy": "Italia", "Sweden": "Suecia",
    "Norway": "Noruega", "Finland": "Finlandia", "South Africa": "Sudáfrica",
    "Luxembourg": "Luxemburgo", "Greece": "Grecia", "Peru": "Perú",
}


@dataclass(frozen=True)
class Activo:
    simbolo: str
    nombre: str
    grupo: str
    descripcion: str = ""
    sector: str = ""
    pais: str = ""
    sp500: bool = False

    @property
    def mercado(self) -> str:
        """Horario que sigue el activo: 'cripto', 'futuro' o 'bolsa'."""
        return tipo_mercado(self.simbolo)


def tipo_mercado(simbolo: str) -> str:
    if simbolo.endswith("-USD"):
        return "cripto"
    return "futuro" if simbolo.endswith("=F") else "bolsa"


def _leer(nombre: str, sep: str) -> pd.DataFrame:
    # keep_default_na=False: "NA" y "NAN" podrían ser símbolos válidos.
    return pd.read_csv(DATOS / nombre, sep=sep, dtype=str, keep_default_na=False)


@lru_cache(maxsize=1)
def cargar_universo() -> dict[str, Activo]:
    textos = _leer("descripciones.csv", "|").set_index("simbolo")["descripcion"].to_dict()
    activos = {}
    for f in _leer("otros_activos.csv", "|").to_dict("records"):
        activos[f["simbolo"]] = Activo(f["simbolo"], f["nombre"], f["grupo"], f["descripcion"])
    for f in _leer("acciones.csv", ",").to_dict("records"):
        s = f["simbolo"]
        if s not in activos:
            activos[s] = Activo(s, f["nombre"], ACCIONES, textos.get(s, ""),
                                SECTORES.get(f["sector"], ""), PAISES.get(f["pais"], f["pais"]), f["sp500"] == "1")
    return activos


def grupos() -> list[str]:
    """Nombres de los grupos, con las acciones primero."""
    otros = dict.fromkeys(a.grupo for a in cargar_universo().values() if a.grupo != ACCIONES)
    return [ACCIONES, *otros]


def seleccionar(grupos_elegidos: list[str], acciones: str = "500") -> list[Activo]:
    """Activos de los grupos pedidos. `acciones` es '500', 'sp500' o 'todas'."""
    salida = []
    for grupo in grupos_elegidos:
        del_grupo = [a for a in cargar_universo().values() if a.grupo == grupo]
        if grupo == ACCIONES:
            if acciones == "sp500":
                del_grupo = [a for a in del_grupo if a.sp500]
            elif acciones == "500":
                del_grupo = del_grupo[:500]
        salida += del_grupo
    return salida


FECHA_INDICES = "21/12/2026"  # última revisión a mano de data/indices.csv


@lru_cache(maxsize=1)
def _indices() -> dict[str, list[str]]:
    salida: dict[str, list[str]] = {}
    for f in _leer("indices.csv", ",").itertuples():
        salida.setdefault(f.simbolo, []).append(f.indice)
    return salida


def indices_de(simbolo: str) -> list[str]:
    """Índices principales de EE. UU. en los que está la acción."""
    a = cargar_universo().get(simbolo)
    return (["S&P 500"] if a and a.sp500 else []) + _indices().get(simbolo, [])


@lru_cache(maxsize=1)
def _industrias() -> dict[str, str]:
    t = _leer("industrias.csv", "|")
    return dict(zip(t["industria"], t["en_espanol"]))


def a_que_se_dedica(industria: str) -> str:
    """Industria de Yahoo en español sencillo, o tal cual si no está traducida."""
    return _industrias().get(industria, industria)
