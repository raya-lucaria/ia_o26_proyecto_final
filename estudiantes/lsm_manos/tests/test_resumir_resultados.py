from pathlib import Path

from lsm.palabras.resumir_resultados import resumen


def test_resumen_usa_json_y_separa_cohortes():
    carpeta = Path(__file__).resolve().parents[1] / "resultados"
    tabla, svg = resumen(carpeta)
    assert "14.6 %" in tabla
    assert "17.5 %" in tabla
    assert "30.9 %" in tabla
    assert "Prueba final UAEMex 10/11 y D1 18/20: **pendiente**" in tabla
    assert "P8, 01–09" in svg and "P9, confirmación 07–09" in svg
    assert "0 con p < 0.05 tras Holm" in tabla
