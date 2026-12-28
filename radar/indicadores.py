"""Cálculos técnicos. Son funciones puras: reciben velas y devuelven números."""
from __future__ import annotations

import numpy as np
import pandas as pd

# Mismos valores que el indicador "RSI Divergence" que trae TradingView.
PIVOTE = 5
SEPARACION_MIN, SEPARACION_MAX = 5, 60
VELAS_MINIMAS = 35


def rsi(cierre: pd.Series, periodo: int = 14) -> pd.Series:
    """RSI de Wilder. Vale 100 si solo hubo subidas y 50 si el precio no se movió."""
    delta = cierre.diff()
    sube = delta.clip(lower=0).ewm(alpha=1 / periodo, min_periods=periodo, adjust=False).mean()
    baja = (-delta.clip(upper=0)).ewm(alpha=1 / periodo, min_periods=periodo, adjust=False).mean()
    total = sube + baja
    valor = 100 * sube / total.where(total > 0)
    return valor.mask(total == 0, 50.0)


def ema(cierre: pd.Series, periodo: int) -> pd.Series:
    """EMA que queda vacía mientras no haya velas suficientes para calcularla."""
    return cierre.ewm(span=periodo, adjust=False, min_periods=periodo).mean()


def regresion_final(serie: pd.Series, n: int = 20) -> pd.Series:
    """Último punto de la recta de regresión de cada ventana de `n` velas."""
    x = np.arange(n) - (n - 1) / 2
    pesos = 1 / n + x[-1] * x / (x**2).sum()
    valores = serie.to_numpy(float)
    salida = np.full(len(valores), np.nan)
    if len(valores) >= n:
        salida[n - 1:] = np.convolve(valores, pesos[::-1], mode="valid")
    return pd.Series(salida, index=serie.index)


def squeeze_momentum(df: pd.DataFrame, n: int = 20) -> pd.Series:
    medio = (df["High"].rolling(n).max() + df["Low"].rolling(n).min()) / 2
    base = (medio + df["Close"].rolling(n).mean()) / 2
    fuente = df["Close"] - base
    return regresion_final(fuente.dropna(), n).reindex(df.index)


def macd(cierre: pd.Series) -> pd.Series:
    """Línea MACD (12, 26)."""
    return ema(cierre, 12) - ema(cierre, 26)


def mfi(df: pd.DataFrame, periodo: int = 14) -> pd.Series:
    """Money Flow Index: parecido al RSI, pero cuenta el volumen. Vacío si no hay volumen."""
    tipico = (df["High"] + df["Low"] + df["Close"]) / 3
    dinero = tipico * df["Volume"]
    cambio = tipico.diff()
    entra = dinero.where(cambio > 0, 0.0).rolling(periodo).sum()
    sale = dinero.where(cambio < 0, 0.0).rolling(periodo).sum()
    total = entra + sale
    return 100 * entra / total.where(total > 0)


def volumen_relativo(df: pd.DataFrame, n: int = 20) -> float | None:
    """Volumen de la última vela frente al promedio de las `n` anteriores (1 = normal)."""
    normal = df["Volume"].iloc[-n - 1:-1].mean()
    return float(df["Volume"].iloc[-1] / normal) if normal > 0 else None


def _pivotes(valores: np.ndarray, minimos: bool, k: int = PIVOTE) -> list[int]:
    """Posiciones que son el punto más bajo (o más alto) entre `k` velas a cada lado."""
    v = valores if minimos else -valores
    salida = []
    for i in range(k, len(v) - k):
        ventana = v[i - k:i + k + 1]
        if not np.isnan(ventana).any() and v[i] < np.delete(ventana, k).min():
            salida.append(i)
    return salida


def divergencia(df: pd.DataFrame, rsi_s: pd.Series, mom: pd.Series, reciente: int = 10) -> dict | None:
    """Divergencia entre los dos últimos giros del RSI, si el último es reciente.

    Un giro solo se confirma `PIVOTE` velas después, así que nunca usa datos futuros.
    """
    r, m = rsi_s.to_numpy(float), mom.to_numpy(float)
    halladas = []
    for alcista in (True, False):
        precio = df["Low" if alcista else "High"].to_numpy(float)
        giros = _pivotes(r, minimos=alcista)
        if len(giros) < 2:
            continue
        a, b = giros[-2:]
        if len(r) - 1 - b > reciente or not SEPARACION_MIN <= b - a <= SEPARACION_MAX:
            continue
        signo = 1 if alcista else -1
        if signo * (precio[b] - precio[a]) < 0 and signo * (r[b] - r[a]) > 0:
            halladas.append({
                "alcista": alcista,
                "confirmada": bool(signo * (m[b] - m[a]) > 0),
                "velas": len(r) - 1 - b,
                "giros": (a, b),
            })
    return min(halladas, key=lambda d: d["velas"]) if halladas else None


