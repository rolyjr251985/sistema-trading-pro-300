"""Abre la aplicación completa con precios falsos y recorre las pantallas."""
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture
def app(yahoo_falso):
    st.cache_data.clear()
    return AppTest.from_file(APP, default_timeout=300).run()


def escanear(app):
    return next(b for b in app.button if "Escanear" in b.label).click().run()


def textos(app):
    return " ".join(m.value for m in [*app.markdown, *app.caption, *app.warning, *app.error])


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


@pytest.mark.parametrize("n", range(2, 7))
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


def test_modulo_2_parte_de_los_avisos_del_radar(app):
    escanear(app)
    avisos = (app.session_state["radar"]["tabla"]["Candidato"] != "").sum()
    app.sidebar.radio[0].set_value(app.sidebar.radio[0].options[1]).run()
    assert any(b.label == f"⚡ Buscar en {avisos} activos" for b in app.button)
