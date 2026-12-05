"""Una regresión logística L2 por representación, con tuning en el loop interno.

Construye, para cada fold externo, la matriz out-of-fold `P_train` y la matriz
`P_test` de los modelos reentrenados, y las escribe a disco para que 05_stack.py
las lea. Aquí no se ajusta ningún meta-aprendiz.

    python src/04_base.py --raiz sintetico
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import hilos  # noqa: F401  DEBE importarse antes que numpy

import json

import numpy as np

from src import apilado, comun


def main(argv=None) -> int:
    ap = comun.argumento_raiz(__doc__.splitlines()[0])
    a = ap.parse_args(argv)
    rutas = comun.rutas_de(a.raiz)

    ctx = comun.cargar_contexto(rutas)
    manifest = comun.leer_manifest(rutas)
    nombres = sorted(manifest)

    print(f"raiz           : {rutas.raiz}")
    print(f"moleculas      : {ctx.n}")
    print(f"checksum       : {ctx.checksum[:16]}...")
    print(f"positivos      : {int(ctx.y.sum())} ({ctx.y.mean():.1%})")
    print(f"folds externos : {[len(f) for f in ctx.folds]}")
    print(f"representaciones: {nombres}")
    print()

    # Todas las matrices se cargan por `cargar_matriz`, que falla si el checksum
    # no cuadra. No hay forma de cargar una matriz sin esa comprobación.
    matrices = {n: comun.cargar_matriz(rutas, n, ctx.checksum) for n in nombres}
    for n, X in matrices.items():
        print(f"  {n:20} {X.shape}  {X.dtype}")
    print()

    todos = np.arange(ctx.n)
    salida = rutas.resultados / "oof"
    salida.mkdir(parents=True, exist_ok=True)

    resumen = []
    for k, fold_test in enumerate(ctx.folds):
        idx_test = np.asarray(fold_test)
        # El train externo es TODO lo que no está en el fold de test. Se calcula
        # por diferencia de conjuntos, no concatenando los otros folds: así, si
        # la partición tuviera un hueco, `validar_particion` ya habría fallado y
        # aquí nunca se cuela una molécula en los dos lados.
        idx_train = np.setdiff1d(todos, idx_test)

        res = apilado.construir_p_del_fold(
            matrices,
            ctx.y,
            idx_train,
            idx_test,
            fold=k,
            grupos=ctx.grupos,
            n_folds_internos=comun.N_FOLDS_INTERNOS,
        )

        np.savez(
            salida / f"fold_{k}.npz",
            p_train=res.p_train,
            p_test=res.p_test,
            y_train=res.y_train,
            y_test=res.y_test,
            idx_train=idx_train,
            idx_test=idx_test,
            nombres=np.array(nombres),
        )

        # Desempeño de cada representación EN SOLITARIO sobre el fold externo.
        # Es la columna que la figura 2 cruza contra el peso de stacking, y la
        # que hace falta para que ECFP4 y la mayoritaria salgan en todas las
        # tablas.
        from sklearn.metrics import balanced_accuracy_score, roc_auc_score

        for j, nombre in enumerate(nombres):
            p = res.p_test[:, j]
            resumen.append({
                "fold": k,
                "representacion": nombre,
                "C": res.c_elegida[nombre],
                "roc_auc": float(roc_auc_score(res.y_test, p)),
                # Accuracy balanceada a 0.5 fijo. El umbral elegido en el loop
                # interno está PENDIENTE de decisión (ver CLAUDE.md); mientras
                # tanto se reporta el umbral neutro, que no puede contaminar.
                "bal_acc_05": float(balanced_accuracy_score(res.y_test, p >= 0.5)),
                "n_test": int(len(idx_test)),
            })

        # Baseline de clase mayoritaria, por fold. Aparece en TODAS las tablas.
        from sklearn.dummy import DummyClassifier

        mayor = DummyClassifier(strategy="prior").fit(
            np.zeros((len(idx_train), 1)), ctx.y[idx_train]
        )
        p_mayor = mayor.predict_proba(np.zeros((len(idx_test), 1)))[:, 1]
        resumen.append({
            "fold": k,
            "representacion": "mayoritaria",
            "C": None,
            # Con una probabilidad constante el ROC-AUC es exactamente 0.5.
            "roc_auc": 0.5,
            "bal_acc_05": float(balanced_accuracy_score(res.y_test, p_mayor >= 0.5)),
            "n_test": int(len(idx_test)),
        })

        print(f"fold {k}: C elegidas {res.c_elegida}")

    import pandas as pd

    df = pd.DataFrame(resumen)
    df.to_csv(rutas.resultados / "base_por_fold.csv", index=False)

    print()
    print("ROC-AUC por representacion (media +- desviacion entre folds):")
    for nombre, g in df.groupby("representacion"):
        print(
            f"  {nombre:20} {g['roc_auc'].mean():.3f} +- {g['roc_auc'].std(ddof=1):.3f}"
            f"   [{', '.join(f'{v:.3f}' for v in g['roc_auc'])}]"
        )
    print()
    print(f"escrito: {rutas.resultados / 'base_por_fold.csv'}")
    print(f"escrito: {salida}/fold_*.npz")
    return 0


if __name__ == "__main__":
    sys.exit(main())