def tendencia(cierre: pd.Series) -> str:
    """Alcista: precio y media de 20 por encima de la media de 50. Bajista: los dos por debajo."""
    if len(cierre) < 50:
        return ""
    m20, m50 = cierre.tail(20).mean(), cierre.tail(50).mean()
    if cierre.iloc[-1] > m50 and m20 > m50:
        return "Alcista"
    if cierre.iloc[-1] < m50 and m20 < m50:
        return "Bajista"
    return "Lateral"


def posicion_medias(cierre: pd.Series) -> dict | None:
    """Distancia en % a las medias de 100 y 200, y si están ordenadas al alza o a la baja."""
    if len(cierre) < 204:
        return None
    m100, m200 = cierre.tail(100).mean(), cierre.tail(200).mean()
    subiendo = m200 >= cierre.iloc[-204:-4].mean()
    estructura = "alcista" if m100 > m200 and subiendo else "bajista" if m100 < m200 and not subiendo else ""
    precio = cierre.iloc[-1]
    return {100: float((precio / m100 - 1) * 100), 200: float((precio / m200 - 1) * 100), "estructura": estructura}


def revisar_temporalidad(df: pd.DataFrame, bajo: float = 30, alto: float = 70) -> dict | None:
    """RSI, extremo y divergencia de una temporalidad, con los indicadores que la muestran.

    Parte de la misma divergencia del RSI que usa el radar y mira si MACD, Squeeze y MFI
    también se separan del precio entre esos mismos dos giros.
    """
    if df is None or len(df) < VELAS_MINIMAS:
        return None
    r, mom = rsi(df["Close"]), squeeze_momentum(df)
    ultimo = float(r.iloc[-1])
    extremo = "Sobreventa" if ultimo <= bajo else "Sobrecompra" if ultimo >= alto else ""
    salida = {"rsi": ultimo, "extremo": extremo, "divergencia": None,
              "volumen": volumen_relativo(df), "tendencia": tendencia(df["Close"]),
              "trimestre": cambio_pct(df["Close"], 91), "medias": posicion_medias(df["Close"]),
              "vela": float(np.sign(df["Close"].iloc[-1] - df["Close"].iloc[-2]))}
    div = divergencia(df, r, mom)
    if div:
        a, b = div["giros"]
        signo = 1 if div["alcista"] else -1
        otros = {"MACD": macd(df["Close"]), "Squeeze": mom, "MFI": mfi(df)}
        coinciden = ["RSI"] + [n for n, x in otros.items()
                               if signo * (x.iloc[b] - x.iloc[a]) > 0]
        salida["divergencia"] = {"alcista": div["alcista"], "velas": div["velas"],
                                 "indicadores": coinciden, "triple": len(coinciden) >= 3,
                                 "volumen": "MFI" in coinciden}
    return salida


def cambio_pct(cierre: pd.Series, dias: int) -> float | None:
    """Cambio en % frente al último cierre de hace `dias` días de calendario o más."""
    fechas = pd.DatetimeIndex(cierre.index).normalize()
    previos = cierre[fechas <= fechas[-1] - pd.Timedelta(days=dias)]
    return None if previos.empty else float((cierre.iloc[-1] / previos.iloc[-1] - 1) * 100)


def analizar(df: pd.DataFrame, bajo: float = 30, alto: float = 70) -> dict | None:
    """Resume un activo: RSI, divergencia, motivo y fuerza de la señal."""
    if df is None or len(df) < VELAS_MINIMAS:
        return None
    r = rsi(df["Close"])
    ultimo = float(r.iloc[-1])
    div = divergencia(df, r, squeeze_momentum(df))
    alza = baja = 0
    motivos = []
    if ultimo <= bajo:
        alza += 1 + (ultimo <= bajo - 5) + (ultimo <= bajo - 10)
        motivos.append("Muy vendida")
    elif ultimo >= alto:
        baja += 1 + (ultimo >= alto + 5) + (ultimo >= alto + 10)
        motivos.append("Muy comprada")
    if div:
        puntos = 2 + div["confirmada"]
        motivos.append(f"Divergencia ({div['velas']} velas)" + (" ✓" if div["confirmada"] else ""))
        if div["alcista"]:
            alza += puntos
        else:
            baja += puntos
    if alza and baja:
        tipo = "Mixto"
    else:
        tipo = "Alcista" if alza else "Bajista" if baja else ""
    return {
        "precio": float(df["Close"].iloc[-1]),
        "dia": cambio_pct(df["Close"], 1),
        "semana": cambio_pct(df["Close"], 7),
        "rsi": ultimo,
        "tipo": tipo,
        "motivo": " + ".join(motivos),
        "fuerza": abs(alza - baja) if tipo == "Mixto" else alza + baja,
        "velas": len(df),
    }
