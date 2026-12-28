"""Módulo 2: sobreventa, sobrecompra, divergencias y trivergencias en varias temporalidades."""
from __future__ import annotations

from typing import Callable

import pandas as pd
import streamlit as st

from . import indicadores
from .universo import CRIPTOS, Activo, cargar_universo, seleccionar
from .vista import (CUANTOS_PRIMERO, avisar_faltantes, con_observacion, elegir_universo,
                    leer_observacion, mostrar_detalle, por_lotes, se_negocia_poco, tabla_con_clic)

TEMPORALIDADES = {"1 hora": "1h", "4 horas": "4h", "Diario": "1d", "Semanal": "1w"}
CORTO = {"1h": "1H", "4h": "4H", "1d": "1D", "1w": "1S", "1mo": "1M"}
VISTAS = {
    "Todo": lambda t: t["Sobrecompra / Sobreventa"].ne("") | t["Divergencia"].ne(""),
    "Extremo + divergencia": lambda t: (t["Sobrecompra / Sobreventa"].ne("")
                                        & t["Divergencia"].ne("") & t["Hacia"].ne("Mixto")),
    "Sobreventa": lambda t: t["Sobrecompra / Sobreventa"].str.contains("Sobreventa"),
    "Sobrecompra": lambda t: t["Sobrecompra / Sobreventa"].str.contains("Sobrecompra"),
    "Divergencia alcista": lambda t: t["Divergencia"].str.contains("Alcista"),
    "Divergencia bajista": lambda t: t["Divergencia"].str.contains("Bajista"),
    "Divergencia con volumen": lambda t: t["Volumen confirma"].ne(""),
    "Trivergencia": lambda t: t["Trivergencia"].ne(""),
    "Criptos": lambda t: (t["Grupo"].eq(CRIPTOS)
                          & (t["Sobrecompra / Sobreventa"].ne("") | t["Divergencia"].ne(""))),
}


def resumir(por_tf: dict[str, dict]) -> dict:
    """Une lo que se vio en cada temporalidad en una sola fila."""
    alza = baja = 0
    extremos: dict[str, list[str]] = {}
    divs: dict[str, list[str]] = {}
    triples, con_volumen = [], []
    for tf, r in por_tf.items():
        if r["extremo"]:
            extremos.setdefault(r["extremo"], []).append(CORTO[tf])
            alza += r["extremo"] == "Sobreventa"
            baja += r["extremo"] == "Sobrecompra"
        d = r["divergencia"]
        if d:
            sentido = "Alcista" if d["alcista"] else "Bajista"
            divs.setdefault(sentido, []).append(CORTO[tf])
            puntos = 3 if d["triple"] else 2
            alza, baja = (alza + puntos, baja) if d["alcista"] else (alza, baja + puntos)
            if d["volumen"]:
                con_volumen.append(CORTO[tf])
            if d["triple"]:
                triples.append(f"{sentido} {CORTO[tf]} ({len(d['indicadores'])} de 4)")

    def unir(partes: dict[str, list[str]]) -> str:
        return " | ".join(f"{k} {', '.join(v)}" for k, v in partes.items())

    return {"Sobrecompra / Sobreventa": unir(extremos), "Divergencia": unir(divs),
            "Volumen confirma": ", ".join(con_volumen),
            "Trivergencia": ", ".join(triples),
            "Hacia": "Mixto" if alza and baja else "Alza" if alza else "Baja" if baja else "",
            # Si las temporalidades se contradicen, las señales se restan.
            "Fuerza": abs(alza - baja)}


