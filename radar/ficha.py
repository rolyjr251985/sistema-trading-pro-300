"""Ficha de un activo: qué es, sus reportes y puntos a favor y en contra."""
from __future__ import annotations

from time import sleep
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
    por_fecha_de_reporte: bool = False  # True si las fechas son del anuncio y no del trimestre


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


def leer_fechas(tabla: pd.DataFrame | None) -> list[dict]:
    """Lo mismo que `leer_reportes`, pero desde el calendario de reportes de Yahoo."""
    if tabla is None or tabla.empty:
        return []
    return leer_reportes(tabla.rename(columns={"Reported EPS": "epsActual",
                                               "EPS Estimate": "epsEstimate"}))


def leer_negocio(estado: pd.DataFrame | None) -> dict:
    """Ventas y ganancias del último trimestre frente al mismo trimestre del año anterior."""
    if estado is None or estado.empty:
        return {}
    fechas = sorted(pd.to_datetime(estado.columns), reverse=True)
    tabla = estado.set_axis(pd.to_datetime(estado.columns), axis=1)
    hace_un_ano = [f for f in fechas if 350 <= (fechas[0] - f).days <= 380]
    salida = {"trimestre": fechas[0].date(), "historia": _historia(tabla, fechas)}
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


def _historia(tabla: pd.DataFrame, fechas: list) -> list[dict]:
    """Ventas y ganancia de cada trimestre, del más viejo al más nuevo."""
    def valor(fila, fecha):
        x = tabla.at[fila, fecha] if fila in tabla.index else None
        return None if x is None or pd.isna(x) else float(x)

    filas = [{"trimestre": f.date(), "ventas": valor("Total Revenue", f), "ganancia": valor("Net Income", f)}
             for f in reversed(fechas)]
    return [x for x in filas if x["ventas"] is not None or x["ganancia"] is not None]


def _info_accion(info: dict | None) -> dict:
    """Con muchas consultas, Yahoo a veces manda solo una parte. Eso cuenta como incompleto."""
    return info if info and (info.get("sector") or info.get("marketCap")) else {}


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


def _insistir(funcion, intentos: int = 2, espera: float = 1.0):
    """Repite la consulta si falla o llega vacía.

    Cuando Yahoo rechaza una consulta, yfinance suele devolver una tabla vacía sin dar error.
    """
    error = None
    for n in range(intentos):
        if n:
            sleep(espera)
        try:
            valor = funcion()
            if valor:
                return valor
        except Exception as e:  # yfinance lanza errores muy variados cuando Yahoo falla
            error = e
    if error:
        raise error
    return None


def cargar_ficha(simbolo: str, tiene_reportes: bool) -> Ficha:
    """Pide cada dato por separado: si uno falla, los demás se muestran igual."""
    f = Ficha(simbolo)

    def nuevo():
        # Un Ticker recuerda sus respuestas vacías, así que cada intento usa uno nuevo.
        return yf.Ticker(simbolo)

    def pedir(nombre, funcion, vacio, obligatorio=True):
        try:
            valor = _insistir(funcion) if obligatorio else funcion()
        except Exception:
            valor = None
            obligatorio = True
        if valor is None and obligatorio:
            f.fallos.append(nombre)
        return vacio if valor is None else valor

    f.info = pedir("descripción", lambda: _info_accion(nuevo().info) if tiene_reportes else nuevo().info, {})
    es_fondo = f.info.get("quoteType") == "ETF"
    if es_fondo:
        f.contenido = pedir("contenido del fondo", lambda: nuevo().funds_data.top_holdings, None, False)
    elif tiene_reportes:
        f.reportes = pedir("reportes", lambda: leer_reportes(nuevo().earnings_history), [])
        if not f.reportes:  # segunda vía: otra página de Yahoo con los mismos datos
            f.reportes = pedir("reportes", lambda: leer_fechas(nuevo().get_earnings_dates(limit=8)),
                               [], False)
            if f.reportes:
                f.por_fecha_de_reporte = True
                f.fallos = [x for x in f.fallos if x != "reportes"]
        f.negocio = pedir("ventas y ganancias",
                          lambda: leer_negocio(nuevo().quarterly_income_stmt), {})
        f.proximo = pedir("próximo reporte", lambda: proximo_reporte(nuevo().calendar), None, False)
    if es_fondo or tiene_reportes:
        f.opciones = pedir("opciones", lambda: nuevo().options, (), False)
    f.fallos = list(dict.fromkeys(f.fallos))
    return f
