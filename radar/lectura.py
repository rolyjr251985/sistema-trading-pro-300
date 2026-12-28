"""Convierte los movimientos del dólar, petróleo, oro, bonos y VIX en explicaciones sencillas."""
from __future__ import annotations

import pandas as pd

from .liquidez import VIENE_MAL
from .sentimiento import MACRO, larga, movimiento

ORDEN = ["DX-Y.NYB", "^TNX", "GC=F", "CL=F", "HYG", "^VIX", "^GSPC", "^NDX", "BTC-USD"]
EN_PUNTOS = {"^TNX", "^VIX"}
SE_MUEVE, FUERTE = 0.75, 1.5  # veces lo normal de ese activo en un mes

# Activo: {1: si sube, -1: si baja}, cada uno con (por qué suele pasar, cuidado con, puede ayudar a)
EXPLICA = {
    "DX-Y.NYB": {
        1: ("Suele subir cuando los intereses de EE. UU. son más altos que en otros países o cuando la gente "
            "busca refugio.",
            "oro, petróleo, Bitcoin, países emergentes y empresas de EE. UU. que venden mucho fuera, como las "
            "grandes tecnológicas", "empresas pequeñas de EE. UU. que venden dentro del país (IWM)"),
        -1: ("Suele bajar cuando se esperan intereses más bajos en EE. UU. o cuando la gente quiere más riesgo.",
             "empresas que compran mucho fuera de EE. UU., porque importar les sale más caro",
             "oro, materias primas, Bitcoin, países emergentes y multinacionales")},
    "^TNX": {
        1: ("Cuando el interés sube, el **precio de los bonos baja**. Suele pasar si se teme inflación, si la "
            "economía va fuerte o si el gobierno pide mucho dinero.",
            "tecnológicas caras, inmobiliarias (XLRE), empresas pequeñas con deuda y fondos de bonos largos (TLT)",
            "bancos (XLF), si la economía sigue sana"),
        -1: ("Cuando el interés baja, el **precio de los bonos sube**. Puede ser buena noticia (menos inflación) "
             "o mala (miedo a una recesión). Mira si la bolsa también baja.",
             "bancos; y toda la bolsa si el interés baja por miedo a una recesión",
             "tecnológicas, inmobiliarias, oro y fondos de bonos (TLT, IEF)")},
    "GC=F": {
        1: ("Suele subir cuando se busca refugio, bajan los intereses reales o compran los bancos centrales.",
            "entrar tarde: después de subir rápido, el oro suele tener caídas bruscas. Si sube por miedo, también "
            "cuidado con la bolsa", "mineras de oro (GDX) y plata (SLV)"),
        -1: ("Suele bajar cuando suben el dólar o los intereses, o cuando la gente ya no busca refugio.",
             "mineras de oro (GDX) y plata, que suelen caer más que el propio oro",
             "la bolsa, si baja porque hay menos miedo")},
    "CL=F": {
        1: ("Suele subir por recortes de producción, conflictos o más demanda.",
            "aerolíneas, transporte y consumo. También puede volver la inflación y subir los intereses",
            "petroleras (XLE)"),
        -1: ("Suele bajar porque sobra petróleo o porque la economía se enfría.",
             "petroleras (XLE) y sus bonos de alto riesgo",
             "aerolíneas, transporte y consumidores; y menos inflación")},
    "HYG": {
        1: ("Los inversionistas prestan con confianza a empresas arriesgadas.",
            "el exceso de confianza, si además la multitud está en euforia",
            "la bolsa en general y las empresas pequeñas"),
        -1: ("Los inversionistas piden más interés a las empresas arriesgadas, o suben los intereses en general.",
             "empresas pequeñas y con mucha deuda. Si cae con fuerza, a veces avisa antes que la bolsa",
             "bonos del gobierno y otros refugios")},
    "^VIX": {
        1: ("Los inversionistas pagan más por protegerse.",
            "movimientos bruscos y opciones caras: si compras una opción y el VIX baja, pierde valor",
            "quien ya tenía protección. Un VIX muy alto a veces aparece cerca de un piso"),
        -1: ("Hay más calma y las opciones se abaratan.",
             "confiarse demasiado: con mucha calma, una mala noticia pega más fuerte",
             "la bolsa mientras dure la calma")},
    "^GSPC": {
        1: ("Los inversionistas aceptan pagar más por las grandes empresas.",
            "perseguir el precio si la multitud ya está en euforia", "la mayoría de las acciones"),
        -1: ("Los inversionistas están reduciendo riesgo.",
             "comprar solo porque está más barato: confirma antes con los módulos 1, 2 y 3",
             "refugios, y las listas de acciones buenas que quieras comprar más baratas")},
    "^NDX": {
        1: ("Las grandes tecnológicas están tirando del mercado.",
            "que dependa de muy pocas empresas", "tecnológicas, chips e inteligencia artificial"),
        -1: ("Las tecnológicas pierden fuerza, muchas veces porque suben los intereses.",
             "tecnológicas, chips e inteligencia artificial",
             "sectores más tranquilos, como salud, consumo básico y servicios públicos")},
    "BTC-USD": {
        1: ("Suele subir cuando hay más liquidez y ganas de riesgo.",
            "comprar con dinero prestado: sus caídas son rápidas", "el resto de las criptomonedas"),
        -1: ("Suele bajar cuando el dólar sube, hay menos liquidez o la gente evita el riesgo.",
             "las demás criptomonedas, que normalmente caen más que Bitcoin",
             "quien espera con paciencia un mejor precio")},
}


