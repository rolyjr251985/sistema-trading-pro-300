"""Datos y reglas del clima del mercado: qué hace la multitud y qué puede pasar."""
from __future__ import annotations

from time import sleep

import numpy as np
import pandas as pd
import requests
import yfinance as yf

from .indicadores import tendencia

# Posiciones semanales de la CFTC (organismo oficial de EE. UU.), informe "Legacy, solo futuros".
URL_CFTC = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
CONTRATOS = {"13874A": "S&P 500", "209742": "Nasdaq 100", "124603": "Dow Jones",
             "133741": "Bitcoin", "088691": "Oro", "067651": "Petróleo", "098662": "Dólar"}
DE_BOLSA = ["S&P 500", "Nasdaq 100", "Dow Jones"]
SEMANAS = 156  # tres años
URL_KRAKEN = "https://futures.kraken.com/derivatives/api/v4/historicalfundingrates"
OPCIONES = {"SPY": "S&P 500", "QQQ": "Nasdaq 100", "IWM": "Empresas pequeñas", "NVDA": "NVIDIA",
            "TSLA": "Tesla", "AAPL": "Apple", "IBIT": "Bitcoin (ETF)", "GLD": "Oro (ETF)"}
VENCIMIENTOS = 5
MACRO = {"^GSPC": "S&P 500", "^NDX": "Nasdaq 100", "^VIX": "VIX", "^VIX3M": "VIX a 3 meses",
         "DX-Y.NYB": "Dólar (índice DXY)", "CL=F": "Petróleo WTI", "GC=F": "Oro",
         "^TNX": "Interés del bono a 10 años", "HYG": "Bonos de alto riesgo",
         "BTC-USD": "Bitcoin"}
MUCHO, POCO = 90, 10  # percentil a partir del cual se avisa


def percentil(serie: pd.Series, ultimos: int | None = None) -> float | None:
    """De 0 a 100: qué parte de las lecturas anteriores queda por debajo de la última."""
    s = serie.dropna()
    s = s.tail(ultimos) if ultimos else s
    if len(s) < 52:
        return None
    antes, ahora = s.iloc[:-1], s.iloc[-1]
    return float(((antes < ahora).mean() + (antes == ahora).mean() / 2) * 100)


# ---------------------------------------------------------------- compradores contra vendedores
def leer_posiciones() -> pd.DataFrame:
    """Compradores y vendedores en futuros: inversionistas pequeños y grandes especuladores."""
    columnas = ["noncomm_positions_long_all", "noncomm_positions_short_all",
                "nonrept_positions_long_all", "nonrept_positions_short_all"]
    codigos = ",".join(f"'{c}'" for c in CONTRATOS)
    r = requests.get(URL_CFTC, timeout=20, params={
        "$select": ",".join(["cftc_contract_market_code", "report_date_as_yyyy_mm_dd", *columnas]),
        "$where": f"cftc_contract_market_code in({codigos})",
        "$order": "report_date_as_yyyy_mm_dd DESC", "$limit": len(CONTRATOS) * (SEMANAS + 4)})
    r.raise_for_status()
    df = pd.DataFrame(r.json())
    df[columnas] = df[columnas].apply(pd.to_numeric, errors="coerce")
    df["fecha"] = pd.to_datetime(df["report_date_as_yyyy_mm_dd"])
    filas = []
    for codigo, nombre in CONTRATOS.items():
        d = df[df["cftc_contract_market_code"] == codigo].sort_values("fecha").drop_duplicates("fecha")
        if d.empty:
            continue
        pequenos = _parte(d, "nonrept")
        grandes = _parte(d, "noncomm")
        filas.append({"Mercado": nombre, "Compradores": pequenos.iloc[-1],
                      "Vendedores": 100 - pequenos.iloc[-1],
                      "Percentil": percentil(pequenos, SEMANAS), "Grandes": grandes.iloc[-1],
                      "Percentil grandes": percentil(grandes, SEMANAS), "Fecha": d["fecha"].iloc[-1]})
    if not filas:
        raise ValueError("La CFTC no devolvió posiciones")
    return pd.DataFrame(filas)


