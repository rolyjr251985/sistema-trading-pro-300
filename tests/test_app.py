"""Abre la aplicación completa con precios falsos y recorre las pantallas."""
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from radar.universo import CRIPTOS, seleccionar

APP = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture
def app(yahoo_falso):
    st.cache_data.clear()
    return AppTest.from_file(APP, default_timeout=300).run()


def escanear(app):
    return next(b for b in app.button if "Escanear" in b.label).click().run()


def textos(app):
    return " ".join(m.value for m in [*app.markdown, *app.caption, *app.warning, *app.error, *app.success, *app.info])


def test_radar_y_ficha(app, yahoo_falso):
    yahoo_falso["faltan"] = {"MSFT"}
    escanear(app)
    assert not app.exception
    res = app.session_state["radar"]
    assert len(res["tabla"]) > 550 and res["sin_datos"] == ["MSFT"]
    assert res["tabla"]["Fuerza"].is_monotonic_decreasing
    assert not res["tabla"]["Candidato"].str.contains("COMPRA|VENTA").any()

    assert "Avisos más importantes (20)" in textos(app)
    nombres = " ".join(e.label for e in app.expander)
    assert "Avisos intermedios" in nombres and "Sin avisos" in nombres

    app.session_state["radar_elegido"] = "NVDA"
    app.run()
    assert not app.exception
    t = textos(app)
    assert "inteligencia artificial" in t and "Últimos reportes" in t and "puntos a favor" in t

    next(b for b in app.button if "Poner en observación" in b.label).click().run()
    assert app.query_params["obs"] in ("NVDA", ["NVDA"])
    app.radio(key="radar_ver").set_value("⭐ En observación").run()
    assert not app.exception
    assert app.dataframe[0].value["Símbolo"].tolist() == ["NVDA"]


@pytest.mark.parametrize("tf", ["Semanal", "4 horas", "1 hora"])
def test_otras_temporalidades(app, tf):
    app.selectbox[0].set_value(tf).run()
    escanear(app)
    assert not app.exception and len(app.session_state["radar"]["tabla"]) > 550
    app.session_state["radar_elegido"] = "ES=F"
    app.run()
    assert not app.exception


def test_si_yahoo_se_cae_lo_dice(app, yahoo_falso, monkeypatch):
    from radar import datos
    monkeypatch.setattr(datos.time, "sleep", lambda _: None)
    yahoo_falso["caido"] = True
    escanear(app)
    assert not app.exception
    assert app.session_state["radar"]["bloqueado"] and "dejó de responder" in textos(app)
    assert yahoo_falso["llamadas"] <= 3


@pytest.mark.parametrize("n", [3, 5, 6])
def test_los_demas_modulos_siguen_funcionando(app, n):
    app.sidebar.radio[0].set_value(app.sidebar.radio[0].options[n]).run()
    if app.button:
        app.button[0].click().run()
    assert not app.exception


def test_los_reportes_vuelven_despues_de_un_fallo(app, yahoo_falso):
    """Antes, una respuesta vacía de Yahoo escondía la tabla durante 6 horas."""
    from conftest import TickerFalso
    escanear(app)
    TickerFalso.rechazos = 1
    app.session_state["radar_elegido"] = "MCD"
    app.run()
    assert "Yahoo no entregó: reportes" in textos(app) and "Sin datos de reportes" in textos(app)
    TickerFalso.rechazos = 0
    next(b for b in app.button if "Volver a pedir" in b.label).click().run()
    assert not app.exception and "Yahoo no entregó" not in textos(app)
    assert any("Resultado" in d.value for d in app.dataframe)


def test_modulo_2(app):
    app.sidebar.radio[0].set_value(app.sidebar.radio[0].options[1]).run()
    app.multiselect(key="extremos_grupos").set_value(["Futuros de índices", "Agrícolas", "Criptomonedas",
                                                      "Metales y energía", "ETFs de sectores"]).run()
    next(b for b in app.button if "Buscar en" in b.label).click().run()
    assert not app.exception
    t = app.session_state["extremos"]["tabla"]
    assert {"RSI 4H", "RSI 1D", "RSI 1S", "Divergencia", "Trivergencia"} <= set(t.columns)
    assert (t.loc[t["Trivergencia"] != "", "Divergencia"] != "").all()
    for vista in app.radio(key="extremos_ver").options:
        app.radio(key="extremos_ver").set_value(vista.rsplit(" (", 1)[0]).run()
        assert not app.exception
    orden = (t["Sobrecompra / Sobreventa"].ne("") & t["Hacia"].ne("Mixto")).tolist()
    assert orden == sorted(orden, reverse=True)  # los extremos van primero
    app.session_state["extremos_elegido"] = "ES=F"
    app.run()
    assert not app.exception and "Futuro S&P 500" in textos(app)


def test_las_criptos_se_revisan_aunque_el_radar_no_avise(app):
    escanear(app)
    t = app.session_state["radar"]["tabla"]
    avisos = set(t.loc[t["Candidato"] != "", "Símbolo"])
    criptos = {a.simbolo for a in seleccionar([CRIPTOS])}
    assert len(criptos) == 10 and "BTC-USD" in criptos
    for modulo, texto in ((1, "⚡ Buscar en"), (2, "🎯 Buscar confluencias en")):
        app.sidebar.radio[0].set_value(app.sidebar.radio[0].options[modulo]).run()
        assert any(b.label == f"{texto} {len(avisos | criptos)} activos" for b in app.button)


