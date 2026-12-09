"""La evidencia de cada fila es exactamente un enlace o un archivo local."""

import re

from lsm.publicar_demo import RAIZ


def test_cada_fila_tiene_una_sola_evidencia():
    for numero, linea in enumerate((RAIZ / "BITACORA.md").read_text(encoding="utf-8").splitlines(), 1):
        if not re.match(r"^\|\s*\d{4}-\d{2}-\d{2}\s*\|", linea):
            continue
        celdas = [celda.strip() for celda in linea.strip("|").split("|")]
        assert len(celdas) == 4, f"BITACORA.md:{numero}: se esperan cuatro columnas"
        evidencia = celdas[-1]
        if re.fullmatch(r"https?://[^\s,]+", evidencia):
            continue
        assert re.fullmatch(r"[\w./-]+", evidencia), f"BITACORA.md:{numero}: evidencia múltiple"
        assert (RAIZ / evidencia).is_file(), f"BITACORA.md:{numero}: archivo de evidencia ausente"
