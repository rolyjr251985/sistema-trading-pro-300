import numpy as np
import pandas as pd
import pytest

from radar.indicadores import posicion_medias, revisar_temporalidad
from radar.urgente import (CONFIRMO, ESCAPO, ROMPIO, VIGILAR, nivel, plan, puntuar, sin_repetidos,
                           zona_media)


def vista(**k):
    return {"rsi": 50.0, "extremo": "", "divergencia": None, "volumen": 1.0, "tendencia": "Lateral",
            "medias": None, "vela": 1.0, **k}


def div(alcista, triple=False):
    return {"alcista": alcista, "triple": triple}


def test_suma_y_exige_dos_senales_distintas():
    r = puntuar({"1d": vista(extremo="Sobreventa", divergencia=div(True)), "1w": vista(tendencia="Alcista")})
    assert r["lado"] == "compra" and r["grados"] == 3 and len(r["motivos"]) == 3
    # Tres puntos de un solo tipo de señal no bastan, aunque la tendencia acompañe.
    assert puntuar({"1d": vista(divergencia=div(True, True)), "1w": vista(tendencia="Alcista")})["lado"] == ""
    assert puntuar({})["lado"] == ""


def test_lo_contrario_resta():
    r = puntuar({"1d": vista(extremo="Sobrecompra", divergencia=div(False, True), volumen=2.0, vela=-1.0),
                 "1w": vista(tendencia="Alcista")})
    assert r["lado"] == "venta" and r["grados"] == 3 and r["en_contra"] == ["Tendencia 1S alcista"]


@pytest.mark.parametrize("medias, puntos", [
    ({100: 9.0, 200: 2.0, "estructura": "alcista"}, 1), ({100: 9.0, 200: 3.0, "estructura": "alcista"}, 0),
    ({100: -1.0, 200: -6.0, "estructura": "alcista"}, 0), ({100: 1.0, 200: 1.0, "estructura": ""}, 0),
    ({100: -1.0, 200: -6.0, "estructura": "bajista"}, 1)])
def test_media_cercana(medias, puntos):
    assert puntuar({"1d": vista(medias=medias)})["grados"] == puntos


def test_nivel():
    assert [nivel(n).count("🔥") for n in (3, 4, 5, 8)] == [1, 2, 3, 3]


def test_posicion_medias():
    c = pd.Series(np.linspace(100, 200, 300))
    m = posicion_medias(c)
    assert m["estructura"] == "alcista" and m[200] > m[100] > 0
    assert posicion_medias(c[::-1])["estructura"] == "bajista" and posicion_medias(c.head(203)) is None


def semanas(final, signo=1):
    c = np.concatenate([100 * (1 + .01 * signo) ** np.arange(240), final])
    s = pd.Series(c, index=pd.date_range("2021-01-04", periods=len(c), freq="W-MON"))
    return pd.DataFrame({"Open": s, "High": s * 1.01, "Low": s * .99, "Close": s, "Volume": 1e6})


def zona(*factores, signo=1, n=200):
    media = semanas([], signo)["Close"].tail(n).mean()
    df = semanas([x * media for x in factores], signo)
    return zona_media(df, "1w", n, revisar_temporalidad(df))


def test_zona_media_estados():
    assert zona(1.4, 1.02)["estado"] == VIGILAR
    assert zona(1.4, 1.02, 1.1)["estado"] == CONFIRMO
    assert zona(1.4, 1.02, .85)["estado"] == ROMPIO
    assert zona(1.4, 1.3) is None  # no llegó a tocarla
    assert zona(1.02, *[1.5] * 5) is None  # la tocó hace demasiado
    z = zona(1.4, 1.02, 1.1)
    assert z["alza"] and z["anula"] < z["media"] * 1.02 < z["confirma"] and z["velas"] == 1


def test_zona_media_bajista_es_al_reves():
    z = zona(.7, .98, signo=-1)
    assert not z["alza"] and z["anula"] > z["confirma"]


def test_zona_media_necesita_historia():
    df = semanas([]).tail(210)
    assert zona_media(df, "1w", 200, revisar_temporalidad(df)) is None


def test_plan_se_escapo():
    c = pd.Series([100.0] * 30 + [101, 103, 106, 110], index=pd.bdate_range("2026-01-01", periods=34))
    df = pd.DataFrame({"Open": c, "High": c + .5, "Low": c - .5, "Close": c, "Volume": 1.0})
    assert plan(df, True, 10)["estado"] == ESCAPO


def test_sin_repetidos():
    t = pd.DataFrame({"Símbolo": ["YM=F", "NVDA", "^DJI", "DIA"], "Nombre": ["Futuro Dow", "NVIDIA", "Dow", "ETF"]})
    r = sin_repetidos(t)
    assert r["Símbolo"].tolist() == ["YM=F", "NVDA"]
    assert r["Nombre"].tolist() == ["Futuro Dow (también ^DJI, DIA)", "NVIDIA"]


def test_revisar_temporalidad_trae_lo_nuevo():
    r = revisar_temporalidad(semanas([]))
    assert r["medias"]["estructura"] == "alcista" and r["vela"] == 1.0
