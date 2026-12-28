"""Módulo 6: activos que volvieron a una media importante y los más calientes para compra o venta."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, wait
from datetime import date
from typing import Callable

import pandas as pd
import streamlit as st
import yfinance as yf

from .ficha import _insistir, proximo_reporte
from .sentimiento import clima_bitcoin, clima_bolsa
from .universo import ACCIONES, CRIPTOS, Activo, cargar_universo
from .urgente import (CONFIRMO, ESCAPO, ESTADOS, MEDIAS, PRUEBA, PRUEBA_MEDIAS,
                      PRUEBA_TRAMPA, ROMPIO, VIGILAR, nivel, plan, puntuar, sin_repetidos, trampa, zona_media)
from .vista import avisar_faltantes, mostrar_detalle
from .vista_extremos import elegir_fuente, escanear

MAXIMO = 10
DIAS_AVISO = 14
MODULO_INFORME = "5. 🔎 Informe de un Activo"
BITCOIN = "BTC-USD"
GRAFICOS = {"Diario": "1d", "Semanal": "1w", "Mensual": "1mo"}
BUSCAR = {"Media de 100": 100, "Media de 200": 200, "La trampa de Cava": 0}  # 0: no es una media
# En la trampa no se usan indicadores: Cava solo mira el precio.
SENALES_TRAMPA = {
    "Todas": lambda t: t["Señal extra"].notna(),
    "También en la media de 100 o 200": lambda t: t["Señal extra"].ne(""),
}
UNIDAD = {"1d": ("Último día", "días"), "1w": ("Última semana", "semanas"), "1mo": ("Último mes", "meses")}
SENALES = {
    "Todas, con o sin señal": lambda t: t["Señal extra"].notna(),
    "Con alguna señal": lambda t: t["Señal extra"].ne(""),
    "Divergencia o trivergencia": lambda t: t["Señal extra"].str.contains("ivergencia"),
    "Solo trivergencia": lambda t: t["Señal extra"].str.contains("Trivergencia"),
    "Sobreventa": lambda t: t["Señal extra"].str.contains("Sobreventa"),
    "Sobrecompra": lambda t: t["Señal extra"].str.contains("Sobrecompra"),
    "La trampa de Cava": lambda t: t["Señal extra"].str.contains("Trampa"),
}
AYUDA_CONFIRMA = "Si cierra más allá de este precio, la idea se confirma."
AYUDA_ANULA = "Si llega a este precio, la idea deja de valer."
FORMATO = {
    "Nombre": st.column_config.TextColumn(width=150),
    "Precio": st.column_config.NumberColumn(format="%.2f"),
    "Estado": st.column_config.TextColumn(width=130),
    "Confirma en": st.column_config.NumberColumn(format="%.2f", help=AYUDA_CONFIRMA),
    "Se anula en": st.column_config.NumberColumn(format="%.2f", help=AYUDA_ANULA),
    "Ojo": st.column_config.TextColumn(width=130, help=f"Avisa si presenta resultados en {DIAS_AVISO} días o menos. "
                                                       "Ese día el precio puede saltar en cualquier dirección."),
    "Temperatura": st.column_config.TextColumn(width=120),
    "Puntos": st.column_config.NumberColumn(help="Puntos a favor menos puntos en contra. Sirve para ordenar. "
                                                 "No es una probabilidad de ganar."),
    "Por qué": st.column_config.TextColumn(width=370, help="1D es diario y 1S es semanal."),
    "En contra": st.column_config.TextColumn(width=130),
    "Señal extra": st.column_config.TextColumn(width=190, help="Señales que apoyan el giro mientras tocaba la media."),
    "Objetivo": st.column_config.NumberColumn(format="%.2f", help="El precio más lejano entre los dos giros. "
                                                                  "Es una referencia, no una promesa."),
    "Valor de la media": st.column_config.NumberColumn(format="%.2f"),
    "Distancia %": st.column_config.NumberColumn(format="%+.1f", help="Del precio a la media."),
}


# ---------------------------------------------------------------- búsqueda
def armar_termometro(activos: list[Activo], res: dict, planes: dict) -> pd.DataFrame:
    filas = []
    for a in activos:
        if a.simbolo not in res["precio"]:
            continue
        p = puntuar(res["detalle"][a.simbolo])
        if not p["lado"]:
            continue
        idea = planes[a.simbolo][p["lado"] == "compra"]
        filas.append({"Símbolo": a.simbolo, "Nombre": a.nombre, "Grupo": a.grupo, "Precio": res["precio"][a.simbolo],
                      "Temperatura": nivel(p["grados"]), "Puntos": p["grados"], "Estado": idea["estado"],
                      "Confirma en": idea["confirma"], "Se anula en": idea["anula"],
                      "Por qué": " + ".join(p["motivos"]), "En contra": " + ".join(p["en_contra"]),
                      "_lado": p["lado"]})
    t = pd.DataFrame(filas)
    if t.empty:
        return t
    # Con los mismos puntos va primero lo que todavía no se escapó y tiene menos en contra.
    t["_o"], t["_contra"] = t["Estado"].map(ESTADOS.index), t["En contra"].ne("")
    t = t.sort_values(["Puntos", "_o", "_contra"], ascending=[False, True, True], kind="stable")
    return pd.concat([sin_repetidos(parte) for _, parte in t.drop(columns=["_o", "_contra"]).groupby("_lado")])


def armar_zonas(activos: list[Activo], res: dict, zonas: dict[tuple, dict]) -> pd.DataFrame:
    """Una fila por activo, gráfico y media."""
    por_simbolo = {a.simbolo: a for a in activos}
    filas = []
    for (simbolo, tf, n), z in zonas.items():
        if simbolo not in res["precio"]:
            continue
        a = por_simbolo[simbolo]
        ultima, varias = UNIDAD[tf]
        precio, estado = res["precio"][simbolo], z["estado"]
        # El gráfico semanal o mensual aún no cerró, pero el precio de hoy ya pudo pasar el nivel que anula.
        if estado in (CONFIRMO, VIGILAR) and (precio < z["anula"] if z["alza"] else precio > z["anula"]):
            estado = ROMPIO
        filas.append({"Símbolo": simbolo, "Nombre": a.nombre, "Grupo": a.grupo, "Precio": precio,
                      "Señal extra": " + ".join(z["senales"]), "Confirma en": z["confirma"],
                      "Se anula en": z["anula"], "En contra": " + ".join(z["contra"]),
                      "Hace": ultima if z["velas"] == 0 else f"{z['velas'] + 1} {varias}",
                      "Objetivo": z.get("objetivo"), "Valor de la media": z["media"],
                      "Distancia %": z["distancia"],
                      "_estado": estado, "_tf": tf, "_n": n, "_alza": z["alza"],
                      "_orden": (-len(z["senales"]), len(z["contra"]), z["velas"], abs(z["distancia"] or 0))})
    t = pd.DataFrame(filas)
    return t if t.empty else t.sort_values("_orden").drop(columns="_orden").reset_index(drop=True)


def buscar(activos: list[Activo], avance: Callable[[float], None]) -> dict:
    zonas, planes, cierres = {}, {}, {}
    velas: dict[tuple[str, str], pd.DataFrame] = {}

    def guardar(simbolo: str, tf: str, df: pd.DataFrame) -> None:
        velas[simbolo, tf] = df

    res = escanear(activos, list(GRAFICOS.values()), avance, guardar)
    for (simbolo, tf), df in velas.items():
        r = res["detalle"][simbolo][tf]
        for n in MEDIAS:
            if z := zona_media(df, tf, n, r):
                zonas[simbolo, tf, n] = z
        if t := trampa(df, tf):
            for n in MEDIAS:  # si las dos cosas coinciden, cada una avisa de la otra
                z = zonas.get((simbolo, tf, n))
                if z and z["alza"] == t["alza"]:
                    z["senales"].append("Trampa")
                    t["senales"].append(f"Media de {n}")
            zonas[simbolo, tf, 0] = t
        if tf == "1d":
            planes[simbolo] = {alza: plan(df, alza, 10) for alza in (True, False)}
            if simbolo in ("^GSPC", "^NDX", "^VIX", BITCOIN):
                cierres[simbolo] = df["Close"]
    for simbolo in res["precio"]:  # sin velas diarias no se puede medir el termómetro
        planes.setdefault(simbolo, {alza: {"estado": VIGILAR, "confirma": None, "anula": None}
                                    for alza in (True, False)})
    sobre = [m[200] > 0 for a in activos if a.grupo == ACCIONES
             and (m := (res["detalle"][a.simbolo].get("1d") or {}).get("medias"))]
    amplitud = (100 * sum(sobre) / len(sobre), len(sobre)) if len(sobre) >= 300 else None
    res["clima"] = {"bolsa": clima_bolsa(cierres, amplitud), "Bitcoin": clima_bitcoin(cierres)}
    res["termometro"] = armar_termometro(activos, res, planes)
    res["zonas"] = armar_zonas(activos, res, zonas)
    return res


# ---------------------------------------------------------------- avisos de peligro
def _fecha_reporte(simbolo: str) -> date | None:
    calendario = _insistir(lambda: yf.Ticker(simbolo).calendar)
    if not calendario:  # Yahoo a veces rechaza la consulta sin dar error; no es lo mismo que "sin reporte"
        raise ValueError("Yahoo no respondió")
    return proximo_reporte(calendario)


def con_reportes(t: pd.DataFrame) -> pd.DataFrame:
    """Añade la columna "Ojo" con los reportes cercanos. Solo pregunta por las acciones que se muestran."""
    fechas = st.session_state.setdefault("urgente_reportes", {})
    faltan = [s for s, g in zip(t["Símbolo"], t["Grupo"]) if g == ACCIONES and s not in fechas]
    if faltan:
        with ThreadPoolExecutor(8) as grupo:
            # Tras una descarga grande el permiso de Yahoo puede estar vencido. La primera consulta va sola
            # para renovarlo: si van todas a la vez, se lo cambian unas a otras y fallan todas.
            primera = grupo.submit(_fecha_reporte, faltan[0])
            wait([primera])
            for s, tarea in [(faltan[0], primera)] + [(s, grupo.submit(_fecha_reporte, s)) for s in faltan[1:]]:
                try:
                    fechas[s] = tarea.result()
                except Exception:
                    pass  # no se guarda, así se vuelve a preguntar la próxima vez

    def ojo(simbolo: str, grupo: str) -> str:
        if grupo != ACCIONES:
            return ""
        if simbolo not in fechas:
            return "Reporte: sin datos"
        dias = (fechas[simbolo] - date.today()).days if fechas[simbolo] else None
        if dias is None or not 0 <= dias <= DIAS_AVISO:
            return ""
        return "📅 Reporte hoy" if dias == 0 else f"📅 Reporte en {dias} días" if dias > 1 else "📅 Reporte mañana"

    t = t.copy()
    t.insert(4, "Ojo", [ojo(s, g) for s, g in zip(t["Símbolo"], t["Grupo"])])
    return t


def _mostrar_clima(climas: dict) -> None:
    for nombre, c in climas.items():
        if c is None:
            continue
        de = "la bolsa" if nombre == "bolsa" else nombre
        texto = f"**Clima de {de}: {c['nombre'].lower()}.** " + ". ".join(t for _, t in c["razones"]) + "."
        if c["nombre"] == "De cuidado":
            st.warning(texto + " Comprar ahora va contra el clima.")
        elif c["nombre"] == "Favorable":
            st.success(texto + " Vender en corto ahora va contra el clima.")
        else:
            st.info(texto)


# ---------------------------------------------------------------- pantalla
def _abrir_informe(simbolo: str, tf: str) -> None:
    st.session_state["informe_activo"] = simbolo
    st.session_state["informe_tf"] = tf
    st.session_state["modulo"] = MODULO_INFORME


def _elegir(clave: str, simbolos: list[str], tf: str) -> None:
    filas = st.session_state[clave].selection.rows
    if filas:
        st.session_state["urgente_elegido"] = simbolos[filas[0]]
        st.session_state["urgente_tf"] = tf


def _tabla(t: pd.DataFrame, clave: str, tf: str) -> None:
    t = con_reportes(t)
    simbolos = t["Símbolo"].tolist()
    ocultas = [c for c in t if c.startswith("_")] + ["Grupo"]
    st.dataframe(t.drop(columns=ocultas), hide_index=True, width="stretch", column_config=FORMATO, key=clave,
                 selection_mode="single-row", on_select=lambda: _elegir(clave, simbolos, tf))


def _mostrar_zonas(z: pd.DataFrame, base: str) -> None:
    st.markdown("### 📏 Medias importantes y la trampa de Cava")
    st.write("Elige el gráfico y qué buscar. **Medias:** activos con una tendencia bien marcada que volvieron a tocar "
             "su media. **Trampa:** el precio rompe un mínimo anterior, asusta a todos y gira al alza con una vela "
             "fuerte, o rompe un máximo y gira a la baja.")
    c1, c2, c3, c4 = st.columns([1, 1.4, 1.5, 1.6])
    tf = GRAFICOS[c1.selectbox("Gráfico", list(GRAFICOS), index=1, key="urgente_grafico")]
    n = BUSCAR[c2.selectbox("Qué buscar", list(BUSCAR), key="urgente_media")]
    alza = c3.selectbox("Hacia dónde", ["Al alza (compra)", "A la baja (venta)"],
                        key="urgente_lado").startswith("Al alza")
    senales = SENALES if n else SENALES_TRAMPA
    senal = c4.selectbox("Señal extra", list(senales), key="urgente_senal" if n else "urgente_senal_trampa")
    if not z.empty:
        z = z[z["_tf"].eq(tf) & z["_n"].eq(n) & z["_alza"].eq(alza)]
        z = sin_repetidos(z[senales[senal](z)])
    if z.empty:
        st.info("Ningún activo cumple esto ahora. Prueba con otro gráfico, otra media u otra señal.")
        return
    cuentas = z["_estado"].value_counts()
    estados = [e for e in ESTADOS if e in cuentas]
    # La clave cambia con las cuentas: si no, Streamlit deja el botón sin marcar al cambiar de lista.
    ver = st.radio("Estado", estados, horizontal=True, format_func=lambda e: f"{e} ({cuentas[e]})",
                   key="urgente_estado_" + "_".join(f"{e}{cuentas[e]}" for e in estados))
    sobran = ["Valor de la media", "Distancia %", "En contra"] if n == 0 else ["Objetivo"]
    z = z[z["_estado"].eq(ver)].drop(columns=sobran)
    clave = f"{base}_{tf}_{n}_{alza}_{senal}_{ver}"
    _tabla(z.head(MAXIMO), clave, tf)
    if len(z) > MAXIMO and st.toggle(f"Ver los otros {len(z) - MAXIMO}", key=clave + "_mas"):
        _tabla(z.iloc[MAXIMO:], clave + "_resto", tf)
    if n == 0:
        st.caption(f"{VIGILAR}: rompió el precio anterior, falta el giro con fuerza. {CONFIRMO}: ya giró y volvió a "
                   f"entrar. {ESCAPO}: ya se movió mucho o llegó a su objetivo. {ROMPIO}: siguió de largo, no era una "
                   "trampa. Cava mira antes la liquidez: revisa el dólar y el crédito en el módulo 4.")
        return
    st.caption(f"{VIGILAR}: tocó la media, falta que confirme. {CONFIRMO}: ya cerró más allá del precio que lo "
               f"confirma. {ESCAPO}: ya se movió mucho, entrar ahora es llegar tarde. {ROMPIO}: la media no aguantó.")


def _bitcoin(res: dict) -> None:
    por_tf = res["detalle"].get(BITCOIN)
    if not por_tf or BITCOIN not in res["precio"]:
        return
    p = puntuar(por_tf)
    texto = (f"{nivel(p['grados'])} para {p['lado']}: {' + '.join(p['motivos'])}." if p["lado"] else
             "sin señal fuerte ahora en el termómetro.")
    z = res["zonas"]
    nombres, que = {v: k.lower() for k, v in GRAFICOS.items()}, {v: k for k, v in BUSCAR.items()}
    zonas = [] if z.empty else [f"{que[f['_n']]} en {nombres[f['_tf']]}, {'al alza' if f['_alza'] else 'a la baja'} "
                                f"({f['_estado']})" for f in z[z["Símbolo"].eq(BITCOIN)].to_dict("records")]
    st.markdown(f"**₿ Bitcoin:** {res['precio'][BITCOIN]:,.0f} USD, {texto}"
                + (f" También: {'; '.join(zonas)}." if zonas else ""))


def mostrar_urgente(grafico: Callable[[str, str, str], None]) -> None:
    st.subheader("🚨 Atención urgente")
    st.write("Dos listas cortas para saber **qué mirar primero**: los activos que volvieron a una media importante "
             "o hicieron la trampa de Cava, en diario, semanal o mensual, y los más calientes para compra o venta.")
    activos = elegir_fuente("urgente")
    if st.button(f"🚨 Medir la temperatura de {len(activos)} activos", type="primary", disabled=not activos):
        barra = st.progress(0.0, "Descargando precios. Con todo el mercado puede tardar un par de minutos.")
        st.session_state["urgente"] = buscar(activos, barra.progress)
        st.session_state.pop("urgente_elegido", None)
        st.session_state.pop("urgente_reportes", None)
        barra.empty()

    res = st.session_state.get("urgente")
    if res is None:
        return
    avisar_faltantes(res)
    if res["tabla"].empty:
        st.warning("No se pudo revisar ningún activo.")
        return
    st.caption(f"Revisados: {len(res['tabla'])}. Hora: {res['hora']:%d/%m/%Y %H:%M} (Chicago). "
               "Solo usa velas ya cerradas. Haz clic en la casilla de una fila para ver su gráfico.")
    _mostrar_clima(res["clima"])
    _bitcoin(res)

    t, z, base = res["termometro"], res["zonas"], f"urgente_{res['hora'].value}"
    if st.toggle("Ver solo criptos", key="urgente_criptos"):
        t, z = (x if x.empty else x[x["Grupo"].eq(CRIPTOS)] for x in (t, z))
        base += "_criptos"
    _mostrar_zonas(z, base)

    st.markdown("### 🌡️ Termómetro: los más calientes")
    for lado, titulo in (("compra", "🟢 Para compra"), ("venta", "🔴 Para venta")):
        parte = t if t.empty else t[t["_lado"].eq(lado)]
        st.markdown(f"#### {titulo}")
        if parte.empty:
            st.info(f"Nada con fuerza suficiente para {lado} ahora. Mejor esperar.")
            continue
        _tabla(parte.head(MAXIMO), f"{base}_{lado}", "1d")
        if len(parte) > MAXIMO:
            st.caption(f"Se muestran los {MAXIMO} primeros de {len(parte)}.")
    _explicacion()

    elegido = st.session_state.get("urgente_elegido")
    if elegido in cargar_universo():
        st.markdown("---")
        tf = st.selectbox("Gráfico de abajo", list(GRAFICOS.values()), key="urgente_tf",
                          format_func={v: k for k, v in GRAFICOS.items()}.get)
        st.button("🔎 Abrir su informe completo", type="primary", on_click=_abrir_informe, args=(elegido, tf))
        mostrar_detalle(elegido, tf, grafico)


def _explicacion() -> None:
    with st.expander("**📖 Cómo se escogen y qué tan bien ha funcionado**"):
        st.markdown(
            "**Medias de 100 y 200.** La media tiene que ir en la dirección de la tendencia, y el precio tiene que "
            "haber pasado casi todo el tiempo anterior a su mismo lado y haberse alejado bastante. "
            "Cuenta si la tocó en los últimos 10 días, 4 semanas o 3 meses, según el gráfico. "
            "Esta tabla dice cuántas veces el precio terminó más arriba, en unas 500 acciones con tendencia "
            "alcista, 20 días, 13 semanas o 6 meses después:")
        st.dataframe(PRUEBA_MEDIAS, hide_index=True, width="stretch")
        st.markdown(
            "Esperar la confirmación **no mejoró** el resultado, y en semanal lo empeoró un poco. "
            "La divergencia ayudó algo en diario, pero no en semanal. En mensual hay muy pocos casos.\n\n"
            "**La trampa.** Resume lo que José Luis Cava explicó en su entrevista con José Vizner. Él no da "
            "distancias exactas, así que se ajustaron a sus propios ejemplos. En la misma prueba:")
        st.dataframe(PRUEBA_TRAMPA, hide_index=True, width="stretch")
        st.markdown(
            "**Termómetro.** Puntos en diario y en semanal: sobreventa o sobrecompra, 1. Divergencia, 1; "
            "trivergencia, 2. Precio en la media de 100 o 200, con las medias ordenadas a favor, 1. "
            "Además, volumen alto en la última vela diaria, 1, y tendencia semanal a favor, 1. "
            "Lo que apunta al otro lado resta. Hacen falta 3 puntos y al menos 2 señales de distinto tipo. "
            "Esto pasó 20 días de bolsa después, de 2017 a 2026:")
        st.dataframe(PRUEBA, hide_index=True, width="stretch")
        st.markdown(
            "**Ninguna de estas señales demostró una ventaja clara.** Las diferencias son pequeñas y pueden ser "
            "casualidad. Sirven para saber **qué mirar primero**, no para comprar o vender solo por ellas. "
            "Las pruebas no incluyen comisiones y solo usan empresas que existen hoy.")
