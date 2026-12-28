"""Módulo 5: informe completo de un activo."""
from __future__ import annotations

from typing import Callable

import pandas as pd
import streamlit as st

from . import datos, informe
from . import sentimiento as sent
from .ficha import Ficha
from .indicadores import revisar_temporalidad
from .universo import ACCIONES, cargar_universo, tipo_mercado
from .vista import _ficha, _lote, cambiar_observacion, leer_observacion, mostrar_ficha
from .vista_clima import _opciones, _posiciones
from .vista_confluencia import confluencia

TFS = list(informe.NOMBRE_TF)
REFERENCIA = "^GSPC"
# Qué mercado de futuros mira la CFTC para cada activo
EN_FUTUROS = {"^GSPC": "S&P 500", "ES=F": "S&P 500", "SPY": "S&P 500", "VOO": "S&P 500", "IVV": "S&P 500",
              "^NDX": "Nasdaq 100", "NQ=F": "Nasdaq 100", "QQQ": "Nasdaq 100", "^DJI": "Dow Jones",
              "YM=F": "Dow Jones", "DIA": "Dow Jones", "BTC-USD": "Bitcoin", "IBIT": "Bitcoin", "GC=F": "Oro",
              "GLD": "Oro", "IAU": "Oro", "CL=F": "Petróleo", "USO": "Petróleo"}


# Los errores no se guardan: así el siguiente intento vuelve a pedir el dato.
@st.cache_data(ttl=6 * 3600, max_entries=200, show_spinner=False)
def _expertos(simbolo: str) -> dict:
    return informe.leer_expertos(simbolo)


@st.cache_data(ttl=1800, max_entries=200, show_spinner=False)
def _noticias(simbolo: str) -> list[dict]:
    return informe.leer_noticias(simbolo)


def _o_nada(funcion, *args):
    try:
        return funcion(*args)
    except Exception:
        return None


def _elegir() -> str:
    universo = cargar_universo()
    opciones = list(universo)
    elegido = st.selectbox(
        "Escribe el nombre o el símbolo", opciones, index=opciones.index("NVDA"), accept_new_options=True,
        format_func=lambda s: f"{universo[s].nombre} ({s})" if s in universo else s, key="informe_activo",
        help="Por ejemplo: Bitcoin, oro, Apple o NVDA. Si un activo no está en la lista, escribe su símbolo de "
             "Yahoo Finance y pulsa Enter.")
    return (elegido or "").strip().upper()


def mostrar_informe(grafico_ema: Callable, grafico_medias: Callable, cnn: dict, cripto: dict) -> None:
    st.subheader("🔎 Informe completo de un activo")
    c1, c2 = st.columns([2, 1])
    with c1:
        simbolo = _elegir()
    tf = c2.selectbox("Temporalidad", TFS, index=2, format_func=lambda t: informe.NOMBRE_TF[t].capitalize(),
                      key="informe_tf")
    if not simbolo:
        return
    activo = cargar_universo().get(simbolo)
    es_accion = (tipo_mercado(simbolo) == "bolsa" and not simbolo.startswith("^")
                 and (activo is None or activo.grupo == ACCIONES))
    with st.spinner("Preparando el informe..."):
        velas = {}
        for t in TFS:
            velas.update({t: v for v in (_o_nada(_lote, (simbolo,), t) or {}).values()})
        if tf not in velas:
            st.warning(f"Yahoo no entregó precios de {simbolo} en {informe.NOMBRE_TF[tf]}. Revisa el símbolo o espera "
                       "un minuto.")
            return
        f = _o_nada(_ficha, simbolo, es_accion) or Ficha(simbolo)
        es_fondo = f.info.get("quoteType") == "ETF"
        referencia = (_o_nada(_lote, (REFERENCIA,), "1d") or {}).get(REFERENCIA)
        tec = informe.tecnico(velas, tf)
        precio = float(velas[min(velas, key=TFS.index)]["Close"].iloc[-1])  # el dato más reciente
        neg = informe.negocio(f) if es_accion and not es_fondo else None
        exp = informe.expertos(_o_nada(_expertos, simbolo) or {}, f.info, precio) if es_accion and not es_fondo else None
        sen = _sentimiento(simbolo, f, cnn, cripto)
        fin = informe.concluir(tf, tec, neg, exp, sen, f.proximo)
        rel = (informe.fuerza_relativa(velas["1d"]["Close"], None if referencia is None else referencia["Close"])
               if "1d" in velas and simbolo != REFERENCIA else None)
        noticias = _o_nada(_noticias, simbolo)

    nombre = activo.nombre if activo else f.info.get("shortName") or simbolo
    c1, c2 = st.columns([3, 1])
    c1.markdown(f"## {nombre} ({simbolo})")
    if activo:
        c2.button("Quitar de observación" if simbolo in leer_observacion() else "⭐ Poner en observación",
                  on_click=cambiar_observacion, args=(simbolo,))
    dia = informe.cambio_pct(velas["1d"]["Close"], 1) if "1d" in velas else None
    c1.markdown(f"**Último precio: {precio:,.2f}**" + (f" · última sesión {dia:+.1f} %" if dia is not None else ""))
    _tarjeta(fin, tec, neg, exp, sen, es_accion and not es_fondo)
    st.caption("El informe completo está al final de la página.")
    _temporalidades(velas)
    _medias_y_niveles(velas, tf, tec)
    t1, t2 = st.tabs(["Medias de 20, 40, 100 y 200", "EMA 10, 55, 200 y Squeeze"])
    with t1:
        grafico_medias(simbolo, nombre, tf)
    with t2:
        grafico_ema(simbolo, nombre, tf)
    mostrar_ficha(simbolo)
    _analisis(nombre, tf, fin, tec, neg, exp, sen, rel, noticias, f, es_accion and not es_fondo)


