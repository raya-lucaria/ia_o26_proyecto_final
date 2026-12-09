"""Meta-aprendiz de mínimos cuadrados no negativos sobre las predicciones OOF.

Lee lo que escribió 04_base.py y ajusta un NNLS por fold externo. El ajuste usa
SÓLO `p_train`, que son predicciones out-of-fold del loop interno: el fold
externo de test no participa en la elección de los pesos.

Salen cinco vectores de pesos, uno por fold externo, no uno solo. Eso da su
dispersión, que es lo que el resultado 2 necesita para poder decir "el
meta-aprendiz usa de verdad esta representación" en lugar de "la usó una vez".

    python src/05_stack.py --raiz sintetico
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import hilos  # noqa: F401  DEBE importarse antes que numpy

import numpy as np

from src import apilado, comun


def _comprobar_que_es_oof(datos, k: int) -> None:
    """Defensa de 05 contra un 04 mal hecho.

    No puede comprobar que cada predicción venga de un modelo que no vio su
    molécula: eso es invisible desde aquí, y es por qué la construcción está
    comentada línea por línea en apilado.py. Lo que SÍ puede comprobar es que
    los índices de train y test no se solapen y que las formas cuadren, que es
    donde se manifestaría el error más probable.
    """
    idx_train, idx_test = datos["idx_train"], datos["idx_test"]
    solape = np.intersect1d(idx_train, idx_test)
    if solape.size:
        raise AssertionError(
            f"fold {k}: idx_train e idx_test comparten {solape.size} moleculas. "
            "La matriz P esta contaminada; los numeros de abajo no valen."
        )
    if datos["p_train"].shape[0] != len(idx_train):
        raise AssertionError(
            f"fold {k}: p_train tiene {datos['p_train'].shape[0]} filas y el "
            f"train externo {len(idx_train)} moleculas. Estan desalineadas."
        )
    if datos["p_test"].shape[0] != len(idx_test):
        raise AssertionError(f"fold {k}: p_test desalineada con idx_test")
    if datos["p_train"].shape[1] != datos["p_test"].shape[1]:
        raise AssertionError(f"fold {k}: p_train y p_test tienen distintas columnas")
    if np.isnan(datos["p_train"]).any() or np.isnan(datos["p_test"]).any():
        raise AssertionError(f"fold {k}: hay NaN en P")


def main(argv=None) -> int:
    ap = comun.argumento_raiz(__doc__.splitlines()[0])
    a = ap.parse_args(argv)
    rutas = comun.rutas_de(a.raiz)

    carpeta_oof = rutas.resultados / "oof"
    archivos = sorted(carpeta_oof.glob("fold_*.npz"))
    if not archivos:
        raise FileNotFoundError(
            f"no hay matrices OOF en {carpeta_oof}. Corre 04_base.py primero."
        )

    from sklearn.metrics import balanced_accuracy_score, roc_auc_score

    filas_pesos, filas_metricas = [], []
    for k, archivo in enumerate(archivos):
        datos = np.load(archivo, allow_pickle=False)
        _comprobar_que_es_oof(datos, k)

        nombres = [str(x) for x in datos["nombres"]]
        p_train, y_train = datos["p_train"], datos["y_train"]
        p_test, y_test = datos["p_test"], datos["y_test"]

        # EL AJUSTE. Sólo p_train e y_train. Nada de p_test entra aquí.
        w = apilado.pesos_nnls(p_train, y_train)

        # La predicción del stack sobre el fold externo: se aplican los pesos
        # ya fijados a las columnas de p_test. Los pesos no se reajustan.
        puntaje = apilado.predecir_apilado(p_test, w)

        # El puntaje del NNLS no es una probabilidad: los pesos no suman 1, así
        # que vive en [0, sum(w)]. ROC-AUC no se ve afectado porque sólo depende
        # del orden; la accuracy balanceada sí, y por eso van las dos columnas.
        #
        # Control: el umbral equivalente a 0.5 en esa escala.
        umbral_05 = 0.5 * float(w.sum()) if w.sum() > 0 else 0.5
        # Elegido: sobre el puntaje del stack en el TRAIN externo, que se
        # construye con los mismos pesos aplicados a p_train (out-of-fold). El
        # fold de test no participa en la elección.
        umbral_interno = apilado.umbral_balanceado(
            y_train, apilado.predecir_apilado(p_train, w)
        )

        for j, nombre in enumerate(nombres):
            filas_pesos.append({"fold": k, "representacion": nombre, "peso": float(w[j])})

        filas_metricas.append({
            "fold": k,
            "roc_auc": float(roc_auc_score(y_test, puntaje)),
            "umbral_interno": float(umbral_interno),
            "bal_acc_interno": float(
                balanced_accuracy_score(y_test, puntaje >= umbral_interno)
            ),
            "bal_acc_05": float(balanced_accuracy_score(y_test, puntaje >= umbral_05)),
            "suma_pesos": float(w.sum()),
            "n_test": int(len(y_test)),
        })

        pesos_txt = ", ".join(f"{n}={w[j]:.3f}" for j, n in enumerate(nombres))
        print(f"fold {k}: {pesos_txt}")

    import pandas as pd

    df_pesos = pd.DataFrame(filas_pesos)
    df_met = pd.DataFrame(filas_metricas)
    df_pesos.to_csv(rutas.resultados / "stack_pesos_por_fold.csv", index=False)
    df_met.to_csv(rutas.resultados / "stack_metricas_por_fold.csv", index=False)

    print()
    print("Peso del meta-aprendiz (media +- desviacion entre folds):")
    for nombre, g in df_pesos.groupby("representacion"):
        print(
            f"  {nombre:20} {g['peso'].mean():.3f} +- {g['peso'].std(ddof=1):.3f}"
            f"   [{', '.join(f'{v:.3f}' for v in g['peso'])}]"
        )
    print()
    print(
        f"Stack ROC-AUC: {df_met['roc_auc'].mean():.3f} +- "
        f"{df_met['roc_auc'].std(ddof=1):.3f}"
        f"   [{', '.join(f'{v:.3f}' for v in df_met['roc_auc'])}]"
    )
    for col, titulo in (
        ("bal_acc_interno", "Stack bal.acc (umbral interno)"),
        ("bal_acc_05", "Stack bal.acc (umbral 0.5, control)"),
    ):
        print(
            f"{titulo}: {df_met[col].mean():.3f} +- {df_met[col].std(ddof=1):.3f}"
            f"   [{', '.join(f'{v:.3f}' for v in df_met[col])}]"
        )
    print()
    print(f"escrito: {rutas.resultados / 'stack_pesos_por_fold.csv'}")
    print(f"escrito: {rutas.resultados / 'stack_metricas_por_fold.csv'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
