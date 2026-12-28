"""Módulo 3: el mismo patrón en varias temporalidades a la vez, con la tendencia como contexto."""
from __future__ import annotations

from typing import Callable

import pandas as pd
import streamlit as st

from .universo import CRIPTOS, Activo, cargar_universo
from .vista import CUANTOS_PRIMERO, avisar_faltantes, mostrar_detalle, tabla_con_clic
from .vista_extremos import CORTO, elegir_fuente, escanear, explicar

TFS = ["1h", "4h", "1d", "1w"]
REFERENCIA = "^GSPC"
PATRONES = ["Sobreventa", "Sobrecompra", "Divergencia alcista", "Divergencia bajista",
            "Trivergencia alcista", "Trivergencia bajista"]
AL_ALZA = {"Sobreventa", "Divergencia alcista", "Trivergencia alcista"}


def patrones(por_tf: dict[str, dict]) -> dict[str, list[str]]:
    """En qué temporalidades aparece cada patrón."""
    salida: dict[str, list[str]] = {p: [] for p in PATRONES}
    for tf in TFS:
        r = por_tf.get(tf)
        if r is None:
            continue
        if r["extremo"]:
            salida[r["extremo"]].append(tf)
        d = r["divergencia"]
        if d:
            sentido = "alcista" if d["alcista"] else "bajista"
            salida[f"Divergencia {sentido}"].append(tf)
            if d["triple"]:
                salida[f"Trivergencia {sentido}"].append(tf)
    return salida


def confluencia(por_tf: dict[str, dict]) -> dict | None:
    """El patrón que más se repite, o None si ninguno aparece en 2 temporalidades.

    Las señales contrarias no suman: se muestran aparte, en "En contra".
    """
    p = patrones(por_tf)
    repetidos = {k: v for k, v in p.items() if len(v) >= 2}
    if not repetidos:
        return None
    # Una trivergencia también es divergencia: si empatan, se nombra la trivergencia.
    mejor = max(repetidos, key=lambda k: (len(repetidos[k]), k.startswith("Trivergencia")))
    alza = mejor in AL_ALZA
    a_favor = {tf for k, v in p.items() if (k in AL_ALZA) == alza for tf in v}
    en_contra = {tf for k, v in p.items() if (k in AL_ALZA) != alza for tf in v}
    mayor = por_tf.get("1w", {}).get("tendencia", "")
    con_tendencia = {"Alcista": alza, "Bajista": not alza}.get(mayor)
    return {
        "patrones": repetidos, "mejor": mejor, "alza": alza, "veces": len(repetidos[mejor]),
        "a_favor": [tf for tf in TFS if tf in a_favor],
        "en_contra": [tf for tf in TFS if tf in en_contra],
        "tendencia": mayor, "con_tendencia": con_tendencia,
    }


def armar_tabla(activos: list[Activo], res: dict) -> pd.DataFrame:
    detalle = res["detalle"]
    sp = (detalle.get(REFERENCIA, {}).get("1d") or {}).get("trimestre")
    filas = []
    for a in activos:
        por_tf = detalle.get(a.simbolo, {})
        c = confluencia(por_tf) if a.simbolo in res["precio"] else None
        if c is None:
            continue
        propio = (por_tf.get("1d") or {}).get("trimestre")
        filas.append({
            "Símbolo": a.simbolo, "Nombre": a.nombre, "Grupo": a.grupo,
            "Precio": res["precio"][a.simbolo],
            "Confluencia": " | ".join(f"{k}: {_lista(v)}" for k, v in c["patrones"].items()
                                      if not _incluida(k, v, c["patrones"])),
            "Veces": c["veces"], "Hacia": "Alza" if c["alza"] else "Baja",
            "En contra": _lista(c["en_contra"]),
            "Tendencia 1D": (por_tf.get("1d") or {}).get("tendencia", ""),
            "Tendencia 1S": c["tendencia"],
            "Va con la tendencia": {True: "Sí", False: "No"}.get(c["con_tendencia"], "Neutral"),
            "Frente al S&P": None if propio is None or sp is None else propio - sp,
            "_orden": (c["veces"] - len(c["en_contra"]), {True: 2, None: 1, False: 0}[c["con_tendencia"]],
                       len(c["a_favor"]), c["mejor"].startswith("Trivergencia")),
        })
    tabla = pd.DataFrame(filas)
    if tabla.empty:
        return tabla
    return tabla.sort_values("_orden", ascending=False).drop(columns="_orden").reset_index(drop=True)


def _lista(tfs: list[str]) -> str:
    return ", ".join(CORTO[tf] for tf in tfs)


def _incluida(patron: str, tfs: list[str], todos: dict[str, list[str]]) -> bool:
    """La divergencia no se repite si la trivergencia ya nombra las mismas temporalidades."""
    return (patron.startswith("Divergencia")
            and todos.get(patron.replace("Divergencia", "Trivergencia")) == tfs)


