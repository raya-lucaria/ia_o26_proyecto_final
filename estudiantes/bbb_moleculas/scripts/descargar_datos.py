"""Descarga BBBP (MoleculeNet) en formato SMILES a datos/BBBP.csv.

Uso:  python scripts/descargar_datos.py
Solo usa la biblioteca estándar. datos/ está en .gitignore: no se sube.
"""
import csv
import hashlib
import sys
import urllib.request
from pathlib import Path

URL = "https://deepchemdata.s3-us-west-1.amazonaws.com/datasets/BBBP.csv"
DESTINO = Path(__file__).resolve().parent.parent / "datos" / "BBBP.csv"


def main() -> int:
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(URL, timeout=60) as r:
        datos = r.read()
    DESTINO.write_bytes(datos)
    with DESTINO.open(newline="", encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    smiles = [x["smiles"] for x in filas if x.get("smiles")]
    positivos = sum(1 for x in filas if x.get("p_np") == "1")
    print(f"Guardado en {DESTINO}")
    print(f"Columnas: {list(filas[0].keys())}")
    print(f"Moléculas: {len(filas)} | con SMILES: {len(smiles)} | p_np=1: {positivos}")
    print(f"SHA256: {hashlib.sha256(datos).hexdigest()}")
    print(f"Ejemplo: {filas[0]['name']} -> {filas[0]['smiles']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
