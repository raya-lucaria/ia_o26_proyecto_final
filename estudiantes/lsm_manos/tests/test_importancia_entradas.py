"""Importancia por permutación: cada parte cambia solo lo suyo."""

import numpy as np
import pytest

from lsm.palabras import importancia_entradas as ie
from lsm.palabras.secuencias import D, POR_MANO


def senas(rng, n=4, E=2, T=5):
    X = np.zeros((n, E, T, D))
    for b in (0, POR_MANO):
        X[..., b:b + 2] = rng.normal(0, 1, (n, E, T, 2))
        X[..., b + 2:b + 62] = rng.normal(0, 1, (n, E, T, 60))
        X[..., b + 62] = 1
    return X


def puntos(X, b=0):
    return X[..., b + 2:b + 62].reshape(*X.shape[:-1], 20, 3)


def test_otra_sena_nunca_es_la_misma():
    rng = np.random.default_rng(0)
    for n in (2, 3, 10):
        j = ie.otra_sena(n, rng)
        assert sorted(j) == list(range(n)) and (j != np.arange(n)).all()


def test_lugar_cambia_la_media_y_deja_el_recorrido():
    rng = np.random.default_rng(1)
    X = senas(rng)
    j = ie.otra_sena(len(X), rng)
    Y = ie.permutar(X, j, "lugar")
    w, wy = X[..., :2], Y[..., :2]
    np.testing.assert_allclose(wy.mean(-2), X[j][..., :2].mean(-2))
    np.testing.assert_allclose(wy - wy.mean(-2, keepdims=True), w - w.mean(-2, keepdims=True))
    b = POR_MANO  # y lo mismo en la otra mano
    np.testing.assert_allclose(Y[..., b:b + 2].mean(-2), X[j][..., b:b + 2].mean(-2))
    np.testing.assert_array_equal(Y[..., 2:62], X[..., 2:62])


def test_movimiento_cambia_el_recorrido_y_deja_la_media():
    rng = np.random.default_rng(2)
    X = senas(rng)
    j = ie.otra_sena(len(X), rng)
    Y = ie.permutar(X, j, "movimiento")
    wy, wj = Y[..., :2], X[j][..., :2]
    np.testing.assert_allclose(wy.mean(-2), X[..., :2].mean(-2))
    np.testing.assert_allclose(wy - wy.mean(-2, keepdims=True), wj - wj.mean(-2, keepdims=True))


def test_trayectoria_es_la_muneca_de_la_otra_sena():
    rng = np.random.default_rng(3)
    X = senas(rng)
    j = ie.otra_sena(len(X), rng)
    np.testing.assert_allclose(ie.permutar(X, j, "trayectoria")[..., :2], X[j][..., :2])


def test_orientacion_y_forma_se_reparten_el_giro_y_la_forma():
    rng = np.random.default_rng(4)
    X = senas(rng)
    j = ie.otra_sena(len(X), rng)
    giro = ie.marco_de_mano
    O, F = ie.permutar(X, j, "orientacion"), ie.permutar(X, j, "forma")
    # Con la orientación de la otra seña: su marco es el de la otra y sus distancias, las de esta.
    np.testing.assert_allclose(giro(puntos(O)), giro(puntos(X[j])), atol=1e-9)
    dist = lambda P: np.linalg.norm(P[..., :, None, :] - P[..., None, :, :], axis=-1)
    np.testing.assert_allclose(dist(puntos(O)), dist(puntos(X)), atol=1e-9)
    # Con la forma de la otra seña: el marco de esta y las distancias de la otra.
    np.testing.assert_allclose(giro(puntos(F)), giro(puntos(X)), atol=1e-9)
    np.testing.assert_allclose(dist(puntos(F)), dist(puntos(X[j])), atol=1e-9)
    np.testing.assert_array_equal(O[..., :2], X[..., :2])


def test_solo_se_tocan_los_cuadros_con_mano_en_las_dos_senas():
    rng = np.random.default_rng(5)
    X = senas(rng)
    X[0, :, 2, 62] = 0  # en la seña 0, cuadro 2 sin mano dominante
    j = np.array([1, 0, 3, 2])
    for parte in ("movimiento", "orientacion", "forma"):
        Y = ie.permutar(X, j, parte)
        # La mano dominante del cuadro 2 no se toca ni en la seña 0 (no se ve) ni en la 1 (su pareja, la 0, no la tiene).
        np.testing.assert_array_equal(Y[[0, 1], :, 2, :POR_MANO], X[[0, 1], :, 2, :POR_MANO])
        assert not np.array_equal(Y[[0, 1], :, 3, :POR_MANO], X[[0, 1], :, 3, :POR_MANO]), "los demás cuadros sí"


def test_otra_mano_y_todo():
    rng = np.random.default_rng(6)
    X = senas(rng)
    j = ie.otra_sena(len(X), rng)
    Y = ie.permutar(X, j, "otra_mano")
    np.testing.assert_array_equal(Y[..., :POR_MANO], X[..., :POR_MANO])
    np.testing.assert_array_equal(Y[..., POR_MANO:], X[j][..., POR_MANO:])
    np.testing.assert_array_equal(ie.permutar(X, j, "todo"), X[j])


def test_medir_partes_con_y_sin_sus_glosas(monkeypatch):
    """Con un «modelo» que solo mira la forma de la mano dominante, revolver el lugar no cuesta
    nada y revolver la forma sí; eligiendo solo entre sus glosas el acierto no baja de ahí."""
    rng = np.random.default_rng(7)
    X = senas(rng, n=6)
    y = np.arange(6)
    huellas = X[:, 0, 0, 2:5]  # tres números de la forma: con eso el «modelo» reconoce cada seña

    def modelo_de_forma(_, Z):
        d = np.linalg.norm(Z[:, 0, 0, None, 2:5] - huellas[None], axis=-1)
        return np.exp(-d) / np.exp(-d).sum(axis=1, keepdims=True)
    monkeypatch.setattr(ie, "probabilidades", modelo_de_forma)
    r = ie.medir_partes(None, X, y, rng, repeticiones=3, suyas=np.array([0, 1, 2, 3, 4, 5]))
    assert r["top1"] == 1 and r["top1_solo_sus_glosas"] == 1
    assert r["lugar"]["caida_top1"] == 0 and r["movimiento"]["caida_top1"] == 0
    assert r["forma"]["caida_top1"] > 0.5 and r["todo"]["top1"] == 0
