"""Actualiza data/acciones.csv: las 1,000 empresas más grandes de NYSE y Nasdaq más el S&P 500.

Uso:  python scripts/actualizar_universo.py
Fuentes: https://github.com/rreichel3/US-Stock-Symbols (listado de las bolsas, a diario) y
https://github.com/datasets/s-and-p-500-companies (miembros del S&P 500).
"""
from __future__ import annotations

import csv
import io
import re
from datetime import date
from pathlib import Path

import requests

BASE = "https://raw.githubusercontent.com/rreichel3/US-Stock-Symbols/main/{b}/{b}_full_tickers.json"
SP500 = "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv"
DESTINO = Path(__file__).resolve().parent.parent / "data" / "acciones.csv"
CANTIDAD = 1000
PRECIO_MINIMO = 5.0
# Preferentes, bonos, warrants y fondos cerrados no son acciones comunes.
EXCLUIR = re.compile(
    r"preferred|preference|warrant|\bunits?\b|\brights?\b|\bnotes?\b|debenture|\bfund\b|"
    r"\betf\b|acquisition corp|subordinated|perpetual|zones|% ",
    re.IGNORECASE,
)
RECORTAR = re.compile(
    r"\s+(\(?The\)?\s+)?(Class [A-Z]\b.*|Common (Stock|Shares?|Units?)\b.*|Ordinary Shares?\b.*|"
    r"Capital Stock\b.*|American Depositary.*|Depositary.*|ADS\b.*|Registry Shares.*|"
    r"New York Registry.*|Subordinate Voting.*|Spons?o[rs]+ed ADR.*|Unsponsored.*|"
    r"Series [A-Z]\b.*|\(each representing.*|\(Holding Company\).*|\(Delaware\).*|Registered)$",
    re.IGNORECASE,
)


def numero(texto) -> float:
    try:
        return float(re.sub(r"[$,%]", "", str(texto)))
    except ValueError:
        return 0.0


def limpiar(filas: list[dict]) -> list[dict]:
    """Acciones comunes, una por empresa (la clase que más dinero negocia), de mayor a menor."""
    por_empresa = {}
    for f in filas:
        simbolo = re.sub(r"[/.]", "-", f["symbol"].strip())
        if "^" in simbolo or EXCLUIR.search(f["name"]):
            continue
        precio, capital = numero(f["lastsale"]), numero(f["marketCap"])
        if precio < PRECIO_MINIMO or capital <= 0:
            continue
        nombre = " ".join(RECORTAR.sub("", f["name"].strip()).split())
        fila = {
            "simbolo": simbolo,
            "nombre": nombre,
            "sector": f.get("sector", ""),
            "industria": f.get("industry", ""),
            "pais": f.get("country", ""),
            "capitalizacion": int(capital),
            "_negociado": precio * numero(f["volume"]),
        }
        anterior = por_empresa.get(nombre.lower())
        if anterior is None or fila["_negociado"] > anterior["_negociado"]:
            por_empresa[nombre.lower()] = fila
    return sorted(por_empresa.values(), key=lambda x: -x["capitalizacion"])


def combinar(acciones: list[dict], sp500: dict[str, dict], cantidad: int = CANTIDAD) -> list[dict]:
    """Las `cantidad` mayores más los miembros del S&P 500 que no estén entre ellas."""
    salida = [a for i, a in enumerate(acciones) if i < cantidad or a["simbolo"] in sp500]
    presentes = {a["simbolo"] for a in salida}
    nombres = {a["nombre"].lower() for a in salida}
    for simbolo, dato in sp500.items():
        base = re.sub(r"\s*\(Class [A-Z]\)", "", dato["Security"]).lower()
        if simbolo in presentes or any(n.startswith(base) for n in nombres):
            continue  # ya está, o está con su otra clase de acción
        salida.append({
            "simbolo": simbolo, "nombre": dato["Security"], "sector": dato["GICS Sector"],
            "industria": dato["GICS Sub-Industry"], "pais": "United States", "capitalizacion": 0,
        })
    for a in salida:
        a["sp500"] = int(a["simbolo"] in sp500)
        a.pop("_negociado", None)
    return salida


def main() -> None:
    filas = []
    for bolsa in ("nyse", "nasdaq"):
        r = requests.get(BASE.format(b=bolsa), timeout=60)
        r.raise_for_status()
        filas += r.json()
    r = requests.get(SP500, timeout=60)
    r.raise_for_status()
    sp500 = {f["Symbol"].replace(".", "-"): f for f in csv.DictReader(io.StringIO(r.text))}
    acciones = combinar(limpiar(filas), sp500)
    if len(acciones) < CANTIDAD or len(sp500) < 490:
        raise SystemExit(f"Solo se encontraron {len(acciones)} acciones; no se cambia la lista.")
    with DESTINO.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(acciones[0]))
        w.writeheader()
        w.writerows(acciones)
    print(f"{date.today()}: {len(acciones)} acciones guardadas en {DESTINO}")


if __name__ == "__main__":
    main()
