"""Informe de un activo: técnico, negocio, expertos y sentimiento, con una conclusión.

Son reglas fijas. Cada punto lleva +1 (a favor de comprar), 0 (neutral) o -1 (en contra).
"""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import yfinance as yf

from .ficha import Ficha, evaluar
from .indicadores import _pivotes, cambio_pct, ema, macd, revisar_temporalidad, rsi, squeeze_momentum

MEDIAS = [20, 40, 100, 200]
NOMBRE_TF = {"1h": "1 hora", "4h": "4 horas", "1d": "diario", "1w": "semanal", "1mo": "mensual"}
MAYOR = {"1h": "4h", "4h": "1d", "1d": "1w", "1w": "1mo"}  # la temporalidad que manda sobre cada una
LARGAS = {"1d", "1w", "1mo"}  # en estas, cómo va la empresa cuenta para la conclusión
DIAS_REPORTE = {"1h": 2, "4h": 5, "1d": 10, "1w": 10, "1mo": 0}  # con menos días, conviene esperar
VERDE, AMARILLO, ROJO = "🟢", "🟡", "🔴"
Puntos = list[tuple[int, str]]


def color(media: float, limite: float = 0.25) -> str:
    return VERDE if media >= limite else ROJO if media <= -limite else AMARILLO


def promedio(puntos: Puntos) -> float:
    return sum(p for p, _ in puntos) / len(puntos) if puntos else 0.0


# ---------------------------------------------------------------- técnico
def rango_medio(df: pd.DataFrame, n: int = 14) -> float:
    """ATR: cuánto se mueve normalmente en una vela."""
    return float(rangos(df, n).iloc[-1])


def rangos(df: pd.DataFrame, n: int = 14) -> pd.Series:
    antes = df["Close"].shift()
    rango = pd.concat([df["High"] - df["Low"], (df["High"] - antes).abs(), (df["Low"] - antes).abs()], axis=1)
    return rango.max(axis=1).ewm(alpha=1 / n, min_periods=n, adjust=False).mean()


def niveles(df: pd.DataFrame, velas: int = 200, cuantos: int = 3) -> dict[str, list[float]]:
    """Soportes y resistencias: giros anteriores del precio, juntando los que están muy cerca."""
    d = df.tail(velas)
    precio, cerca = float(d["Close"].iloc[-1]), rango_medio(df)
    giros = sorted([float(d["Low"].iloc[i]) for i in _pivotes(d["Low"].to_numpy(float), True)]
                   + [float(d["High"].iloc[i]) for i in _pivotes(d["High"].to_numpy(float), False)])
    grupos: list[list[float]] = []
    for g in giros:
        if grupos and g - np.mean(grupos[-1]) <= cerca / 2:
            grupos[-1].append(g)
        else:
            grupos.append([g])
    puntos = [float(np.mean(g)) for g in grupos]
    return {"soportes": [p for p in puntos if p < precio][::-1][:cuantos],
            "resistencias": [p for p in puntos if p > precio][:cuantos]}


def tabla_medias(velas: dict[str, pd.DataFrame], tf: str) -> pd.DataFrame:
    filas = []
    for t in dict.fromkeys([tf, "1d"]):
        if t not in velas:
            continue
        c = velas[t]["Close"]
        for n in MEDIAS:
            m = float(c.tail(n).mean()) if len(c) >= n else None
            filas.append({"Media": f"{n} ({NOMBRE_TF[t]})", "Valor": m,
                          "El precio está": "Sin historia" if m is None else
                          "▲ Por encima" if c.iloc[-1] > m else "▼ Por debajo",
                          "Distancia": None if m is None else 100 * (c.iloc[-1] / m - 1)})
    return pd.DataFrame(filas)


