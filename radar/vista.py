"""Pantallas del radar y de la ficha."""
from __future__ import annotations

import time
from datetime import date
from typing import Callable, Iterator

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from . import datos, indicadores
from .ficha import AVISO_REPORTE_DIAS, Ficha, cargar_ficha, evaluar
from .universo import (ACCIONES, FECHA_INDICES, OPCIONES_ACCIONES, Activo, a_que_se_dedica,
                       cargar_universo, grupos, indices_de, seleccionar, tipo_mercado)

OBSERVACION = "⭐ En observación"
VOLUMEN_MINIMO = 10_000_000  # dólares por día; solo se aplica a las acciones
CUANTOS_PRIMERO = 20
TEMPORALIDADES = {"Diario": "1d", "Semanal": "1w", "4 horas": "4h", "1 hora": "1h"}


# ---------------------------------------------------------------- En observación
def leer_observacion() -> list[str]:
    """La lista vive en la dirección de la página, para poder guardarla en favoritos."""
    texto = st.query_params.get("obs", "")
    return [s for s in dict.fromkeys(texto.split(",")) if s]


def cambiar_observacion(simbolo: str) -> None:
    lista = leer_observacion()
    if simbolo in lista:
        lista.remove(simbolo)
    else:
        lista.append(simbolo)
    if lista:
        st.query_params["obs"] = ",".join(lista)
    else:
        st.query_params.pop("obs", None)


# ---------------------------------------------------------------- Escaneo
@st.cache_data(ttl=900, max_entries=60, show_spinner=False)
def _lote(simbolos: tuple[str, ...], temporalidad: str) -> dict[str, pd.DataFrame]:
    return datos.descargar_lote(list(simbolos), temporalidad)


def por_lotes(activos: list[Activo], temporalidad: str, avance: Callable[[float], None],
              estado: dict) -> Iterator[tuple[Activo, pd.DataFrame | None]]:
    """Descarga los activos por partes y entrega sus velas (None si no llegaron)."""
    por_mercado: dict[str, list[Activo]] = {}
    for a in activos:
        por_mercado.setdefault(a.mercado, []).append(a)
    # Cada mercado va aparte porque sus horarios son distintos.
    lotes = [lista[i:i + datos.TAMANO_LOTE] for lista in por_mercado.values()
             for i in range(0, len(lista), datos.TAMANO_LOTE)]
    for n, lote in enumerate(lotes):
        velas = {}
        if estado.get("fallos", 0) < 2:  # si Yahoo está bloqueando, insistir lo empeora
            try:
                velas = _lote(tuple(a.simbolo for a in lote), temporalidad)
                estado["fallos"] = 0
            except Exception:
                estado["fallos"] = estado.get("fallos", 0) + 1
        for a in lote:
            yield a, velas.get(a.simbolo)
        avance((n + 1) / len(lotes))


def se_negocia_poco(a: Activo, df: pd.DataFrame, temporalidad: str) -> bool:
    return (a.grupo == ACCIONES and temporalidad != "1w"
            and datos.dinero_diario(df) < VOLUMEN_MINIMO)


def escanear(activos: list[Activo], temporalidad: str, avance: Callable[[float], None]) -> dict:
    """Revisa los activos y dice también cuáles no pudo revisar."""
    filas, sin_datos, poca_historia, poco_volumen = [], [], [], []
    estado: dict = {}
    for a, df in por_lotes(activos, temporalidad, avance, estado):
        if df is None:
            sin_datos.append(a.simbolo)
            continue
        if se_negocia_poco(a, df, temporalidad):
            poco_volumen.append(a.simbolo)
            continue
        r = indicadores.analizar(df)
        if r is None:
            poca_historia.append(a.simbolo)
            continue
        filas.append({
            "Símbolo": a.simbolo, "Nombre": a.nombre, "Grupo": a.grupo,
            "Precio": r["precio"],
            "Día %": None if temporalidad == "1w" else r["dia"], "Semana %": r["semana"],
            "RSI": r["rsi"], "Candidato": r["tipo"], "Motivo": r["motivo"], "Fuerza": r["fuerza"],
            "Última vela": df.index[-1],
        })
    tabla = pd.DataFrame(filas)
    if not tabla.empty:
        tabla["_extremo"] = (tabla["RSI"] - 50).abs()
        tabla = (tabla.sort_values(["Fuerza", "_extremo"], ascending=False)
                 .drop(columns="_extremo").reset_index(drop=True))
    return {"tabla": tabla, "sin_datos": sin_datos, "poca_historia": poca_historia,
            "poco_volumen": poco_volumen, "bloqueado": estado.get("fallos", 0) >= 2,
            "temporalidad": temporalidad, "hora": pd.Timestamp.now(tz="America/Chicago")}


