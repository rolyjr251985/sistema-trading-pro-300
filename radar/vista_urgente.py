"""Módulo 6: los activos más calientes para compra o venta, y los que llegaron a la media de 200 semanal."""
from __future__ import annotations

from typing import Callable

import pandas as pd
import streamlit as st

from .universo import CRIPTOS, Activo, cargar_universo
from .urgente import PRUEBA, REBOTO, ROMPIO, SEMANAS, TOCANDO, media_200_semanal, nivel, puntuar
from .vista import avisar_faltantes, mostrar_detalle, tabla_con_clic
from .vista_extremos import elegir_fuente, escanear

MAXIMO = 10
MODULO_INFORME = "5. 🔎 Informe de un Activo"
BITCOIN = "BTC-USD"
FORMATO = {
    "Nombre": st.column_config.TextColumn(width=150),
    "Precio": st.column_config.NumberColumn(format="%.2f"),
    "Temperatura": st.column_config.TextColumn(width=135),
    "Puntos": st.column_config.NumberColumn(help="Puntos a favor menos puntos en contra. Sirve para ordenar. "
                                                 "No es una probabilidad de ganar."),
    "Por qué": st.column_config.TextColumn(width=430, help="1D es diario y 1S es semanal."),
    "En contra": st.column_config.TextColumn(width=130),
    "Tendencia 1S": st.column_config.TextColumn(help="Tendencia de las últimas 50 semanas. Si es bajista, "
                                                     "el rebote todavía no está confirmado."),
    "Media de 200": st.column_config.NumberColumn(format="%.2f"),
    "Distancia %": st.column_config.NumberColumn(format="%+.1f", help="Del precio a la media de 200 semanal."),
    "Desde su máximo %": st.column_config.NumberColumn(format="%+.0f", help="Caída desde el cierre semanal más "
                                                                            "alto del último año."),
}


