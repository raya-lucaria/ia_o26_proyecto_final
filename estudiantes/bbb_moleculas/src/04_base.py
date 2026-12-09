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
    tuning = []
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
            u = res.umbral[nombre]
            resumen.append({
                "fold": k,
                "representacion": nombre,
                "C": res.c_elegida[nombre],
                "roc_auc": float(roc_auc_score(res.y_test, p)),
                # Las DOS columnas de accuracy balanceada, decisión confirmada
                # el 2026-12-05 (ver CLAUDE.md):
                #  - `bal_acc_interno`: umbral elegido dentro del train externo
                #    sobre las predicciones out-of-fold, aplicado tal cual aquí.
                #  - `bal_acc_05`: umbral neutro, columna de control. Si las dos
                #    difieren mucho, el umbral está sobreajustado y se ve.
                "umbral_interno": float(u),
                "bal_acc_interno": float(balanced_accuracy_score(res.y_test, p >= u)),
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
            # La mayoritaria predice una constante, así que NINGÚN umbral la
            # mejora: las dos columnas valen 0.5 y se escriben iguales en lugar
            # de dejar un hueco que luego parezca un dato perdido.
            "umbral_interno": None,
            "bal_acc_interno": float(balanced_accuracy_score(res.y_test, p_mayor >= 0.5)),
            "bal_acc_05": float(balanced_accuracy_score(res.y_test, p_mayor >= 0.5)),
            "n_test": int(len(idx_test)),
        })

        # Curva de tuning completa, no sólo el argmax: una fila por
        # (fold, representacion, C). Es lo que permite ver si la C ganó por ser
        # mejor o por desempate sobre una curva plana, y si quedó en el borde.
        for nombre, curva in res.curva_c.items():
            for punto in curva:
                tuning.append({
                    "fold": k,
                    "representacion": nombre,
                    "C": punto["C"],
                    "auc_interno_medio": punto["auc_interno_medio"],
                    "auc_interno_sd": punto["auc_interno_sd"],
                    "elegida": punto["C"] == res.c_elegida[nombre],
                })

        print(f"fold {k}: C elegidas {res.c_elegida}")

    import pandas as pd

    df = pd.DataFrame(resumen)
    df.to_csv(rutas.resultados / "base_por_fold.csv", index=False)
    df_tuning = pd.DataFrame(tuning)
    df_tuning.to_csv(rutas.resultados / "tuning_c.csv", index=False)

    # Criterio de aceptación de la rejilla: la C elegida tiene que quedar en el
    # INTERIOR. Si se clava en un extremo, el óptimo puede estar más allá y el
    # loop interno no lo alcanza. Es un aviso, no un error: la corrida sigue
    # siendo válida, pero la rejilla hay que extenderla.
    extremos = {min(apilado.REJILLA_C), max(apilado.REJILLA_C)}
    en_borde = df[df["C"].notna() & df["C"].isin(extremos)]
    if len(en_borde):
        print()
        print(
            f"AVISO: la C elegida quedó en un extremo de la rejilla en "
            f"{len(en_borde)} de {int(df['C'].notna().sum())} celdas:"
        )
        for _, r in en_borde.iterrows():
            print(f"  fold {r['fold']} {r['representacion']:20} C={r['C']:g}")
        print("  Extiende REJILLA_C en esa dirección y vuelve a correr.")

    print()
    for metrica, titulo in (
        ("roc_auc", "ROC-AUC"),
        ("bal_acc_interno", "Accuracy balanceada (umbral del loop interno)"),
        ("bal_acc_05", "Accuracy balanceada (umbral 0.5, control)"),
    ):
        print(f"{titulo} por representacion (media +- desviacion entre folds):")
        for nombre, g in df.groupby("representacion"):
            g = g.sort_values("fold")
            print(
                f"  {nombre:20} {g[metrica].mean():.3f} +- {g[metrica].std(ddof=1):.3f}"
                f"   [{', '.join(f'{v:.3f}' for v in g[metrica])}]"
            )
        print()
    print("C elegida por celda (fold x representacion):")
    piv = df[df["C"].notna()].pivot(index="fold", columns="representacion", values="C")
    print(piv.to_string())
    print()
    print(f"escrito: {rutas.resultados / 'tuning_c.csv'}")
    print(f"escrito: {rutas.resultados / 'base_por_fold.csv'}")
    print(f"escrito: {salida}/fold_*.npz")
    return 0


if __name__ == "__main__":
    sys.exit(main())
