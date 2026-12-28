"""Evita mezclar piezas viejas y nuevas del programa cuando se publica una versión."""
import sys
import threading
from pathlib import Path

CARPETA = Path(__file__).resolve().parent / "radar"
_candado = threading.Lock()


def _firma() -> tuple:
    return tuple((p.name, p.stat().st_mtime_ns, p.stat().st_size) for p in sorted(CARPETA.glob("*.py")))


def _olvidar() -> None:
    for nombre in [n for n in sys.modules if n.split(".")[0] == "radar"]:
        sys.modules.pop(nombre, None)


_leida = _firma()
_olvidar()  # la primera vez no se sabe qué versión había en memoria


def olvidar_piezas_viejas() -> None:
    global _leida
    with _candado:
        ahora = _firma()
        if ahora != _leida:
            _olvidar()
            _leida = ahora
