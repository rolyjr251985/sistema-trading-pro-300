import pandas as pd
import pytest

from radar import datos


def horas(inicio, n, zona="America/New_York"):
    idx = pd.date_range(inicio, periods=n, freq="h", tz=zona).tz_convert("UTC")
    return pd.DataFrame({"Open": 1., "High": 2., "Low": .5, "Close": 1., "Volume": 1.}, index=idx)


@pytest.mark.parametrize("dia", ["2026-12-14", "2026-07-13"])  # invierno y verano
def test_4h_de_la_bolsa_empieza_en_la_apertura(dia):
    r = datos.velas_4h(horas(f"{dia} 09:30", 7), "bolsa")
    assert [f"{t:%H:%M}" for t in r.index] == ["09:30", "13:30"]
    assert r["Volume"].tolist() == [4, 3]


def test_4h_de_futuros_y_cripto():
    r = datos.velas_4h(horas("2026-12-14 18:00", 8), "futuro")
    assert [t.hour for t in r.index] == [18, 22]
    r = datos.velas_4h(horas("2026-12-14 00:00", 8, "UTC"), "cripto")
    assert [t.hour for t in r.index] == [0, 4]


def ny(texto):
    return pd.Timestamp(texto, tz="America/New_York")


def quedan(fechas, tf, mercado, ahora):
    df = pd.DataFrame({"Close": 1.}, index=pd.DatetimeIndex(fechas))
    return len(datos.solo_cerradas(df, tf, mercado, ahora))


def test_vela_abierta_se_descarta():
    dias = ["2026-12-21", "2026-12-22"]
    assert quedan(dias, "1d", "bolsa", ny("2026-12-22 15:00")) == 1
    assert quedan(dias, "1d", "bolsa", ny("2026-12-22 16:30")) == 2
    assert quedan(dias, "1d", "futuro", ny("2026-12-22 16:30")) == 1
    assert quedan(dias, "1d", "cripto", ny("2026-12-22 23:00")) == 2  # ya es día 23 en UTC
    semanas = ["2026-12-14", "2026-12-21"]
    assert quedan(semanas, "1w", "bolsa", ny("2026-12-23 12:00")) == 1
    assert quedan(semanas, "1w", "bolsa", ny("2026-12-26 12:00")) == 2
    # La última vela de 4 horas de la bolsa cierra a las 16:00, no a las 17:30.
    assert quedan(["2026-12-22 13:30"], "4h", "bolsa", ny("2026-12-22 16:30")) == 1


def test_semana_parcial_no_se_duplica():
    df = pd.DataFrame({"Open": [1., 3], "High": [2., 5], "Low": [1., 2], "Close": [2., 4],
                       "Volume": [1., 1]}, index=pd.to_datetime(["2026-12-14", "2026-12-17"]))
    r = datos._semanas(df)
    assert len(r) == 1 and r.iloc[0].tolist() == [1, 5, 1, 4, 2]


def test_lote_reintenta_y_avisa(yahoo_falso, monkeypatch):
    monkeypatch.setattr(datos.time, "sleep", lambda _: None)
    yahoo_falso["faltan"] = {"MAL"}
    r = datos.descargar_lote(["NVDA", "MAL"], "1d")
    assert set(r) == {"NVDA"} and yahoo_falso["llamadas"] == 2
    yahoo_falso["caido"] = True
    with pytest.raises(datos.ErrorDescarga):
        datos.descargar_lote(["NVDA"], "1d")


def test_la_sesion_del_domingo_no_esta_cerrada():
    """Yahoo pone fecha de domingo a la vela diaria de futuros que cierra el lunes."""
    df = pd.DataFrame({"Close": [1.0, 2.0]}, index=pd.DatetimeIndex(["2026-12-24", "2026-12-27"]))
    domingo = pd.Timestamp("2026-12-28T03:50", tz="UTC")
    lunes = pd.Timestamp("2026-12-28T23:00", tz="UTC")
    assert len(datos.solo_cerradas(df, "1d", "futuro", domingo)) == 1
    assert len(datos.solo_cerradas(df, "1d", "futuro", lunes)) == 2
    assert len(datos.solo_cerradas(df, "1d", "cripto", domingo)) == 2
