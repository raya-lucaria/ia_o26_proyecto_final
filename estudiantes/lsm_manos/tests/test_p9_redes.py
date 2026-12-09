"""Redes de P9 (lsm.palabras.experimentos.p9_redes) contra diferencias finitas centrales."""

import numpy as np
import pytest

from lsm.palabras.experimentos import p9_redes
from redneuronal import recurrente


def lote(T=5, d=4, m=3, K=3, semilla=0):
    rng = np.random.default_rng(semilla)
    X = rng.standard_normal((T, d, m))
    Y = np.eye(K)[:, rng.integers(0, K, m)]
    return X, Y


def error_relativo_maximo(p, X, Y, arquitectura, mu, mascara=None, h=1e-5, muestras=12, semilla=0):
    """max |analítico − numérico| / max(|analítico| + |numérico|, 1e-8), en una
    muestra de entradas de cada bloque de parámetros.

    h = 1e-5 y no 1e-6: con h más chico domina el redondeo al restar dos pérdidas casi
    iguales. En la GRU el peor error crece al achicar h (1e-4: 4e-8, 1e-5: 5e-7,
    1e-6: 1.03e-5, 1e-7: 4e-5), que es la firma del redondeo, no de un gradiente mal."""
    _, g = p9_redes.gradiente(p, X, Y, arquitectura, mu, mascara)
    rng = np.random.default_rng(semilla)
    peor = {}
    for nombre, W in p.items():
        errores = []
        for _ in range(muestras):
            i = tuple(rng.integers(0, s) for s in W.shape)
            original = W[i]
            W[i] = original + h
            mas = p9_redes.gradiente(p, X, Y, arquitectura, mu, mascara)[0]
            W[i] = original - h
            menos = p9_redes.gradiente(p, X, Y, arquitectura, mu, mascara)[0]
            W[i] = original
            numerico = (mas - menos) / (2 * h)
            errores.append(abs(g[nombre][i] - numerico) / max(abs(g[nombre][i]) + abs(numerico), 1e-8))
        peor[nombre] = max(errores)
    return peor


@pytest.mark.parametrize("arquitectura", p9_redes.ARQUITECTURAS)
def test_gradientes_coinciden(arquitectura):
    X, Y = lote(T=1 if arquitectura == "densa" else 5)
    p = p9_redes.red_inicial(arquitectura, d=4, n=6, K=3, semilla=1)
    for k in p:  # sesgos distintos de cero para probar también esos caminos
        if not p9_redes.es_peso(k):
            p[k] = p[k] + 0.1 * np.random.default_rng(2).standard_normal(p[k].shape)
    peor = error_relativo_maximo(p, X, Y, arquitectura, mu=1e-3)
    assert max(peor.values()) < 1e-5, peor


def test_gradientes_con_abandono():
    X, Y = lote()
    p = p9_redes.red_inicial("bigru", d=4, n=5, K=3, semilla=3)
    mascara = (np.random.default_rng(4).random((20, X.shape[2])) > 0.3) / 0.7
    peor = error_relativo_maximo(p, X, Y, "bigru", mu=0.0, mascara=mascara)
    assert max(peor.values()) < 1e-5, peor


def test_la_capa_gru_es_la_de_recurrente():
    """Misma inicialización y mismas cuentas que redneuronal/recurrente.py."""
    X, Y = lote(T=6, d=5, m=4, K=3)
    red = recurrente.gru_inicial(5, 7, 3, semilla=0)
    p = {("a." + k if k not in ("V", "c") else k): v for k, v in red.p.items()}
    assert np.allclose(p9_redes.predecir(p, X, "gru"), recurrente.predecir(red, X))
    perdida, g = p9_redes.gradiente(p, X, Y, "gru", mu=1e-3)
    perdida_r, g_r = recurrente.gradiente(red, X, Y, mu=1e-3)
    assert perdida == pytest.approx(perdida_r)
    for k, v in g_r.items():
        assert np.allclose(g[k if k in ("V", "c") else "a." + k], v)


def test_gradientes_con_objetivo_suavizado():
    """Con etiquetas suavizadas (cada columna de Y suma 1) el error de salida sigue siendo ŷ − y."""
    X, Y = lote()
    Y = 0.9 * Y + 0.1 / Y.shape[0]
    p = p9_redes.red_inicial("tcn", d=4, n=6, K=3, semilla=5)
    peor = error_relativo_maximo(p, X, Y, "tcn", mu=1e-3)
    assert max(peor.values()) < 1e-5, peor
