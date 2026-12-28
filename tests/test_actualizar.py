import sys

import actualizar


def test_olvida_las_piezas_viejas_solo_si_cambiaron(monkeypatch):
    import radar.universo
    antes = {n: m for n, m in sys.modules.items() if n.split(".")[0] == "radar"}
    try:
        actualizar.olvidar_piezas_viejas()
        assert sys.modules["radar.universo"] is radar.universo
        monkeypatch.setattr(actualizar, "_leida", ())
        actualizar.olvidar_piezas_viejas()
        assert not [n for n in sys.modules if n.split(".")[0] == "radar"]
        actualizar.olvidar_piezas_viejas()  # no falla si ya no están
    finally:
        sys.modules.update(antes)