def escanear(activos: list[Activo], tfs: list[str], avance: Callable[[float], None],
             extra: Callable[[str, str, pd.DataFrame], None] | None = None) -> dict:
    """Revisa cada activo en cada temporalidad. `extra` recibe símbolo, temporalidad y velas."""
    vistos: dict[str, dict[str, dict]] = {a.simbolo: {} for a in activos}
    precio: dict[str, tuple] = {}
    sin_datos, poca_historia, poco_volumen = set(), set(), set()
    estado: dict = {}
    for n, tf in enumerate(tfs):
        for a, df in por_lotes(activos, tf, lambda x: avance((n + x) / len(tfs)), estado):
            if df is None:
                sin_datos.add(f"{a.simbolo} ({CORTO[tf]})")
                continue
            if se_negocia_poco(a, df, tf):
                poco_volumen.add(a.simbolo)
                continue
            r = indicadores.revisar_temporalidad(df)
            if r is None:
                poca_historia.add(f"{a.simbolo} ({CORTO[tf]})")
                continue
            vistos[a.simbolo][tf] = r
            if extra:
                extra(a.simbolo, tf, df)
            # Se muestra el cierre más reciente de todas las temporalidades.
            if a.simbolo not in precio or df.index[-1] > precio[a.simbolo][0]:
                precio[a.simbolo] = (df.index[-1], float(df["Close"].iloc[-1]))
    tf_volumen = "1d" if "1d" in tfs else tfs[-1]
    filas = []
    for a in activos:
        por_tf = vistos[a.simbolo]
        if not por_tf or a.simbolo in poco_volumen:
            continue
        filas.append({"Símbolo": a.simbolo, "Nombre": a.nombre, "Grupo": a.grupo,
                      "Precio": precio[a.simbolo][1],
                      **{f"RSI {CORTO[tf]}": por_tf.get(tf, {}).get("rsi") for tf in tfs},
                      "Volumen": por_tf.get(tf_volumen, {}).get("volumen"), **resumir(por_tf)})
    tabla = pd.DataFrame(filas)
    if not tabla.empty:
        rsis = tabla[[f"RSI {CORTO[tf]}" for tf in tfs]].astype(float)
        tabla["_lejos"] = (rsis - 50).abs().max(axis=1)
        # Primero lo que tiene extremo y divergencia hacia el mismo lado; después, los demás extremos.
        extremo = tabla["Sobrecompra / Sobreventa"].ne("")
        tabla["_orden"] = (extremo & tabla["Hacia"].ne("Mixto")).astype(int) * (
            1 + tabla["Divergencia"].ne("").astype(int))
        tabla = (tabla.sort_values(["_orden", "Fuerza", "_lejos"], ascending=False)
                 .drop(columns=["_orden", "_lejos"]).reset_index(drop=True))
    return {"tabla": tabla, "sin_datos": sorted(sin_datos), "poca_historia": sorted(poca_historia),
            "poco_volumen": sorted(poco_volumen), "bloqueado": estado.get("fallos", 0) >= 2,
            "detalle": vistos, "precio": {s: p for s, (_, p) in precio.items()}, "tfs": tfs, "hora": pd.Timestamp.now(tz="America/Chicago")}


def explicar(simbolo: str, res: dict) -> None:
    """Dice en palabras qué se vio en cada temporalidad."""
    for tf in res["tfs"]:
        r = res["detalle"].get(simbolo, {}).get(tf)
        if r is None:
            st.write(f"- **{CORTO[tf]}:** sin datos")
            continue
        partes = [f"RSI {r['rsi']:.0f}" + (f", {r['extremo'].lower()}" if r["extremo"] else "")]
        d = r["divergencia"]
        if d:
            nombre = "trivergencia" if d["triple"] else "divergencia"
            partes.append(f"{nombre} {'alcista' if d['alcista'] else 'bajista'} hace {d['velas']} "
                          f"velas en {', '.join(d['indicadores'])}; el volumen "
                          f"{'la confirma' if d['volumen'] else 'no la confirma'}")
        st.write(f"- **{CORTO[tf]}:** {'; '.join(partes)}")


def _formato(tfs: list[str]) -> dict:
    return {
        "Nombre": st.column_config.TextColumn(width=125),
        "Precio": st.column_config.NumberColumn(format="%.2f"),
        **{f"RSI {CORTO[tf]}": st.column_config.NumberColumn(format="%.0f") for tf in tfs},
        "Volumen": st.column_config.NumberColumn(
            format="%.1fx", help="Volumen de la última vela diaria frente al promedio de las 20 "
                                 "anteriores. 1x es normal y 2x es el doble. Si no elegiste el "
                                 "gráfico diario, usa la temporalidad más larga."),
        "Volumen confirma": st.column_config.TextColumn(
            width=95, help="Temporalidades en las que el MFI, que cuenta el volumen, también se "
                            "separa del precio."),
        "Sobrecompra / Sobreventa": st.column_config.TextColumn(
            width=165, help="Sobreventa: RSI de 30 o menos. Sobrecompra: RSI de 70 o más."),
        "Divergencia": st.column_config.TextColumn(
            width=120, help="El precio y el RSI van en direcciones contrarias entre los dos "
                            "últimos giros."),
        "Trivergencia": st.column_config.TextColumn(
            width=150, help="Al menos 3 de estos 4 indicadores se separan del precio a la vez: "
                            "RSI, MACD, Squeeze Momentum y MFI (volumen)."),
        "Hacia": st.column_config.TextColumn(
            width=60, help="Hacia dónde apuntan las señales. Mixto: se contradicen."),
        "Fuerza": st.column_config.NumberColumn(
            help="Solo sirve para ordenar: 1 punto por cada sobrecompra o sobreventa, 2 por "
                 "divergencia y 3 por trivergencia. No es una probabilidad de ganar."),
    }