def medir(cierres: dict[str, pd.Series]) -> dict[str, dict]:
    """Cambio en un mes de cada activo, y si es más fuerte de lo normal para él."""
    salida = {}
    for s in ORDEN:
        mov = movimiento(cierres[s], en_puntos=s in EN_PUNTOS) if s in cierres else None
        if mov:
            cambio, fuerza = mov
            salida[s] = {"cambio": cambio, "fuerza": fuerza,
                         "rumbo": 0 if abs(fuerza) < SE_MUEVE else 1 if fuerza > 0 else -1}
    return salida


def _cuanto(s: str, cambio: float) -> str:
    return f"{abs(cambio):.2f} puntos" if s in EN_PUNTOS else f"{abs(cambio):.1f} %"


def explicar(medidas: dict[str, dict]) -> tuple[list[str], list[str]]:
    """Un párrafo por activo que se mueve (el más fuerte primero) y los símbolos de los tranquilos."""
    movidos = sorted((s for s in medidas if medidas[s]["rumbo"]), key=lambda s: -abs(medidas[s]["fuerza"]))
    textos = []
    for s in movidos:
        m = medidas[s]
        porque, cuidado, ayuda = EXPLICA[s][m["rumbo"]]
        flecha, verbo = ("▲", "sube") if m["rumbo"] > 0 else ("▼", "baja")
        fuerte = ", bastante más de lo normal" if abs(m["fuerza"]) >= FUERTE else ""
        textos.append(f"**{flecha} {MACRO[s]} {verbo} {_cuanto(s, m['cambio'])} en un mes{fuerte}.** {porque}  \n"
                      f"⚠️ **Cuidado con:** {cuidado}.  \n✅ **Suele ayudar a:** {ayuda}.")
    return textos, [s for s in medidas if not medidas[s]["rumbo"]]


def guia(simbolos: list[str]) -> list[str]:
    """Qué pasaría si subieran o bajaran, para los activos que ahora están tranquilos."""
    out = []
    for s in simbolos:
        for rumbo, verbo in ((1, "▲ Si sube"), (-1, "▼ Si baja")):
            porque, cuidado, ayuda = EXPLICA[s][rumbo]
            out.append(f"**{verbo}: {MACRO[s]}.** {porque} Cuidado con {cuidado}. Suele ayudar a: {ayuda}.")
    return out


def combinaciones(m: dict[str, dict]) -> list[str]:
    """Lo que dicen varios activos juntos, que vale más que uno solo."""
    r = {s: d["rumbo"] for s, d in m.items()}
    v = lambda s: r.get(s, 0)  # noqa: E731
    out = []
    if v("DX-Y.NYB") > 0 and v("^TNX") > 0:
        out.append("**Suben el dólar y los intereses a la vez.** El dinero se pone más caro: es la combinación que "
                   "más suele pesar sobre tecnológicas, oro y Bitcoin.")
    if v("DX-Y.NYB") < 0 and v("^TNX") < 0:
        out.append("**Bajan el dólar y los intereses a la vez.** El dinero se abarata, y eso suele ayudar a "
                   "tecnológicas, oro y Bitcoin.")
    if v("GC=F") > 0 and v("DX-Y.NYB") > 0:
        out.append("**Suben el oro y el dólar juntos.** No es lo normal: suele indicar que se busca refugio.")
    if v("CL=F") > 0 and v("^TNX") > 0:
        out.append("**Suben el petróleo y los intereses.** El mercado puede estar temiendo más inflación.")
    if v("^TNX") < 0 and v("^GSPC") < 0:
        out.append("**Bajan los intereses y también la bolsa.** Puede ser miedo a que la economía se enfríe.")
    if v("^TNX") > 0 and v("^GSPC") < 0:
        out.append("**Suben los intereses y baja la bolsa.** El mercado está sufriendo por el costo del dinero.")
    if v("^GSPC") > 0 and v("HYG") < 0:
        out.append("**La bolsa sube, pero los bonos de alto riesgo bajan.** Los que prestan dinero no confían "
                   "tanto como los que compran acciones. Conviene ir con cuidado.")
    if v("^GSPC") > 0 and v("^VIX") > 0:
        out.append("**La bolsa sube y el VIX también.** Muchos se protegen aunque el precio suba.")
    if v("^NDX") < 0 and v("^GSPC") >= 0 and "^GSPC" in r:
        out.append("**Las tecnológicas caen, pero el S&P 500 aguanta.** El dinero puede estar pasando a otros "
                   "sectores.")
    if v("BTC-USD") < 0 and v("^GSPC") >= 0 and "^GSPC" in r:
        out.append("**Bitcoin baja y la bolsa no.** La debilidad es de las criptomonedas, no de todo el mercado.")
    return out


