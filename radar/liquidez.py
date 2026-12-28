"""Liquidez (dinero en circulación) y crédito: cuánto dinero hay y si se presta con miedo."""
from __future__ import annotations

import io
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests
import yfinance as yf

from . import datos
from .sentimiento import movimiento

URL_FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv"
URL_BCE = "https://data-api.ecb.europa.eu/service/data/BSI/M.U2.Y.V.M20.X.1.U2.2300.Z01.E"
URL_CHINA = "https://datacenter-web.eastmoney.com/api/data/v1/get"
FRED = ["WALCL", "WTREGEN", "RRPONTSYD", "M2SL", "M1SL", "NFCI"]
# Los índices ICE BofA que publica FRED (BAMLH0A...) no se pueden reproducir sin permiso de ICE.
# Se mide lo mismo con ETFs de cada calidad y se enlaza al dato original.
CREDITO = {"XBB": ("BB: los menos arriesgados", "BAMLH0A1HYBB"), "XB": ("B: riesgo medio", "BAMLH0A2HYB"),
           "XCCC": ("CCC: los más arriesgados", "BAMLH0A3HYC"), "HYG": ("Todos juntos", "BAMLH0A0HYM2")}
VIENE_MAL = -3.0  # % frente al gobierno en 3 meses
GOBIERNO = "IEI"  # bonos del gobierno a 3-7 años, de duración parecida


def _fred(serie: str) -> pd.Series:
    desde = f"{pd.Timestamp.now() - pd.DateOffset(years=3):%Y-%m-%d}"
    r = requests.get(URL_FRED, params={"id": serie, "cosd": desde}, timeout=25)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text), index_col=0, parse_dates=True)
    return pd.to_numeric(df[serie], errors="coerce").dropna()


def leer_eeuu() -> dict[str, pd.Series]:
    with ThreadPoolExecutor(3) as grupo:
        d = dict(zip(FRED, grupo.map(_fred, FRED)))
    # En billones de dólares (millón de millones). La Fed publica en millones, y el repo en miles de millones.
    repo = d["RRPONTSYD"].reindex(d["WALCL"].index, method="ffill")
    neta = (d["WALCL"] - d["WTREGEN"] - repo * 1000).dropna() / 1e6
    return {"neta": neta, "fed": d["WALCL"] / 1e6, "tesoro": d["WTREGEN"] / 1e6, "m2": d["M2SL"] / 1e3,
            "m1": d["M1SL"] / 1e3, "condiciones": d["NFCI"]}


def leer_europa() -> pd.Series:
    """M2 de la zona euro, en billones de euros."""
    r = requests.get(URL_BCE, timeout=25, params={
        "format": "csvdata", "detail": "dataonly", "startPeriod": str(pd.Timestamp.now().year - 3)})
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    return pd.Series(df["OBS_VALUE"].values / 1e6, index=pd.to_datetime(df["TIME_PERIOD"])).sort_index()


def leer_china() -> pd.DataFrame:
    """M2 y M1 de China, en billones de yuanes, con su crecimiento anual oficial."""
    r = requests.get(URL_CHINA, timeout=25, params={
        "reportName": "RPT_ECONOMY_CURRENCY_SUPPLY", "source": "WEB", "client": "WEB", "pageNumber": 1,
        "pageSize": 36, "sortColumns": "REPORT_DATE", "sortTypes": -1,
        "columns": "REPORT_DATE,BASIC_CURRENCY,BASIC_CURRENCY_SAME,CURRENCY,CURRENCY_SAME"})
    r.raise_for_status()
    df = pd.DataFrame(r.json()["result"]["data"])
    df.index = pd.to_datetime(df.pop("REPORT_DATE"))
    df = df.apply(pd.to_numeric, errors="coerce").sort_index()
    return pd.DataFrame({"m2": df["BASIC_CURRENCY"] / 1e4, "m2_anual": df["BASIC_CURRENCY_SAME"],
                         "m1": df["CURRENCY"] / 1e4, "m1_anual": df["CURRENCY_SAME"]})


def leer_cambios() -> dict[str, float]:
    """Dólares por euro y yuanes por dólar."""
    c = yf.download(["EURUSD=X", "CNY=X"], period="5d", interval="1d", progress=False,
                    auto_adjust=False)["Close"].ffill().iloc[-1]
    return {"euro": float(c["EURUSD=X"]), "yuan": float(c["CNY=X"])}


