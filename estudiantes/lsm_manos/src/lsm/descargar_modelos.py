"""Descarga los cinco archivos de la demo pública y verifica tamaño y SHA-256.

Las huellas son prefijos de 16 cifras publicados en LEEME 2.2. El archivo
existente solo se reemplaza después de verificar íntegramente la descarga.
"""

import argparse
import hashlib
import os
import tempfile
from pathlib import Path
from urllib.request import urlopen

from .publicar_demo import MODELOS, RAIZ

BASE = "https://alexiscuevasheras.github.io/lsm-manos-demo/modelos/"
HUELLAS = {
    "palabras.json": (6_371_969, "63bfee09bb5b1e9c"),  # N25: receta A de P18 + p5–p9, con el P5 de esa receta
    "pesos.json": (1_045_360, "b04b3006304726b0"),
    "animaciones.json": (8_483_806, "c4a974f601c9e81d"),  # 2026-12-09: canales B–F, propias y p5–p9, prioridad nueva
    "hand_landmarker.task": (7_819_105, "fbc2a30080c3c557"),
    "pose_landmarker_full.task": (9_398_198, "4eaa5eb7a9836522"),
}


def verificar(ruta, nombre):
    tamano, huella = HUELLAS[nombre]
    if ruta.stat().st_size != tamano:
        raise ValueError(f"{nombre}: tamaño incorrecto (se esperaban {tamano} bytes)")
    h = hashlib.sha256()
    with ruta.open("rb") as archivo:
        for bloque in iter(lambda: archivo.read(1024 * 1024), b""):
            h.update(bloque)
    if not h.hexdigest().startswith(huella):
        raise ValueError(f"{nombre}: SHA-256 no coincide con LEEME 2.2")


def descargar(destino=RAIZ / "modelos", base=BASE, nombres=MODELOS):
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    for nombre in nombres:
        ruta = destino / nombre
        if ruta.exists():
            try:
                verificar(ruta, nombre)
                print(f"{nombre}: verificado", flush=True)
                continue
            except ValueError:
                print(f"{nombre}: versión distinta; descargando", flush=True)
        temporal = None
        try:
            with tempfile.NamedTemporaryFile(dir=destino, prefix=f".{nombre}.", delete=False) as salida:
                temporal = Path(salida.name)
                with urlopen(base + nombre, timeout=60) as respuesta:
                    for bloque in iter(lambda: respuesta.read(1024 * 1024), b""):
                        salida.write(bloque)
            verificar(temporal, nombre)
            os.replace(temporal, ruta)
            print(f"{nombre}: descargado y verificado", flush=True)
        finally:
            if temporal is not None:
                temporal.unlink(missing_ok=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--destino", type=Path, default=RAIZ / "modelos")
    args = ap.parse_args()
    descargar(args.destino)


if __name__ == "__main__":
    main()
