import numpy as np
import pandas as pd
import pytest

from radar import lectura, liquidez
from radar.sentimiento import MACRO

MESES = pd.date_range("2024-11-01", periods=25, freq="MS")
SEMANAS = pd.date_range("2025-06-04", periods=80, freq="7D")


def mensual(valor, crecimiento):
    return pd.Series(valor * (1 + crecimiento) ** (np.arange(-24, 1) / 12), index=MESES)


def eeuu():
    neta = pd.Series(np.linspace(5.0, 6.0, 80), index=SEMANAS)
    return {"neta": neta, "fed": neta, "tesoro": neta, "m2": mensual(20.0, .05), "m1": mensual(18.0, .05),
            "condiciones": pd.Series(np.linspace(0, -.6, 80), index=SEMANAS)}


def europa():
    return mensual(10.0, .05)


def china():
    return pd.DataFrame({"m2": mensual(350.0, .05), "m2_anual": 5.0, "m1": 100.0, "m1_anual": 4.0})


def credito(fuerza=-2.0, trimestre=-1.0):
    return pd.DataFrame({"Bonos de empresas": ["CCC"], "Mes": [-3.0], "3 meses": [trimestre],
                         "fuerza": [fuerza], "Lectura": ["x"], "Dato original": ["https://example.com"]})


def test_liquidez_neta_convierte_las_unidades(monkeypatch):
    """La Fed publica en millones y el repo en miles de millones."""
    fechas = pd.date_range("2026-01-07", periods=30, freq="7D")
    datos = {"WALCL": 6_700_000.0, "WTREGEN": 800_000.0, "RRPONTSYD": 100.0, "M2SL": 23_600.0,
             "M1SL": 20_000.0, "NFCI": -.4}
    monkeypatch.setattr(liquidez, "_fred", lambda s: pd.Series(datos[s], index=fechas))
    d = liquidez.leer_eeuu()
    assert d["neta"].iloc[-1] == pytest.approx(5.8) and d["m2"].iloc[-1] == pytest.approx(23.6)


def test_m2_global_usa_cambio_fijo_y_crece_como_sus_partes():
    r = liquidez.resumir(eeuu(), europa(), china(), {"euro": 1.1, "yuan": 7.0})
    t = r["tabla"].set_index("Qué mide")
    fila = t.loc["M2 global (EE. UU. + euro + China)"]
    assert fila["Cantidad"] == "81.0 billones USD" and fila["Crece"] == "+5.0 % al año"
    assert r["nombre"] == "Mejorando"


def test_sin_fuentes_no_inventa():
    r = liquidez.resumir(None, None, None, None)
    assert r["nombre"] is None and r["tabla"].empty
    sin_china = liquidez.resumir(eeuu(), europa(), None, {"euro": 1.1, "yuan": 7.0})
    assert "global" not in " ".join(sin_china["tabla"]["Qué mide"])


def medida(rumbo):
    return {"cambio": 3.0 * rumbo, "fuerza": 1.0 * rumbo, "rumbo": rumbo}


def test_hay_explicacion_para_cada_activo_en_las_dos_direcciones():
    for rumbo in (1, -1):
        textos, tranquilos = lectura.explicar({s: medida(rumbo) for s in lectura.ORDEN})
        assert len(textos) == len(lectura.ORDEN) and not tranquilos
    assert set(lectura.ORDEN) <= set(MACRO)
    assert lectura.explicar({"GC=F": medida(0)}) == ([], ["GC=F"])
    assert len(lectura.guia(["GC=F"])) == 2


def test_combinaciones():
    juntas = lectura.combinaciones({"DX-Y.NYB": medida(1), "^TNX": medida(1), "^GSPC": medida(1),
                                    "HYG": medida(-1)})
    assert len(juntas) == 2 and "dólar y los intereses" in juntas[0] and "alto riesgo bajan" in juntas[1]
    assert lectura.combinaciones({}) == []


def test_resumen():
    precio = pd.Series(np.r_[np.full(251, 100.0), 101.0])
    unido = " ".join(lectura.resumen({"^GSPC": precio, "^VIX": precio * 0 + 15}, {"GC=F": medida(1)},
                                     {"nombre": "Neutral"}, {"valor": 70}, "Empeorando", credito()))
    for parte in ("mezclado", "Oro (sube 3.0 %)", "Está saliendo dinero", "nervios en los bonos CCC",
                  "media de 200 días", "VIX está en 15.0"):
        assert parte in unido
    assert "tres meses malos" in " ".join(lectura.resumen({}, {}, None, None, None, credito(1.0, -6.0)))
    assert lectura.resumen({}, {}, None, None, None, None) == []
