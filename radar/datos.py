"""Descarga y limpieza de velas. Para cambiar de proveedor basta con cambiar `_bajar`."""
from __future__ import annotations

import time

import pandas as pd
import yfinance as yf

from .universo import tipo_mercado

NY = "America/New_York"
COLUMNAS = ["Open", "High", "Low", "Close", "Volume"]
RESUMEN = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
# temporalidad: (intervalo que se pide, historia que se pide)
PEDIDO = {"1h": ("1h", "3mo"), "4h": ("1h", "6mo"), "1d": ("1d", "2y"), "1w": ("1wk", "5y"),
          "1mo": ("1mo", "max")}
TAMANO_LOTE = 100
HILOS = 16  # consultas a la vez; con más de 16 casi no se gana tiempo
# Yahoo entrega los precios de la bolsa con unos 15 minutos de retraso.
RETRASO = pd.Timedelta(minutes=20)


class ErrorDescarga(RuntimeError):
    """El proveedor no devolvió nada para todo un lote."""


def _bajar(simbolos: list[str], intervalo: str, periodo: str) -> pd.DataFrame:
    # Sin ajuste por dividendos, como los gráficos de TradingView por defecto.
    return yf.download(simbolos, period=periodo, interval=intervalo, group_by="ticker",
                       auto_adjust=False, threads=HILOS, progress=False)


def _hora_local(df: pd.DataFrame, mercado: str) -> pd.DataFrame:
    """Índice sin zona horaria: hora de Nueva York, o UTC para las criptos."""
    indice = pd.DatetimeIndex(df.index)
    if indice.tz is not None:
        indice = indice.tz_convert("UTC" if mercado == "cripto" else NY).tz_localize(None)
    return df.set_axis(indice, axis=0)


def velas_4h(df_1h: pd.DataFrame, mercado: str) -> pd.DataFrame:
    """Agrupa velas de 1 hora en velas de 4 horas, cortadas como en TradingView.

    Bolsa: 9:30 y 13:30. Futuros: cada 4 horas desde las 18:00. Cripto: desde las 00:00 UTC.
    """
    desfase = {"bolsa": "9h30min", "futuro": "2h", "cripto": "0h"}[mercado]
    df = _hora_local(df_1h, mercado)
    return df.resample("4h", offset=desfase).agg(RESUMEN).dropna(subset=["Close"])


def _semanas(df: pd.DataFrame) -> pd.DataFrame:
    """Una sola vela por semana, con fecha del lunes."""
    lunes = df.index.normalize() - pd.to_timedelta(df.index.day_of_week, unit="D")
    return df.groupby(lunes).agg(RESUMEN)


def fin_de_vela(inicio: pd.DatetimeIndex, temporalidad: str, mercado: str) -> pd.DatetimeIndex:
    """Hora local en la que cierra cada vela."""
    cierre_dia = pd.Timedelta(hours={"bolsa": 16, "futuro": 17, "cripto": 24}[mercado])
    if temporalidad == "1mo":
        return inicio.to_period("M").to_timestamp() + pd.offsets.MonthEnd(1) + cierre_dia
    if temporalidad == "1w":
        return inicio + pd.Timedelta(days=6 if mercado == "cripto" else 4) + cierre_dia
    if temporalidad == "1d":
        dia = inicio.normalize()
        if mercado != "cripto":  # la sesión que abre el domingo por la noche cierra el lunes
            dia = dia.where(dia.day_of_week != 6, dia + pd.Timedelta(days=1))
        return dia + cierre_dia
    fin = inicio + pd.Timedelta(hours=1 if temporalidad == "1h" else 4)
    if mercado == "bolsa":
        tope = inicio.normalize() + cierre_dia
        fin = fin.where(fin < tope, tope)
    return fin


def solo_cerradas(df: pd.DataFrame, temporalidad: str, mercado: str,
                  ahora: pd.Timestamp | None = None) -> pd.DataFrame:
    """Quita la vela que todavía se está formando."""
    ahora = ahora or pd.Timestamp.now(tz="UTC")
    local = ahora.tz_convert("UTC" if mercado == "cripto" else NY).tz_localize(None)
    espera = pd.Timedelta(0) if mercado == "cripto" else RETRASO
    return df[fin_de_vela(df.index, temporalidad, mercado) + espera <= local]


def preparar(df: pd.DataFrame, temporalidad: str, mercado: str,
             ahora: pd.Timestamp | None = None) -> pd.DataFrame:
    """Deja las velas limpias, agrupadas y cerradas."""
    df = df[COLUMNAS].dropna(subset=["Close"]).sort_index()
    if df.empty:
        return df
    if temporalidad == "4h":
        df = velas_4h(df, mercado)
    else:
        df = _hora_local(df, mercado)
        if temporalidad == "1w":
            df = _semanas(df)
    return solo_cerradas(df, temporalidad, mercado, ahora)


def descargar_lote(simbolos: list[str], temporalidad: str) -> dict[str, pd.DataFrame]:
    """Velas cerradas de varios activos. Los que falten no aparecen en el resultado."""
    intervalo, periodo = PEDIDO[temporalidad]
    salida = {}
    pendientes = list(simbolos)
    for intento in range(2):  # el segundo intento es solo para los que faltaron
        if intento:
            time.sleep(1)
        try:
            crudo = _bajar(pendientes, intervalo, periodo)
        except Exception:
            if not salida:
                raise
            break  # si falla el segundo intento, se conserva lo que ya llegó
        if crudo is not None and not crudo.empty:
            disponibles = set(crudo.columns.get_level_values(0))
            for s in pendientes:
                if s in disponibles:
                    df = preparar(crudo[s], temporalidad, tipo_mercado(s))
                    if not df.empty:
                        salida[s] = df
        pendientes = [s for s in pendientes if s not in salida]
        if not pendientes or not salida:
            break
    if not salida:
        raise ErrorDescarga(f"Sin respuesta para {len(simbolos)} activos")
    return salida


def dinero_diario(df: pd.DataFrame, sesiones: int = 20) -> float:
    """Promedio de dólares negociados por sesión (aproximado: cierre por volumen)."""
    por_dia = (df["Close"] * df["Volume"]).groupby(df.index.normalize()).sum()
    return float(por_dia.tail(sesiones).mean())
