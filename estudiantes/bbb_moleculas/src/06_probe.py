"""Probing lineal: ridge de cada embedding a cada descriptor RDKit, R² por fold.

Incluye `chemberta_aleatorio` como fila de control. Si una representación no
supera al control aleatorio en el probing, no tiene información estructural que
las huellas no tengan ya, y eso es la explicación del benchmark.

Los descriptores los escribe `src/01b_descriptores.py` (o `src/sintetico.py` en
el sandbox), con su checksum al lado.

    python src/06_probe.py --raiz sintetico
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import hilos  # noqa: F401  DEBE importarse antes que numpy

from src import comun, probing


def main(argv=None) -> int:
    ap = comun.argumento_raiz(__doc__.splitlines()[0])
    a = ap.parse_args(argv)
    rutas = comun.rutas_de(a.raiz)

    import pandas as pd

    ctx = comun.cargar_contexto(rutas)

    # Los descriptores pasan por el mismo contrato que las matrices: checksum
    # declarado, número de filas y orden canónico. `cargar_descriptores` falla
    # si alguno no cuadra; no hay camino para cargarlos sin esa comprobación.
    nombres_desc, descriptores = comun.cargar_descriptores(
        rutas, ctx.checksum, ctx.claves
    )

    manifest = comun.leer_manifest(rutas)
    matrices = {
        n: comun.cargar_matriz(rutas, n, ctx.checksum) for n in sorted(manifest)
    }

    print(f"raiz          : {rutas.raiz}")
    print(f"representaciones: {len(matrices)}")
    print(f"descriptores  : {len(descriptores)}")
    print(f"folds         : {len(ctx.folds)}")
    print()

    filas = probing.tabla_probing(matrices, descriptores, ctx.folds)
    df = pd.DataFrame(filas)
    df.to_csv(rutas.resultados / "probing_por_fold.csv", index=False)

    # Media entre folds por celda del heatmap, que es lo que la figura 3 pinta.
    pivote = df.groupby(["representacion", "descriptor"])["r2"].mean().unstack()
    pivote = pivote[nombres_desc]  # orden estable de columnas
    pivote.to_csv(rutas.resultados / "probing_media.csv")

    print("R2 medio por representacion (sobre todos los descriptores):")
    for nombre, g in df.groupby("representacion"):
        print(f"  {nombre:20} {g['r2'].mean():+.3f}")
    print()
    print(f"escrito: {rutas.resultados / 'probing_por_fold.csv'}")
    print(f"escrito: {rutas.resultados / 'probing_media.csv'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