def _sentimiento(simbolo: str, f: Ficha, cnn: dict, cripto: dict) -> dict | None:
    opciones = _o_nada(_opciones, simbolo) if f.opciones else None
    futuros = None
    if simbolo in EN_FUTUROS:
        pos = _o_nada(_posiciones)
        if pos is not None:
            fila = pos[(pos["Mercado"] == EN_FUTUROS[simbolo]) & pos["Percentil"].notna()]
            futuros = fila.iloc[0].to_dict() if len(fila) else None
    es_cripto = tipo_mercado(simbolo) == "cripto" or simbolo == "IBIT"
    info = cripto if es_cripto else cnn
    miedo = ("las criptomonedas" if es_cripto else "la bolsa", float(info["score"])) if info["ok"] else None
    res, clima = st.session_state.get("clima"), None
    if res:
        c = (sent.clima_bitcoin(res["cierres"]) if es_cripto
             else sent.clima_bolsa(res["cierres"], res["amplitud"]))
        clima = c["nombre"] if c else None
    return informe.sentimiento(f.info, opciones, futuros, miedo, clima)


def _tarjeta(fin: dict, tec, neg, exp, sen, es_empresa: bool) -> None:
    with st.container(border=True):
        st.markdown(f"### {fin['color']} {fin['titulo']}")
        if fin["razones"]:
            st.write("Porque " + "; ".join(fin["razones"]) + ".")
        for col, (titulo, parte) in zip(st.columns(4), (("Técnico", tec), ("La empresa", neg), ("Expertos", exp),
                                                        ("Sentimiento", sen))):
            col.metric(titulo, ("Sin datos" if es_empresa else "No aplica") if parte is None else
                       {"🟢": "🟢 A favor", "🟡": "🟡 Mixto", "🔴": "🔴 En contra"}[parte["color"]])


def _temporalidades(velas: dict[str, pd.DataFrame]) -> None:
    st.markdown("#### ⏱️ Todas las temporalidades")
    filas, revisadas = [], {}
    for t in TFS:
        r = revisar_temporalidad(velas[t]) if t in velas else None
        if r is None:
            continue
        revisadas[t] = r
        d, c = r["divergencia"], velas[t]["Close"]
        filas.append({
            "Temporalidad": informe.NOMBRE_TF[t].capitalize(), "Tendencia": r["tendencia"], "RSI": round(r["rsi"], 1),
            "Extremo": r["extremo"],
            "Divergencia": "" if not d else ("Trivergencia " if d["triple"] else "Divergencia ")
            + ("alcista" if d["alcista"] else "bajista"),
            "Media de 200": "" if len(c) < 200 else "▲ Por encima" if c.iloc[-1] > c.tail(200).mean()
            else "▼ Por debajo"})
    st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch")
    c = confluencia(revisadas)
    if c:
        st.write(f"🎯 **Confluencia:** {c['mejor'].lower()} en {c['veces']} temporalidades a la vez.")


def _medias_y_niveles(velas: dict, tf: str, tec: dict | None) -> None:
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### 📏 Medias")
        st.dataframe(informe.tabla_medias(velas, tf), hide_index=True, width="stretch", column_config={
            "Valor": st.column_config.NumberColumn(format="%.2f"),
            "Distancia": st.column_config.NumberColumn(format="%+.1f %%")})
    if tec is None:
        return
    with c2:
        st.markdown("#### 🧱 Niveles importantes")
        precio, n = tec["precio"], tec["niveles"]
        filas = ([("Resistencia", x) for x in n["resistencias"][::-1]] + [("Última vela cerrada", precio)]
                 + [("Soporte", x) for x in n["soportes"]])
        st.dataframe(pd.DataFrame([{"Nivel": a, "Valor": x, "Distancia": 100 * (x / precio - 1)} for a, x in filas]),
                     hide_index=True, width="stretch", column_config={
                         "Valor": st.column_config.NumberColumn(format="%.2f"),
                         "Distancia": st.column_config.NumberColumn(format="%+.1f %%")})
        st.caption(f"En una vela de esta temporalidad se mueve normalmente {tec['atr']:,.2f} "
                   f"({100 * tec['atr'] / precio:.1f} %).")


