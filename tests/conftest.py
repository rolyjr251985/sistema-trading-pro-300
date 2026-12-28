import sys
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import actualizar  # noqa: E402, F401  Antes que radar: al cargarse, olvida las piezas de radar.

VELAS = {"max": 6300, "3mo": 63, "6mo": 125, "1y": 252, "2y": 504, "5y": 1260, "10y": 2520, "1mo": 21}


def velas_falsas(simbolo, period, interval):
    """Precios al azar, pero siempre los mismos para cada símbolo."""
    fin = pd.Timestamp("2026-12-24")
    if interval == "1h":
        dias = pd.bdate_range(end=fin, periods=VELAS[period])
        idx = pd.DatetimeIndex([d + pd.Timedelta(hours=h, minutes=30) for d in dias
                                for h in range(9, 16)]).tz_localize("America/New_York").tz_convert("UTC")
    elif interval == "1mo":
        idx = pd.date_range(end=fin, periods=VELAS[period] // 21, freq="MS")
    elif interval == "1wk":
        idx = pd.date_range(end=fin, periods=VELAS[period] // 5, freq="W-MON")
    else:
        idx = pd.bdate_range(end=fin, periods=VELAS[period])
    azar = np.random.default_rng(zlib.crc32((simbolo + interval).encode()))
    c = 100 * np.exp(np.cumsum(azar.normal(0, 0.02, len(idx))))
    return pd.DataFrame({"Open": c * .999, "High": c * 1.01, "Low": c * .99, "Close": c,
                         "Adj Close": c, "Volume": 5e6}, index=idx)


class TickerFalso:
    info = {"quoteType": "EQUITY", "shortName": "Prueba", "longBusinessSummary": "Text",
            "totalDebt": 1e9, "totalCash": 5e9, "ebitda": 9e9, "financialCurrency": "USD",
            "forwardPE": 30.0, "sector": "Technology", "currentPrice": 100.0}
    options = ("2027-01-02",)
    calendar = {"Earnings Date": [pd.Timestamp("2027-01-03").date()]}

    rechazos = 0  # cuántas veces seguidas Yahoo devuelve los reportes vacíos

    def get_earnings_dates(self, limit=12):
        return None

    recommendations = pd.DataFrame({"strongBuy": [10], "buy": [20], "hold": [5], "sell": [1], "strongSell": [0]})
    upgrades_downgrades = None
    eps_revisions = pd.DataFrame({"upLast30days": [9], "downLast30days": [2]}, index=["0y"])

    def __init__(self, simbolo):
        trimestres = pd.to_datetime(["2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"])
        self.earnings_history = pd.DataFrame(
            {"epsActual": [1.1, 1.2, 1.3, 1.0], "epsEstimate": [1.0, 1.0, 1.0, 1.0]}, index=trimestres)
        self.quarterly_income_stmt = pd.DataFrame(
            {pd.Timestamp("2026-09-30"): [2e9, 5e8], pd.Timestamp("2025-09-30"): [1e9, 2e8]},
            index=["Total Revenue", "Net Income"])
        if TickerFalso.rechazos > 0:
            self.vacio()

    def vacio(self):
        self.earnings_history = pd.DataFrame()


@pytest.fixture
def yahoo_falso(monkeypatch):
    import requests
    import yfinance as yf

    estado = {"faltan": set(), "caido": False, "llamadas": 0}

    def download(tickers, period="1mo", interval="1d", **_):
        estado["llamadas"] += 1
        lista = [tickers] if isinstance(tickers, str) else list(tickers)
        if estado["caido"]:
            return pd.DataFrame()
        return pd.concat({t: velas_falsas(t, period, interval) for t in lista
                          if t not in estado["faltan"]}, axis=1) if not isinstance(tickers, str) \
            else velas_falsas(tickers, period, interval)

    class Busqueda:
        def __init__(self, simbolo, **_):
            self.news = [{"title": "Titular [de] prueba", "publisher": "Medio", "link": "https://example.com/a",
                          "providerPublishTime": pd.Timestamp.now().timestamp() - 3600,
                          "relatedTickers": [simbolo]}]

    def sin_red(*_, **__):
        raise requests.ConnectionError

    monkeypatch.setattr(yf, "download", download)
    monkeypatch.setattr(yf, "Ticker", TickerFalso)
    monkeypatch.setattr(yf, "Search", Busqueda)
    monkeypatch.setattr(TickerFalso, "rechazos", 0)
    monkeypatch.setattr("radar.ficha.sleep", lambda _: None)
    monkeypatch.setattr("radar.sentimiento.sleep", lambda _: None)
    monkeypatch.setattr(requests, "get", sin_red)
    return estado
