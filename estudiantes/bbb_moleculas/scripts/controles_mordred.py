"""Permutación de etiquetas con las matrices de Mordred (control anti-fuga).

    python scripts/controles_mordred.py

Mismo protocolo que la sección 1.1 de `docs/CONTROLES_ANTIFUGA.md`: 20
permutaciones x 5 folds externos congelados, regresión logística L2 con C=0.01
fija. Se permutan SÓLO las etiquetas de train; el test se evalúa con las reales.

Nada se reimplementa: el ajuste es `apilado._ajustar`, el mismo `Pipeline` de
`04_base.py`. Por eso la mediana de `mordred_imputado` sale del train del fold.

`ecfp4` va de referencia: CLAUDE.md la exige en todas las tablas, y aquí permite
además comparar con el valor que obtuvo el script de Emilio. Las filas con
etiquetas `reales` son el control POSITIVO: sin ellas, un script roto que diera
siempre 0.5 pasaría la prueba.

Sólo lee de `resultados/`. Si el archivo de salida existe, falla sin escribir.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import hilos  # noqa: E402  DEBE importarse antes que numpy

import argparse  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from joblib import Parallel, delayed  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

from src import apilado, comun  # noqa: E402

REPRESENTACIONES = ("mordred_sin_nan", "mordred_imputado", "ecfp4")
N_PERMUTACIONES = 20
C_FIJA = 0.01
SEMILLA = 0
# Fijado ANTES de correr, heredado de docs/CONTROLES_ANTIFUGA.md 1.1. No se mueve.
UMBRAL = 0.02


def cargar_contexto_congelado() -> comun.Contexto:
    """El contexto real, comprobando que usa los splits de `congelados/`."""
    rutas = comun.rutas_reales()
    congelado = comun.CARPETA / "congelados" / "splits.json"
    if rutas.splits.read_bytes() != congelado.read_bytes():
        raise RuntimeError(f"{rutas.splits} no es idéntico a {congelado}")
    return comun.cargar_contexto(rutas)


def una_corrida(X, y, idx_test, nombre, fold, permutacion) -> dict:
    """Un ajuste. `permutacion=None` usa las etiquetas reales (control positivo)."""
    idx_train = np.setdiff1d(np.arange(len(y)), idx_test)  # igual que 04_base
    y_train = y[idx_train]
    if permutacion is not None:
        # La semilla no depende de la representación: todas ven las mismas
        # etiquetas barajadas y la comparación entre ellas es pareada.
        rng = np.random.default_rng([SEMILLA, permutacion, fold])
        y_train = rng.permutation(y_train)
    pipe = apilado._ajustar(X[idx_train], y_train, C_FIJA)
    p = apilado._probabilidad(pipe, X[idx_test])
    return {
        "representacion": nombre,
        "etiquetas_train": "reales" if permutacion is None else "permutadas",
        "permutacion": permutacion,
        "fold": fold,
        "C": C_FIJA,
        "roc_auc": float(roc_auc_score(y[idx_test], p)),
        "n_iter": int(pipe[-1].n_iter_[0]),
        "n_test": len(idx_test),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--salida", type=Path,
                    default=comun.CARPETA / "resultados" / "controles_mordred.csv")
    salida = ap.parse_args(argv).salida
    if salida.exists():
        raise FileExistsError(f"{salida} ya existe; usa --salida con otra ruta")

    ctx = cargar_contexto_congelado()
    print(f"moleculas {ctx.n}  checksum {ctx.checksum[:8]}  umbral |media-0.5| <= {UMBRAL}")
    filas = []
    for nombre in REPRESENTACIONES:
        X = comun.cargar_matriz(ctx.rutas, nombre, ctx.checksum)
        filas += Parallel(n_jobs=hilos.N_JOBS)(
            delayed(una_corrida)(X, ctx.y, np.asarray(f), nombre, k, perm)
            for perm in (None, *range(N_PERMUTACIONES))
            for k, f in enumerate(ctx.folds)
        )
        print(f"  {nombre}: {X.shape} listo", flush=True)

    df = pd.DataFrame(filas)
    df["permutacion"] = df["permutacion"].astype("Int64")
    df.to_csv(salida, index=False, lineterminator="\n", mode="x")

    for nombre in REPRESENTACIONES:
        d = df[df["representacion"] == nombre]
        g = d[d["etiquetas_train"] == "permutadas"]
        real = d[d["etiquetas_train"] == "reales"].sort_values("fold")["roc_auc"]
        media = g["roc_auc"].mean()
        por_fold = g.groupby("fold")["roc_auc"].mean()
        por_perm = g.groupby("permutacion")["roc_auc"].mean()
        print(f"\n{nombre}: media {media:.4f}  sd {g['roc_auc'].std(ddof=1):.4f}  "
              f"n {len(g)}  min {g['roc_auc'].min():.3f}  max {g['roc_auc'].max():.3f}  "
              f"cumple {'SI' if abs(media - 0.5) <= UMBRAL else 'NO'}")
        print(f"  media por fold       : {[f'{v:.4f}' for v in por_fold]}")
        print(f"  sd entre permutaciones (media de 5 folds): {por_perm.std(ddof=1):.4f}")
        print(f"  etiquetas reales     : {[f'{v:.4f}' for v in real]}  media {real.mean():.4f}")
    print(f"\nescrito: {salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
