import numpy as np
import pandas as pd
import pytest

from radar.indicadores import posicion_medias, revisar_temporalidad
from radar.universo import Activo
from radar.urgente import (CONFIRMO, ESCAPO, ROMPIO, VIGILAR, buscar_trampas, nivel, plan, puntuar,
                           sin_repetidos, trampa, zona_media)
from radar.vista_urgente import armar_zonas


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
    assert z["alza"] and z["anula"] < z["confirma"] and z["velas"] == 1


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


def con_trampa(ultimas):
    """Baja a 90, rebota a 110 y luego hace `ultimas`: (apertura, máximo, mínimo, cierre)."""
    c = np.concatenate([np.full(100, 100.0), np.linspace(100, 90, 10), np.linspace(90, 110, 20), np.linspace(110, 92, 20)])
    o = np.concatenate([[100.0], c[:-1]])
    filas = [(a, max(a, b) + .5, min(a, b) - .5, b) for a, b in zip(o, c)] + ultimas
    df = pd.DataFrame(filas, columns=["Open", "High", "Low", "Close"], index=pd.bdate_range("2026-01-01", periods=len(filas)))
    return df.assign(Volume=1e6)


def alreves(df):
    """El mismo gráfico boca abajo."""
    return pd.DataFrame({"Open": 200 - df["Open"], "High": 200 - df["Low"], "Low": 200 - df["High"],
                         "Close": 200 - df["Close"], "Volume": 1e6})


ROMPE, GIRA = (92, 92.5, 88, 88.5), (88.5, 93, 88.2, 92.5)


def test_trampa_estados():
    ver = lambda *f: trampa(con_trampa(list(f)), "1d")  # noqa: E731
    assert ver(ROMPE)["estado"] == VIGILAR
    t = ver(ROMPE, GIRA)
    assert t["estado"] == CONFIRMO and t["alza"] and t["anula"] == 88 and t["confirma"] == 89.5
    assert t["objetivo"] == pytest.approx(110.5)
    assert ver(ROMPE, GIRA, (92, 92, 85, 86))["estado"] == ROMPIO
    assert ver((92, 93, 90, 92.5)) is None  # no rompió el mínimo anterior
    assert ver(ROMPE, (88.5, 89.3, 88.2, 89.2), (89.2, 90.2, 89, 90)) is None  # volvió a entrar sin fuerza


def test_trampa_a_la_baja_es_el_espejo():
    a, b = trampa(con_trampa([ROMPE, GIRA]), "1d"), trampa(
        alreves(con_trampa([ROMPE, GIRA])), "1d")
    assert not b["alza"] and b["estado"] == a["estado"] and b["anula"] == 200 - a["anula"]


def test_trampa_no_usa_datos_futuros():
    df = con_trampa([ROMPE, GIRA, (92.5, 96, 92, 95), (95, 99, 94, 98)])
    completas = [t for t in buscar_trampas(df, "1d") if t["i"] <= len(df) - 3]
    assert completas == buscar_trampas(df.iloc[:-2], "1d") and any(t["girada"] for t in completas)


def test_el_precio_de_hoy_puede_anular_un_grafico_que_no_ha_cerrado():
    a = Activo("AAA", "Prueba", "Acciones")
    z = {"estado": CONFIRMO, "alza": True, "confirma": 105, "anula": 100, "velas": 1, "media": 101, "distancia": 4,
         "senales": [], "contra": []}
    ver = lambda precio: armar_zonas([a], {"precio": {"AAA": precio}}, {("AAA", "1mo", 100): z})["_estado"][0]  # noqa: E731
    assert ver(106) == CONFIRMO and ver(99) == ROMPIO