def test_modulo_6_termometro(app):
    app.sidebar.radio[0].set_value(app.sidebar.radio[0].options[5]).run()
    next(b for b in app.button if "Medir la temperatura" in b.label).click().run()
    assert not app.exception
    t = textos(app)
    assert "Para compra" in t and "Para venta" in t and "Bitcoin" in t and "Clima de la bolsa" in t
    assert not app.session_state["urgente"]["zonas"].empty
    for grafico in ("Diario", "Mensual"):
        app.selectbox(key="urgente_grafico").set_value(grafico).run()
        assert not app.exception
    for buscar in ("Media de 200", "La trampa de Cava"):
        app.selectbox(key="urgente_media").set_value(buscar).run()
        assert not app.exception
    app.selectbox(key="urgente_media").set_value("Media de 100").run()
    app.selectbox(key="urgente_senal").set_value("Con alguna señal").run()
    assert not app.exception
    res = app.session_state["urgente"]
    assert len(res["tabla"]) > 550 and res["termometro"].groupby("_lado")["Puntos"].apply(lambda p: p.is_monotonic_decreasing).all()
    assert res["termometro"]["Puntos"].min() >= 3
    assert all(len(d.value) <= 10 for d in app.dataframe[:3])
    app.toggle(key="urgente_criptos").set_value(True).run()
    assert not app.exception

    app.session_state["urgente_elegido"] = "NVDA"
    app.run()
    assert not app.exception
    next(b for b in app.button if "Abrir su informe" in b.label).click().run()
    assert not app.exception
    assert app.sidebar.radio[0].value.startswith("5.") and app.selectbox(key="informe_activo").value == "NVDA"
    assert "Análisis completo" in textos(app)


def test_modulo_3(app):
    app.sidebar.radio[0].set_value(app.sidebar.radio[0].options[2]).run()
    app.multiselect(key="confluencia_grupos").set_value(["Agrícolas", "Metales y energía", "Bonos",
                                                         "Criptomonedas", "ETFs de sectores"]).run()
    next(b for b in app.button if "Buscar confluencias" in b.label).click().run()
    assert not app.exception
    t = app.session_state["confluencia"]["confluencias"]
    assert not t.empty and t["Veces"].min() >= 2 and "^GSPC" not in set(t["Símbolo"])
    assert t["Frente al S&P"].notna().any()
    for n in (2, 3, 4):
        app.selectbox(key="confluencia_minimo").set_value(n).run()
        assert not app.exception
    app.session_state["confluencia_elegido"] = "GC=F"
    app.run()
    assert not app.exception and "Oro" in textos(app)


def test_modulo_4_sin_internet_lo_dice(app):
    app.sidebar.radio[0].set_value(app.sidebar.radio[0].options[3]).run()
    next(b for b in app.button if "Revisar el clima" in b.label).click().run()
    assert not app.exception
    assert "No respondieron: CFTC" in textos(app) and "Ojo, puede pasar esto" in textos(app)


def test_modulo_4_con_todas_las_fuentes(app, monkeypatch):
    import pandas as pd

    from radar import liquidez, sentimiento
    from test_liquidez import china, credito, eeuu, europa
    monkeypatch.setattr(liquidez, "leer_eeuu", eeuu)
    monkeypatch.setattr(liquidez, "leer_europa", europa)
    monkeypatch.setattr(liquidez, "leer_china", china)
    monkeypatch.setattr(liquidez, "leer_cambios", lambda: {"euro": 1.1, "yuan": 7.0})
    monkeypatch.setattr(liquidez, "leer_credito", credito)
    pos = pd.DataFrame({"Mercado": list(sentimiento.CONTRATOS.values()), "Compradores": 62.0,
                        "Vendedores": 38.0, "Percentil": 95.0, "Grandes": 40.0, "Percentil grandes": 20.0,
                        "Fecha": pd.Timestamp("2026-12-22")})
    monkeypatch.setattr(sentimiento, "leer_posiciones", lambda: pos)
    monkeypatch.setattr(sentimiento, "leer_financiacion", lambda: {"anual": 35.0, "percentil": 96.0})
    monkeypatch.setattr(sentimiento, "leer_opciones", lambda x: {
        "Activo": x, "Calls %": 60.0, "Puts %": 40.0, "Puts por call": .67, "Puts por call (abiertos)": .9})
    app.sidebar.radio[0].set_value(app.sidebar.radio[0].options[3]).run()
    next(b for b in app.button if "Revisar el clima" in b.label).click().run()
    assert not app.exception and "No respondieron" not in textos(app)
    assert "muy compradores en Bitcoin" in textos(app)
    assert "A qué prestar atención hoy" in textos(app) and "Cuidado con" in textos(app)
    assert any("M2 global" in str(d.value) for d in app.dataframe)


@pytest.mark.parametrize("simbolo, tf", [("NVDA", "1d"), ("BTC-USD", "1mo"), ("GC=F", "4h"), ("NOLISTA", "1w")])
def test_modulo_5(app, simbolo, tf):
    # De una sola vez: AppTest no sabe leer un símbolo escrito a mano que no está en la lista.
    app.session_state["informe_activo"] = simbolo
    app.session_state["informe_tf"] = tf
    app.sidebar.radio[0].set_value(app.sidebar.radio[0].options[4]).run()
    assert not app.exception
    t = textos(app)
    for parte in ("Análisis técnico", "Análisis fundamental", "expertos", "Sentimiento", "noticias", "Conclusión",
                  "Titular (de) prueba", simbolo):
        assert parte in t
    if simbolo == "NVDA":
        assert "Fabrica" not in t and "S&P 500, Nasdaq 100, Dow Jones" in t and "Últimos reportes" in t
        assert "De 36 analistas, 30 dicen comprar" in t


def test_modulo_5_simbolo_que_no_existe(app, yahoo_falso):
    yahoo_falso["caido"] = True
    app.sidebar.radio[0].set_value(app.sidebar.radio[0].options[4]).run()
    assert not app.exception and "no entregó precios" in textos(app)