# ---------------------------------------------------------------- Tablas
FORMATO = {
    "Precio": st.column_config.NumberColumn(format="%.2f"),
    "Día %": st.column_config.NumberColumn(format="%+.1f"),
    "Semana %": st.column_config.NumberColumn(format="%+.1f"),
    "RSI": st.column_config.NumberColumn(format="%.0f"),
    "Nombre": st.column_config.TextColumn(width=170),
    "Candidato": st.column_config.TextColumn(width=85),
    "Motivo": st.column_config.TextColumn(
        width=240, help="Muy vendida: RSI de 30 o menos. Muy comprada: RSI de 70 o más. "
                        "Divergencia: el precio y el RSI van en direcciones contrarias; entre "
                        "paréntesis, hace cuántas velas. ✓: el Squeeze Momentum lo confirma."),
    "Fuerza": st.column_config.NumberColumn(
        help="Sirve para ordenar: suma puntos por RSI extremo y por divergencia. "
             "No es una probabilidad de ganar."),
    "Última vela": st.column_config.DatetimeColumn(format="DD/MM/YYYY HH:mm"),
}


def _al_elegir(clave: str, simbolos: list[str], destino: str) -> None:
    filas = st.session_state[clave].selection.rows
    if filas:
        st.session_state[destino] = simbolos[filas[0]]


def tabla_con_clic(df: pd.DataFrame, clave: str, destino: str = "radar_elegido",
                   formato: dict | None = None) -> None:
    """Tabla en la que hacer clic en una fila guarda su símbolo en `destino`."""
    simbolos = df["Símbolo"].tolist()
    st.dataframe(df.drop(columns="Grupo"), hide_index=True, width="stretch",
                 column_config=formato or FORMATO, key=clave, selection_mode="single-row",
                 on_select=lambda: _al_elegir(clave, simbolos, destino))


def avisar_faltantes(res: dict) -> None:
    if res["bloqueado"]:
        st.error("Yahoo Finance dejó de responder, probablemente por demasiadas consultas. "
                 "Espera unos minutos y vuelve a escanear. Los resultados están incompletos.")
    detalle = {"No se pudieron descargar": res["sin_datos"],
               "Tienen muy poca historia": res["poca_historia"],
               "Se negocian poco (menos de 10 millones de dólares al día)": res["poco_volumen"]}
    total = sum(map(len, detalle.values()))
    if total:
        with st.expander(f"⚠️ {total} activos quedaron fuera de esta lista"):
            for texto, simbolos in detalle.items():
                if simbolos:
                    st.write(f"**{texto} ({len(simbolos)}):** {', '.join(simbolos)}")


def elegir_universo(clave: str) -> list[Activo]:
    """Controles para elegir grupos y acciones. Lo que está en observación se incluye siempre."""
    c1, c2 = st.columns([2, 1])
    elegidos = c1.multiselect("Grupos", grupos(), default=grupos(), key=f"{clave}_grupos")
    cuales = OPCIONES_ACCIONES[c2.selectbox("Acciones", list(OPCIONES_ACCIONES),
                                            disabled=ACCIONES not in elegidos,
                                            key=f"{clave}_acciones")]
    return con_observacion(seleccionar(elegidos, cuales))


def con_observacion(activos: list[Activo]) -> list[Activo]:
    universo, ya = cargar_universo(), {a.simbolo for a in activos}
    return activos + [universo[s] for s in leer_observacion() if s in universo and s not in ya]


def mostrar_detalle(simbolo: str, temporalidad: str,
                    grafico: Callable[[str, str, str], None]) -> None:
    """Nombre, botón de observación, gráfico y ficha del activo elegido."""
    a = cargar_universo()[simbolo]
    c1, c2 = st.columns([3, 1])
    c1.markdown(f"### {a.nombre} ({a.simbolo})")
    c2.button("Quitar de observación" if simbolo in leer_observacion() else "⭐ Poner en observación",
              on_click=cambiar_observacion, args=(simbolo,))
    grafico(simbolo, a.nombre, temporalidad)
    mostrar_ficha(simbolo)


