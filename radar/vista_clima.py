"""Módulo 4: clima del mercado y sentimiento, con la idea de la opinión contraria."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from . import lectura, liquidez
from . import sentimiento as s
from .universo import ACCIONES, seleccionar
from .vista import _lote, por_lotes

AZUL, GRIS, NARANJA = "#4aa3df", "#8a8f98", "#e8833a"
MARCA = {"Favorable": "🟢", "Neutral": "🟡", "De cuidado": "🔴"}
TIPOS = {"cuidado": ("🔴 Ojo, cuidado", st.error), "oportunidad": ("🟢 Posible oportunidad", st.success),
         "vigilar": ("🟡 Para vigilar", st.warning)}


# Los errores no se guardan: así el siguiente intento vuelve a pedir el dato.
@st.cache_data(ttl=6 * 3600, show_spinner=False)
def _posiciones() -> pd.DataFrame:
    return s.leer_posiciones()


@st.cache_data(ttl=1800, show_spinner=False)
def _financiacion() -> dict:
    return s.leer_financiacion()


@st.cache_data(ttl=1800, show_spinner=False)
def _opciones(simbolo: str) -> dict:
    return s.leer_opciones(simbolo)


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def _liquidez(cual: str):
    return {"eeuu": liquidez.leer_eeuu, "europa": liquidez.leer_europa, "china": liquidez.leer_china,
            "cambios": liquidez.leer_cambios}[cual]()


@st.cache_data(ttl=1800, show_spinner=False)
def _credito() -> pd.DataFrame:
    return liquidez.leer_credito()


def _intentar(fallos: list[str], nombre: str, funcion, *args):
    try:
        return funcion(*args)
    except Exception:
        fallos.append(nombre)
        return None


def revisar(avance) -> dict:
    fallos: list[str] = []
    avance(0.02, "Precios de índices, dólar, petróleo, oro y Bitcoin")
    macro = {}
    for grupo in ([x for x in s.MACRO if not x.endswith(("=F", "-USD"))],
                  [x for x in s.MACRO if x.endswith("=F")], ["BTC-USD"]):
        macro.update(_intentar(fallos, "Yahoo: " + ", ".join(s.MACRO[x] for x in grupo),
                               _lote, tuple(grupo), "1d") or {})
    cierres = {k: v["Close"] for k, v in macro.items()}
    fallos += [f"Yahoo: {s.MACRO[x]}" for x in s.MACRO
               if x not in cierres and not any(s.MACRO[x] in f for f in fallos)]
    avance(0.15, "Compradores contra vendedores")
    posiciones = _intentar(fallos, "CFTC: compradores y vendedores en futuros", _posiciones)
    financiacion = _intentar(fallos, "Kraken: compras de Bitcoin con dinero prestado", _financiacion)
    avance(0.18, "Liquidez de Estados Unidos, Europa y China")
    dinero = liquidez.resumir(*(_intentar(fallos, nombre, _liquidez, cual) for cual, nombre in (
        ("eeuu", "Reserva Federal (FRED): liquidez de EE. UU."), ("europa", "Banco Central Europeo: M2"),
        ("china", "M2 y M1 de China"), ("cambios", "Yahoo: euro y yuan"))))
    credito = _intentar(fallos, "Yahoo: bonos de empresas", _credito)
    opciones = []
    for n, simbolo in enumerate(s.OPCIONES):
        avance(0.2 + 0.3 * n / len(s.OPCIONES), f"Opciones de {simbolo}")
        o = _intentar(fallos, f"Opciones de {simbolo}", _opciones, simbolo)
        if o:
            opciones.append(o)
    velas = {a.simbolo: df for a, df in por_lotes(
        seleccionar([ACCIONES], "500"), "1d",
        lambda p: avance(0.5 + 0.5 * p, "Las 500 acciones más grandes"), {}) if df is not None}
    amplitud = s.sobre_media(velas)
    if amplitud is None:
        fallos.append("Yahoo: las 500 acciones más grandes")
    return {"cierres": cierres, "posiciones": posiciones, "financiacion": financiacion,
            "opciones": pd.DataFrame(opciones), "amplitud": amplitud, "liquidez": dinero,
            "credito": credito, "fallos": fallos,
            "hora": pd.Timestamp.now(tz="America/Chicago")}


def _promedio_percentil(posiciones: pd.DataFrame | None, mercados: list[str]) -> float | None:
    if posiciones is None:
        return None
    p = posiciones.loc[posiciones["Mercado"].isin(mercados), "Percentil"].dropna()
    return None if p.empty else float(p.mean())


def _tarjeta(titulo: str, clima: dict | None, gente: dict | None) -> None:
    with st.container(border=True):
        st.markdown(f"### {titulo}")
        c1, c2 = st.columns(2)
        c1.markdown("Clima del mercado")
        c1.markdown(f"#### {MARCA[clima['nombre']]} {clima['nombre']}" if clima else "#### Sin datos")
        c2.markdown("La multitud")
        c2.markdown(f"#### {gente['nombre']} ({gente['valor']:.0f}/100)" if gente else "#### Sin datos")
        if gente:
            st.progress(gente["valor"] / 100)
            st.caption("0: todos venden. 100: todos compran. Promedio de "
                       + ", ".join(f"{k} ({v:.0f})" for k, v in gente["partes"].items()) + ".")
        if clima:
            with st.expander("Por qué"):
                for puntos, texto in clima["razones"]:
                    st.write(f"{ {1: '🟢', 0: '🟡', -1: '🔴'}[puntos]} {texto}")


def _barras(nombres, compra, vende, texto_compra: str, texto_vende: str, clave: str) -> None:
    fig = go.Figure()
    for valores, nombre, color in ((compra, texto_compra, AZUL), (vende, texto_vende, NARANJA)):
        fig.add_trace(go.Bar(y=list(nombres), x=list(valores), name=nombre, orientation="h",
                             marker_color=color, text=[f"{v:.0f} %" for v in valores],
                             textposition="inside", insidetextanchor="middle",
                             textfont=dict(color="#111111", size=14),
                             hovertemplate="%{y}: %{x:.1f} %<extra>" + nombre + "</extra>"))
    fig.add_vline(x=50, line_dash="dot", line_color="#ffffff")
    fig.update_layout(barmode="stack", height=70 + 42 * len(nombres), template="plotly_dark", bargap=0.3,
                      margin=dict(l=10, r=10, t=30, b=10), legend=dict(orientation="h", y=1.02, yanchor="bottom", traceorder="normal"),
                      xaxis=dict(range=[0, 100], visible=False), yaxis=dict(autorange="reversed"))
    st.plotly_chart(fig, width="stretch", key=clave)


def _que_hace(p: float | None) -> str:
    if p is None or pd.isna(p):
        return "Sin historia"
    return ("Compran mucho más de lo normal: cuidado" if p >= s.MUCHO else "Venden mucho más de lo normal: posible rebote" if p <= s.POCO
            else "Compran algo más de lo normal" if p > 60 else "Venden algo más de lo normal" if p < 40
            else "Normal")


def _compradores(res: dict) -> None:
    st.markdown("### ⚖️ Compradores contra vendedores")
    pos = res["posiciones"]
    if pos is None:
        st.info("La CFTC no respondió. Vuelve a intentarlo en unos minutos.")
    else:
        st.markdown("**Futuros: qué hacen los inversionistas pequeños**")
        _barras(pos["Mercado"], pos["Compradores"], pos["Vendedores"], "Compradores", "Vendedores", "g_cot")
        tabla = pd.DataFrame({
            "Mercado": pos["Mercado"], "Pequeños: compradores": pos["Compradores"],
            "Comparado con 3 años": pos["Percentil"], "Lectura contraria": pos["Percentil"].map(_que_hace),
            "Grandes: compradores": pos["Grandes"], "Grandes, 3 años": pos["Percentil grandes"]})
        entero = st.column_config.NumberColumn(format="%.0f")
        pct = st.column_config.NumberColumn(format="%.0f %%")
        st.dataframe(tabla, hide_index=True, width="stretch", column_config={
            "Pequeños: compradores": pct, "Grandes: compradores": pct, "Grandes, 3 años": entero,
            "Comparado con 3 años": st.column_config.ProgressColumn(
                format="%.0f", min_value=0, max_value=100,
                help="0: nunca habían comprado tan poco. 100: nunca habían comprado tanto.")})
        st.caption(f"Datos oficiales de la CFTC con fecha {pos['Fecha'].max():%d/%m/%Y}; salen una vez por "
                   "semana. En cada contrato hay un comprador y un vendedor: aquí se ve de qué lado están los "
                   "pequeños y los grandes fondos.")
    op = res["opciones"]
    if not op.empty:
        st.markdown("**Opciones: calls contra puts**")
        _barras(op["Activo"], op["Calls %"], op["Puts %"], "Calls (apuestan a que sube)",
                "Puts (apuestan a que baja o se protegen)", "g_opciones")
        st.caption(f"Volumen de la última sesión en los {s.VENCIMIENTOS} vencimientos más cercanos. En SPY y QQQ "
                   "es normal ver muchos puts, porque los fondos los usan como seguro. No hay historia gratis para "
                   "saber si hoy es extremo, así que esto no genera avisos.")
    f = res["financiacion"]
    if f:
        pagan = "los compradores a los vendedores" if f["anual"] >= 0 else "los vendedores a los compradores"
        st.metric("Bitcoin con dinero prestado: costo al año", f"{f['anual']:.1f} %",
                  help="Promedio de 7 días en Kraken. Si es muy alto, hay demasiados comprando con préstamo.")
        st.caption(f"Ahora pagan {pagan}.")


def _tabla_macro(cierres: dict[str, pd.Series]) -> None:
    st.markdown("### 🌍 Dólar, petróleo, oro, bonos y VIX")
    filas = []
    for simbolo in ("^GSPC", "^NDX", "BTC-USD", "^VIX", "DX-Y.NYB", "CL=F", "GC=F", "^TNX", "HYG"):
        c = cierres.get(simbolo)
        if c is None or len(c) < 21:
            continue
        puntos = simbolo in ("^TNX", "^VIX")
        dif = (lambda n: c.iloc[-1] - c.iloc[-1 - n]) if puntos else \
            (lambda n: 100 * (c.iloc[-1] / c.iloc[-1 - n] - 1))
        unidad = " pts" if puntos else " %"
        t = s.tendencia(c)
        filas.append({"Activo": s.MACRO[simbolo], "Valor": float(c.iloc[-1]),
                      "Semana": f"{dif(5):+.2f}{unidad}", "Mes": f"{dif(20):+.2f}{unidad}",
                      "Tendencia": {"Alcista": "▲ Sube", "Bajista": "▼ Baja"}.get(t, "Lateral")})
    if filas:
        st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch",
                     column_config={
            "Valor": st.column_config.NumberColumn(format="%.2f"),
            "Tendencia": st.column_config.TextColumn(
                help="Compara el precio con sus medias de 20 y 50 días. Puede decir Baja aunque el mes sea "
                     "positivo, si el precio viene cayendo en las últimas semanas.")})
    else:
        st.info("Yahoo no respondió. Vuelve a intentarlo en unos minutos.")


def _explicaciones(res: dict, clima: dict | None, gente: dict | None) -> None:
    medidas = lectura.medir(res["cierres"])
    parrafos = lectura.resumen(res["cierres"], medidas, clima, gente, res["liquidez"]["nombre"], res["credito"])
    if parrafos:
        with st.container(border=True):
            st.markdown("### 📝 A qué prestar atención hoy")
            for p in parrafos:
                st.markdown(p)
    textos, tranquilos = lectura.explicar(medidas)
    if textos:
        st.markdown("#### Qué significa cada movimiento")
        for t in textos:
            st.markdown(t)
    if tranquilos:
        st.caption("Sin movimientos fuera de lo normal este mes: " + ", ".join(s.MACRO[t] for t in tranquilos) + ".")
        with st.expander("¿Y qué pasaría si estos se mueven?"):
            for t in lectura.guia(tranquilos):
                st.markdown(t)
    st.caption("La app escribe estos textos sola, con reglas fijas y los precios de hoy. Dicen lo que **suele** "
               "pasar. No leen noticias, así que no saben la causa exacta de cada movimiento.")


def _dinero(dinero: dict, credito: pd.DataFrame | None) -> None:
    st.markdown("### 💧 Liquidez: cuánto dinero hay")
    if dinero["nombre"]:
        marca = {"Mejorando": "🟢", "Estable": "🟡", "Empeorando": "🔴"}[dinero["nombre"]]
        st.markdown(f"#### {marca} {dinero['nombre']}")
        for puntos, texto in dinero["razones"]:
            st.write(f"{ {1: '🟢', 0: '🟡', -1: '🔴'}[puntos]} {texto}")
        st.dataframe(dinero["tabla"], hide_index=True, width="stretch", column_config={
            "Qué mide": st.column_config.TextColumn(width=240),
            "Antes": st.column_config.TextColumn(help="Cuánto crecía hace 3 meses."),
            "Va": st.column_config.TextColumn(help="Acelera: ahora crece más rápido que hace 3 meses.")})
        with st.expander("Qué es cada cosa"):
            st.markdown(
                "- **Liquidez neta de la Fed:** el dinero que la Reserva Federal deja disponible para el mercado. "
                "Es todo lo que tiene la Fed, menos lo que guarda el gobierno en su cuenta y lo que los fondos "
                "dejan estacionado en ella.\n"
                "- **M1:** efectivo y cuentas que se usan a diario.\n"
                "- **M2:** la M1 más ahorros y depósitos. Es la medida que más se cita.\n"
                "- **M2 global:** suma de EE. UU., zona euro y China en dólares, con el cambio de moneda fijo.\n"
                "- Un billón es un millón de millones (en inglés, *trillion*).")
        st.caption("La M2 sale una vez al mes y con retraso. La liquidez es un viento de fondo, no una señal de "
                   "entrada: ha habido años en que la bolsa subió con la liquidez quieta o bajando.")
    else:
        st.info("Las fuentes de liquidez no respondieron. Vuelve a intentarlo en unos minutos.")
    st.markdown("#### Bonos de empresas: ¿quién presta con miedo?")
    if credito is None:
        st.info("Yahoo no respondió con los bonos de empresas.")
        return
    st.dataframe(credito.drop(columns="fuerza"), hide_index=True, width="stretch", column_config={
        "Mes": st.column_config.NumberColumn(format="%+.1f %%", help="Frente a los bonos del gobierno."),
        "3 meses": st.column_config.NumberColumn(format="%+.1f %%", help="Frente a los bonos del gobierno."),
        "Dato original": st.column_config.LinkColumn(display_text="Ver en FRED")})
    st.caption("Compara fondos de bonos de empresas (XBB, XB, XCCC, HYG) con bonos del gobierno (IEI). Si bajan "
               "frente al gobierno, hay miedo a que las empresas no paguen. El problema suele empezar en los CCC.")


def _historial(titulo: str, info: dict, clave: str) -> None:
    st.markdown(f"**{titulo}**")
    df = info["historico_df"]
    if not info["ok"] or df is None or df.empty:
        st.info("Sin respuesta en este momento.")
        return
    fig = go.Figure(go.Scatter(x=df["Fecha"], y=df["Score"], mode="lines", line=dict(color="#ffffff", width=2),
                               hovertemplate="%{x|%d/%m/%Y}: %{y:.0f}<extra></extra>"))
    fig.add_hrect(y0=75, y1=100, fillcolor=NARANJA, opacity=0.25, line_width=0,
                  annotation_text="Codicia extrema: cuidado", annotation_position="top left")
    fig.add_hrect(y0=0, y1=25, fillcolor=AZUL, opacity=0.25, line_width=0,
                  annotation_text="Miedo extremo: posible oportunidad", annotation_position="bottom left")
    fig.update_layout(height=280, template="plotly_dark", yaxis=dict(range=[0, 100]),
                      margin=dict(l=10, r=10, t=10, b=10))
    st.plotly_chart(fig, width="stretch", key=clave)


def _de_cnn(cnn: dict, texto: str) -> float | None:
    for c in cnn["componentes"]:
        if texto in c["Indicador CNN"] and c["Puntaje (0-100)"] != "N/D":
            return float(c["Puntaje (0-100)"])
    return None


def mostrar_clima(cnn: dict, cripto: dict) -> None:
    st.subheader("🌡️ Clima del mercado y sentimiento")
    st.write("Mira esto antes de buscar acciones. El **clima** dice cómo está el mercado. La **multitud** dice "
             "qué hace la gente: cuando casi todos compran, cuidado; cuando casi todos venden, puede haber "
             "oportunidad.")
    if st.button("🌡️ Revisar el clima ahora", type="primary"):
        barra = st.progress(0.0)
        st.session_state["clima"] = revisar(
            lambda p, t: barra.progress(min(p, 1.0), f"{t}… Puede tardar uno o dos minutos."))
        barra.empty()
    res = st.session_state.get("clima")
    if res:
        _resultado(res, cnn, cripto)
    st.markdown("### 😨 Miedo y codicia")
    c1, c2 = st.columns(2)
    with c1:
        _historial("Bolsa (CNN)", cnn, "g_cnn")
    with c2:
        _historial("Criptomonedas (Alternative.me)", cripto, "g_cripto")
    if cnn["componentes"]:
        with st.expander("Los 7 indicadores de CNN"):
            st.dataframe(pd.DataFrame(cnn["componentes"]), hide_index=True, width="stretch")
    st.caption("Otra encuesta útil: cada jueves, [AAII](https://www.aaii.com/sentimentsurvey) publica cuántos "
               "inversionistas esperan que la bolsa suba o baje.")


def _resultado(res: dict, cnn: dict, cripto: dict) -> None:
    m, pos, fin = res["cierres"], res["posiciones"], res["financiacion"]
    miedo_bolsa = cnn["score"] if cnn["ok"] else None
    miedo_cripto = cripto["score"] if cripto["ok"] else None
    st.caption(f"Revisado: {res['hora']:%d/%m/%Y %H:%M} (Chicago).")
    if res["fallos"]:
        st.warning("No respondieron: " + "; ".join(res["fallos"]) + ". Lo demás sí está al día.")
    clima = s.clima_bolsa(m, res["amplitud"])
    gente = s.multitud({"miedo y codicia": miedo_bolsa, "opciones según CNN": _de_cnn(cnn, "Put and Call"),
                        "pequeños en futuros": _promedio_percentil(pos, s.DE_BOLSA)})
    c1, c2 = st.columns(2)
    with c1:
        _tarjeta("🏛️ Bolsa", clima, gente)
    with c2:
        _tarjeta("₿ Bitcoin", s.clima_bitcoin(m), s.multitud({
            "miedo y codicia": miedo_cripto, "pequeños en futuros": _promedio_percentil(pos, ["Bitcoin"]),
            "compras con préstamo": fin["percentil"] if fin else None}))
    st.markdown("### 🔔 Ojo, puede pasar esto")
    lista = s.avisos(m, res["amplitud"], pos, fin, miedo_bolsa, miedo_cripto, res["credito"])
    if not lista:
        st.info("No hay nada extremo ahora mismo en los datos que respondieron.")
    for tipo, (titulo, caja) in TIPOS.items():
        textos = [t for k, t in lista if k == tipo]
        if textos:
            caja(f"**{titulo}**\n\n" + "\n".join(f"- {t}" for t in textos))
    st.caption("Son posibilidades, no predicciones. Un mercado eufórico puede seguir subiendo mucho tiempo. "
               "Úsalo para cuidar el riesgo, no como señal de compra o venta por sí solo.")
    _tabla_macro(m)
    _explicaciones(res, clima, gente)
    _dinero(res["liquidez"], res["credito"])
    _compradores(res)