def tecnico(velas: dict[str, pd.DataFrame], tf: str) -> dict | None:
    """Puntos técnicos de la temporalidad elegida."""
    df = velas.get(tf)
    r = revisar_temporalidad(df) if df is not None else None
    if r is None:
        return None
    c, precio = df["Close"], float(df["Close"].iloc[-1])
    p: Puntos = []

    m = {n: float(c.tail(n).mean()) for n in MEDIAS if len(c) >= n}
    if m:
        arriba = [str(n) for n in m if precio > m[n]]
        abajo = [str(n) for n in m if precio <= m[n]]
        texto = ("Está por encima de todas sus medias (" + ", ".join(arriba) + ")" if not abajo else
                 "Está por debajo de todas sus medias (" + ", ".join(abajo) + ")" if not arriba else
                 f"Está por encima de la media de {', '.join(arriba)} y por debajo de la de {', '.join(abajo)}")
        p.append((1 if not abajo else -1 if not arriba else 0, texto))
    if 200 in m:
        p.append((1, "Está sobre la media de 200: la tendencia de fondo es alcista") if precio > m[200] else
                 (-1, "Está bajo la media de 200: la tendencia de fondo es bajista"))
    if len(m) == 4:
        orden = [m[n] for n in MEDIAS]
        if orden == sorted(orden, reverse=True):
            p.append((1, "Las medias están ordenadas al alza (20 > 40 > 100 > 200)"))
        elif orden == sorted(orden):
            p.append((-1, "Las medias están ordenadas a la baja (20 < 40 < 100 < 200)"))
        else:
            p.append((0, "Las medias están mezcladas: no hay una tendencia ordenada"))

    v = r["rsi"]
    p.append((-1, f"RSI en {v:.0f}: muy comprada. Comprar aquí es entrar tarde") if v >= 70 else
             (0, f"RSI en {v:.0f}: muy vendida. Puede rebotar, pero falta que lo confirme") if v <= 30 else
             (1, f"RSI en {v:.0f}: hay fuerza sin exceso") if v >= 50 else
             (-1 if v < 45 else 0, f"RSI en {v:.0f}: los vendedores mandan un poco más"))

    mom = squeeze_momentum(df).dropna()
    if len(mom) >= 2:
        ahora, antes = float(mom.iloc[-1]), float(mom.iloc[-2])
        p.append((1, "Squeeze Momentum positivo y creciendo") if ahora > 0 and ahora >= antes else
                 (0, "Squeeze Momentum positivo, pero perdiendo fuerza") if ahora > 0 else
                 (0, "Squeeze Momentum negativo, pero la bajada pierde fuerza") if ahora > antes else
                 (-1, "Squeeze Momentum negativo y empeorando"))
    linea = macd(c)
    if linea.notna().sum() >= 9:
        sobre = linea.iloc[-1] > ema(linea.dropna(), 9).iloc[-1]
        p.append((1, "MACD por encima de su señal") if sobre else (-1, "MACD por debajo de su señal"))

    d = r["divergencia"]
    if d:
        nombre = "Trivergencia" if d["triple"] else "Divergencia"
        texto = f"{nombre} {'alcista' if d['alcista'] else 'bajista'} hace {d['velas']} velas ({', '.join(d['indicadores'])})"
        p += [(1 if d["alcista"] else -1, texto)]

    mayor = MAYOR.get(tf)
    arriba_tf = revisar_temporalidad(velas[mayor]) if mayor in velas else None
    if arriba_tf and arriba_tf["tendencia"]:
        t = arriba_tf["tendencia"]
        p.append(({"Alcista": 1, "Bajista": -1}.get(t, 0),
                  f"La temporalidad mayor ({NOMBRE_TF[mayor]}) tiene tendencia {t.lower()}"))

    n = niveles(df)
    atr = rango_medio(df)
    soporte = n["soportes"][0] if n["soportes"] else None
    techo = n["resistencias"][0] if n["resistencias"] else None
    limite = soporte - atr / 2 if soporte else precio - 2 * atr
    if soporte and precio - limite > 4 * atr:  # el soporte está demasiado lejos para servir de referencia
        limite = precio - 2 * atr
    relacion = (techo - precio) / (precio - limite) if techo else None
    if relacion is not None:
        p.append((1 if relacion >= 2 else -1 if relacion < 1 else 0,
                  f"Por cada dólar que se arriesga (hasta {_num(limite)}), hay {relacion:.1f} por ganar hasta la "
                  f"resistencia ({_num(techo)})"))
    media = promedio(p)
    return {"puntos": p, "media": media, "color": color(media), "precio": precio, "atr": atr, "niveles": n,
            "limite": limite, "techo": techo, "relacion": relacion, "rsi": v, "volumen": r["volumen"]}


def _num(x: float) -> str:
    return f"{x:,.2f}" if abs(x) >= 1 else f"{x:.4f}"


# ---------------------------------------------------------------- negocio
def negocio(f: Ficha) -> dict | None:
    """Cómo va la empresa y si el precio está caro."""
    _, favor, contra = evaluar(f)
    if len(favor) + len(contra) < 3:
        return None
    p: Puntos = [(1, t) for t in favor] + [(-1, t) for t in contra]
    i = f.info
    margen = i.get("profitMargins")
    if margen is not None:
        p.append((1 if margen >= 0.15 else -1 if margen < 0 else 0,
                  f"De cada 100 que vende, {'gana' if margen >= 0 else 'pierde'} {abs(margen) * 100:.0f}"))
    caja = i.get("freeCashflow")
    if caja is not None:
        p.append((1, "Le sobra dinero después de pagar gastos e inversiones") if caja > 0 else
                 (-1, "Gasta más dinero del que entra"))
    pe, crece = i.get("forwardPE"), i.get("pegRatio") or i.get("trailingPegRatio")
    if pe and pe > 0:
        if crece and crece > 0:
            p.append((1 if crece <= 1 else -1 if crece > 2.5 else 0,
                      f"El precio es {pe:.0f} veces lo que se espera que gane, "
                      + ("barato para lo que crece" if crece <= 1 else "caro para lo que crece" if crece > 2.5
                         else "razonable para lo que crece")))
        else:
            p.append((-1 if pe > 40 else 0, f"El precio es {pe:.0f} veces lo que se espera que gane"
                      + (", bastante caro" if pe > 40 else "")))
    media = promedio(p)
    return {"puntos": p, "media": media, "color": color(media)}


