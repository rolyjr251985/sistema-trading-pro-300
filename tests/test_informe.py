from datetime import date

import numpy as np
import pandas as pd
import pytest

from radar import datos, informe
from radar.ficha import Ficha
from radar.universo import a_que_se_dedica, indices_de


def velas(cierres):
    c = pd.Series(np.asarray(cierres, float), index=pd.bdate_range(end="2026-12-24", periods=len(cierres)))
    return pd.DataFrame({"Open": c, "High": c * 1.01, "Low": c * .99, "Close": c, "Volume": 1e6})


SUBE = velas(100 * 1.002 ** np.arange(260) * (1 + .03 * np.sin(np.arange(260) / 4)))
BAJA = velas(200 * .997 ** np.arange(260) * (1 + .03 * np.sin(np.arange(260) / 4)))


def test_niveles_separa_soportes_y_resistencias():
    n = informe.niveles(SUBE)
    precio = SUBE["Close"].iloc[-1]
    assert n["soportes"] and all(x < precio for x in n["soportes"]) and n["soportes"] == sorted(n["soportes"])[::-1]
    assert all(x > precio for x in n["resistencias"])


def test_tecnico_distingue_subida_y_bajada():
    a, b = (informe.tecnico({"1d": x}, "1d") for x in (SUBE, BAJA))
    assert a["media"] > b["media"] and b["color"] == "🔴"
    assert any("sobre la media de 200" in t for _, t in a["puntos"])
    assert a["limite"] < a["precio"]
    assert informe.tecnico({"1d": SUBE.tail(20)}, "1d") is None


def test_tabla_de_medias_tiene_las_cuatro_en_la_elegida_y_en_diario():
    t = informe.tabla_medias({"1d": SUBE, "1h": SUBE.tail(50)}, "1h")
    assert len(t) == 8 and (t["El precio está"] == "Sin historia").sum() == 2


def tec(color="🟢", rsi=60, relacion=2.0):
    return {"color": color, "rsi": rsi, "relacion": relacion, "puntos": [(-1, "algo malo"), (1, "algo bueno")]}


ROJO = {"color": "🔴"}
HOY = date(2026, 12, 28)


@pytest.mark.parametrize("caso, color", [
    (dict(tec=tec()), "🟢"),
    (dict(tec=tec("🟡")), "🟡"),
    (dict(tec=tec("🔴")), "🔴"),
    (dict(tec=tec(rsi=75)), "🟡"),
    (dict(tec=tec(relacion=.5)), "🟡"),
    (dict(tec=tec(), neg=ROJO), "🟡"),
    (dict(tec=tec(), sen=ROJO), "🟡"),
    (dict(tec=tec(), proximo=date(2027, 1, 2)), "🟡"),
    (dict(tec=tec(), proximo=date(2027, 2, 20)), "🟢"),
    (dict(tec=None), "🟡"),
])
def test_conclusion(caso, color):
    base = dict(neg=None, exp=None, sen=None, proximo=None)
    r = informe.concluir("1d", **{**base, **caso}, hoy=HOY)
    assert r["color"] == color and (color != "🟡" or "esperar" in r["titulo"] or "Sin datos" in r["titulo"])


def test_en_una_hora_la_empresa_debil_no_cambia_la_conclusion():
    assert informe.concluir("1h", tec(), ROJO, None, None, None, HOY)["color"] == "🟢"


def test_expertos():
    r = informe.expertos({"comprar": 9, "mantener": 1, "vender": 0, "suben": 0, "bajan": 5},
                         {"targetMeanPrice": 150.0, "numberOfAnalystOpinions": 10}, 100.0)
    assert [p for p, _ in r["puntos"]] == [1, 1, -1] and "50 % por encima" in r["puntos"][1][1]
    assert informe.expertos({}, {}, 100.0) is None


def test_sentimiento_contrario():
    r = informe.sentimiento({}, {"Calls %": 90.0}, {"Percentil": 95.0, "Mercado": "Oro"}, ("la bolsa", 80.0), None)
    assert r["color"] == "🔴"
    assert informe.sentimiento({}, None, None, ("la bolsa", 15.0), None)["color"] == "🟢"
    assert informe.sentimiento({}, None, None, None, None) is None


def test_negocio_sin_datos():
    assert informe.negocio(Ficha("X")) is None


def test_vela_mensual_cierra_a_fin_de_mes():
    df = pd.DataFrame({"Close": [1.0, 2.0]}, index=pd.DatetimeIndex(["2026-11-01", "2026-12-01"]))
    assert len(datos.solo_cerradas(df, "1mo", "bolsa", pd.Timestamp("2026-12-28", tz="UTC"))) == 1
    assert len(datos.solo_cerradas(df, "1mo", "bolsa", pd.Timestamp("2027-01-01", tz="UTC"))) == 2


def test_indices_e_industria():
    assert indices_de("NVDA") == ["S&P 500", "Nasdaq 100", "Dow Jones"] and indices_de("PLTR") == ["S&P 500", "Nasdaq 100"]
    assert a_que_se_dedica("Semiconductors") == "Fabrica o diseña chips" and a_que_se_dedica("Otra") == "Otra"
