"""02: Butina a Tanimoto 0.6, 5 folds externos por cluster. Se corre UNA vez.

    python src/02_splits.py

Falla si `datos/splits.json` ya existe. Eso es a propósito: los splits son
congelados y todos los números reportados dependen de ellos. Si hace falta unos
nuevos, hay que borrar el archivo a mano y asumir que lo anterior deja de ser
comparable.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import hilos  # noqa: F401,E402  DEBE importarse antes que numpy

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src import comun, particion  # noqa: E402


def main(argv=None) -> int:
    ap = comun.argumento_raiz(__doc__.splitlines()[0])
    a = ap.parse_args(argv)
    rutas = comun.rutas_de(a.raiz)

    # Se comprueba ANTES de calcular nada: media hora de Butina para después
    # estrellarse al escribir sería absurdo.
    if rutas.splits.exists():
        print(
            f"{rutas.splits} ya existe y los splits NUNCA se regeneran.\n"
            "No se ha calculado nada.",
            file=sys.stderr,
        )
        return 1

    if not rutas.moleculas.is_file():
        raise FileNotFoundError(f"falta {rutas.moleculas}. Corre 01_limpia.py.")

    tabla = pd.read_parquet(rutas.moleculas)
    claves = list(tabla["inchikey"])
    comun.verificar_orden_canonico(claves)
    checksum = comun.checksum_moleculas(claves)
    y = np.asarray(tabla["etiqueta"], dtype=int)

    print(f"{len(claves)} moléculas, {int(y.sum())} positivas")
    print(
        f"Butina a Tanimoto {comun.TANIMOTO_CORTE} "
        f"(cutoff de distancia {comun.BUTINA_CORTE_DISTANCIA})"
    )
    clusters = particion.clusters_butina(list(tabla["smiles"]))
    tamanos = sorted((len(c) for c in clusters), reverse=True)
    print(
        f"{len(clusters)} clusters. Mayores: {tamanos[:5]}. "
        f"Singletons: {sum(1 for t in tamanos if t == 1)}"
    )

    folds = particion.repartir_clusters(clusters, y, comun.N_FOLDS_EXTERNOS)

    print("\nfold   n   positivas   tasa")
    for k, f in enumerate(folds):
        pos = int(y[f].sum())
        print(f"  {k}  {len(f):>5}  {pos:>8}   {pos / len(f):.3f}")

    comun.escribir_splits(rutas, {
        "checksum_moleculas": checksum,
        "tanimoto_corte": comun.TANIMOTO_CORTE,
        "cutoff_distancia": comun.BUTINA_CORTE_DISTANCIA,
        "n_folds_externos": comun.N_FOLDS_EXTERNOS,
        "n_folds_internos": comun.N_FOLDS_INTERNOS,
        "n_clusters": len(clusters),
        "folds_externos": folds,
        # Los clusters se guardan junto a los folds para poder auditar después
        # que ningún cluster se partió entre folds, sin recalcular Butina.
        "clusters": clusters,
    })
    print(f"\nescrito: {rutas.splits}")
    print("NO vuelvas a correr este script.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
