"""Ficha de un activo: qué es, sus reportes y puntos a favor y en contra."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import pandas as pd
import yfinance as yf

PARECIDO = 0.02  # hasta 2 % de diferencia se considera "parecido a lo esperado"
AVISO_REPORTE_DIAS = 14
SIN_REGLA_DE_DEUDA = {"Financial Services", "Real Estate"}  # su negocio funciona con deuda


@dataclass
class Ficha:
    simbolo: str
    info: dict = field(default_factory=dict)
    reportes: list[dict] = field(default_factory=list)
    negocio: dict = field(default_factory=dict)
    proximo: date | None = None
    opciones: tuple = ()
    contenido: pd.DataFrame | None = None
    fallos: list[str] = field(default_factory=list)


def leer_reportes(hist: pd.DataFrame | None) -> list[dict]:
    """Últimos 4 trimestres con dato real y esperado, del más nuevo al más viejo."""
    if hist is None or hist.empty or not {"epsActual", "epsEstimate"} <= set(hist.columns):
        return []
    salida = []
    validos = hist.dropna(subset=["epsActual", "epsEstimate"]).sort_index(ascending=False)
    for fecha, f in validos.head(4).iterrows():
        real, esperado = float(f["epsActual"]), float(f["epsEstimate"])
        if esperado:
            sorpresa = (real - esperado) / abs(esperado)
        else:
            sorpresa = float((real > 0) - (real < 0))
        marca = "🟢 Mejor" if sorpresa > PARECIDO else "🔴 Peor" if sorpresa < -PARECIDO else "🟡 Parecido"
        salida.append({"trimestre": pd.Timestamp(fecha).date(), "real": real,
                       "esperado": esperado, "sorpresa": sorpresa if esperado else None,
                       "marca": marca})
    return salida


def leer_negocio(estado: pd.DataFrame | None) -> dict:
    """Ventas y ganancias del último trimestre frente al mismo trimestre del año anterior."""
    if estado is None or estado.empty:
        return {}
    fechas = sorted(pd.to_datetime(estado.columns), reverse=True)
    tabla = estado.set_axis(pd.to_datetime(estado.columns), axis=1)
    hace_un_ano = [f for f in fechas if 350 <= (fechas[0] - f).days <= 380]
    salida = {"trimestre": fechas[0].date()}
    for nombre, fila in (("ventas", "Total Revenue"), ("ganancia", "Net Income")):
        if fila not in tabla.index:
            continue
        actual = tabla.at[fila, fechas[0]]
        if pd.isna(actual):
            continue
        salida[nombre] = float(actual)
        if hace_un_ano and pd.notna(tabla.at[fila, hace_un_ano[0]]):
            salida[nombre + "_antes"] = float(tabla.at[fila, hace_un_ano[0]])
    return salida


def evaluar(f: Ficha) -> tuple[str, list[str], list[str]]:
    """Conclusión, puntos a favor y puntos en contra. No mira si la acción está cara."""
    favor, contra = [], []

    if len(f.reportes) >= 3:
        mejores = sum("Mejor" in r["marca"] for r in f.reportes)
        peores = sum("Peor" in r["marca"] for r in f.reportes)
        n = len(f.reportes)
        if mejores >= 3:
            favor.append(f"Superó lo esperado en {mejores} de sus últimos {n} reportes")
        elif peores >= 2:
            contra.append(f"Quedó por debajo de lo esperado en {peores} de sus últimos {n} reportes")

    v, v0 = f.negocio.get("ventas"), f.negocio.get("ventas_antes")
    if v is not None and v0:
        cambio = v / v0 - 1
        if cambio >= 0.05:
            favor.append(f"Sus ventas subieron {cambio:.0%} en un año")
        elif cambio < 0:
            contra.append(f"Sus ventas bajaron {-cambio:.0%} en un año")

    g, g0 = f.negocio.get("ganancia"), f.negocio.get("ganancia_antes")
    if g is not None:
        if g <= 0:
            contra.append("Perdió dinero en el último trimestre")
        else:
            favor.append("Ganó dinero en el último trimestre")
            if g0 is not None and g0 > 0:
                if g >= g0 * 1.05:
                    favor.append("Gana más que hace un año")
                elif g < g0 * 0.95:
                    contra.append("Gana menos que hace un año")

    deuda, ebitda = f.info.get("totalDebt"), f.info.get("ebitda")
    if deuda is not None and ebitda and ebitda > 0 and f.info.get("sector") not in SIN_REGLA_DE_DEUDA:
        anos = (deuda - (f.info.get("totalCash") or 0)) / ebitda
        if anos <= 2:
            favor.append("Tiene poca deuda para lo que genera")
        elif anos > 4:
            contra.append(f"Tiene mucha deuda: unas {anos:.0f} veces lo que genera en un año")

    if len(favor) + len(contra) < 3:
        return "Sin datos suficientes", favor, contra
    diferencia = len(favor) - len(contra)
    if diferencia >= 2:
        return "🟢 Más puntos a favor", favor, contra
    if diferencia <= -2:
        return "🔴 Más puntos en contra", favor, contra
    return "🟡 Mixta", favor, contra


def proximo_reporte(calendario: dict | None, hoy: date | None = None) -> date | None:
    hoy = hoy or date.today()
    fechas = [pd.Timestamp(x).date() for x in (calendario or {}).get("Earnings Date", [])]
    return min((x for x in fechas if x >= hoy), default=None)


def cargar_ficha(simbolo: str, tiene_reportes: bool) -> Ficha:
    """Pide cada dato por separado: si uno falla, los demás se muestran igual."""
    f = Ficha(simbolo)
    tk = yf.Ticker(simbolo)

    def pedir(nombre, funcion, vacio):
        try:
            valor = funcion()
            return vacio if valor is None else valor
        except Exception:  # yfinance lanza errores muy variados cuando Yahoo falla
            f.fallos.append(nombre)
            return vacio

    f.info = pedir("descripción", lambda: tk.info, {})
    es_fondo = f.info.get("quoteType") == "ETF"
    if es_fondo:
        f.contenido = pedir("contenido del fondo", lambda: tk.funds_data.top_holdings, None)
    elif tiene_reportes:
        f.reportes = pedir("reportes", lambda: leer_reportes(tk.earnings_history), [])
        f.negocio = pedir("ventas y ganancias", lambda: leer_negocio(tk.quarterly_income_stmt), {})
        f.proximo = pedir("próximo reporte", lambda: proximo_reporte(tk.calendar), None)
    if es_fondo or tiene_reportes:
        f.opciones = pedir("opciones", lambda: tk.options, ())
    return f