# ---------------------------------------------------------------- expertos y noticias
def leer_expertos(simbolo: str) -> dict:
    """Recomendaciones, cambios recientes de opinión y revisiones de ganancias."""
    salida: dict = {}
    tk = yf.Ticker(simbolo)
    r = tk.recommendations
    if r is not None and not r.empty:
        f = r.iloc[0]
        salida["comprar"] = int(f["strongBuy"] + f["buy"])
        salida["mantener"] = int(f["hold"])
        salida["vender"] = int(f["sell"] + f["strongSell"])
    try:
        u = tk.upgrades_downgrades
        if u is not None and not u.empty:
            u = u[u.index >= pd.Timestamp.now() - pd.Timedelta(days=60)]
            salida["suben"], salida["bajan"] = int((u["Action"] == "up").sum()), int((u["Action"] == "down").sum())
    except Exception:
        pass  # es un complemento: sin esto el resto sigue siendo útil
    try:
        e = tk.eps_revisions
        if e is not None and not e.empty and "0y" in e.index:
            salida["mejoran"], salida["empeoran"] = int(e.at["0y", "upLast30days"]), int(e.at["0y", "downLast30days"])
    except Exception:
        pass
    return salida


def expertos(datos: dict, info: dict, precio: float) -> dict | None:
    p: Puntos = []
    total = sum(datos.get(k, 0) for k in ("comprar", "mantener", "vender"))
    if total >= 3:
        parte = datos["comprar"] / total
        # Los analistas casi siempre recomiendan comprar: solo una mayoría muy clara cuenta a favor.
        p.append((1 if parte >= 0.7 else -1 if parte < 0.4 else 0,
                  f"De {total} analistas, {datos['comprar']} dicen comprar, {datos['mantener']} mantener y "
                  f"{datos['vender']} vender"))
    meta = info.get("targetMeanPrice")
    if meta and precio and (info.get("numberOfAnalystOpinions") or 0) >= 3:
        sube = 100 * (meta / precio - 1)
        p.append((1 if sube >= 15 else -1 if sube < 0 else 0,
                  f"Su precio objetivo medio es {_num(meta)}, un {abs(sube):.0f} % "
                  f"{'por encima' if sube >= 0 else 'por debajo'} del actual (van de "
                  f"{_num(info.get('targetLowPrice') or meta)} a {_num(info.get('targetHighPrice') or meta)})"))
    if datos.get("suben", 0) + datos.get("bajan", 0):
        s, b = datos["suben"], datos["bajan"]
        p.append((1 if s > b else -1 if b > s else 0,
                  f"En 2 meses, {s} firmas mejoraron su recomendación y {b} la empeoraron"))
    if datos.get("mejoran", 0) + datos.get("empeoran", 0) >= 3:
        s, b = datos["mejoran"], datos["empeoran"]
        p.append((1 if s > 1.5 * b else -1 if b > 1.5 * s else 0,
                  f"En 30 días, {s} subieron lo que esperan que gane este año y {b} lo bajaron"))
    if not p:
        return None
    media = promedio(p)
    return {"puntos": p, "media": media, "color": color(media)}


def leer_noticias(simbolo: str, dias: int = 14, cuantas: int = 6) -> list[dict]:
    """Titulares recientes que Yahoo relaciona con el activo."""
    desde = pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=dias)
    salida, vistos = [], set()
    for n in yf.Search(simbolo, max_results=1, news_count=20).news:
        hora = pd.Timestamp(n.get("providerPublishTime") or 0, unit="s", tz="UTC")
        titulo, enlace = n.get("title"), str(n.get("link") or "")
        if (hora < desde or not titulo or titulo in vistos or not enlace.startswith("https://")
                or simbolo not in (n.get("relatedTickers") or [])):
            continue
        vistos.add(titulo)
        salida.append({"titulo": titulo, "medio": n.get("publisher") or "", "enlace": enlace, "hora": hora})
    return sorted(salida, key=lambda n: n["hora"], reverse=True)[:cuantas]