# ---------------------------------------------------------------- Pantalla del radar
def mostrar_radar(grafico: Callable[[str, str, str], None]) -> None:
    st.subheader("📡 Radar del mercado")
    st.write("Revisa todo el mercado y te muestra **qué activos merecen que los investigues**. "
             "No dice comprar ni vender.")

    observacion = leer_observacion()
    temporalidad = TEMPORALIDADES[st.selectbox("Temporalidad", list(TEMPORALIDADES))]
    activos = elegir_universo("radar")

    if st.button(f"📡 Escanear {len(activos)} activos", type="primary", disabled=not activos):
        barra = st.progress(0.0, "Descargando precios. Puede tardar unos minutos.")
        st.session_state["radar"] = escanear(activos, temporalidad, barra.progress)
        st.session_state.pop("radar_elegido", None)
        barra.empty()

    res = st.session_state.get("radar")
    if res is None:
        st.info("Elige lo que quieres revisar y pulsa **Escanear**.")
        return
    avisar_faltantes(res)
    tabla = res["tabla"]
    if tabla.empty:
        st.warning("No se pudo revisar ningún activo.")
        return

    nombre_tf = next(k for k, v in TEMPORALIDADES.items() if v == res["temporalidad"])
    st.caption(f"Revisados: {len(tabla)}. Temporalidad: {nombre_tf}. "
               f"Hora del escaneo: {res['hora']:%d/%m/%Y %H:%M} (Chicago). "
               "Solo se usan velas ya cerradas, así que el precio puede no ser el de este momento.")

    presentes = [g for g in grupos() if (tabla["Grupo"] == g).any()]
    vista = st.radio("Ver", ["Todos", *presentes, OBSERVACION], horizontal=True, key="radar_ver")
    if vista == OBSERVACION:
        parte = tabla[tabla["Símbolo"].isin(observacion)]
        avisos = parte
        st.caption("Para no perder esta lista, guarda la dirección de esta página en tus favoritos "
                   "después de agregar o quitar activos.")
    else:
        parte = tabla if vista == "Todos" else tabla[tabla["Grupo"] == vista]
        avisos = parte[parte["Candidato"] != ""]

    base = f"radar_{res['hora'].value}_{vista}_{len(parte)}"
    if avisos.empty:
        st.info("Ningún activo con aviso aquí." if vista != OBSERVACION
                else "Todavía no hay activos en observación. Haz clic en uno y márcalo con ⭐.")
    else:
        primeros, resto = avisos.head(CUANTOS_PRIMERO), avisos.iloc[CUANTOS_PRIMERO:]
        titulo = OBSERVACION if vista == OBSERVACION else "🔥 Avisos más importantes"
        st.markdown(f"#### {titulo} ({len(primeros)})")
        st.caption("Haz clic en la casilla de una fila para ver su gráfico y su ficha.")
        tabla_con_clic(primeros, base + "_primeros")
        if len(resto):
            nombre = "Más activos en observación" if vista == OBSERVACION else "🔔 Avisos intermedios"
            with st.expander(f"**{nombre} ({len(resto)})**"):
                tabla_con_clic(resto, base + "_resto")
    if vista != OBSERVACION and len(parte) > len(avisos):
        with st.expander(f"**⚪ Sin avisos ({len(parte) - len(avisos)})**"):
            st.caption("Se revisaron y hoy no tienen nada especial. No significa que sean malos.")
            tabla_con_clic(parte[parte["Candidato"] == ""], base + "_sin")

    elegido = st.session_state.get("radar_elegido")
    if elegido in cargar_universo():
        st.markdown("---")
        mostrar_detalle(elegido, res["temporalidad"], grafico)


# ---------------------------------------------------------------- Ficha
class _Incompleta(Exception):
    """Lleva la ficha a la que le faltan datos, para mostrarla sin guardarla en memoria."""

    def __init__(self, ficha: Ficha):
        super().__init__(ficha.simbolo)
        self.ficha = ficha


@st.cache_data(ttl=6 * 3600, max_entries=300, show_spinner="Buscando información...")
def _ficha_completa(simbolo: str, tiene_reportes: bool) -> Ficha:
    f = cargar_ficha(simbolo, tiene_reportes)
    if f.fallos:
        raise _Incompleta(f)  # Streamlit no guarda los errores: la próxima vez se vuelve a pedir
    return f