def elegir_fuente(clave: str) -> list[Activo]:
    """Todo el mercado, o solo lo que ya llamó la atención en el radar."""
    radar = st.session_state.get("radar")
    hay_radar = radar is not None and not radar["tabla"].empty
    fuente = st.radio("Qué revisar", ["Todo el mercado", "Avisos del radar, ⭐ y las 10 criptos"],
                      horizontal=True, index=1 if hay_radar else 0, key=f"{clave}_fuente",
                      help="La segunda opción es mucho más rápida. Necesita un escaneo del módulo 1 "
                           "o activos en observación. Las criptos se revisan siempre.")
    if fuente == "Todo el mercado":
        return elegir_universo(clave)
    universo = cargar_universo()
    t = radar["tabla"] if hay_radar else pd.DataFrame({"Símbolo": [], "Candidato": []})
    avisos = t.loc[t["Candidato"] != "", "Símbolo"].tolist()
    # Las criptos se revisan siempre, aunque el radar no las haya avisado.
    simbolos = dict.fromkeys([*avisos, *(a.simbolo for a in seleccionar([CRIPTOS]))])
    if not avisos and not leer_observacion():
        st.info("Ahora solo se revisarán las criptos. Escanea en el módulo 1 o pon activos en observación.")
    return con_observacion([universo[s] for s in simbolos])


def mostrar_extremos(grafico: Callable[[str, str, str], None]) -> None:
    st.subheader("⚡ Extremos, divergencias y trivergencias")
    st.write("Busca activos con **mucha sobrecompra o sobreventa** en las temporalidades que "
             "elijas, y te dice cuáles tienen además **divergencia o trivergencia**.")

    nombres = st.multiselect("Temporalidades", list(TEMPORALIDADES),
                             default=["4 horas", "Diario", "Semanal"])
    tfs = [v for k, v in TEMPORALIDADES.items() if k in nombres]
    activos = elegir_fuente("extremos")

    if st.button(f"⚡ Buscar en {len(activos)} activos", type="primary",
                 disabled=not activos or not tfs):
        barra = st.progress(0.0, "Descargando precios. Con todo el mercado puede tardar varios minutos.")
        st.session_state["extremos"] = escanear(activos, tfs, barra.progress)
        st.session_state.pop("extremos_elegido", None)
        barra.empty()

    res = st.session_state.get("extremos")
    if res is None:
        return
    avisar_faltantes(res)
    tabla = res["tabla"]
    if tabla.empty:
        st.warning("No se pudo revisar ningún activo.")
        return
    st.caption(f"Revisados: {len(tabla)}. Temporalidades: "
               f"{', '.join(CORTO[tf] for tf in res['tfs'])} (1S es semanal). "
               f"Hora: {res['hora']:%d/%m/%Y %H:%M} (Chicago). Solo se usan velas ya cerradas.")

    cuentas = {n: int(f(tabla).sum()) for n, f in VISTAS.items()}
    vista = st.radio("Ver", list(VISTAS), horizontal=True, key="extremos_ver",
                     format_func=lambda n: f"{n} ({cuentas[n]})")
    parte = tabla[VISTAS[vista](tabla)]
    if parte.empty:
        st.info("Ningún activo cumple esto ahora. Es normal, sobre todo en trivergencia.")
    else:
        base = f"extremos_{res['hora'].value}_{vista}"
        formato = _formato(res["tfs"])
        st.markdown(f"#### 🔥 Más importantes ({min(len(parte), CUANTOS_PRIMERO)})")
        st.caption("Haz clic en la casilla de una fila para ver su gráfico y su ficha.")
        tabla_con_clic(parte.head(CUANTOS_PRIMERO), base + "_primeros", "extremos_elegido", formato)
        if len(parte) > CUANTOS_PRIMERO:
            with st.expander(f"**🔔 Intermedios ({len(parte) - CUANTOS_PRIMERO})**"):
                tabla_con_clic(parte.iloc[CUANTOS_PRIMERO:], base + "_resto",
                               "extremos_elegido", formato)

    elegido = st.session_state.get("extremos_elegido")
    if elegido in cargar_universo():
        st.markdown("---")
        tf = st.selectbox("Temporalidad del gráfico", res["tfs"], format_func=CORTO.get,
                          index=res["tfs"].index("1d") if "1d" in res["tfs"] else 0)
        st.markdown("**Qué se vio**")
        explicar(elegido, res)
        mostrar_detalle(elegido, tf, grafico)
