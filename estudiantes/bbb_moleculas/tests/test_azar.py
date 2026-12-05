"""Un embedding aleatorio da desempeño de azar y probing R² cercano a cero.

Es el control negativo del proyecto entero. Si una matriz de ruido puro saca
ROC-AUC de 0.75 o R² de 0.40, el pipeline está filtrando información del test al
train en algún punto, y ningún número del benchmark significa nada.

Cada test lleva además su control POSITIVO: con señal metida a mano, el mismo
código tiene que detectarla. Sin eso, un test que devolviera siempre cero pasaría.

Todo en memoria, sin tocar disco: lo que se prueba es la estadística, no las rutas.
"""
import numpy as np
import pytest
from sklearn.metrics import roc_auc_score

from src import apilado, probing

SEMILLA = 20261204
# Semilla de los números que cada test genera por su cuenta, para no depender del
# estado de un generador compartido.
SEMILLA_LOCAL = 7
N = 400          # moléculas simuladas
N_COLS = 40      # columnas del embedding
N_FOLDS = 5

# Tolerancias. Con 400 filas repartidas en 5 folds, cada fold evalúa ~80
# moléculas; el error estándar del ROC-AUC de un clasificador sin información
# sobre 80 casos balanceados ronda 0.065, y el de la media de los 5 folds ronda
# 0.03. 0.10 son ~3 errores estándar de esa media: suficientemente holgado para
# no fallar por azar, suficientemente estrecho para que una fuga real no quepa.
#
# Valor observado con esta semilla (2026-12-04): media 0.552, desviación 0.081,
# por fold [0.447, 0.574, 0.487, 0.618, 0.632]. Queda a 0.052 del centro, o sea
# a la mitad de la banda. Con la semilla fija el test es determinista: la banda
# protege contra una fuga, no contra la variación del muestreo.
BANDA_AUC = 0.10
# R²: el de un predictor sin información es 0 o negativo. Se permite un poco por
# encima de cero (el R² fuera de muestra fluctúa), nunca una fracción apreciable.
# Observado: media -0.005, por fold [0.003, -0.001, -0.032, 0.003, 0.002].
TECHO_R2_RUIDO = 0.05


def _folds(n: int, k: int, rng) -> list[list[int]]:
    """Partición aleatoria en k folds. No imita a Butina: aquí no hay clusters,
    sólo hace falta una partición válida sobre la que medir."""
    orden = rng.permutation(n)
    return [sorted(int(i) for i in trozo) for trozo in np.array_split(orden, k)]


@pytest.fixture(scope="module")
def caso():
    """Base común: ruido, etiqueta independiente y partición.

    Cada test que necesite más números crea su PROPIO generador con su propia
    semilla, en lugar de seguir consumiendo éste. Compartir un generador haría
    que el resultado de un test dependiera de cuáles se corrieron antes, y
    `pytest -k` dejaría de dar lo mismo que la suite completa.
    """
    rng = np.random.default_rng(SEMILLA)
    X_ruido = rng.standard_normal((N, N_COLS))
    y = rng.integers(0, 2, size=N)          # etiqueta independiente de X_ruido
    folds = _folds(N, N_FOLDS, rng)
    return X_ruido, y, folds


def test_los_folds_de_la_prueba_son_una_particion(caso):
    """Si la partición de este archivo estuviera mal, los demás tests medirían
    otra cosa. Se comprueba antes de usarla."""
    from src import comun

    _X, _y, folds = caso
    comun.validar_particion(folds, N)


def test_embedding_aleatorio_da_auc_de_azar(caso):
    X_ruido, y, folds = caso

    aucs = []
    for k, fold_test in enumerate(folds):
        idx_test = np.asarray(fold_test)
        idx_train = np.setdiff1d(np.arange(N), idx_test)
        r = apilado.construir_p_del_fold(
            {"aleatoria": X_ruido}, y, idx_train, idx_test, fold=k, grupos=np.arange(N)
        )
        # Columna 0: hay una sola representación.
        aucs.append(roc_auc_score(r.y_test, r.p_test[:, 0]))

    media = float(np.mean(aucs))
    assert abs(media - 0.5) < BANDA_AUC, (
        f"ROC-AUC medio {media:.3f} sobre ruido puro. Por fold: "
        f"{[round(a, 3) for a in aucs]}"
    )


def test_control_positivo_del_benchmark(caso):
    """Con señal real, el MISMO código tiene que separar bien.

    Sin este test, `test_embedding_aleatorio_da_auc_de_azar` pasaría incluso si
    `construir_p_del_fold` devolviera siempre la misma probabilidad.
    """
    X_ruido, _y, folds = caso
    rng = np.random.default_rng(SEMILLA_LOCAL)
    # La etiqueta sale de la primera columna, más ruido: separable pero no trivial.
    logit = 1.6 * X_ruido[:, 0] + 0.8 * rng.standard_normal(N)
    y_senal = (logit > 0).astype(int)

    aucs = []
    for k, fold_test in enumerate(folds):
        idx_test = np.asarray(fold_test)
        idx_train = np.setdiff1d(np.arange(N), idx_test)
        r = apilado.construir_p_del_fold(
            {"con_senal": X_ruido}, y_senal, idx_train, idx_test, fold=k, grupos=np.arange(N)
        )
        aucs.append(roc_auc_score(r.y_test, r.p_test[:, 0]))

    media = float(np.mean(aucs))
    assert media > 0.75, f"el control positivo sólo saca {media:.3f}"


def test_probing_de_embedding_aleatorio_da_r2_cercano_a_cero(caso):
    X_ruido, _y, folds = caso
    rng = np.random.default_rng(SEMILLA_LOCAL)
    # Descriptor independiente del embedding: no hay nada que recuperar.
    d_ruido = rng.standard_normal(N)

    r2s = probing.r2_por_fold(X_ruido, d_ruido, folds)
    media = float(np.mean(r2s))

    assert media < TECHO_R2_RUIDO, (
        f"R² medio {media:.3f} prediciendo ruido desde ruido. Por fold: "
        f"{[round(r, 3) for r in r2s]}"
    )
    # Que sea muy negativo tampoco sería normal: con ridge y alpha alto el modelo
    # debería colapsar hacia la media del train, no empeorarla mucho.
    assert media > -0.5, f"R² medio {media:.3f}: demasiado negativo para ser ruido"


def test_control_positivo_del_probing(caso):
    """Con un descriptor que SÍ es función del embedding, el probing lo ve."""
    X_ruido, _y, folds = caso
    rng = np.random.default_rng(SEMILLA_LOCAL)
    d_senal = (
        2.0 * X_ruido[:, 0] - 1.0 * X_ruido[:, 1] + 0.3 * rng.standard_normal(N)
    )
    r2s = probing.r2_por_fold(X_ruido, d_senal, folds)
    media = float(np.mean(r2s))
    assert media > 0.80, f"el control positivo del probing sólo saca R²={media:.3f}"


def test_el_r2_se_devuelve_por_fold_no_promediado(caso):
    """Invariante de CLAUDE.md: nunca una media sola."""
    X_ruido, _y, folds = caso
    rng = np.random.default_rng(SEMILLA_LOCAL)
    r2s = probing.r2_por_fold(X_ruido, rng.standard_normal(N), folds)
    assert len(r2s) == N_FOLDS