def resumen(cierres: dict[str, pd.Series], medidas: dict[str, dict], clima: dict | None, gente: dict | None,
            liquidez: str | None, credito: pd.DataFrame | None) -> list[str]:
    """Los párrafos de "a qué prestar atención hoy"."""
    p = []
    if clima:
        texto = {"Favorable": "El mercado está sano y la mayoría de las señales acompañan.",
                 "Neutral": "El mercado está mezclado: hay señales buenas y malas a la vez.",
                 "De cuidado": "El mercado está débil. Es momento de cuidar lo que tienes más que de "
                               "buscar compras."}[clima["nombre"]]
        if gente and gente["valor"] >= 60:
            texto += (" Además, la gente está más compradora que miedosa, así que hay menos margen para una mala "
                      "noticia.")
        elif gente and gente["valor"] < 40:
            texto += " Además, la gente tiene miedo; por la opinión contraria, eso a veces precede a un rebote."
        p.append("**Cómo está la bolsa.** " + texto)
    fuertes = sorted((s for s in medidas if abs(medidas[s]["fuerza"]) >= SE_MUEVE),
                     key=lambda s: -abs(medidas[s]["fuerza"]))[:3]
    if fuertes:
        lista = [f"{MACRO[s]} ({'sube' if medidas[s]['rumbo'] > 0 else 'baja'} "
                 f"{_cuanto(s, medidas[s]['cambio'])})" for s in fuertes]
        p.append("**Lo que más llama la atención este mes.** " + "; ".join(lista) + ".")
    elif medidas:
        p.append("**Lo que más llama la atención este mes.** Nada se mueve más de lo normal.")
    juntas = combinaciones(medidas)
    if juntas:
        p.append("**Mirándolos juntos.**\n" + "\n".join(f"- {t}" for t in juntas))
    if liquidez:
        p.append("**Liquidez.** " + {
            "Mejorando": "Está entrando dinero, y eso suele ayudar a la bolsa y a Bitcoin.",
            "Estable": "No está entrando ni saliendo mucho dinero. Ahora no empuja en ninguna dirección.",
            "Empeorando": "Está saliendo dinero o cuesta más conseguirlo. Eso suele quitar fuerza a la bolsa y a "
                          "Bitcoin."}[liquidez])
    if credito is not None:
        malos = credito[credito["fuerza"] <= -0.75]
        p.append("**Quienes prestan a las empresas.** " + (
            ("Este mes están más confiados, pero vienen de tres meses malos. Falta ver si dura."
             if (credito["3 meses"] <= VIENE_MAL).any() else
             "Están tranquilos: no se ve miedo a que las empresas dejen de pagar.") if malos.empty else
            "Hay nervios en los bonos " + "; ".join(malos["Bonos de empresas"]) + ". Si se extiende a los menos "
            "arriesgados, la bolsa suele sentirlo."))
    vigilar = _vigilar(cierres)
    if vigilar:
        p.append("**Qué vigilar esta semana.**\n" + "\n".join(f"- {t}" for t in vigilar))
    return p


def _vigilar(c: dict[str, pd.Series]) -> list[str]:
    """Niveles cercanos que cambiarían la lectura."""
    out = []
    for s in ("^GSPC", "^NDX", "BTC-USD"):
        if s not in c or larga(c[s]) is None:
            continue
        media, precio = c[s].tail(200).mean(), c[s].iloc[-1]
        lejos = 100 * (precio / media - 1)
        if abs(lejos) <= 3:
            out.append(f"{MACRO[s]} está a solo {abs(lejos):.1f} % de su media de 200 días ({media:,.0f}). "
                       + ("Si la pierde, el clima empeora." if lejos > 0 else "Si la recupera, el clima mejora."))
    if "^VIX" in c and len(c["^VIX"]):
        v = float(c["^VIX"].iloc[-1])
        out.append(f"El VIX está en {v:.1f}. " + (
            "Por encima de 20, los nervios estarían volviendo." if v < 20 else
            "Si baja de 20, sería señal de calma." if v < 30 else "Con este nivel, los movimientos serán grandes."))
    return out
