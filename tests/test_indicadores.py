import numpy as np
import pandas as pd
import pytest

from radar import indicadores as ind


def velas(cierre):
    c = pd.Series(np.asarray(cierre, float), index=pd.bdate_range("2025-01-01", periods=len(cierre)))
    return pd.DataFrame({"Open": c, "High": c * 1.005, "Low": c * .995, "Close": c, "Volume": 1.0})


def azar(n, semilla=0):
    return 100 * np.exp(np.cumsum(np.random.default_rng(semilla).normal(0, .02, n)))


def test_rsi_en_los_casos_extremos():
    assert ind.rsi(velas(range(100, 180))["Close"]).iloc[-1] == 100
    assert ind.rsi(velas(range(180, 100, -1))["Close"]).iloc[-1] == 0
    assert ind.rsi(velas([100] * 50)["Close"]).iloc[-1] == 50


def test_rsi_coincide_con_wilder_calculado_a_mano():
    c = azar(600)
    sube = baja = None
    for d in np.diff(c):
        s, b = max(d, 0), max(-d, 0)
        sube, baja = (s, b) if sube is None else (sube + (s - sube) / 14, baja + (b - baja) / 14)
    assert ind.rsi(velas(c)["Close"]).iloc[-1] == pytest.approx(100 - 100 / (1 + sube / baja), abs=1e-6)


def test_regresion_igual_a_polyfit():
    s = pd.Series(azar(60))
    x = np.arange(20)
    m, b = np.polyfit(x, s.iloc[-20:], 1)
    assert ind.regresion_final(s).iloc[-1] == pytest.approx(b + m * 19)


def test_ema_200_queda_vacia_sin_historia():
    assert np.isnan(ind.ema(pd.Series(azar(150)), 200).iloc[-1])


def test_divergencia_alcista_con_dos_giros():
    # Caída fuerte, rebote y una segunda caída más lenta hasta un mínimo un poco más bajo.
    c = np.concatenate([np.linspace(120, 118, 30) + np.tile([0, .3], 15), np.linspace(117, 90, 10),
                        np.linspace(91, 104, 12), np.linspace(103.4, 89, 25), np.linspace(90, 94, 6)])
    df = velas(c)
    d = ind.divergencia(df, ind.rsi(df["Close"]), ind.squeeze_momentum(df))
    assert d and d["alcista"]


def test_divergencia_no_cambia_el_pasado():
    """Un giro ya confirmado sigue siendo el mismo cuando llegan velas nuevas."""
    r = ind.rsi(velas(azar(300, 3))["Close"]).to_numpy()
    antes = ind._pivotes(r[:250], True)
    despues = [p for p in ind._pivotes(r, True) if p < 250 - ind.PIVOTE]
    assert antes == despues


def test_analizar_no_da_orden_y_explica_el_motivo():
    r = ind.analizar(velas(np.linspace(100, 60, 80)))
    assert r["tipo"] == "Alcista" and "Muy vendida" in r["motivo"]
    assert ind.analizar(velas(azar(20))) is None


def test_cambio_del_dia_y_de_la_semana():
    c = pd.Series([100, 101, 102, 103, 104, 110.], index=pd.bdate_range("2026-12-14", periods=6))
    assert ind.cambio_pct(c, 1) == pytest.approx((110 / 104 - 1) * 100)
    assert ind.cambio_pct(c, 7) == pytest.approx(10)


def test_mfi_y_macd():
    sube = velas(range(100, 160))
    assert ind.mfi(sube).iloc[-1] == 100 and ind.macd(sube["Close"]).iloc[-1] > 0
    assert np.isnan(ind.mfi(sube.assign(Volume=0.0)).iloc[-1])  # índices sin volumen


def test_trivergencia_exige_tres_indicadores():
    vistos = set()
    for semilla in range(400):
        df = velas(azar(200, semilla))
        d = ind.revisar_temporalidad(df)["divergencia"]
        if d:
            assert d["indicadores"][0] == "RSI"
            assert d["triple"] == (len(d["indicadores"]) >= 3)
            vistos.add(d["triple"])
    assert vistos == {True, False}


def test_radar_y_modulo_2_ven_la_misma_divergencia():
    for semilla in range(200):
        df = velas(azar(200, semilla))
        d = ind.revisar_temporalidad(df)["divergencia"]
        assert bool(d) == ("Divergencia" in ind.analizar(df)["motivo"])


def test_volumen_relativo():
    df = velas(azar(60))
    df.iloc[-1, df.columns.get_loc("Volume")] = 2.5
    assert ind.volumen_relativo(df) == pytest.approx(2.5)
    assert ind.volumen_relativo(df.assign(Volume=0.0)) is None
