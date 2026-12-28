from radar.vista_extremos import resumir


def tf(extremo="", div=None):
    return {"rsi": 50, "extremo": extremo, "divergencia": div}


def d(alcista, *indicadores):
    return {"alcista": alcista, "velas": 6, "indicadores": list(indicadores),
            "triple": len(indicadores) >= 3,
            "volumen": "MFI" in indicadores}


def test_resumen_de_una_accion():
    r = resumir({"4h": tf("Sobreventa"), "1d": tf("Sobreventa", d(True, "RSI", "MACD", "MFI")),
                 "1w": tf()})
    assert r["Sobrecompra / Sobreventa"] == "Sobreventa 4H, 1D"
    assert r["Divergencia"] == "Alcista 1D" and r["Trivergencia"] == "Alcista 1D (3 de 4)"
    assert r["Volumen confirma"] == "1D"
    assert r["Hacia"] == "Alza" and r["Fuerza"] == 5


def test_senales_contrarias_no_suman():
    """La versión anterior contaba compras y ventas juntas."""
    r = resumir({"4h": tf("Sobrecompra"), "1d": tf("Sobreventa")})
    assert r["Hacia"] == "Mixto" and r["Fuerza"] == 0


def test_dos_indicadores_no_son_trivergencia():
    r = resumir({"1d": tf("", d(False, "RSI", "MACD"))})
    assert r["Divergencia"] == "Bajista 1D" and r["Trivergencia"] == "" and r["Volumen confirma"] == ""