def _parte(d: pd.DataFrame, grupo: str) -> pd.Series:
    largos, cortos = d[f"{grupo}_positions_long_all"], d[f"{grupo}_positions_short_all"]
    return 100 * largos / (largos + cortos)


def leer_financiacion(simbolo: str = "PF_XBTUSD") -> dict:
    """Lo que pagan al año los que compran Bitcoin con dinero prestado (promedio de 7 días).

    Si es negativo, los que pagan son los que apuestan a la baja.
    """
    r = requests.get(URL_KRAKEN, params={"symbol": simbolo}, timeout=15)
    r.raise_for_status()
    df = pd.DataFrame(r.json()["rates"])
    por_hora = pd.Series(pd.to_numeric(df["relativeFundingRate"]).values,
                         index=pd.to_datetime(df["timestamp"], utc=True)).sort_index()
    diario = por_hora.resample("1D").mean().rolling(7).mean().dropna() * 24 * 365 * 100
    return {"anual": float(diario.iloc[-1]), "percentil": percentil(diario, 365)}


def leer_opciones(simbolo: str, intentos: int = 2) -> dict:
    """Puts por cada call en los próximos vencimientos, por volumen y por contratos abiertos."""
    try:
        return _leer_opciones(simbolo)
    except Exception:
        if intentos <= 1:
            raise
        sleep(1)
        return leer_opciones(simbolo, intentos - 1)


def _leer_opciones(simbolo: str) -> dict:
    tk = yf.Ticker(simbolo)
    total = dict.fromkeys(["vc", "vp", "ac", "ap"], 0.0)
    for fecha in list(tk.options)[:VENCIMIENTOS]:
        cadena = tk.option_chain(fecha)
        for lado, tabla in (("c", cadena.calls), ("p", cadena.puts)):
            total["v" + lado] += float(tabla["volume"].fillna(0).sum())
            total["a" + lado] += float(tabla["openInterest"].fillna(0).sum())
    if not total["vc"]:
        raise ValueError(f"Sin volumen de opciones para {simbolo}")
    calls = 100 * total["vc"] / (total["vc"] + total["vp"])
    return {"Activo": f"{OPCIONES.get(simbolo, simbolo)} ({simbolo})", "Calls %": calls,
            "Puts %": 100 - calls, "Puts por call": total["vp"] / total["vc"],
            "Puts por call (abiertos)": total["ap"] / total["ac"] if total["ac"] else None}


# ---------------------------------------------------------------- dólar, petróleo, oro, VIX...
def movimiento(cierre: pd.Series, dias: int = 20, en_puntos: bool = False) -> tuple[float, float] | None:
    """Cambio en `dias` velas y cuántas veces supera lo normal de ese mismo activo."""
    if len(cierre) < 120:
        return None
    pasos = cierre.diff() if en_puntos else np.log(cierre).diff()
    total = pasos.tail(dias).sum()
    normal = pasos.iloc[:-dias].std() * dias ** 0.5
    cambio = float(total) if en_puntos else float((np.exp(total) - 1) * 100)
    return cambio, float(total / normal) if normal else 0.0


def sobre_media(velas: dict[str, pd.DataFrame], dias: int = 200) -> tuple[float, int] | None:
    """% de acciones por encima de su media, y cuántas se pudieron medir."""
    arriba = [df["Close"].iloc[-1] > df["Close"].tail(dias).mean()
              for df in velas.values() if len(df) >= dias]
    return (100 * float(np.mean(arriba)), len(arriba)) if len(arriba) >= 100 else None


def larga(cierre: pd.Series) -> bool | None:
    return None if len(cierre) < 200 else bool(cierre.iloc[-1] > cierre.tail(200).mean())