def _lista(puntos) -> str:
    marca = {1: "🟢", 0: "🟡", -1: "🔴"}
    return "\n".join(f"- {marca[p]} {t}." for p, t in sorted(puntos, key=lambda x: -x[0]))


def _analisis(nombre: str, tf: str, fin, tec, neg, exp, sen, rel, noticias, f: Ficha, es_empresa: bool) -> None:
    st.markdown("---")
    st.markdown(f"## 🧠 Análisis completo de {nombre}")
    dice = {"🟢": "está a favor", "🟡": "está mezclado", "🔴": "está en contra"}

    st.markdown(f"### 1. Análisis técnico ({informe.NOMBRE_TF[tf]})")
    if tec:
        st.markdown(f"**{tec['color']} El técnico {dice[tec['color']]}.**\n\n" + _lista(tec["puntos"]))
        if rel:
            st.markdown(_lista([rel]))
    else:
        st.write("No hay velas suficientes en esta temporalidad.")

    st.markdown("### 2. Análisis fundamental: cómo va el negocio")
    if neg:
        st.markdown(f"**{neg['color']} El negocio {dice[neg['color']]}.**\n\n" + _lista(neg["puntos"]))
        if f.proximo:
            st.write(f"📅 Próximo reporte: {f.proximo:%d/%m/%Y}. Ese día el precio puede saltar en cualquier dirección.")
    elif es_empresa:
        st.write("Yahoo no entregó suficientes datos de la empresa. Espera un minuto y vuelve a pedirlos en la ficha de arriba.")
    else:
        st.write("No aplica: los fondos, índices, futuros y criptomonedas no presentan "
                 "reportes de ganancias.")

    st.markdown("### 3. Qué dicen los expertos")
    if exp:
        st.markdown(f"**{exp['color']} La opinión de los analistas {dice[exp['color']]}.**\n\n" + _lista(exp["puntos"]))
        st.caption("Los analistas casi siempre recomiendan comprar, y suelen cambiar de opinión después de que el "
                   "precio se movió. Fíjate más en si están mejorando o empeorando su opinión.")
    else:
        st.write("No hay opiniones de analistas para este activo.")

    st.markdown("### 4. Sentimiento: qué hace la gente")
    if sen:
        st.markdown(f"**{sen['color']} El sentimiento {dice[sen['color']]}.**\n\n" + _lista(sen["puntos"]))
        if st.session_state.get("clima") is None:
            st.caption("Si antes revisas el módulo 4, aquí también se tiene en cuenta el clima del mercado.")
    else:
        st.write("Sin datos de sentimiento en este momento.")

    st.markdown("### 5. Qué está pasando: noticias")
    if noticias:
        for n in noticias:
            titulo = n["titulo"].replace("[", "(").replace("]", ")").replace("$", "\\$")
            st.markdown(f"- {n['hora'].tz_convert('America/Chicago'):%d/%m} · [{titulo}]({n['enlace']}) · {n['medio']}")
        st.caption("Titulares en inglés, de los últimos 14 días. La app no los interpreta: léelos antes de decidir. "
                   "Para verlos en español, haz clic derecho en la página y elige «Traducir».")
    else:
        st.write("Yahoo no mostró noticias recientes de este activo.")

    with st.container(border=True):
        st.markdown(f"### {fin['color']} Conclusión: {fin['titulo'].lower()}")
        if fin["razones"]:
            st.write("Porque " + "; ".join(fin["razones"]) + ".")
        if neg and tec and neg["color"] != tec["color"]:
            st.write({("🟢", "🔴"): "La empresa va bien, pero el precio no. Una buena empresa puede seguir cayendo: "
                                    "conviene esperar a que el gráfico mejore.",
                      ("🔴", "🟢"): "El precio sube, pero los números de la empresa son débiles. La subida tiene menos "
                                    "respaldo."}.get((neg["color"], tec["color"]),
                                                     "La empresa y el precio no dicen lo mismo, así que conviene "
                                                     "ir con calma."))
        if fin["falta"]:
            st.markdown("**Lo que está en contra ahora:**\n" + "\n".join(f"- {t}." for t in fin["falta"]))
        if tec:
            soporte = tec["niveles"]["soportes"][0] if tec["niveles"]["soportes"] else None
            st.markdown(
                "**Niveles para vigilar:** " + "; ".join(x for x in (
                    f"si supera {tec['techo']:,.2f}, gana fuerza" if tec["techo"] else "",
                    f"si pierde {soporte:,.2f}, empeora" if soporte else "",
                    f"la idea de compra quedaría anulada por debajo de {tec['limite']:,.2f}") if x) + ".")
        st.caption("Esto lo calculan reglas fijas con datos públicos. No conoce tu dinero ni tu situación, y todavía no "
                   "está probado con datos históricos. Es una ayuda para decidir, no una orden de compra.")