def _ficha(simbolo: str, tiene_reportes: bool) -> Ficha:
    """Las fichas completas duran 6 horas; las incompletas, 2 minutos."""
    parciales = st.session_state.setdefault("fichas_parciales", {})
    hora, guardada = parciales.get(simbolo, (0, None))
    if guardada is not None and time.time() - hora < 120:
        return guardada
    try:
        f = _ficha_completa(simbolo, tiene_reportes)
        parciales.pop(simbolo, None)
        return f
    except _Incompleta as e:
        parciales[simbolo] = (time.time(), e.ficha)
        return e.ficha


def _dinero(valor: float, moneda: str) -> str:
    for limite, nombre in ((1e9, "mil millones"), (1e6, "millones")):
        if abs(valor) >= limite:
            return f"{valor / limite:,.1f} {nombre} {moneda}"
    return f"{valor:,.0f} {moneda}"


def _linea_negocio(f: Ficha, clave: str, nombre: str, moneda: str) -> None:
    actual = f.negocio.get(clave)
    if actual is None:
        st.write(f"**{nombre}:** sin datos")
        return
    texto = f"**{nombre}:** {_dinero(actual, moneda)}"
    antes = f.negocio.get(clave + "_antes")
    if antes and antes > 0:
        texto += f" ({actual / antes - 1:+.0%} frente a hace un año)"
    st.write(texto)


def mostrar_ficha(simbolo: str) -> None:
    """Se usa en el radar y en la búsqueda individual."""
    activo = cargar_universo().get(simbolo)
    tiene_reportes = (tipo_mercado(simbolo) == "bolsa" and not simbolo.startswith("^")
                      and (activo is None or activo.grupo == ACCIONES))
    try:
        f = _ficha(simbolo, tiene_reportes)
    except Exception:
        f = Ficha(simbolo, fallos=["los datos de Yahoo Finance"])

    if f.fallos:
        c1, c2 = st.columns([3, 1])
        c1.warning(f"Yahoo no entregó: {', '.join(f.fallos)}. Suele pasar después de muchas "
                   "consultas. Espera un minuto y pulsa el botón.")
        c2.button("🔄 Volver a pedir", key=f"reintentar_{simbolo}",
                  on_click=lambda: st.session_state["fichas_parciales"].pop(simbolo, None))

    st.markdown("#### 📄 Qué es")
    if activo and activo.descripcion:
        st.write(activo.descripcion)
    elif activo and activo.sector:
        pais = f" País: {activo.pais}." if activo.pais else ""
        st.write(f"Empresa del sector **{activo.sector}**.{pais}")
    elif not f.info.get("longBusinessSummary"):
        st.write("Sin descripción.")
    if tiene_reportes and f.info.get("quoteType") != "ETF":
        _datos_empresa(simbolo, f.info)
    if f.info.get("longBusinessSummary"):
        with st.expander("Descripción completa de Yahoo Finance (en inglés)"):
            st.write(f.info["longBusinessSummary"])

    if f.contenido is not None and not f.contenido.empty:
        st.markdown("#### 🧺 Lo que más pesa en el fondo")
        t = f.contenido.reset_index()
        t = t.set_axis(["Símbolo", "Nombre", "Peso %"], axis=1) if t.shape[1] == 3 else t
        if "Peso %" in t:
            t["Peso %"] = (t["Peso %"].astype(float) * 100).round(1)
        st.dataframe(t, hide_index=True, width="stretch")

    es_fondo = f.info.get("quoteType") == "ETF"
    if tiene_reportes and not es_fondo:
        _mostrar_reportes(f)
    if f.opciones:
        st.write(f"**Opciones:** sí tiene. Próximo vencimiento: {f.opciones[0]}.")
    elif (tiene_reportes or es_fondo) and "opciones" not in f.fallos and f.info:
        st.write("**Opciones:** Yahoo no muestra opciones para este activo.")


def _datos_empresa(simbolo: str, info: dict) -> None:
    industria, empleados, valor = info.get("industry"), info.get("fullTimeEmployees"), info.get("marketCap")
    lineas = []
    if industria:
        lineas.append(f"**A qué se dedica:** {a_que_se_dedica(industria)}")
    indices = indices_de(simbolo)
    lineas.append("**Índices:** " + (", ".join(indices) if indices else
                                     "no está en el S&P 500, el Nasdaq 100 ni el Dow Jones"))
    if valor:
        lineas.append(f"**Vale en bolsa:** {_dinero(valor, info.get('currency') or '')}")
    if empleados:
        lineas.append(f"**Empleados:** {empleados:,}")
    st.markdown("\n".join(f"- {x}" for x in lineas))
    st.caption(f"Nasdaq 100 y Dow Jones revisados el {FECHA_INDICES}.")