def armar(activos: list[Activo], res: dict, medias: dict[str, dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Tabla del termómetro y tabla de la media de 200 semanal."""
    puntos, semanal = [], []
    for a in activos:
        if a.simbolo not in res["precio"]:
            continue
        base = {"Símbolo": a.simbolo, "Nombre": a.nombre, "Grupo": a.grupo, "Precio": res["precio"][a.simbolo]}
        p = puntuar(res["detalle"][a.simbolo])
        if p["lado"]:
            puntos.append({**base, "Temperatura": nivel(p["grados"]), "Puntos": p["grados"],
                           "Por qué": " + ".join(p["motivos"]), "En contra": " + ".join(p["en_contra"]),
                           "_lado": p["lado"]})
        m = medias.get(a.simbolo)
        if m:
            semanal.append({**base, "Estado": m["estado"], "Media de 200": m["media"],
                            "La tocó": "Última semana" if m["semanas"] == 0 else f"Hace {m['semanas'] + 1} semanas",
                            "Tendencia 1S": res["detalle"][a.simbolo].get("1w", {}).get("tendencia", ""),
                            "_semanas": m["semanas"], "Distancia %": m["distancia"], "Desde su máximo %": m["caida"]})
    termometro, tabla = pd.DataFrame(puntos), pd.DataFrame(semanal)
    if not termometro.empty:
        # Con los mismos puntos va primero lo que tiene menos en contra.
        termometro["_contra"] = termometro["En contra"].ne("")
        termometro = (termometro.sort_values(["Puntos", "_contra"], ascending=[False, True], kind="stable")
                      .drop(columns="_contra").reset_index(drop=True))
    if not tabla.empty:
        orden = {REBOTO: 0, TOCANDO: 1, ROMPIO: 2}
        tabla = (tabla.assign(_o=tabla["Estado"].map(orden), _d=tabla["Distancia %"].abs())
                 .sort_values(["_o", "_semanas", "_d"]).drop(columns=["_o", "_d", "_semanas"]).reset_index(drop=True))
    return termometro, tabla


def buscar(activos: list[Activo], avance: Callable[[float], None]) -> dict:
    medias: dict[str, dict] = {}

    def semanal(simbolo: str, tf: str, df: pd.DataFrame) -> None:
        if tf == "1w" and (m := media_200_semanal(df)):
            medias[simbolo] = m

    res = escanear(activos, ["1d", "1w"], avance, semanal)
    res["termometro"], res["media_200"] = armar(activos, res, medias)
    return res


def _abrir_informe(simbolo: str) -> None:
    st.session_state["informe_activo"] = simbolo
    st.session_state["informe_tf"] = "1d"
    st.session_state["modulo"] = MODULO_INFORME


def _lista(titulo: str, t: pd.DataFrame, clave: str, vacio: str) -> None:
    st.markdown(f"### {titulo}")
    if t.empty:
        st.info(vacio)
        return
    tabla_con_clic(t.head(MAXIMO).drop(columns="_lado"), clave, "urgente_elegido", FORMATO)
    if len(t) > MAXIMO:
        st.caption(f"Se muestran los {MAXIMO} primeros de {len(t)}.")


def _bitcoin(res: dict) -> None:
    por_tf = res["detalle"].get(BITCOIN)
    if not por_tf or BITCOIN not in res["precio"]:
        return
    p = puntuar(por_tf)
    texto = (f"{nivel(p['grados'])} para {p['lado']}: {' + '.join(p['motivos'])}." if p["lado"] else
             "sin señal fuerte ahora.")
    st.markdown(f"**₿ Bitcoin:** {res['precio'][BITCOIN]:,.0f} USD, {texto}")


def mostrar_urgente(grafico: Callable[[str, str, str], None]) -> None:
    st.subheader("🚨 Atención urgente: el termómetro")
    st.write("Revisa el mercado y te muestra solo **los activos más calientes para compra o para venta**, "
             "cuando varias señales distintas apuntan al mismo lado. También te avisa de los que "
             "**llegaron a su media de 200 semanal**.")
    activos = elegir_fuente("urgente")
    if st.button(f"🚨 Medir la temperatura de {len(activos)} activos", type="primary", disabled=not activos):
        barra = st.progress(0.0, "Descargando precios. Con todo el mercado puede tardar un par de minutos.")
        st.session_state["urgente"] = buscar(activos, barra.progress)
        st.session_state.pop("urgente_elegido", None)
        barra.empty()

    res = st.session_state.get("urgente")
    if res is None:
        return
    avisar_faltantes(res)
    if res["tabla"].empty:
        st.warning("No se pudo revisar ningún activo.")
        return
    st.caption(f"Revisados: {len(res['tabla'])}. Hora: {res['hora']:%d/%m/%Y %H:%M} (Chicago). "
               "Usa velas diarias y semanales ya cerradas. Haz clic en la casilla de una fila para ver su gráfico.")
    _bitcoin(res)

    t, base = res["termometro"], f"urgente_{res['hora'].value}"
    solo_criptos = st.toggle("Ver solo criptos", key="urgente_criptos")
    m = res["media_200"]
    if solo_criptos:
        t, m = (x if x.empty else x[x["Grupo"].eq(CRIPTOS)] for x in (t, m))
        base += "_criptos"
    for lado, titulo in (("compra", "🟢 Más calientes para compra"), ("venta", "🔴 Más calientes para venta")):
        _lista(titulo, t if t.empty else t[t["_lado"].eq(lado)], f"{base}_{lado}",
               f"Nada con fuerza suficiente para {lado} ahora. Mejor esperar.")

    st.markdown("### 📏 Llegó a la media de 200 semanal")
    st.write("Activos con una tendencia grande al alza que estaban muy por encima de su media de 200 semanal "
             f"y la tocaron en las últimas {SEMANAS} semanas. {TOCANDO}: a vigilar. {REBOTO}: más interesante. "
             f"{ROMPIO}: cuidado, el soporte falló.")
    if m.empty:
        st.info("Ningún activo cumple esto ahora.")
    else:
        cuentas = m["Estado"].value_counts()
        estados = [e for e in (REBOTO, TOCANDO, ROMPIO) if e in cuentas]
        ver = st.radio("Estado", estados, horizontal=True, key="urgente_estado",
                       format_func=lambda e: f"{e} ({cuentas[e]})")
        parte = m[m["Estado"].eq(ver)].drop(columns="Estado")
        clave = f"{base}_media_{ver}"
        tabla_con_clic(parte.head(MAXIMO), clave, "urgente_elegido", FORMATO)
        if len(parte) > MAXIMO:
            with st.expander(f"**Los demás ({len(parte) - MAXIMO})**"):
                tabla_con_clic(parte.iloc[MAXIMO:], clave + "_resto", "urgente_elegido", FORMATO)
    _explicacion()

    elegido = st.session_state.get("urgente_elegido")
    if elegido in cargar_universo():
        st.markdown("---")
        st.button("🔎 Abrir su informe completo", type="primary", on_click=_abrir_informe, args=(elegido,))
        tf = st.selectbox("Temporalidad del gráfico", ["1d", "1w"], key="urgente_tf",
                          format_func={"1d": "Diario", "1w": "Semanal"}.get)
        mostrar_detalle(elegido, tf, grafico)


def _explicacion() -> None:
    with st.expander("**📖 Cómo se dan los puntos y qué tan bien ha funcionado**"):
        st.markdown(
            "**Puntos, en diario y en semanal:** sobreventa o sobrecompra, 1. Divergencia, 1; trivergencia, 2. "
            "Precio en la media de 100 o 200, con las medias ordenadas a favor, 1. "
            "Además, volumen alto en la última vela diaria, 1, y tendencia semanal a favor, 1. "
            "Lo que apunta al otro lado resta.\n\n"
            "**Para salir en la lista** hacen falta 3 puntos y al menos 2 señales de distinto tipo. "
            "Con 3 está tibio, con 4 caliente y con 5 o más muy caliente.\n\n"
            "**¿Ha funcionado?** Se probó con 9 años de datos, de 2017 a 2026. "
            "Esto pasó 20 días de bolsa después:")
        st.dataframe(PRUEBA, hide_index=True, width="stretch")
        st.markdown(
            "**No demostró una ventaja clara.** Las diferencias son pequeñas y pueden ser casualidad. "
            "Después de los avisos de venta, el precio subió más veces de las que bajó. "
            "Por eso el termómetro sirve para saber **qué mirar primero**, no para comprar o vender solo por él. "
            "La prueba no incluye comisiones y solo usa empresas que existen hoy.")
