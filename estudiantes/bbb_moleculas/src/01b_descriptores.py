"""01b: descriptores RDKit de cada molécula, para el probing de 06_probe.py.

    python src/01b_descriptores.py

Escribe `datos/descriptores.parquet` y su `datos/descriptores.manifest.json`
con el checksum de la lista de moléculas.

Por qué es un script aparte y no un paso de `01_limpia.py`: `01_limpia.py`
reescribe `moleculas.parquet`, y esa lista es la que fija el checksum contra el
que están congelados los splits y las cinco matrices. Volver a correrlo sólo
para obtener los descriptores arriesgaría el invariante que menos se puede
tocar. Este script LEE `moleculas.parquet` y nunca lo escribe.

Los descriptores son `src.datos.DESCRIPTORES` tal cual, los 10 de la primera
fase, sin ampliar la lista: el probing pregunta si un embedding contiene lo que
ya contienen los descriptores clásicos, y ésos son los clásicos del proyecto.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import hilos  # noqa: F401,E402  DEBE importarse antes que numpy

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from rdkit import Chem  # noqa: E402

from src import comun  # noqa: E402
from src.datos import DESCRIPTORES  # noqa: E402


def main(argv=None) -> int:
    ap = comun.argumento_raiz(__doc__.splitlines()[0])
    a = ap.parse_args(argv)
    rutas = comun.rutas_de(a.raiz)

    if not rutas.moleculas.is_file():
        raise FileNotFoundError(f"falta {rutas.moleculas}. Corre 01_limpia.py.")

    tabla = pd.read_parquet(rutas.moleculas)
    claves = list(tabla["inchikey"])
    # El orden canónico se hereda de moleculas.parquet y se verifica aquí: si
    # el parquet de entrada no estuviera ordenado, los descriptores saldrían
    # con el mismo desorden y el checksum lo ocultaría.
    comun.verificar_orden_canonico(claves)
    checksum = comun.checksum_moleculas(claves)

    nombres = list(DESCRIPTORES)
    print(f"moleculas   : {len(claves)}")
    print(f"checksum    : {checksum}")
    print(f"descriptores: {len(nombres)} {nombres}")

    D = np.empty((len(claves), len(nombres)), dtype=float)
    fallos = []
    for i, smiles in enumerate(tabla["smiles"]):
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            # No debería pasar: 01_limpia.py garantiza SMILES releíbles. Si pasa,
            # es que el parquet no lo escribió 01_limpia.py.
            fallos.append((i, claves[i], "SMILES no parseable"))
            D[i, :] = np.nan
            continue
        for j, f in enumerate(DESCRIPTORES.values()):
            D[i, j] = f(mol)

    if fallos:
        detalle = "\n".join(f"  fila {i} ({k}): {m}" for i, k, m in fallos[:10])
        raise ValueError(
            f"{len(fallos)} moléculas no dieron descriptores:\n{detalle}\n"
            "01_limpia.py sólo emite SMILES releíbles, así que esto significa "
            "que moleculas.parquet no viene de él."
        )

    # Un NaN aquí llegaría al ridge del probing y saldría como R² raro en lugar
    # de como error. Se corta en el sitio donde se puede decir qué descriptor y
    # qué molécula lo produjeron.
    malos = np.argwhere(~np.isfinite(D))
    if malos.size:
        detalle = "\n".join(
            f"  {claves[i]} / {nombres[j]}" for i, j in malos[:10]
        )
        raise ValueError(
            f"{len(malos)} valores no finitos en los descriptores:\n{detalle}"
        )

    ruta = comun.escribir_descriptores(rutas, claves, nombres, D)
    print()
    print("rango por descriptor (min / mediana / max):")
    for j, n in enumerate(nombres):
        c = D[:, j]
        print(f"  {n:12} {c.min():>10.3f} {np.median(c):>10.3f} {c.max():>10.3f}")
    print()
    print(f"escrito: {ruta}")
    print(f"escrito: {rutas.descriptores_manifest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
