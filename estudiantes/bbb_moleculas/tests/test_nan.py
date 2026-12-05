"""Los NaN de Mordred se imputan DENTRO del fold, nunca con todo el dataset.

`mordred_imputado` se guarda en disco con sus NaN a propósito (ver
`src/representaciones.py`). Quien los rellena es el pipeline, una vez por fold
interno, con la mediana del train de ese fold. Este archivo prueba las dos
mitades de esa frase: que se rellenan, y que se rellenan con el train.

La segunda es la que importa. Imputar con la mediana del dataset completo es una
fuga pequeña y perfectamente invisible: no rompe nada, no levanta ningún aviso, y
mejora los números lo justo para que no se note.
"""
import numpy as np
import pytest

from src import apilado, probing

SEMILLA = 11

# Los dos avisos que estos tests PROVOCAN a propósito, silenciados aquí para que
# no tapen un aviso de verdad:
#
# - "Skipping features without any observed values": `SimpleImputer` descarta las
#   columnas que están enteras en NaN en el train del fold. Es su comportamiento
#   correcto y aquí se busca. Consecuencia real que hay que saber: con Mordred,
#   el número de columnas que llega al modelo puede diferir entre folds. Es
#   consistente dentro de cada fold (el `transform` descarta las mismas), así que
#   no es una fuga, pero sí hace que "1613 columnas" sea un máximo, no un dato.
# - "All-NaN slice encountered": `np.nanmedian` sobre una columna entera en NaN.
#   Devuelve NaN, que es justo lo que el test usa para saber qué columnas viven.
pytestmark = [
    pytest.mark.filterwarnings("ignore:Skipping features without any observed values"),
    pytest.mark.filterwarnings("ignore:All-NaN slice encountered"),
]


@pytest.fixture
def matriz_con_nan():
    """200×30 con señal, 15% de celdas en NaN y dos columnas enteras vacías."""
    rng = np.random.default_rng(SEMILLA)
    n, p = 200, 30
    latente = rng.normal(size=n)
    X = rng.normal(size=(n, p))
    X[:, :6] += np.outer(latente, rng.normal(scale=1.5, size=6))
    y = (latente + rng.normal(scale=0.5, size=n) > 0).astype(int)

    X[rng.random(X.shape) < 0.15] = np.nan
    X[:, -2:] = np.nan  # columnas que fallan para toda molécula
    return X, y


def test_la_mediana_de_la_imputacion_sale_del_train_no_de_todo(matriz_con_nan):
    """El test directo de la fuga: se comparan las dos medianas posibles.

    Si el imputador se hubiera ajustado con toda la X, sus `statistics_` serían
    las medianas de las columnas completas. Tienen que ser las del train.
    """
    X, y = matriz_con_nan
    idx_train = np.arange(0, 120)

    pipe = apilado._ajustar(X[idx_train], y[idx_train], C=1.0)
    imputador = pipe.named_steps["imputar"]

    medianas_train = np.nanmedian(X[idx_train], axis=0)
    medianas_todo = np.nanmedian(X, axis=0)

    # `SimpleImputer` descarta las columnas que están enteras en NaN en el train,
    # así que se comparan sólo las que sobreviven.
    vivas = ~np.isnan(medianas_train)
    np.testing.assert_allclose(
        imputador.statistics_[vivas], medianas_train[vivas], rtol=1e-12
    )

    # Y que las dos medianas NO son iguales, porque si lo fueran el test de
    # arriba pasaría sin probar nada.
    assert not np.allclose(medianas_train[vivas], medianas_todo[vivas]), (
        "las medianas de train y de todo coinciden: este test no está midiendo nada"
    )


def test_el_benchmark_sobrevive_a_los_nan_y_mantiene_la_senal(matriz_con_nan):
    X, y = matriz_con_nan
    folds = [list(range(k, 200, 5)) for k in range(5)]

    from sklearn.metrics import roc_auc_score

    aucs = []
    for k, fold in enumerate(folds):
        idx_test = np.asarray(fold)
        idx_train = np.setdiff1d(np.arange(200), idx_test)
        r = apilado.construir_p_del_fold(
            {"con_nan": X}, y, idx_train, idx_test, fold=k, grupos=np.arange(200)
        )
        # Ninguna predicción puede salir NaN: si sale, el NaN atravesó el
        # pipeline en lugar de ser imputado.
        assert np.isfinite(r.p_train).all(), "p_train tiene NaN o inf"
        assert np.isfinite(r.p_test).all(), "p_test tiene NaN o inf"
        aucs.append(roc_auc_score(r.y_test, r.p_test[:, 0]))

    media = float(np.mean(aucs))
    # Con 15% de celdas perdidas la señal se degrada, pero no desaparece.
    assert media > 0.70, f"ROC-AUC {media:.3f} con NaN: la señal se perdió"


def test_el_probing_sobrevive_a_los_nan(matriz_con_nan):
    X, _y = matriz_con_nan
    rng = np.random.default_rng(SEMILLA + 1)
    folds = [list(range(k, 200, 5)) for k in range(5)]

    # Descriptor que SÍ es función de las columnas con señal.
    d = np.nansum(X[:, :3], axis=1) + 0.2 * rng.normal(size=200)

    r2s = probing.r2_por_fold(X, d, folds)
    assert all(np.isfinite(r) for r in r2s), f"R² no finito: {r2s}"
    assert float(np.mean(r2s)) > 0.30, f"R² medio {np.mean(r2s):.3f} con NaN"
