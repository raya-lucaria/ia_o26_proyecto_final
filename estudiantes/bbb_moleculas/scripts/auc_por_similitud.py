"""ROC-AUC de test por tramo de similitud Tanimoto máxima test -> train.

    python scripts/auc_por_similitud.py

Para cada fold externo congelado parte el test en dos tramos, < 0.6 y >= 0.6,
según el vecino más parecido que cada molécula tiene en train, y mide el ROC-AUC
de las cinco representaciones en cada uno.

Nada se reimplementa: el ajuste es `apilado._ajustar` (el de `04_base.py`), la C
de cada fold es la marcada `elegida` en `resultados/tuning_c.csv` y las huellas
son `particion.huellas_ecfp4_bits`, las del clustering de Butina.

PRUEBA DE CORDURA: el AUC del fold completo tiene que reproducir el de
`resultados/base_por_fold.csv`. Si alguno no cuadra, no se escribe nada.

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
from rdkit import DataStructs  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

from scripts.controles_mordred import cargar_contexto_congelado  # noqa: E402
from src import apilado, comun, particion  # noqa: E402

REPRESENTACIONES = (
    "ecfp4", "chemberta", "chemberta_aleatorio", "mordred_sin_nan", "mordred_imputado",
)
TRAMOS = ("todo", "<0.6", ">=0.6")
TOLERANCIA_AUC = 5e-4  # media unidad del tercer decimal, como entrenar_app.py


def predecir(X, y, idx_test, C) -> np.ndarray:
    idx_train = np.setdiff1d(np.arange(len(y)), idx_test)  # igual que 04_base
    return apilado._probabilidad(apilado._ajustar(X[idx_train], y[idx_train], C), X[idx_test])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--salida", type=Path,
                    default=comun.CARPETA / "resultados" / "auc_por_similitud.csv")
    salida = ap.parse_args(argv).salida
    if salida.exists():
        raise FileExistsError(f"{salida} ya existe; usa --salida con otra ruta")

    ctx = cargar_contexto_congelado()
    folds = [np.asarray(f) for f in ctx.folds]
    resultados = comun.CARPETA / "resultados"
    tuning = pd.read_csv(resultados / "tuning_c.csv")
    c_de = tuning[tuning["elegida"]].set_index(["fold", "representacion"])["C"]
    reportado = pd.read_csv(resultados / "base_por_fold.csv").set_index(
        ["fold", "representacion"])["roc_auc"]

    huellas = particion.huellas_ecfp4_bits(pd.read_parquet(ctx.rutas.moleculas)["smiles"])
    mascaras = []
    for k, idx_test in enumerate(folds):
        train = [huellas[i] for i in np.setdiff1d(np.arange(ctx.n), idx_test)]
        s = np.array([max(DataStructs.BulkTanimotoSimilarity(huellas[i], train))
                      for i in idx_test])
        alto = s >= comun.TANIMOTO_CORTE
        mascaras.append({"todo": np.ones(len(s), bool), "<0.6": ~alto, ">=0.6": alto})
        print(f"fold {k}: mediana {np.median(s):.3f}  >=0.6: {alto.mean():.2%}", flush=True)

    filas, peor = [], 0.0
    for nombre in (*REPRESENTACIONES, "mayoritaria"):
        if nombre == "mayoritaria":  # probabilidad constante: AUC 0.5 exacto
            ps = [np.zeros(len(f)) for f in folds]
        else:
            X = comun.cargar_matriz(ctx.rutas, nombre, ctx.checksum)
            ps = Parallel(n_jobs=hilos.N_JOBS)(
                delayed(predecir)(X, ctx.y, f, float(c_de[k, nombre]))
                for k, f in enumerate(folds))
        for k, (f, p) in enumerate(zip(folds, ps)):
            y = ctx.y[f]
            dif = abs(roc_auc_score(y, p) - reportado[k, nombre])
            peor = max(peor, dif)
            if dif > TOLERANCIA_AUC:
                raise RuntimeError(f"{nombre} fold {k}: no reproduce base_por_fold ({dif:.5f})")
            for tramo in TRAMOS:
                m = mascaras[k][tramo]
                filas.append({
                    "fold": k, "representacion": nombre, "tramo": tramo,
                    "C": None if nombre == "mayoritaria" else float(c_de[k, nombre]),
                    "n_test": int(m.sum()), "n_positivas": int(y[m].sum()),
                    "roc_auc": float(roc_auc_score(y[m], p[m])),
                })
        print(f"  {nombre} listo", flush=True)

    df = pd.DataFrame(filas)
    df.to_csv(salida, index=False, lineterminator="\n", mode="x")
    print(f"\ndiferencia maxima con base_por_fold.csv: {peor:.2e}")
    print(df[df["representacion"] == "ecfp4"].pivot(
        index="fold", columns="tramo", values=["n_test", "n_positivas"]).to_string())
    for nombre, d in df.groupby("representacion", sort=False):
        piv = d.pivot(index="fold", columns="tramo", values="roc_auc")
        piv["dif"] = piv[">=0.6"] - piv["<0.6"]
        print(f"\n{nombre}")
        for col in (*TRAMOS, "dif"):
            v = piv[col]
            print(f"  {col:6} {v.mean():+.3f} +- {v.std(ddof=1):.3f}  "
                  f"[{', '.join(f'{x:.3f}' for x in v)}]")
    print(f"\nescrito: {salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