def _grafico_ventas(f: Ficha) -> None:
    h = f.negocio.get("historia") or []
    if len(h) < 2:
        return
    fig = go.Figure()
    for clave, nombre, tono in (("ventas", "Ventas", "#4aa3df"), ("ganancia", "Ganancia", "#58b368")):
        fig.add_trace(go.Bar(x=[f"{x['trimestre']:%m/%Y}" for x in h], name=nombre, marker_color=tono,
                             y=[None if x[clave] is None else x[clave] / 1e6 for x in h],
                             hovertemplate="%{x}: %{y:,.0f} millones<extra>" + nombre + "</extra>"))
    fig.update_layout(barmode="group", height=280, template="plotly_dark", margin=dict(l=10, r=10, t=30, b=10),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom"),
                      xaxis=dict(type="category"), yaxis=dict(title=f"Millones {f.info.get('financialCurrency') or ''}"))
    st.markdown("**Ventas y ganancia por trimestre**")
    st.plotly_chart(fig, width="stretch", key=f"ventas_{f.simbolo}")


def _mostrar_reportes(f: Ficha) -> None:
    if f.proximo:
        dias = (f.proximo - date.today()).days
        texto = f"Próximo reporte: {f.proximo:%d/%m/%Y} (en {dias} días). La fecha puede cambiar."
        if dias <= AVISO_REPORTE_DIAS:
            st.warning(f"⚠️ {texto} El precio puede dar un salto fuerte ese día.")
        else:
            st.write(f"📅 {texto}")
    else:
        st.write("📅 Próximo reporte: sin datos")

    st.markdown("#### 🧾 Últimos reportes")
    fecha = "Fecha del reporte" if f.por_fecha_de_reporte else "Trimestre que terminó"
    if f.reportes:
        st.dataframe(pd.DataFrame([{
            fecha: r["trimestre"], "Ganó por acción": r["real"],
            "Se esperaba": r["esperado"],
            "Diferencia %": None if r["sorpresa"] is None else round(r["sorpresa"] * 100, 1),
            "Resultado": r["marca"]} for r in f.reportes]), hide_index=True, width="stretch",
            column_config={
                fecha: st.column_config.DateColumn(format="DD/MM/YYYY"),
                "Ganó por acción": st.column_config.NumberColumn(format="%.2f"),
                "Se esperaba": st.column_config.NumberColumn(format="%.2f")})
    else:
        st.write("Sin datos de reportes.")

    st.markdown("#### 🏭 Cómo va el negocio")
    moneda = f.info.get("financialCurrency") or ""
    if f.negocio.get("trimestre"):
        st.caption(f"Trimestre que terminó el {f.negocio['trimestre']:%d/%m/%Y}")
    _linea_negocio(f, "ventas", "Ventas", moneda)
    _linea_negocio(f, "ganancia", "Ganancia", moneda)
    _grafico_ventas(f)
    deuda, efectivo = f.info.get("totalDebt"), f.info.get("totalCash")
    st.write(f"**Deuda:** {_dinero(deuda, moneda) if deuda is not None else 'sin datos'}. "
             f"**Efectivo:** {_dinero(efectivo, moneda) if efectivo is not None else 'sin datos'}.")
    pe = f.info.get("forwardPE")
    if pe and pe > 0:
        st.write(f"**Precio frente a lo que se espera que gane:** {pe:.0f} veces. "
                 "Un número alto significa que el mercado ya espera mucho de ella.")

    conclusion, favor, contra = evaluar(f)
    st.markdown(f"#### ⚖️ Resumen: {conclusion}")
    c1, c2 = st.columns(2)
    c1.markdown("**A favor**\n" + "\n".join(f"- {x}" for x in favor or ["Nada destacado"]))
    c2.markdown("**En contra**\n" + "\n".join(f"- {x}" for x in contra or ["Nada destacado"]))
    st.caption("Resume cómo va la empresa, no si la acción va a subir. No tiene en cuenta si el "
               "precio está caro. Una buena empresa puede caer, incluso después de un buen reporte.")
