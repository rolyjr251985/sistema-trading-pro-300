from datetime import date

import pandas as pd

from radar import universo as u
from radar.ficha import Ficha, evaluar, leer_negocio, leer_reportes, proximo_reporte


def test_universo_completo_y_sin_simbolos_viejos():
    todos = u.cargar_universo()
    acciones = [a for a in todos.values() if a.grupo == u.ACCIONES]
    assert len(acciones) >= 1000 and sum(a.sp500 for a in acciones) >= 490
    for s in ("ES=F", "NQ=F", "YM=F", "RTY=F", "SPY", "QQQ", "IWM", "^DJI", "GC=F", "ZC=F",
              "KC=F", "BTC-USD", "DRAM", "XYZ", "NVDA"):
        assert s in todos, s
    assert not {"SQ", "FI", "SWN", "USDT-USD"} & set(todos)
    assert next(a for a in todos.values() if a.grupo == "Criptomonedas").simbolo == "BTC-USD"
    assert all(a.descripcion for a in todos.values() if a.grupo != u.ACCIONES)


def test_descripciones_apuntan_a_acciones_que_existen():
    textos = u._leer("descripciones.csv", "|")["simbolo"]
    assert not set(textos) - set(u.cargar_universo()) and textos.is_unique


def test_seleccion_de_acciones():
    assert len(u.seleccionar([u.ACCIONES], "500")) == 500
    assert all(a.sp500 for a in u.seleccionar([u.ACCIONES], "sp500"))
    assert len(u.seleccionar([u.ACCIONES], "todas")) >= 1000


def reportes(*pares):
    idx = pd.date_range("2025-12-31", periods=len(pares), freq="QE")
    return leer_reportes(pd.DataFrame(pares, columns=["epsActual", "epsEstimate"], index=idx))


def test_marcas_de_los_reportes():
    r = reportes((1.0, 1.0), (1.2, 1.0), (.8, 1.0), (-.1, -.2), (None, 1.0))
    assert [x["marca"][2:] for x in r] == ["Mejor", "Peor", "Mejor", "Parecido"]
    assert leer_reportes(None) == [] and leer_reportes(pd.DataFrame()) == []


def test_negocio_compara_con_el_mismo_trimestre():
    t = pd.DataFrame({"2026-09-30": [20., 2], "2026-06-30": [99., 9], "2025-09-30": [10., 1]},
                     index=["Total Revenue", "Net Income"])
    n = leer_negocio(t)
    assert (n["ventas"], n["ventas_antes"]) == (20, 10)
    assert "ventas_antes" not in leer_negocio(t.iloc[:, :2])


def test_conclusiones():
    buena = Ficha("A", {"totalDebt": 1, "totalCash": 0, "ebitda": 1}, reportes(*[(1.2, 1)] * 4),
                  {"ventas": 20, "ventas_antes": 10, "ganancia": 2, "ganancia_antes": 1})
    mala = Ficha("B", {"totalDebt": 9, "totalCash": 0, "ebitda": 1}, reportes(*[(.8, 1)] * 4),
                 {"ventas": 5, "ventas_antes": 10, "ganancia": -2, "ganancia_antes": 1})
    assert "a favor" in evaluar(buena)[0] and "en contra" in evaluar(mala)[0]
    assert evaluar(Ficha("C"))[0] == "Sin datos suficientes"
    banco = Ficha("D", {"totalDebt": 9, "ebitda": 1, "sector": "Financial Services"})
    assert evaluar(banco)[2] == []


def test_proximo_reporte_ignora_fechas_pasadas():
    c = {"Earnings Date": [date(2026, 1, 1), date(2027, 2, 1)]}
    assert proximo_reporte(c, date(2026, 12, 28)) == date(2027, 2, 1)
    assert proximo_reporte({}, date(2026, 12, 28)) is None


def test_segunda_via_para_los_reportes(yahoo_falso, monkeypatch):
    from conftest import TickerFalso
    from radar.ficha import cargar_ficha
    TickerFalso.rechazos = 1
    tabla = pd.DataFrame({"EPS Estimate": [2, 1.0], "Reported EPS": [None, 1.5]},
                         index=pd.to_datetime(["2027-02-01", "2026-11-01"]))
    monkeypatch.setattr(TickerFalso, "get_earnings_dates", lambda self, limit: tabla)
    f = cargar_ficha("MCD", True)
    assert [r["marca"] for r in f.reportes] == ["🟢 Mejor"]
    assert f.por_fecha_de_reporte and not f.fallos
