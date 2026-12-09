"""Baja B3DB (subconjunto de clasificación) a `datos/`. Sólo biblioteca estándar.

Por qué sólo stdlib: este script tiene que poder correr en una máquina recién
clonada, antes de instalar nada. No importa requests, pandas ni rdkit.

    python scripts/descargar_b3db.py            # baja y verifica
    python scripts/descargar_b3db.py --solo-verificar   # no descarga nada

Qué se verifica y con qué autoridad, dicho sin adornos:

1. **Tamaño exacto** en bytes.
2. **SHA-1 de blob de git**, que es `sha1("blob <n>\\0" + contenido)`. Es el
   identificador que git le da al archivo, y GitHub lo publica en su API
   (`api.github.com/repos/theochem/B3DB/contents/B3DB`), que es un endpoint
   DISTINTO del que sirve el contenido (`raw.githubusercontent.com`). Un archivo
   truncado o alterado en tránsito por uno de los dos caminos no cuadraría.
3. **SHA-256** del contenido, que se imprime siempre y se compara si está fijado
   en `SHA256_ESPERADO`. La primera vez está vacío a propósito: nadie puede fijar
   un sha256 que no haya calculado, y escribir uno inventado sería peor que no
   tener ninguno. Tras la primera descarga se pega aquí el valor impreso.

Lo que esto NO es: una raíz de confianza. En esta máquina Kaspersky intercepta
HTTPS, así que los dos endpoints pasan por el mismo proxy. Las comprobaciones
detectan corrupción y truncamiento, no un adversario con la clave del proxy. Se
anotan los metadatos leídos el 2026-12-04 y se comprueban; eso es lo que hay.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
from pathlib import Path

CARPETA = Path(__file__).resolve().parent.parent
DESTINO = CARPETA / "datos" / "B3DB_classification.tsv"

URL = (
    "https://raw.githubusercontent.com/theochem/B3DB/main/B3DB/"
    "B3DB_classification.tsv"
)
# Leídos de la API de GitHub el 2026-12-04, rama `main`.
TAMANO_ESPERADO = 2_635_683
BLOB_SHA1_ESPERADO = "ae21ca402d571dd5373d21061acef789533bb54f"
# Se rellena tras la primera descarga, con el valor que este script imprime.
SHA256_ESPERADO = "47a160aea1551423ead2aab70b301fb1646aea03cf151fd614eb37c78fa55b82"

BLOQUE = 1 << 16  # 64 KiB


def blob_sha1(datos: bytes) -> str:
    """El SHA-1 de blob de git: sha1(b"blob " + len + b"\\0" + contenido)."""
    h = hashlib.sha1()
    h.update(b"blob %d\0" % len(datos))
    h.update(datos)
    return h.hexdigest()


def descargar(url: str, destino: Path) -> tuple[bytes, Path]:
    """Descarga a un archivo temporal y sólo renombra si TODO cuadra.

    Así una descarga interrumpida no deja un `.tsv` a medias que el pipeline
    leería como si estuviera completo.
    """
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_suffix(destino.suffix + ".parcial")

    trozos: list[bytes] = []
    # Sin cabeceras propias: no se manda nada que identifique al usuario.
    with urllib.request.urlopen(url, timeout=180) as r:  # noqa: S310  (https fijo)
        if r.status != 200:
            raise RuntimeError(f"{url} respondió {r.status}")
        while True:
            t = r.read(BLOQUE)
            if not t:
                break
            trozos.append(t)
    datos = b"".join(trozos)
    parcial.write_bytes(datos)
    return datos, parcial


def verificar(datos: bytes) -> list[str]:
    """Devuelve la lista de problemas. Vacía significa que todo cuadra."""
    problemas = []
    sha256 = hashlib.sha256(datos).hexdigest()
    sha1 = blob_sha1(datos)

    print(f"  bytes      : {len(datos)}  (esperado {TAMANO_ESPERADO})")
    print(f"  blob sha1  : {sha1}")
    print(f"  sha256     : {sha256}")

    if len(datos) != TAMANO_ESPERADO:
        problemas.append(
            f"el tamaño es {len(datos)} y se esperaban {TAMANO_ESPERADO} bytes"
        )
    if sha1 != BLOB_SHA1_ESPERADO:
        problemas.append(
            f"el blob sha1 es {sha1} y se esperaba {BLOB_SHA1_ESPERADO}.\n"
            "    Si B3DB publicó una revisión nueva, hay que decidirlo a mano: "
            "cambiar el dataset invalida los splits congelados."
        )
    if SHA256_ESPERADO and sha256 != SHA256_ESPERADO:
        problemas.append(f"el sha256 es {sha256} y se esperaba {SHA256_ESPERADO}")
    if not SHA256_ESPERADO:
        print(
            "  AVISO: SHA256_ESPERADO está vacío. Pega el sha256 de arriba en "
            "el script para que la próxima descarga lo compruebe."
        )
    return problemas


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--solo-verificar",
        action="store_true",
        help="no descarga: verifica el archivo que ya esté en datos/",
    )
    a = ap.parse_args(argv)

    if a.solo_verificar:
        if not DESTINO.is_file():
            print(f"no existe {DESTINO}", file=sys.stderr)
            return 1
        print(f"verificando {DESTINO}")
        datos, parcial = DESTINO.read_bytes(), None
    else:
        print(f"bajando {URL}")
        datos, parcial = descargar(URL, DESTINO)

    problemas = verificar(datos)
    if problemas:
        if parcial is not None:
            parcial.unlink(missing_ok=True)
            print("  descarga descartada: no se escribió datos/", file=sys.stderr)
        for p in problemas:
            print(f"  ERROR: {p}", file=sys.stderr)
        return 1

    if parcial is not None:
        parcial.replace(DESTINO)
    print(f"ok -> {DESTINO}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