# ---------------------------------------------------------------- lecturas
def multitud(partes: dict[str, float | None]) -> dict | None:
    """Promedio de 0 (todos venden) a 100 (todos compran)."""
    hay = {k: v for k, v in partes.items() if v is not None}
    if not hay:
        return None
    valor = float(np.mean(list(hay.values())))
    nombre = ("Miedo fuerte" if valor <= 20 else "Más miedo que ganas" if valor < 40 else
              "Equilibrada" if valor <= 60 else "Más ganas que miedo" if valor < 80 else "Euforia")
    return {"valor": valor, "nombre": nombre, "partes": hay}


def clima(razones: list[tuple[int, str]]) -> dict | None:
    """Junta razones a favor (+1), neutrales (0) y en contra (-1)."""
    if len(razones) < 2:
        return None
    media = sum(p for p, _ in razones) / len(razones)
    nombre = "Favorable" if media >= 0.4 else "De cuidado" if media <= -0.4 else "Neutral"
    return {"nombre": nombre, "razones": razones}


def _razon_tendencia(nombre: str, cierre: pd.Series) -> list[tuple[int, str]]:
    salida = []
    t = tendencia(cierre)
    if t:
        salida.append(({"Alcista": 1, "Bajista": -1}.get(t, 0), f"{nombre}: tendencia {t.lower()}"))
    sobre = larga(cierre)
    if sobre is not None:
        salida.append((1 if sobre else -1,
                       f"{nombre}: {'por encima' if sobre else 'por debajo'} de su media de 200 días"))
    return salida


def clima_bolsa(m: dict[str, pd.Series], amplitud: tuple[float, int] | None) -> dict | None:
    r = []
    for s in ("^GSPC", "^NDX"):
        if s in m:
            r += _razon_tendencia(MACRO[s], m[s])
    if "^VIX" in m:
        v = float(m["^VIX"].iloc[-1])
        r.append((1 if v < 20 else -1 if v >= 25 else 0, f"VIX en {v:.1f}"))
    if amplitud:
        p = amplitud[0]
        r.append((1 if p >= 60 else -1 if p < 40 else 0,
                  f"{p:.0f} de cada 100 acciones grandes están sobre su media de 200 días"))
    return clima(r)


def clima_bitcoin(m: dict[str, pd.Series]) -> dict | None:
    if "BTC-USD" not in m:
        return None
    return clima(_razon_tendencia("Bitcoin", m["BTC-USD"]))


# Activo: (qué puede pasar si sube mucho, qué puede pasar si baja mucho)
EFECTOS = {
    "DX-Y.NYB": ("suele presionar al oro, al petróleo, a Bitcoin y a las empresas que venden fuera de EE. UU.",
                 "suele ayudar al oro, a las materias primas, a Bitcoin y a los mercados de otros países."),
    "CL=F": ("puede subir la inflación. Suele ayudar a las petroleras y dañar a aerolíneas y transporte.",
             "puede avisar de una economía más débil. Suele dañar a las petroleras y ayudar a las aerolíneas."),
    "GC=F": ("puede ser gente buscando refugio, o menos confianza en el dólar.",
             "puede indicar que la gente ya no busca refugio, o que suben el dólar o los intereses."),
    "^TNX": ("suele presionar a las tecnológicas y a las empresas con mucha deuda.",
             "suele ayudar a las tecnológicas, salvo que baje por miedo a una recesión."),
}


