"""Módulo 6: zonas de medias y termómetro.

Los puntos se fijaron antes de probarlos y no se ajustaron para mejorar el resultado histórico.
Son funciones puras: reciben lo que ya calculó `revisar_temporalidad` y las velas semanales.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .indicadores import rsi
from .informe import rango_medio, rangos

CERCA = {"1d": 2.5, "1w": 4.0}  # distancia máxima a la media de 100 o 200, en %
VOLUMEN_ALTO = 1.5
MINIMO, FAMILIAS_MINIMAS = 3, 2
NOMBRE = {"1d": "1D", "1w": "1S"}  # 1S es semanal
# Zonas de medias: tendencia marcada que vuelve a la media de 100 o de 200, en cada gráfico
MEDIAS = (100, 200)
VENTANA = {"1d": 10, "1w": 4, "1mo": 3}  # velas recientes en las que pudo tocarla
ANTES = {"1d": 60, "1w": 40, "1mo": 24}  # velas anteriores que deben estar casi todas a un lado de la media
LEJOS = {"1d": 5.0, "1w": 15.0, "1mo": 20.0}  # cuánto se había alejado antes, en %
TOCA = {"1d": 1.0, "1w": 2.0, "1mo": 3.0}  # a esta distancia o menos cuenta como tocarla, en %
RANGOS_ESCAPO = 4  # veces lo que se mueve normalmente en una vela
CONFIRMO, VIGILAR, ESCAPO, ROMPIO = "🟢 Confirmado", "🟡 Vigilar", "⚪ Ya se escapó", "🔴 Se anuló"
ESTADOS = (CONFIRMO, VIGILAR, ESCAPO, ROMPIO)

# La trampa de José Luis Cava: rompe un mínimo previo, vuelve a entrar y gira con una vela fuerte (o al revés).
# Las distancias se ajustaron a los ejemplos que él enseña (S&P 500, Nasdaq, Bitcoin y petróleo), no al resultado.
TRAMPA = {"1d": (100, 15, 10), "1w": (30, 4, 4), "1mo": (12, 2, 2)}  # velas: máximo y mínimo entre giros, y para girar
CUERPO, REBOTE = 0.7, 1.5  # tamaño de la vela del giro y del rebote entre los dos extremos, en rangos medios

# Lo mismo con otro nombre: se muestra una sola vez.
GEMELOS = [("^GSPC", "ES=F", "SPY", "VTI"), ("^NDX", "NQ=F", "QQQ"), ("^DJI", "YM=F", "DIA"),
           ("^RUT", "RTY=F", "IWM"), ("GC=F", "GLD"), ("SI=F", "SLV"), ("CL=F", "BZ=F", "USO"), ("NG=F", "UNG"),
           ("ZC=F", "CORN"), ("ZW=F", "WEAT"), ("ZS=F", "SOYB"), ("SMH", "SOXX"), ("GOOGL", "GOOG"),
           ("BRK-B", "BRK-A"), ("FOXA", "FOX"), ("NWSA", "NWS")]
FAMILIA = {s: g[0] for g in GEMELOS for s in g}

# Resultado de la prueba histórica (ver docs/prueba-termometro.md).
PRUEBA = pd.DataFrame({
    "Señal": ["Compra, 3 puntos o más", "Compra, 4 puntos o más", "Venta, 3 puntos o más",
              "Venta, 4 puntos o más", "Cualquier día"],
    "Veces": [7396, 1645, 4928, 847, None],
    "Terminó más arriba": ["59 %", "57 %", "54 %", "55 %", "57 %"],
    "Frente al resto de la lista": ["+0.03 %", "+0.33 %", "-0.22 %", "-0.43 %", ""],
})

# La trampa, con los mismos plazos. Los techos deberían terminar más abajo, y no fue así.
PRUEBA_TRAMPA = pd.DataFrame(
    [("Diario", "60 % (4,548 veces)", "56 % (8,147 veces)", "57 %"),
     ("Semanal", "62 % (5,764 veces)", "63 % (10,157 veces)", "62 %"),
     ("Mensual", "67 % (1,088 veces)", "64 % (1,623 veces)", "66 %")],
    columns=["Gráfico", "Subió tras una trampa al alza", "Subió tras una trampa a la baja", "Subió en cualquier momento"])

# % de veces que terminó más arriba, con tendencia alcista: 20 días, 13 semanas o 6 meses después.
PRUEBA_MEDIAS = pd.DataFrame(
    [("Diario, media de 100", "57 %", "57 %", "59 % (821 veces)", "57 %"),
     ("Diario, media de 200", "54 %", "56 %", "58 % (809 veces)", "57 %"),
     ("Semanal, media de 100", "65 %", "61 %", "53 % (258 veces)", "62 %"),
     ("Semanal, media de 200", "65 %", "63 %", "62 % (289 veces)", "62 %"),
     ("Mensual, media de 100", "67 %", "67 %", "76 % (solo 21 veces)", "66 %"),
     ("Mensual, media de 200", "70 %", "64 %", "75 % (solo 12 veces)", "66 %")],
    columns=["Gráfico y media", "Al tocarla", "Al confirmar", "Al confirmar con divergencia", "Cualquier momento"])


def puntuar(por_tf: dict[str, dict]) -> dict:
    """Puntos y motivos de compra y de venta, con las velas diarias y semanales."""
    lados: dict[bool, dict] = {alza: {"puntos": 0, "motivos": [], "familias": set()} for alza in (True, False)}

    def sumar(alza: bool, puntos: int, familia: str, texto: str) -> None:
        lado = lados[alza]
        lado["puntos"] += puntos
        lado["motivos"].append(texto)
        if familia != "tendencia":  # la tendencia acompaña, pero no cuenta como señal
            lado["familias"].add(familia)

    for tf in ("1d", "1w"):
        r = por_tf.get(tf)
        if r is None:
            continue
        if r["extremo"]:
            sumar(r["extremo"] == "Sobreventa", 1, "extremo", f"{r['extremo']} {NOMBRE[tf]} (RSI {r['rsi']:.0f})")
        d = r["divergencia"]
        if d:
            sumar(d["alcista"], 1 + d["triple"], "divergencia",
                  f"{'Trivergencia' if d['triple'] else 'Divergencia'} {NOMBRE[tf]}")
        m = r["medias"]
        if m:
            cerca = [n for n in (100, 200) if abs(m[n]) <= CERCA[tf]]
            alza, baja = m["estructura"] == "alcista" and m[200] >= -CERCA[tf], (
                m["estructura"] == "bajista" and m[200] <= CERCA[tf])
            if cerca and (alza or baja):
                sumar(alza, 1, "media", f"Media de {' y '.join(map(str, cerca))} {NOMBRE[tf]}")
    diario, semanal = por_tf.get("1d"), por_tf.get("1w")
    if diario and (diario["volumen"] or 0) >= VOLUMEN_ALTO and diario["vela"]:
        sumar(diario["vela"] > 0, 1, "volumen",
              f"Día {'de subida' if diario['vela'] > 0 else 'de caída'} con volumen {diario['volumen']:.1f}x")
    if semanal and semanal["tendencia"] in ("Alcista", "Bajista"):
        sumar(semanal["tendencia"] == "Alcista", 1, "tendencia", f"Tendencia 1S {semanal['tendencia'].lower()}")

    neto = lados[True]["puntos"] - lados[False]["puntos"]
    favor, contra = lados[neto > 0], lados[neto <= 0]
    vale = abs(neto) >= MINIMO and len(favor["familias"]) >= FAMILIAS_MINIMAS
    return {"lado": ("compra" if neto > 0 else "venta") if vale else "", "grados": abs(neto),
            "motivos": favor["motivos"], "en_contra": contra["motivos"]}


def nivel(grados: int) -> str:
    return "🔥🔥🔥 Muy caliente" if grados >= 5 else "🔥🔥 Caliente" if grados == 4 else "🔥 Tibio"


def plan(df: pd.DataFrame, alza: bool, ventana: int) -> dict:
    """Estado de la idea y sus dos precios clave.

    Se parte de la vela más extrema de la ventana. Al alza: confirma al cerrar sobre el máximo de esa
    vela, y se anula medio rango por debajo de su mínimo. A la baja es al revés.
    """
    v, cierre, atr = df.tail(ventana), float(df["Close"].iloc[-1]), rango_medio(df)
    s = 1 if alza else -1
    lado, otro = ("Low", "High") if alza else ("High", "Low")
    vela = v.loc[v[lado].idxmin() if alza else v[lado].idxmax()]
    extremo, confirma = float(vela[lado]), float(vela[otro])
    estado = (ESCAPO if s * (cierre - extremo) > RANGOS_ESCAPO * atr else
              CONFIRMO if s * (cierre - confirma) > 0 else VIGILAR)
    return {"estado": estado, "confirma": confirma, "anula": extremo - s * atr / 2}


def zona_media(df: pd.DataFrame, tf: str, n: int, r: dict) -> dict | None:
    """Tendencia marcada que volvió a su media de `n` velas, o None. `r` es `revisar_temporalidad`."""
    ventana, antes = VENTANA[tf], ANTES[tf]
    if len(df) < n + max(ventana + antes // 2, 10):
        return None
    c = df["Close"]
    m = c.rolling(n).mean()
    distancia = (c / m - 1) * 100
    previas = distancia.iloc[-ventana - antes:-ventana].dropna()
    alza = bool(previas.median() > 0)
    s = 1 if alza else -1
    if ((s * previas > 0).mean() < 0.85 or (s * previas).max() < LEJOS[tf]
            or s * (m.iloc[-1] - m.iloc[-11]) <= 0):
        return None
    cerca = s * (df["Low" if alza else "High"] / m - 1).tail(ventana) * 100 <= TOCA[tf]
    if not cerca.any():
        return None
    p = plan(df, alza, ventana)
    if s * distancia.iloc[-1] < -TOCA[tf]:
        p["estado"] = ROMPIO

    senales, contra = _apoyos(df, r, alza, ventana)
    return {**p, "alza": alza, "media": float(m.iloc[-1]), "distancia": float(distancia.iloc[-1]),
            "velas": ventana - 1 - int(np.flatnonzero(cerca.to_numpy())[-1]), "senales": senales, "contra": contra}


def _apoyos(df: pd.DataFrame, r: dict, alza: bool, ventana: int) -> tuple[list[str], list[str]]:
    """Divergencias, sobreventa y sobrecompra recientes: las que apoyan el giro y las contrarias."""
    senales, contra = [], []
    d = r["divergencia"]
    if d:
        texto = f"{'Trivergencia' if d['triple'] else 'Divergencia'} {'alcista' if d['alcista'] else 'bajista'}"
        (senales if d["alcista"] == alza else contra).append(texto)
    valores = rsi(df["Close"]).tail(ventana)  # cuenta toda la ventana, no solo la última vela
    if valores.min() <= 30:
        (senales if alza else contra).append("Sobreventa")
    if valores.max() >= 70:
        (contra if alza else senales).append("Sobrecompra")
    return senales, contra


def buscar_trampas(df: pd.DataFrame, tf: str, desde: int = 0) -> list[dict]:
    """Trampas vistas desde la vela `desde`. Cada una usa solo lo que se sabía en su vela `i`.

    `girada` dice si esa vela ya cerró de vuelta con fuerza. Si no, el precio rompió y falta el giro.
    """
    maximo, minimo, giro = TRAMPA[tf]
    o, h, l, c = (df[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    atr = rangos(df).to_numpy()
    salida = []
    for i in range(max(desde, maximo + giro), len(c)):
        if not atr[i] > 0:
            continue
        for s in (1, -1):  # 1: suelo; -1: techo, que es lo mismo mirado al revés
            fuera, dentro = (l, h) if s == 1 else (-h, -l)
            a = i - giro + 1
            e = a + int(np.argmin(fuera[a:i + 1]))
            fin = e - minimo
            p = e - maximo + int(np.argmin(fuera[e - maximo:fin + 1]))
            previo = fuera[p]
            if (fuera[e] >= previo or fuera[fin + 1:max(fin + 1, e - giro)].min(initial=np.inf) < previo
                    or dentro[p:e].max() - previo < REBOTE * atr[i]):
                continue
            girada = s * (c[i] - o[i]) >= CUERPO * atr[i] and s * c[i] > previo
            salida.append({"i": i, "alza": s == 1, "girada": bool(girada), "previo": s * previo,
                           "extremo": s * fuera[e], "objetivo": s * dentro[p:e].max(), "e": e})
    return salida


def trampa(df: pd.DataFrame, tf: str) -> dict | None:
    """La trampa más reciente que sigue viva, con su estado y sus precios."""
    ventana = VENTANA[tf]
    n = len(df)
    vistas = buscar_trampas(df, tf, n - ventana)
    giradas = [t for t in vistas if t["girada"]]
    ultimo = float(df["Close"].iloc[-1])
    # Sin giro solo se vigila si el precio sigue fuera; si volvió a entrar sin fuerza, no es la trampa.
    fuera = [t for t in vistas if t["i"] == n - 1 and (ultimo <= t["previo"] if t["alza"] else ultimo >= t["previo"])]
    t = giradas[-1] if giradas else fuera[0] if fuera else None
    if t is None:
        return None
    s = 1 if t["alza"] else -1
    c, atr = ultimo, rango_medio(df)
    if s * (c - t["extremo"]) < 0:
        estado = ROMPIO
    elif not t["girada"]:
        estado = VIGILAR
    elif s * (c - t["objetivo"]) >= 0 or s * (c - t["extremo"]) > RANGOS_ESCAPO * atr:
        estado = ESCAPO
    else:
        estado = CONFIRMO
    return {"estado": estado, "alza": t["alza"], "confirma": t["previo"], "anula": t["extremo"],
            "objetivo": t["objetivo"], "velas": n - 1 - t["e"], "senales": [], "contra": [],
            "media": None, "distancia": None}


def sin_repetidos(t: pd.DataFrame) -> pd.DataFrame:
    """Deja el primero de cada familia (Dow Jones y su futuro) y nombra a los demás."""
    if t.empty:
        return t
    familia = t["Símbolo"].map(lambda s: FAMILIA.get(s, s))
    otros = t.groupby(familia)["Símbolo"].agg(lambda x: ", ".join(x.iloc[1:]))
    salida = t[~familia.duplicated()].copy()
    extra = familia[salida.index].map(otros)
    salida["Nombre"] = [n + (f" (también {o})" if o else "") for n, o in zip(salida["Nombre"], extra)]
    return salida.reset_index(drop=True)
