"""Construcción out-of-fold y meta-aprendiz NNLS.

Este módulo es importable (los scripts `04_base.py` y `05_stack.py` no lo son:
un nombre de módulo no puede empezar con dígito). Los tests importan de aquí.

AQUÍ ESTÁ EL BUG QUE INVALIDA TODO SI SE COMETE. Lee `construir_p_del_fold`
entero antes de cambiar un índice.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import nnls
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

# Rejilla de C para la regresión logística L2. Se recorre SÓLO en el loop interno.
#
# Extendida el 2026-12-05. La rejilla vieja era (0.01, 0.1, 1.0, 10.0) y en la
# primera corrida sobre B3DB real la C elegida salió 0.01 en 23 de 25 celdas
# (5 folds × 5 representaciones), o sea pegada al BORDE INFERIOR: con eso no se
# puede saber si 0.01 era el óptimo o sólo el extremo alcanzable. Los tres
# valores nuevos por abajo existen para que el óptimo quede en el INTERIOR.
# Si vuelve a clavarse en el extremo, hay que extenderla otra vez.
REJILLA_C = (1e-5, 1e-4, 1e-3, 0.01, 0.1, 1.0, 10.0)


@dataclass
class ResultadoFold:
    """Lo que sale de un fold externo. Todo por fold: nunca una media sola."""

    fold: int
    p_train: np.ndarray  # (n_train_ext, n_representaciones) out-of-fold interno
    p_test: np.ndarray  # (n_test_ext, n_representaciones) de modelos reentrenados
    y_train: np.ndarray
    y_test: np.ndarray
    c_elegida: dict[str, float]
    # Curva de tuning: por representación, el AUC interno medio de CADA C, no
    # sólo el argmax. Sin esto no se puede distinguir "0.01 ganó porque es
    # mejor" de "0.01 ganó por desempate en una curva plana".
    curva_c: dict[str, list[dict]] = field(default_factory=dict)
    # Umbral elegido DENTRO del train externo, sobre las predicciones
    # out-of-fold. No mira el fold de test.
    umbral: dict[str, float] = field(default_factory=dict)


# --------------------------------------------------------------- modelo base


def _nuevo_modelo(C: float) -> LogisticRegression:
    """Regresión logística L2. Una sola clase de modelo para todas las
    representaciones: si cambiara entre ellas, el benchmark no sería justo.

    Nota de API: scikit-learn 1.8 deprecó `penalty` y lo elimina en 1.10. La
    penalización se expresa ahora con `l1_ratio`, donde 0.0 es L2 pura y 1.0 es
    L1. Se pasa explícito aunque 0.0 ya sea el default, porque "L2" es parte del
    protocolo congelado y no debe depender de que el default no cambie.
    """
    return LogisticRegression(l1_ratio=0.0, C=C, max_iter=5000, solver="lbfgs")


def _ajustar(X: np.ndarray, y: np.ndarray, C: float) -> Pipeline:
    """Imputa, estandariza y ajusta, TODO con los datos de entrenamiento.

    Va como `Pipeline` y no como tres pasos a mano por una razón concreta: el
    pipeline garantiza que la mediana de la imputación y la media y varianza del
    escalador se calculan con la X que se le pasa a `fit` y con ninguna otra. Si
    se hiciera a mano, la tentación de imputar una vez sobre todo el dataset
    "para no repetir trabajo" está a una línea de distancia, y eso es la fuga de
    información que el protocolo prohíbe.

    La imputación por mediana es la que el protocolo congelado exige para
    `mordred_imputado`, y aquí queda DENTRO del loop interno porque este `fit` se
    llama una vez por cada fold interno. Para las representaciones sin NaN
    (ECFP4, mordred_sin_nan) el imputador no cambia nada.
    """
    return Pipeline([
        ("imputar", SimpleImputer(strategy="median")),
        ("escalar", StandardScaler()),
        ("modelo", _nuevo_modelo(C)),
    ]).fit(X, y)


def _probabilidad(pipe: Pipeline, X: np.ndarray) -> np.ndarray:
    """Probabilidad de la clase 1. El pipeline aplica a X la mediana y la escala
    aprendidas en el train, nunca las de X."""
    return pipe.predict_proba(X)[:, 1]


def umbral_balanceado(y: np.ndarray, p: np.ndarray) -> float:
    """Umbral que maximiza la accuracy balanceada sobre (y, p).

    Se llama SÓLO con predicciones del train externo (las out-of-fold del loop
    interno). Elegirlo mirando el fold externo de test contaminaría la métrica
    que se reporta, que es justo lo que el protocolo prohíbe.

    Los candidatos salen de `roc_curve`, que devuelve exactamente los umbrales
    donde la matriz de confusión cambia: recorrer una rejilla fija de umbrales
    daría lo mismo o peor, y más despacio. La accuracy balanceada es
    (sensibilidad + especificidad) / 2 = (tpr + (1 - fpr)) / 2.

    Desempate: `argmax` de numpy devuelve el PRIMER máximo, y `roc_curve`
    entrega los umbrales en orden descendente, así que un empate se lo lleva el
    umbral más ALTO, es decir el más conservador para declarar permeable. Es una
    convención, no un resultado; va escrita para que no parezca accidente.
    """
    from sklearn.metrics import roc_curve

    fpr, tpr, umbrales = roc_curve(y, p)
    balanceada = (tpr + (1.0 - fpr)) / 2.0
    j = int(np.argmax(balanceada))
    u = float(umbrales[j])
    # roc_curve mete un umbral infinito al principio (el punto (0,0)). Si ese
    # ganara, cualquier umbral por encima del máximo daría lo mismo; se devuelve
    # algo usable en lugar de inf.
    if not np.isfinite(u):
        return float(np.nextafter(p.max(), np.inf))
    return u


def elegir_c(X: np.ndarray, y: np.ndarray, folds_internos, semilla: int):
    """Elige C por CV interna sobre el train externo.

    Devuelve `(mejor_c, curva)`, donde `curva` lleva el AUC interno medio y su
    dispersión para CADA valor de la rejilla. La curva se guarda en
    `resultados/tuning_c.csv`: con sólo el argmax no se puede saber si la C
    ganadora lo fue por ser mejor o por desempate sobre una curva plana.

    DESEMPATE, deliberado: la comparación es `>` estricta y la rejilla se
    recorre ASCENDENTE, así que ante dos C con el mismo AUC interno medio gana
    la más PEQUEÑA, o sea la regularización más fuerte. Es la elección
    defendible (el modelo más simple de los que empatan) y está documentada en
    CLAUDE.md; antes era un accidente del orden de iteración.

    CAVEAT QUE HAY QUE SABER DEFENDER: la C se elige usando TODO el train
    externo, incluidos los mismos folds internos que después generan las
    predicciones out-of-fold. Eso hace que `p_train` sea ligeramente optimista.
    No contamina el número que se reporta, porque el fold externo de test no
    participa en nada de esto; sí hace que los pesos del NNLS se ajusten sobre
    predicciones un poco mejores de lo que serían en datos nuevos.
    La alternativa (un tercer nivel de CV para elegir C dentro de cada fold
    interno) es correcta pero multiplica el cómputo por 3.
    """
    from sklearn.metrics import roc_auc_score

    mejor_c, mejor_puntaje = REJILLA_C[0], -np.inf
    curva = []
    for C in REJILLA_C:
        puntajes = []
        for idx_tr, idx_va in folds_internos:
            pipe = _ajustar(X[idx_tr], y[idx_tr], C)
            p = _probabilidad(pipe, X[idx_va])
            # ROC-AUC como criterio de tuning: no necesita umbral, así que no
            # mete una segunda decisión dentro de la primera.
            puntajes.append(roc_auc_score(y[idx_va], p))
        medio = float(np.mean(puntajes))
        curva.append({
            "C": C,
            "auc_interno_medio": medio,
            "auc_interno_sd": float(np.std(puntajes, ddof=1)) if len(puntajes) > 1 else 0.0,
            "auc_por_fold_interno": [float(v) for v in puntajes],
        })
        if medio > mejor_puntaje:  # estricta: el empate se queda con la C menor
            mejor_c, mejor_puntaje = C, medio
    return mejor_c, curva


# ------------------------------------------------- construcción out-of-fold


def construir_p_del_fold(
    matrices: dict[str, np.ndarray],
    y: np.ndarray,
    idx_train_ext: np.ndarray,
    idx_test_ext: np.ndarray,
    *,
    fold: int,
    grupos: np.ndarray,
    n_folds_internos: int = 3,
    semilla: int = 0,
) -> ResultadoFold:
    """Construye `p_train` (out-of-fold) y `p_test` para UN fold externo.

    Los índices son la parte delicada, así que van comentados uno por uno.

    `matrices`      : nombre de representación -> matriz (n_total, n_columnas).
                      Todas comparten el orden canónico global de moléculas.
    `y`             : etiquetas en el orden canónico global, longitud n_total.
    `idx_train_ext` : índices GLOBALES de las moléculas del train externo.
    `idx_test_ext`  : índices GLOBALES de las moléculas del test externo.
    `grupos`        : id de cluster de Butina por molécula (orden canónico global,
                      longitud n_total). Los folds internos NO parten un cluster:
                      si lo hicieran, p_train sale optimista (medido en BBBP:
                      AUC interno 0.908 con folds al azar vs 0.880 agrupados) y
                      el NNLS y la C se calibran con una señal inflada.
    """
    idx_train_ext = np.asarray(idx_train_ext)
    idx_test_ext = np.asarray(idx_test_ext)

    # Blindaje: el train y el test externos no pueden compartir ni una molécula.
    # Si esto salta, los splits están mal y todo lo de abajo es basura.
    solape = np.intersect1d(idx_train_ext, idx_test_ext)
    if solape.size:
        raise ValueError(
            f"fold {fold}: train y test externos comparten {solape.size} moléculas"
        )

    y_train = y[idx_train_ext]  # etiquetas del train externo, en su propio orden
    y_test = y[idx_test_ext]

    # Los folds internos se definen SOBRE EL TRAIN EXTERNO, y sus índices son
    # POSICIONES DENTRO DE `idx_train_ext` (0..len(idx_train_ext)-1), NO índices
    # globales. Esta es la distinción que más fácil se rompe: si aquí entraran
    # índices globales, `p_train` quedaría desalineada con `y_train` y el NNLS
    # ajustaría contra etiquetas de otras moléculas, sin que nada fallara.
    grupos = np.asarray(grupos)
    if grupos.shape[0] != y.shape[0]:
        raise ValueError(f"grupos tiene {grupos.shape[0]} filas y hay {y.shape[0]} moléculas")
    g_train = grupos[idx_train_ext]
    division_interna = StratifiedGroupKFold(
        n_splits=n_folds_internos, shuffle=True, random_state=semilla + fold
    )
    folds_internos = list(
        division_interna.split(np.zeros(len(y_train)), y_train, groups=g_train)
    )
    for pos_tr, pos_va in folds_internos:
        if np.intersect1d(g_train[pos_tr], g_train[pos_va]).size:
            raise AssertionError(f"fold {fold}: un cluster cruza folds internos")

    nombres = sorted(matrices)  # orden fijo de columnas de P, reproducible
    n_train, n_test = len(idx_train_ext), len(idx_test_ext)

    # NaN inicial a propósito: si alguna posición no se llena, se nota al final
    # en la comprobación, en lugar de quedarse como un cero plausible.
    p_train = np.full((n_train, len(nombres)), np.nan)
    p_test = np.full((n_test, len(nombres)), np.nan)
    c_elegida: dict[str, float] = {}
    curva_c: dict[str, list[dict]] = {}
    umbral: dict[str, float] = {}

    for j, nombre in enumerate(nombres):
        X = matrices[nombre]
        if X.shape[0] != y.shape[0]:
            raise ValueError(
                f"«{nombre}» tiene {X.shape[0]} filas y hay {y.shape[0]} moléculas"
            )

        # Submatriz del train externo. Se indexa con los índices GLOBALES porque
        # X está en el orden canónico global.
        X_train_ext = X[idx_train_ext]
        X_test_ext = X[idx_test_ext]

        # La C se elige con la CV interna, nunca mirando el test externo.
        C, curva = elegir_c(X_train_ext, y_train, folds_internos, semilla)
        c_elegida[nombre] = C
        curva_c[nombre] = curva

        # --- p_train: predicciones out-of-fold dentro del train externo -------
        for pos_tr, pos_va in folds_internos:
            # `pos_tr` y `pos_va` son posiciones locales dentro del train
            # externo. Se usan para cortar X_train_ext, que ya está en ese mismo
            # espacio de posiciones. Nunca se mezclan con idx_train_ext.
            pipe = _ajustar(X_train_ext[pos_tr], y_train[pos_tr], C)
            # La predicción de `pos_va` viene de un modelo que NO vio `pos_va`:
            # ni sus etiquetas, ni su mediana, ni su media y varianza. Esa es la
            # definición de out-of-fold y el invariante del proyecto.
            p_train[pos_va, j] = _probabilidad(pipe, X_train_ext[pos_va])

        # --- p_test: modelo reentrenado en el train externo COMPLETO ----------
        # Decisión tomada el 2026-12-04: reentrenar, no promediar los 3 internos.
        # El modelo ve los cuatro folds externos de entrenamiento y predice el
        # fold de test una sola vez.
        pipe = _ajustar(X_train_ext, y_train, C)
        p_test[:, j] = _probabilidad(pipe, X_test_ext)

    # Ninguna posición puede haber quedado sin llenar: los folds internos tienen
    # que ser una partición del train externo.
    if np.isnan(p_train).any():
        n = int(np.isnan(p_train).sum())
        raise AssertionError(
            f"fold {fold}: {n} posiciones de p_train sin predicción. "
            "Los folds internos no cubren el train externo."
        )
    if np.isnan(p_test).any():
        raise AssertionError(f"fold {fold}: p_test tiene NaN")

    # El umbral se elige AQUÍ, con `p_train` ya completa: son las predicciones
    # out-of-fold del train externo, así que el fold de test no ha participado.
    # Se aplica tal cual al fold externo en 04_base.py, sin reajustar.
    for j, nombre in enumerate(nombres):
        umbral[nombre] = umbral_balanceado(y_train, p_train[:, j])

    return ResultadoFold(
        fold=fold,
        p_train=p_train,
        p_test=p_test,
        y_train=y_train,
        y_test=y_test,
        c_elegida=c_elegida,
        curva_c=curva_c,
        umbral=umbral,
    )


# ------------------------------------------------------- meta-aprendiz NNLS


def pesos_nnls(P: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Mínimos cuadrados no negativos de P a y. Devuelve un peso por columna.

    No negativos por interpretabilidad: un peso es "cuánto usa el meta-aprendiz
    esta representación", y un peso negativo no se puede leer así.

    No se añade intercepto ni se normalizan los pesos a sumar 1: cualquiera de
    las dos cosas cambiaría el problema que `nnls` resuelve y haría que el test
    de conservación de la suma dejara de tener una referencia limpia.
    """
    P = np.asarray(P, dtype=float)
    y = np.asarray(y, dtype=float)
    if P.ndim != 2:
        raise ValueError(f"P tiene que ser 2D, es {P.ndim}D")
    if P.shape[0] != y.shape[0]:
        raise ValueError(f"P tiene {P.shape[0]} filas y y tiene {y.shape[0]}")
    w, _residuo = nnls(P, y)
    return w


def predecir_apilado(P: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Predicción del stack: combinación lineal de las columnas de P."""
    return np.asarray(P, dtype=float) @ np.asarray(w, dtype=float)