VISTAS = {
    "Todas": lambda t: t["Veces"] >= 2,
    "Sobreventa": lambda t: t["Confluencia"].str.contains("Sobreventa"),
    "Sobrecompra": lambda t: t["Confluencia"].str.contains("Sobrecompra"),
    "Divergencia o trivergencia": lambda t: t["Confluencia"].str.contains("ivergencia"),
    "Con la tendencia": lambda t: t["Va con la tendencia"].eq("Sí"),
    "Criptos": lambda t: t["Grupo"].eq(CRIPTOS),
}
FORMATO = {
    "Nombre": st.column_config.TextColumn(width=105),
    "Precio": st.column_config.NumberColumn(format="%.2f"),
    "Confluencia": st.column_config.TextColumn(
        width=200, help="El patrón que se repite y en qué temporalidades. 1S es semanal."),
    "Veces": st.column_config.NumberColumn(help="En cuántas temporalidades se repite, de 4."),
    "Hacia": st.column_config.TextColumn(width=60, help="Hacia dónde apunta el patrón."),
    "En contra": st.column_config.TextColumn(
        width=75, help="Temporalidades que tienen una señal contraria."),
    "Tendencia 1D": st.column_config.TextColumn(width=95),
    "Tendencia 1S": st.column_config.TextColumn(
        width=95, help="Alcista: el precio y su media de 20 están por encima de la media de 50. "
                       "Bajista: los dos por debajo."),
    "Va con la tendencia": st.column_config.TextColumn(
        width=120, help="Si el patrón apunta hacia donde va la tendencia semanal."),
    "Frente al S&P": st.column_config.NumberColumn(
        format="%+.0f", help="Puntos porcentuales de ventaja o desventaja frente al S&P 500 en "
                             "los últimos 3 meses."),
}


def mostrar_confluencia(grafico: Callable[[str, str, str], None]) -> None:
    st.subheader("🎯 Confluencia de temporalidades")
    st.write("Busca activos con el **mismo patrón en 2, 3 o 4 temporalidades a la vez** "
             "(1 hora, 4 horas, diario y semanal), y te dice si va a favor o en contra de la tendencia.")
    activos = elegir_fuente("confluencia")
    if st.button(f"🎯 Buscar confluencias en {len(activos)} activos", type="primary",
                 disabled=not activos):
        barra = st.progress(0.0, "Descargando precios. Con todo el mercado puede tardar varios minutos.")
        pedidos = activos
        if all(a.simbolo != REFERENCIA for a in activos):
            pedidos = [*activos, cargar_universo()[REFERENCIA]]
        res = escanear(pedidos, TFS, barra.progress)
        res["confluencias"] = armar_tabla(activos, res)
        st.session_state["confluencia"] = res
        st.session_state.pop("confluencia_elegido", None)
        barra.empty()

    res = st.session_state.get("confluencia")
    if res is None:
        return
    avisar_faltantes(res)
    tabla = res["confluencias"]
    st.caption(f"Revisados: {len(res['tabla'])}. Hora: {res['hora']:%d/%m/%Y %H:%M} (Chicago). "
               "Solo se usan velas ya cerradas.")
    if tabla.empty:
        st.info("Ningún activo repite un patrón en 2 temporalidades ahora.")
        return
    c1, c2 = st.columns([1, 3])
    minimo = c1.selectbox("Mínimo de temporalidades", [2, 3, 4], key="confluencia_minimo")
    tabla = tabla[tabla["Veces"] >= minimo]
    cuentas = {n: int(f(tabla).sum()) for n, f in VISTAS.items()}
    vista = c2.radio("Ver", list(VISTAS), horizontal=True, key="confluencia_ver",
                     format_func=lambda n: f"{n} ({cuentas[n]})")
    parte = tabla[VISTAS[vista](tabla)]
    if parte.empty:
        st.info("Ningún activo cumple esto ahora. Es normal si pides 3 o 4 temporalidades.")
    else:
        base = f"confluencia_{res['hora'].value}_{vista}_{minimo}"
        st.markdown(f"#### 🔥 Más importantes ({min(len(parte), CUANTOS_PRIMERO)})")
        st.caption("Haz clic en la casilla de una fila para ver su gráfico y su ficha.")
        tabla_con_clic(parte.head(CUANTOS_PRIMERO), base + "_primeros", "confluencia_elegido", FORMATO)
        if len(parte) > CUANTOS_PRIMERO:
            with st.expander(f"**🔔 Intermedios ({len(parte) - CUANTOS_PRIMERO})**"):
                tabla_con_clic(parte.iloc[CUANTOS_PRIMERO:], base + "_resto",
                               "confluencia_elegido", FORMATO)

    elegido = st.session_state.get("confluencia_elegido")
    if elegido in cargar_universo():
        st.markdown("---")
        tf = st.selectbox("Temporalidad del gráfico", TFS, format_func=CORTO.get, index=2)
        st.markdown("**Qué se vio**")
        explicar(elegido, res)
        mostrar_detalle(elegido, tf, grafico)
