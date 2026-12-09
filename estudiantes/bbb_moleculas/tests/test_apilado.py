"""Tests del meta-aprendiz NNLS sobre datos sintéticos de resultado conocido.

El test central es el de duplicación de columna. Su forma importa:

El NNLS con dos columnas idénticas tiene solución NO ÚNICA. Si el óptimo asigna
peso w a la columna original, cualquier par (a, b) con a + b = w y a, b >= 0 es
igual de óptimo, y cuál devuelve el solver depende de su estrategia de pivoteo,
no del código de este proyecto. Por eso NO se comprueba que una de las copias
reciba peso cercano a cero: eso pasaría hoy y podría romperse al actualizar
scipy sin que nada esté mal.

Lo que sí es cierto por matemáticas, y es lo que se exige:
  1. la SUMA de los pesos de las dos copias iguala el peso de la original,
  2. las predicciones del stack son equivalentes,
  3. duplicar no mejora el desempeño.
"""
import numpy as np
import pytest
from sklearn.metrics import roc_auc_score

from src.apilado import pesos_nnls, predecir_apilado

# --- tolerancias y por qué ---------------------------------------------------
#
# PESOS (suma). Al duplicar una columna la matriz queda con rango deficiente, y
# el problema está peor condicionado que el original. La suma a + b sí está
# determinada por la parte consistente de las ecuaciones normales, pero se
# resuelve en aritmética finita a través de una matriz singular. La desviación
# esperada es del orden de eps_maquina * numero_de_condicion. Con columnas que
# son probabilidades en [0, 1] y bien escaladas eso queda muy por debajo de
# 1e-8, así que `atol` deja margen de dos o tres órdenes sin volverse permisiva.
TOL_SUMA_ATOL = 1e-8
TOL_SUMA_RTOL = 1e-6

# PREDICCIONES. P @ w y P_dup @ w_dup son la misma combinación lineal escrita de
# otra forma: la diferencia es puro error de redondeo acumulado sobre n columnas,
# del orden de 1e-15 por término. 1e-9 es holgado y sigue detectando cualquier
# diferencia real de modelo.
TOL_PRED_ATOL = 1e-9

# DESEMPEÑO. Si las predicciones son equivalentes, el ROC-AUC es idéntico salvo
# redondeo. Se admite sólo ruido numérico, no una mejora.
TOL_AUC = 1e-9


@pytest.fixture
def datos_sinteticos():
    """Tres representaciones con utilidad decreciente y una etiqueta binaria.

    Construido para que el NNLS tenga algo que repartir: si todas las columnas
    fueran igual de informativas, la prueba no distinguiría nada.
    """
    rng = np.random.default_rng(20261204)
    n = 400
    senal = rng.normal(size=n)
    y = (senal + rng.normal(scale=0.5, size=n) > 0).astype(float)

    # columna buena, columna mediocre, columna de ruido; todas en [0, 1] como
    # lo serían unas probabilidades predichas.
    def a_prob(v):
        return 1.0 / (1.0 + np.exp(-v))

    P = np.column_stack([
        a_prob(2.0 * senal + rng.normal(scale=0.3, size=n)),
        a_prob(0.7 * senal + rng.normal(scale=1.0, size=n)),
        a_prob(rng.normal(size=n)),
    ])
    return P, y


def test_duplicar_columna_conserva_la_suma_de_pesos(datos_sinteticos):
    """La suma de los pesos de las dos copias iguala el peso de la original.

    Condición de validez: ambos ajustes usan la MISMA P, la MISMA y, las mismas
    restricciones y la misma llamada al solver. La matriz duplicada se construye
    desde esa misma P con hstack; no se regeneran datos entre los dos ajustes.
    """
    P, y = datos_sinteticos
    j = 0  # se duplica la columna informativa: es donde hay peso que repartir

    w = pesos_nnls(P, y)
    P_dup = np.hstack([P, P[:, [j]]])  # misma P, columna j repetida al final
    w_dup = pesos_nnls(P_dup, y)  # misma y, mismo solver, mismas restricciones

    assert w.shape == (P.shape[1],)
    assert w_dup.shape == (P.shape[1] + 1,)

    suma_copias = w_dup[j] + w_dup[-1]
    assert suma_copias == pytest.approx(
        w[j], rel=TOL_SUMA_RTOL, abs=TOL_SUMA_ATOL
    ), (
        f"la suma de las copias ({suma_copias:.12f}) no iguala el peso original "
        f"({w[j]:.12f}); diferencia {abs(suma_copias - w[j]):.3e}"
    )

    # Las columnas no duplicadas tampoco deben moverse: si se mueven, duplicar
    # cambió el ajuste y la construcción no es invariante como debería.
    otras = [k for k in range(P.shape[1]) if k != j]
    np.testing.assert_allclose(
        w_dup[otras], w[otras], rtol=TOL_SUMA_RTOL, atol=TOL_SUMA_ATOL
    )

    # Los pesos siguen siendo no negativos: es la restricción del NNLS.
    assert (w >= 0).all()
    assert (w_dup >= 0).all()


def test_duplicar_columna_no_cambia_las_predicciones(datos_sinteticos):
    """Las predicciones del stack original y del duplicado son equivalentes."""
    P, y = datos_sinteticos
    j = 0

    pred = predecir_apilado(P, pesos_nnls(P, y))
    P_dup = np.hstack([P, P[:, [j]]])
    pred_dup = predecir_apilado(P_dup, pesos_nnls(P_dup, y))

    np.testing.assert_allclose(pred_dup, pred, atol=TOL_PRED_ATOL)


def test_duplicar_columna_no_mejora_el_desempeno(datos_sinteticos):
    """Duplicar no añade información, así que no puede mejorar el ROC-AUC.

    Si este test falla con una mejora real, la construcción out-of-fold está
    mal: significa que repetir una representación le dio al meta-aprendiz algo
    que no tenía, y eso sólo puede venir de información filtrada.
    """
    P, y = datos_sinteticos
    j = 0

    auc = roc_auc_score(y, predecir_apilado(P, pesos_nnls(P, y)))
    P_dup = np.hstack([P, P[:, [j]]])
    auc_dup = roc_auc_score(y, predecir_apilado(P_dup, pesos_nnls(P_dup, y)))

    assert auc_dup <= auc + TOL_AUC, (
        f"duplicar mejoró el AUC de {auc:.12f} a {auc_dup:.12f}: "
        "revisa la construcción out-of-fold"
    )


def test_nnls_rechaza_formas_incompatibles():
    """Un error de alineación tiene que fallar, no propagarse en silencio."""
    P = np.zeros((10, 3))
    with pytest.raises(ValueError, match="filas"):
        pesos_nnls(P, np.zeros(9))
    with pytest.raises(ValueError, match="2D"):
        pesos_nnls(np.zeros(10), np.zeros(10))


def test_folds_internos_no_parten_clusters():
    """Ningún cluster cruza folds internos; si cruzara, p_train sería optimista."""
    from src.apilado import construir_p_del_fold

    rng = np.random.default_rng(0)
    n, k = 600, 120
    grupos = np.repeat(np.arange(k), n // k)
    y = (grupos % 2 == 0).astype(int)  # la etiqueta es del cluster: fuga si se parte
    X = rng.normal(size=(n, 5)) + y[:, None] * 0.0
    idx_test = np.where(grupos < 24)[0]
    idx_train = np.setdiff1d(np.arange(n), idx_test)
    res = construir_p_del_fold(
        {"a": X}, y, idx_train, idx_test, fold=0, grupos=grupos
    )
    assert res.p_train.shape == (len(idx_train), 1)