def avisos(m: dict[str, pd.Series], amplitud, posiciones: pd.DataFrame | None, financiacion: dict | None,
           miedo_bolsa: float | None, miedo_cripto: float | None,
           credito: pd.DataFrame | None = None) -> list[tuple[str, str]]:
    """Lista de ("cuidado" | "oportunidad" | "vigilar", texto)."""
    out = []
    for valor, que in ((miedo_bolsa, "la bolsa"), (miedo_cripto, "las criptomonedas")):
        if valor is None:
            continue
        if valor >= 75:
            out.append(("cuidado", f"**Codicia extrema en {que} ({valor:.0f}/100).** Casi todos están "
                                   "confiados. Puede venir un retroceso, aunque a veces tarda semanas."))
        elif valor <= 25:
            out.append(("oportunidad", f"**Miedo extremo en {que} ({valor:.0f}/100).** Muchos ya vendieron. "
                                       "A veces aparece cerca de un piso, pero también puede seguir bajando."))
    if posiciones is not None:
        for f in posiciones.itertuples():
            p = f.Percentil
            if pd.isna(p):
                continue
            if p >= MUCHO:
                out.append(("cuidado", f"**Los pequeños están muy compradores en {f.Mercado}:** más que en "
                                       f"{p:.0f} de cada 100 semanas de los últimos 3 años. Si se asustan, "
                                       "pueden vender todos a la vez."))
            elif p <= POCO:
                out.append(("oportunidad", f"**Los pequeños están muy vendedores en {f.Mercado}:** solo "
                                           f"estuvieron menos compradores en {p:.0f} de cada 100 semanas de "
                                           "los últimos 3 años. Si sube, tendrán que recomprar y empujarlo más."))
    if financiacion:
        a, p = financiacion["anual"], financiacion["percentil"]
        if p is not None and p >= MUCHO and a > 0:
            out.append(("cuidado", f"**Muchos compran Bitcoin con dinero prestado** (pagan {a:.0f} % al año). "
                                   "Una bajada puede obligarlos a vender y hacerla más fuerte."))
        elif a < 0:
            out.append(("oportunidad", "**En Bitcoin dominan las apuestas a la baja con dinero prestado.** "
                                       "Una subida puede obligarlos a recomprar y acelerarla."))
    if "^VIX" in m:
        v = m["^VIX"]
        ahora = float(v.iloc[-1])
        if ahora >= 30:
            out.append(("cuidado", f"**VIX muy alto ({ahora:.1f}).** Hay miedo fuerte: espera movimientos "
                                   "grandes en las dos direcciones y opciones caras."))
        elif len(v) > 5 and ahora >= 1.3 * float(v.iloc[-6]):
            out.append(("cuidado", f"**El VIX subió {100 * (ahora / float(v.iloc[-6]) - 1):.0f} % en una "
                                   "semana.** El nerviosismo está creciendo rápido."))
        elif ahora <= 13:
            out.append(("vigilar", f"**VIX muy bajo ({ahora:.1f}).** Hay mucha calma y las opciones están más "
                                   "baratas, pero una mala noticia sorprendería a casi todos."))
        if "^VIX3M" in m and ahora > float(m["^VIX3M"].iloc[-1]):
            out.append(("cuidado", "**El VIX de hoy está por encima del VIX a 3 meses.** No es lo normal: el "
                                   "mercado teme algo inmediato."))
    for s, (sube, baja) in EFECTOS.items():
        mov = movimiento(m[s], en_puntos=s == "^TNX") if s in m else None
        if mov and abs(mov[1]) >= 1.5:
            cuanto = f"{abs(mov[0]):.2f} puntos" if s == "^TNX" else f"{abs(mov[0]):.1f} %"
            verbo, efecto = ("subió", sube) if mov[0] > 0 else ("bajó", baja)
            out.append(("vigilar", f"**{MACRO[s]} {verbo} {cuanto} en un mes,** más de lo normal. "
                                   f"Esto {efecto}"))
    if credito is not None:
        if (credito["fuerza"] <= -1.5).any():
            out.append(("cuidado", "**Los inversionistas huyen de los bonos de alto riesgo.** Temen que las "
                                   "empresas no paguen. A veces avisa antes que la bolsa."))
    if amplitud and "^GSPC" in m:
        p, sobre = amplitud[0], larga(m["^GSPC"])
        if sobre and p < 50:
            out.append(("cuidado", f"**El S&P 500 se sostiene con pocas acciones:** solo {p:.0f} de cada 100 "
                                   "grandes están sobre su media de 200 días. Es una subida frágil."))
        elif p <= 20:
            out.append(("oportunidad", f"**Casi todo el mercado está golpeado:** solo {p:.0f} de cada 100 "
                                       "grandes están sobre su media de 200 días."))
    return out
