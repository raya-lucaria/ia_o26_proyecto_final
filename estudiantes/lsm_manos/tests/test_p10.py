"""Piezas de P10 (lsm.palabras.experimentos.p10_modelos y p10_seleccion)."""

import numpy as np
import pytest

from redneuronal import recurrente

from lsm.palabras.experimentos import p10_seleccion
from lsm.palabras.experimentos.p10_modelos import (ConfigTCNAum, ModeloGRUDestilado, ModeloTCNAum,
                                                    ajustar_bias_de_clase, enmascarar_tiempo, etiquetas_suaves,
                                                    logit_ajustado)
from lsm.palabras.modelos import ConfigGRU, ConfigTCN, ModeloGRU, ModeloTCN
from lsm.palabras.secuencias import D, POR_MANO


def senas(n=12, K=3, semilla=0):
    rng = np.random.default_rng(semilla)
    X = rng.normal(size=(n, 16, D))
    X[:, :, POR_MANO - 1] = X[:, :, 2 * POR_MANO - 1] = 1.0  # las dos manos presentes
    return X, np.arange(n) % K, np.arange(n) % 2


def test_mascara_temporal_borra_un_solo_tramo_seguido():
    X, _, _ = senas()
    Xm = enmascarar_tiempo(X, np.random.default_rng(1), prob=1.0, largo_maximo=4)
    for original, enmascarada in zip(X, Xm):
        borrados = np.flatnonzero((enmascarada == 0).all(axis=1))
        assert 1 <= len(borrados) <= 4
        assert np.array_equal(borrados, np.arange(borrados[0], borrados[-1] + 1))
        intactos = np.setdiff1d(np.arange(16), borrados)
        assert np.array_equal(enmascarada[intactos], original[intactos])


def test_mascara_con_probabilidad_cero_no_cambia_nada():
    X, _, _ = senas()
    assert np.array_equal(enmascarar_tiempo(X, np.random.default_rng(0), 0.0, 4), X)


def test_etiquetas_suaves():
    rng = np.random.default_rng(0)
    L, y = rng.normal(size=(6, 4)), np.array([0, 1, 2, 3, 0, 1])
    S = etiquetas_suaves(L, y, alfa=0.3, temperatura=2.0)
    assert np.allclose(S.sum(axis=1), 1)
    assert np.array_equal(etiquetas_suaves(L, y, 1.0, 1.0), np.eye(4)[y])


def test_gradiente_con_etiquetas_suaves_coincide_con_diferencias_finitas():
    """La GRU destilada reutiliza recurrente.gradiente (error ŷ − y): solo vale si y suma 1."""
    rng = np.random.default_rng(0)
    T, d, m, K = 5, 3, 4, 3
    X = rng.standard_normal((T, d, m))
    Y = etiquetas_suaves(rng.normal(size=(m, K)), rng.integers(0, K, m), alfa=0.2, temperatura=2.0).T
    red = recurrente.gru_inicial(d, 4, K, semilla=2)
    for P in red.p.values():
        P += rng.normal(0, 0.3, P.shape)
    _, g = recurrente.gradiente(red, X, Y, mu=1e-2)
    h = 1e-5
    for nombre, P in red.p.items():
        for idx in [tuple(np.unravel_index(i, P.shape)) for i in range(0, P.size, max(1, P.size // 7))]:
            original = P[idx]
            P[idx] = original + h
            mas, _ = recurrente.gradiente(red, X, Y, mu=1e-2)
            P[idx] = original - h
            menos, _ = recurrente.gradiente(red, X, Y, mu=1e-2)
            P[idx] = original
            numerico = (mas - menos) / (2 * h)
            assert abs(numerico - g[nombre][idx]) < 1e-6 * max(1.0, abs(numerico)), (nombre, idx)


def test_bias_de_clase():
    L = np.log(np.array([[0.7, 0.2, 0.1], [0.6, 0.3, 0.1]]))
    prior = ajustar_bias_de_clase(L)
    assert np.allclose(np.exp(prior), [0.65, 0.25, 0.1])
    assert np.array_equal(logit_ajustado(L, prior, 0.0), L)
    assert logit_ajustado(L, prior, 1.0).argmax(axis=1).tolist() == [0, 1]


def test_gru_destilada_sin_objetivo_es_la_gru_de_siempre():
    X, y, persona = senas()
    config = ConfigGRU(oculta=8, epocas=2, geometria=True, apagar=0.15, coseno=True, reemplazo=0.8, abandono=0.5)
    P = ModeloGRU(config).ajustar(X, y, 3, persona=persona).probabilidades(X)
    Q = ModeloGRUDestilado(config).ajustar(X, y, 3, persona=persona).probabilidades(X)
    assert np.allclose(P, Q)


def test_tcn_aum_sin_reemplazo_ni_coseno_es_la_tcn_de_siempre():
    X, y, persona = senas()
    base = dict(oculta=8, epocas=2, swa_desde=1)
    P = ModeloTCN(ConfigTCN(**base)).ajustar(X, y, 3).probabilidades(X)
    Q = ModeloTCNAum(ConfigTCNAum(**base, reemplazo=0.0, coseno=False)).ajustar(X, y, 3, persona=persona)
    assert np.allclose(P, Q.probabilidades(X))


def test_validacion_anidada_no_usa_el_pliegue_que_corrige():
    """Si el pliegue p cambia, su τ elegido y su corrección no cambian."""
    rng = np.random.default_rng(0)
    pliegues = ["a", "b", "c", "d"]
    L = {p: rng.normal(size=(20, 5)) for p in pliegues}
    y = {p: rng.integers(0, 5, 20) for p in pliegues}
    _, taus = p10_seleccion.bias_anidado(L, y, pliegues)
    L2 = dict(L, a=rng.normal(size=(20, 5)) * 5)
    corregidos2, taus2 = p10_seleccion.bias_anidado(L2, y, pliegues)
    assert taus["a"] == taus2["a"]
    assert taus["a"] in p10_seleccion.TAUS
    assert corregidos2["a"].shape == (20, 5)


@pytest.mark.parametrize("nombre", ["mas_semillas", "tcn_aum", "gru_mascara"])
def test_recetas_reparten_un_tercio_por_bloque(nombre):
    pesos = p10_seleccion.recetas_de_miembros()[nombre]
    assert sum(w for _, _, w in pesos) == pytest.approx(1.0)
    assert sum(w for m, _, w in pesos if m == "tres_lineal") == pytest.approx(1 / 3)
