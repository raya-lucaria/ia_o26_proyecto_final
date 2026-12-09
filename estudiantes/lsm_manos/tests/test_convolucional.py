"""La TCN (redneuronal/convolucional.py) contra diferencias finitas, y que aprende algo simple."""

import numpy as np

from redneuronal.convolucional import gradiente, predecir, tcn_inicial


def lote(T=9, d=4, m=3, K=3, semilla=0):
    rng = np.random.default_rng(semilla)
    return rng.standard_normal((T, d, m)), np.eye(K)[:, rng.integers(0, K, m)]


def error_relativo_maximo(p, X, Y, mu, mascara=None, h=1e-6, muestras=10):
    _, g = gradiente(p, X, Y, mu, mascara)
    rng = np.random.default_rng(1)
    peor = 0.0
    for nombre, W in p.items():
        for _ in range(muestras):
            i = tuple(rng.integers(0, s) for s in W.shape)
            original = W[i]
            W[i] = original + h
            mas = gradiente(p, X, Y, mu, mascara)[0]
            W[i] = original - h
            menos = gradiente(p, X, Y, mu, mascara)[0]
            W[i] = original
            numerico = (mas - menos) / (2 * h)
            peor = max(peor, abs(g[nombre][i] - numerico) / max(abs(g[nombre][i]) + abs(numerico), 1e-8))
    return peor


def _red():
    p = tcn_inicial(d=4, n=6, K=3, semilla=2)
    for k in p:  # sesgos distintos de cero para probar todos los caminos de la ReLU
        if k.endswith(".b") or k == "c":
            p[k] = p[k] + 0.1 * np.random.default_rng(3).standard_normal(p[k].shape)
    return p


def test_gradiente_coincide_con_diferencias_finitas():
    X, Y = lote()
    assert error_relativo_maximo(_red(), X, Y, mu=1e-3) < 1e-5


def test_gradiente_con_abandono_del_resumen():
    X, Y = lote()
    mascara = (np.random.default_rng(4).random((12, X.shape[2])) > 0.5) / 0.5
    assert error_relativo_maximo(_red(), X, Y, mu=0.0, mascara=mascara) < 1e-5


def test_aprende_donde_aparece_un_pico():
    """Clase = canal que tiene un pico en algún momento (en cualquier momento)."""
    rng = np.random.default_rng(0)
    T, d, n, K = 10, 3, 300, 3
    clase = rng.integers(0, K, n)
    X = rng.normal(0, 0.3, (T, d, n))
    X[rng.integers(0, T, n), clase, np.arange(n)] += 3
    Y = np.eye(K)[:, clase]
    p = tcn_inicial(d, 8, K, semilla=1)
    for _ in range(150):
        _, g = gradiente(p, X, Y)
        for k in p:
            p[k] -= 0.3 * g[k]
    assert np.mean(predecir(p, X).argmax(axis=0) == clase) > 0.9
