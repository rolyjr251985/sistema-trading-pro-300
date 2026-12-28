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
            })
    return min(halladas, key=lambda d: d["velas"]) if halladas else None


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
        motivos.append(f"RSI en {ultimo:.0f}, muy vendida")
    elif ultimo >= alto:
        baja += 1 + (ultimo >= alto + 5) + (ultimo >= alto + 10)
        motivos.append(f"RSI en {ultimo:.0f}, muy comprada")
    if div:
        puntos = 2 + div["confirmada"]
        extra = " (Squeeze lo confirma)" if div["confirmada"] else ""
        if div["alcista"]:
            alza += puntos
            motivos.append(f"Divergencia alcista hace {div['velas']} velas{extra}")
        else:
            baja += puntos
            motivos.append(f"Divergencia bajista hace {div['velas']} velas{extra}")
    if alza and baja:
        tipo = "Mixto"
    else:
        tipo = "Candidato alcista" if alza else "Candidato bajista" if baja else ""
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