def leer_credito() -> pd.DataFrame:
    """Rendimiento de los bonos de riesgo frente a los del gobierno, contando los intereses que pagan."""
    crudo = yf.download([*CREDITO, GOBIERNO], period="1y", interval="1d", group_by="ticker",
                        auto_adjust=True, progress=False)
    cierre = {s: datos.preparar(crudo[s], "1d", "bolsa")["Close"] for s in [*CREDITO, GOBIERNO]}
    filas = []
    for s, (nombre, serie) in CREDITO.items():
        razon = (cierre[s] / cierre[GOBIERNO]).dropna()
        mov = movimiento(razon)
        if mov is None:
            continue
        trimestre = float(100 * (razon.iloc[-1] / razon.iloc[-64] - 1))
        filas.append({"Bonos de empresas": nombre, "Mes": mov[0], "3 meses": trimestre, "fuerza": mov[1],
                      "Lectura": ("Se están asustando" if mov[1] <= -1.5 else "Algo nerviosos"
                                  if mov[1] <= -0.75 else "Mejoran tras 3 meses malos"
                                  if trimestre <= VIENE_MAL else "Confiados" if mov[1] >= 0.75 else "Tranquilos"),
                      "Dato original": f"https://fred.stlouisfed.org/series/{serie}"})
    if not filas:
        raise ValueError("Sin datos de bonos de empresas")
    return pd.DataFrame(filas)


def anual(serie: pd.Series, hace: int = 0) -> float | None:
    """Crecimiento en 12 meses, visto hace `hace` meses."""
    s = serie.iloc[:len(serie) - hace]
    return None if len(s) < 13 else float(100 * (s.iloc[-1] / s.iloc[-13] - 1))


def resumir(eeuu: dict | None, europa: pd.Series | None, china: pd.DataFrame | None,
            cambios: dict | None) -> dict:
    """Tabla de liquidez, razones y conclusión: Mejorando, Estable o Empeorando."""
    filas, razones, partes = [], [], []

    def fila(nombre, valor, ahora, antes, fecha, plazo="al año"):
        filas.append({"Qué mide": nombre, "Cantidad": valor, "Crece": f"{ahora:+.1f} % {plazo}",
                      "Antes": f"{antes:+.1f} %", "Va": _rumbo(ahora - antes), "Dato de": fecha})

    if eeuu:
        neta = eeuu["neta"]
        ahora, antes = (float(100 * (neta.iloc[-1 - k] / neta.iloc[-14 - k] - 1)) for k in (0, 13))
        fila("Liquidez neta de la Fed", f"{neta.iloc[-1]:.2f} billones USD", ahora, antes,
             f"{neta.index[-1]:%d/%m/%Y}", "en 3 meses")
        razones.append((1 if ahora >= 1 else -1 if ahora <= -1 else 0,
                        f"La liquidez neta de la Fed cambió {ahora:+.1f} % en 3 meses"))
        for clave, nombre in (("m2", "M2 de EE. UU."), ("m1", "M1 de EE. UU.")):
            s = eeuu[clave]
            fila(nombre, f"{s.iloc[-1]:.2f} billones USD", anual(s), anual(s, 3), f"{s.index[-1]:%m/%Y}")
        partes.append((eeuu["m2"].iloc[-1], anual(eeuu["m2"]), anual(eeuu["m2"], 3)))
        c = eeuu["condiciones"]
        cambio = float(c.iloc[-1] - c.iloc[-14])
        razones.append((1 if cambio <= -0.05 else -1 if cambio >= 0.05 else 0,
                        "Conseguir dinero prestado en EE. UU. está "
                        + ("más fácil" if cambio <= -0.05 else "más difícil" if cambio >= 0.05 else "igual")
                        + " que hace 3 meses (índice NFCI de la Fed de Chicago)"))
    if europa is not None:
        fila("M2 de la zona euro", f"{europa.iloc[-1]:.2f} billones EUR", anual(europa), anual(europa, 3),
             f"{europa.index[-1]:%m/%Y}")
        if cambios:
            partes.append((europa.iloc[-1] * cambios["euro"], anual(europa), anual(europa, 3)))
    if china is not None:
        for clave in ("m2", "m1"):
            fila(f"{clave.upper()} de China", f"{china[clave].iloc[-1]:.1f} billones CNY",
                 china[clave + "_anual"].iloc[-1], china[clave + "_anual"].iloc[-4],
                 f"{china.index[-1]:%m/%Y}")
        if cambios:
            partes.append((china["m2"].iloc[-1] / cambios["yuan"], china["m2_anual"].iloc[-1],
                           china["m2_anual"].iloc[-4]))
    if len(partes) == 3:
        total = sum(p[0] for p in partes)
        # Con el cambio de moneda fijo, para que una subida del dólar no parezca una caída de liquidez.
        ahora = 100 * (total / sum(v / (1 + g / 100) for v, g, _ in partes) - 1)
        antes = sum(v * g for v, _, g in partes) / total
        fila("M2 global (EE. UU. + euro + China)", f"{total:.1f} billones USD", ahora, antes, "Último de cada uno")
        razones.append((1 if ahora - antes >= 0.2 else -1 if ahora - antes <= -0.2 else 0,
                        f"La M2 global crece {ahora:.1f} % al año; hace 3 meses crecía {antes:.1f} %"))
    media = sum(p for p, _ in razones) / len(razones) if razones else 0
    return {"tabla": pd.DataFrame(filas), "razones": razones,
            "nombre": None if not razones else "Mejorando" if media >= 0.34 else
            "Empeorando" if media <= -0.34 else "Estable"}


def _rumbo(diferencia: float) -> str:
    return "▲ Acelera" if diferencia >= 0.2 else "▼ Frena" if diferencia <= -0.2 else "Igual"
