import numpy as np
import pandas as pd
import pytest

from radar import sentimiento as s


class Respuesta:
    def __init__(self, datos):
        self.datos = datos

    def raise_for_status(self):
        pass

    def json(self):
        return self.datos


def filas_cftc(codigo, pequenos):
    fechas = pd.date_range("2023-12-19", periods=len(pequenos), freq="7D")
    return [{"cftc_contract_market_code": codigo, "report_date_as_yyyy_mm_dd": f.isoformat(),
             "noncomm_positions_long_all": "300", "noncomm_positions_short_all": "100",
             "nonrept_positions_long_all": str(p), "nonrept_positions_short_all": str(1000 - p)}
            for f, p in zip(fechas, pequenos)][::-1]


def test_posiciones_de_la_cftc(monkeypatch):
    datos = filas_cftc("13874A", range(400, 556)) + filas_cftc("133741", range(600, 444, -1))
    monkeypatch.setattr(s.requests, "get", lambda *a, **k: Respuesta(datos))
    t = s.leer_posiciones().set_index("Mercado")
    assert t.loc["S&P 500", "Compradores"] == pytest.approx(55.5) and t.loc["S&P 500", "Percentil"] == 100
    assert t.loc["Bitcoin", "Percentil"] == 0 and t.loc["S&P 500", "Grandes"] == 75


def test_financiacion_en_porcentaje_anual(monkeypatch):
    horas = pd.date_range("2026-10-01", periods=24 * 80, freq="h", tz="UTC")
    datos = {"rates": [{"timestamp": h.isoformat(), "relativeFundingRate": 1e-5} for h in horas]}
    monkeypatch.setattr(s.requests, "get", lambda *a, **k: Respuesta(datos))
    f = s.leer_financiacion()
    assert f["anual"] == pytest.approx(8.76) and f["percentil"] == 50


def serie(final=1.0, n=252):
    x = np.random.default_rng(1).normal(0, .005, n)
    x[-20:] = np.log(final) / 20
    return pd.Series(100 * np.exp(np.cumsum(x)))


def test_movimiento_mide_lo_que_es_normal_para_cada_activo():
    cambio, fuerza = s.movimiento(serie(1.10))
    assert cambio == pytest.approx(10) and fuerza > 3
    assert abs(s.movimiento(serie(1.0))[1]) < .1


def textos(**k):
    base = dict(m={}, amplitud=None, posiciones=None, financiacion=None, miedo_bolsa=None, miedo_cripto=None)
    return s.avisos(**{**base, **k})


def test_avisos_de_opinion_contraria():
    assert textos() == [] and textos(miedo_bolsa=50, miedo_cripto=60) == []
    assert textos(miedo_bolsa=80)[0][0] == "cuidado"
    assert textos(miedo_cripto=12)[0][0] == "oportunidad"
    pos = pd.DataFrame({"Mercado": ["Oro", "Bitcoin", "Dow Jones"], "Percentil": [95.0, 4.0, np.nan]})
    assert [t for t, _ in textos(posiciones=pos)] == ["cuidado", "oportunidad"]
    assert textos(financiacion={"anual": 40.0, "percentil": 97.0})[0][0] == "cuidado"
    assert textos(financiacion={"anual": -3.0, "percentil": 2.0})[0][0] == "oportunidad"


def test_avisos_de_vix_dolar_y_amplitud():
    vix = pd.Series([15.0] * 250 + [16, 22.0])
    a = textos(m={"^VIX": vix, "^VIX3M": vix * 0 + 20, "DX-Y.NYB": serie(1.08), "^GSPC": serie(1.2)},
               amplitud=(40.0, 500))
    unido = " ".join(t for _, t in a)
    assert "El VIX subió" in unido and "VIX a 3 meses" in unido
    assert "Dólar (índice DXY) subió 8.0 %" in unido and "pocas acciones" in unido


def test_clima_y_multitud():
    sube = {"^GSPC": serie(1.2), "^NDX": serie(1.2), "^VIX": pd.Series([14.0] * 252), "BTC-USD": serie(.8)}
    assert s.clima_bolsa(sube, (70.0, 500))["nombre"] == "Favorable"
    assert s.clima_bitcoin(sube)["nombre"] == "De cuidado"
    assert s.clima_bolsa({}, None) is None and s.multitud({"a": None}) is None
    assert s.multitud({"a": 90, "b": None, "c": 84})["nombre"] == "Euforia"