# ---------------------------------------------------------------- sentimiento
def sentimiento(info: dict, opciones: dict | None, futuros: dict | None, miedo: tuple[str, float] | None,
                clima: str | None) -> dict | None:
    """Qué hace la gente con este activo. Los extremos se leen con opinión contraria."""
    p: Puntos = []
    if opciones:
        calls = opciones["Calls %"]
        p.append((-1, f"Opciones: {calls:.0f} de cada 100 son calls. Hay demasiado optimismo") if calls >= 80 else
                 (1, f"Opciones: solo {calls:.0f} de cada 100 son calls. Hay mucho miedo, y eso a veces precede a un "
                     "rebote") if calls <= 35 else
                 (0, f"Opciones: {calls:.0f} de cada 100 son calls. Sin exceso"))
    corto = info.get("shortPercentOfFloat")
    if corto is not None:
        texto = f"{corto:.1%} de sus acciones están vendidas en corto (apuestan a que baja)"
        antes, ahora = info.get("sharesShortPriorMonth"), info.get("sharesShort")
        if antes and ahora:
            texto += f"; en un mes esas apuestas {'subieron' if ahora >= antes else 'bajaron'} {abs(ahora / antes - 1):.0%}"
        p.append((-1 if corto >= 0.10 else 0, texto + (". Es mucho: hay desconfianza, aunque si sube puede "
                                                        "acelerarse" if corto >= 0.10 else "")))
    if futuros:
        x = futuros["Percentil"]
        p.append((-1 if x >= 90 else 1 if x <= 10 else 0,
                  f"Los inversionistas pequeños están más compradores que en {x:.0f} de cada 100 semanas de los "
                  f"últimos 3 años ({futuros['Mercado']})"))
    if miedo:
        nombre, x = miedo
        p.append((-1 if x >= 75 else 1 if x <= 25 else 0, f"Miedo y codicia en {nombre}: {x:.0f} de 100"
                  + (". Codicia extrema: cuidado" if x >= 75 else
                     ". Miedo extremo: a veces es oportunidad" if x <= 25 else "")))
    if clima:
        p.append(({"Favorable": 1, "De cuidado": -1}.get(clima, 0), f"El clima del módulo 4 está: {clima.lower()}"))
    if not p:
        return None
    media = promedio(p)
    return {"puntos": p, "media": media, "color": color(media)}


def fuerza_relativa(propio: pd.Series, referencia: pd.Series | None) -> tuple[int, str] | None:
    """Cambio en 3 meses frente al S&P 500."""
    if referencia is None or len(propio) < 64 or len(referencia) < 64:
        return None
    a, b = (100 * (x.iloc[-1] / x.iloc[-64] - 1) for x in (propio, referencia))
    d = a - b
    return (1 if d >= 3 else -1 if d <= -3 else 0,
            f"En 3 meses cambió {a:+.0f} %, y el S&P 500 {b:+.0f} %: va "
            + ("mejor" if d >= 3 else "peor" if d <= -3 else "parecido"))


# ---------------------------------------------------------------- conclusión
def concluir(tf: str, tec: dict | None, neg: dict | None, exp: dict | None, sen: dict | None,
             proximo: date | None, hoy: date | None = None) -> dict:
    """¿Se cumplen las condiciones de compra en esta temporalidad?"""
    if tec is None:
        return {"color": AMARILLO, "titulo": "Sin datos suficientes en esta temporalidad", "razones": [], "falta": []}
    razones, falta = [], []
    verde = tec["color"] == VERDE
    if not verde:
        falta += [t for p, t in tec["puntos"] if p < 0][:4]
    if tec["rsi"] >= 70:
        verde = False
        razones.append("el precio está muy comprado")
    if tec["relacion"] is not None and tec["relacion"] < 1:
        verde = False
        razones.append("la resistencia está demasiado cerca para el riesgo que se corre")
    if tf in LARGAS and neg and neg["color"] == ROJO:
        verde = False
        razones.append("los números de la empresa son débiles")
    if sen and sen["color"] == ROJO:
        verde = False
        razones.append("el sentimiento está en contra")
    dias = (proximo - (hoy or date.today())).days if proximo else None
    if dias is not None and 0 <= dias <= DIAS_REPORTE[tf]:
        verde = False
        razones.append(f"presenta su reporte en {dias} días y el precio puede saltar")
    nombre = NOMBRE_TF[tf]
    if tec["color"] == ROJO:
        return {"color": ROJO, "titulo": f"No se cumplen las condiciones de compra en {nombre}",
                "razones": ["el análisis técnico está en contra", *razones], "falta": falta}
    if verde:
        return {"color": VERDE, "titulo": f"Se cumplen las condiciones de compra en {nombre}",
                "razones": ["el análisis técnico acompaña y no hay ningún aviso en contra"], "falta": []}
    if tec["color"] == AMARILLO:
        razones.insert(0, "las señales técnicas están mezcladas")
    return {"color": AMARILLO, "titulo": f"Mejor esperar en {nombre}", "razones": razones, "falta": falta}
