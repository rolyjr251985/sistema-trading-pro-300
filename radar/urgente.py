"""Módulo 6: termómetro. Suma puntos cuando varias señales distintas apuntan al mismo lado.

Los puntos se fijaron antes de probarlos y no se ajustaron para mejorar el resultado histórico.
Son funciones puras: reciben lo que ya calculó `revisar_temporalidad` y las velas semanales.
"""
from __future__ import annotations

import pandas as pd

CERCA = {"1d": 2.5, "1w": 4.0}  # distancia máxima a la media de 100 o 200, en %
VOLUMEN_ALTO = 1.5
MINIMO, FAMILIAS_MINIMAS = 3, 2
NOMBRE = {"1d": "1D", "1w": "1S"}  # 1S es semanal
# Media de 200 semanal
SEMANAS, TOCA, ANTES_LEJOS = 4, 3.0, 20.0
TOCANDO, REBOTO, ROMPIO = "🟡 La está tocando", "🟢 Rebotó y se mantiene arriba", "🔴 La rompió hacia abajo"

# Resultado de la prueba histórica (ver docs/prueba-termometro.md).
PRUEBA = pd.DataFrame({
    "Señal": ["Compra, 3 puntos o más", "Compra, 4 puntos o más", "Venta, 3 puntos o más",
              "Venta, 4 puntos o más", "Cualquier día"],
    "Veces": [7396, 1645, 4928, 847, None],
    "Terminó más arriba": ["59 %", "57 %", "54 %", "55 %", "57 %"],
    "Frente al resto de la lista": ["+0.03 %", "+0.33 %", "-0.22 %", "-0.43 %", ""],
})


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


def media_200_semanal(df: pd.DataFrame) -> dict | None:
    """¿Llegó a su media de 200 semanal viniendo de muy arriba, con la media subiendo?

    Mira las últimas `SEMANAS` velas. None si no la tocó o si no había una tendencia grande al alza.
    """
    if df is None or len(df) < 220:
        return None
    c = df["Close"]
    media = c.rolling(200).mean()
    baja = (df["Low"] / media - 1) * 100
    tocadas = baja.tail(SEMANAS)
    tocadas = tocadas[tocadas <= TOCA]
    if tocadas.empty:
        return None
    primera = df.index.get_loc(tocadas.index[0])
    previas = (c / media - 1).iloc[max(0, primera - 52):primera] * 100
    if previas.empty or not previas.max() > ANTES_LEJOS or not media.iloc[-1] > media.iloc[-9]:
        return None
    distancia = float((c.iloc[-1] / media.iloc[-1] - 1) * 100)
    estado = ROMPIO if distancia < 0 else TOCANDO if distancia <= TOCA else REBOTO
    return {"media": float(media.iloc[-1]), "distancia": distancia, "estado": estado,
            "minimo": float(df["Low"].iloc[primera:].min()), "semanas": len(df) - 1 - df.index.get_loc(tocadas.index[-1]),
            "caida": float((c.iloc[-1] / c.tail(53).max() - 1) * 100)}
