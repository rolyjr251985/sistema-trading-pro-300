import numpy as np
import pandas as pd

from radar.indicadores import tendencia
from radar.universo import cargar_universo
from radar.vista_confluencia import armar_tabla, confluencia


def tf(extremo="", div=None, tend="Lateral", trimestre=0.0):
    return {"rsi": 50, "extremo": extremo, "divergencia": div, "tendencia": tend,
            "trimestre": trimestre}


def d(alcista, triple=False):
    return {"alcista": alcista, "triple": triple}


def test_un_solo_patron_no_es_confluencia():
    assert confluencia({"1d": tf("Sobreventa"), "4h": tf()}) is None


def test_senales_contrarias_no_son_confluencia():
    """El módulo anterior contaba compra en una y venta en otra como 2 confluencias."""
    assert confluencia({"1d": tf("Sobreventa"), "4h": tf("Sobrecompra")}) is None
    c = confluencia({"1h": tf("Sobrecompra"), "4h": tf("Sobreventa"), "1d": tf("Sobreventa")})
    assert c["veces"] == 2 and c["alza"] and c["en_contra"] == ["1h"]


def test_sobreventa_y_divergencia_distintas_no_son_el_mismo_patron():
    assert confluencia({"4h": tf("Sobreventa"), "1d": tf(div=d(True))}) is None


def test_tendencia_mayor():
    c = confluencia({"4h": tf("Sobreventa"), "1d": tf("Sobreventa"), "1w": tf(tend="Alcista")})
    assert c["con_tendencia"] is True
    c = confluencia({"4h": tf("Sobrecompra"), "1d": tf("Sobrecompra"), "1w": tf(tend="Alcista")})
    assert c["con_tendencia"] is False


def test_calculo_de_tendencia():
    assert tendencia(pd.Series(np.arange(100.) + 1)) == "Alcista"
    assert tendencia(pd.Series(100. - np.arange(100.) * .5)) == "Bajista"
    assert tendencia(pd.Series([1.0] * 30)) == ""


def test_tabla_ordena_y_compara_con_el_sp500():
    u = cargar_universo()
    detalle = {
        "NVDA": {"4h": tf("Sobreventa"), "1d": tf("Sobreventa", trimestre=5.0), "1w": tf(tend="Alcista")},
        "AMD": {"1h": tf("Sobreventa"), "4h": tf("Sobreventa"), "1d": tf("Sobreventa"), "1w": tf()},
        "MSFT": {"4h": tf(div=d(False, True)), "1d": tf(div=d(False, True))},
        "KO": {"1d": tf("Sobreventa")},
        "^GSPC": {"1d": tf(trimestre=8.0)},
    }
    t = armar_tabla([u[s] for s in ("KO", "NVDA", "AMD", "MSFT")],
                    {"detalle": detalle, "precio": dict.fromkeys(detalle, 1.0)})
    assert t["Símbolo"].tolist() == ["AMD", "NVDA", "MSFT"]
    assert t.loc[1, "Frente al S&P"] == -3 and t.loc[1, "Va con la tendencia"] == "Sí"
    assert t.loc[2, "Confluencia"] == "Trivergencia bajista: 4H, 1D"
