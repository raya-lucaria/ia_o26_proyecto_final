"""Probing lineal: ¿cuánto de un descriptor clásico recupera cada embedding?

Es el resultado que EXPLICA el benchmark en lugar de sólo reportarlo. Si una
representación fancy gana, el probing dice qué información tiene; si no gana,
dice que no tiene nada que las huellas no tuvieran ya.

Diseño: ridge del embedding a cada descriptor, R² validado cruzadamente sobre
los MISMOS folds externos congelados que usa el benchmark. Usar otros folds
haría que las dos tablas no fueran comparables.
"""
from __future__ import annotations

import numpy as np
from sklearn.impute import SimpleImputer
from sklearn.linear_model import RidgeCV
from sklearn.metrics import r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

# Rejilla de alpha. RidgeCV la recorre por validación interna sobre los datos de
# ENTRENAMIENTO del fold, así que el hiperparámetro nunca ve el fold de prueba.
REJILLA_ALPHA = np.logspace(-2, 4, 13)


def r2_por_fold(
    X: np.ndarray,
    d: np.ndarray,
    folds_externos: list[list[int]],
) -> list[float]:
    """R² de predecir el descriptor `d` desde el embedding `X`, por fold.

    Devuelve una lista con un R² por fold externo, nunca una media sola: la
    dispersión entre folds es parte del resultado.
    """
    X = np.asarray(X, dtype=np.float64)
    d = np.asarray(d, dtype=np.float64)
    r2s: list[float] = []

    todos = np.arange(X.shape[0])
    for fold in folds_externos:
        idx_test = np.asarray(fold)
        idx_train = np.setdiff1d(todos, idx_test)

        # El escalador se ajusta SÓLO con el train del fold. Ajustarlo con todo
        # filtraría la media y la varianza del test.
        #
        # Lleva imputación por mediana delante por la misma razón que el
        # benchmark: `mordred_imputado` se guarda en disco CON sus NaN, para que
        # la mediana se calcule dentro del fold y no sobre el dataset completo.
        # Para las matrices sin NaN el imputador no cambia nada.
        esc_X = Pipeline([
            ("imputar", SimpleImputer(strategy="median")),
            ("escalar", StandardScaler()),
        ]).fit(X[idx_train])
        # El objetivo también se estandariza, con sus propios parámetros de
        # train: así el alpha de la rejilla significa lo mismo para descriptores
        # con escalas muy distintas (TPSA en decenas, FracCSP3 en [0, 1]).
        esc_d = StandardScaler().fit(d[idx_train].reshape(-1, 1))

        modelo = RidgeCV(alphas=REJILLA_ALPHA).fit(
            esc_X.transform(X[idx_train]),
            esc_d.transform(d[idx_train].reshape(-1, 1)).ravel(),
        )
        pred = modelo.predict(esc_X.transform(X[idx_test]))
        verdad = esc_d.transform(d[idx_test].reshape(-1, 1)).ravel()

        # R² sobre el objetivo estandarizado con parámetros de train. Puede ser
        # negativo, y eso es informativo: significa que el modelo predice peor
        # que la media del train, no que haya un bug.
        r2s.append(float(r2_score(verdad, pred)))
    return r2s


def tabla_probing(
    matrices: dict[str, np.ndarray],
    descriptores: dict[str, np.ndarray],
    folds_externos: list[list[int]],
) -> list[dict]:
    """Una fila por (representación, descriptor, fold)."""
    filas = []
    for nombre_rep in sorted(matrices):
        X = matrices[nombre_rep]
        for nombre_desc in descriptores:
            r2s = r2_por_fold(X, descriptores[nombre_desc], folds_externos)
            for k, r2 in enumerate(r2s):
                filas.append({
                    "representacion": nombre_rep,
                    "descriptor": nombre_desc,
                    "fold": k,
                    "r2": r2,
                })
    return filas
