"""P17: el voto de la lineal. Las variantes solo vuelven a pesar los mismos miembros del ensamble."""

from functools import partial

import numpy as np

from lsm.palabras import modelos as M
from lsm.palabras.experimentos import p17_voto_lineal as p17


def test_actual_es_la_pagina_y_las_reglas_son_las_aprobadas():
    p17.comprobar_receta()
    assert np.allclose(p17.pesos("actual"), [w for _, w in M.MIEMBROS_PAGINA])
    assert p17.pesos("sin_lineal")[-1] == 0 and np.isclose(p17.pesos("mitad")[-1], 1 / 6)
    assert (p17.MEJORA, p17.CAIDA_MAXIMA_PERSONA, p17.P_MAXIMA, p17.TOLERANCIA_UAEMEX, p17.EMPATE) == \
        (0.02, 0.03, 0.025, 0.01, 0.005)


class _Fijo:
    """Miembro de juguete: P = softmax(Σ_t X_t · W) con X (n, T, D)."""

    def __init__(self, W):
        self.W = W

    def probabilidades(self, X):
        return M.softmax_filas(X.sum(axis=1) @ self.W)


def test_recombinar_las_salidas_por_miembro_es_el_modelo_de_la_pagina():
    rng = np.random.default_rng(0)
    n, E, D, K = 5, 3, 4, 6
    X = rng.normal(size=(n, E, 2, D))  # (señas, extracciones, cuadros, columnas)
    miembros = [_Fijo(rng.normal(size=(D, K))) for _ in range(3)]
    w = [0.5, 0.3, 0.2]
    ensamble = M.ModeloEnsamble([(partial(_Fijo, None), wi) for wi in w])
    ensamble.modelos = miembros
    pagina = M.ModeloExtracciones(None)
    pagina.modelo = ensamble
    logps = [p17.log_p(m, X) for m in miembros]
    assert np.allclose(p17.recombinar(logps, w), pagina.probabilidades(X), atol=1e-6)


def test_un_miembro_con_peso_cero_no_entra():
    a, b = np.log(np.array([[0.7, 0.3]])), np.array([[-np.inf, 0.0]])
    assert np.allclose(p17.recombinar([a, b], [1.0, 0.0]), [[0.7, 0.3]])


def test_las_cuatro_reglas():
    actual = {f"q{i}": 0.5 for i in range(7)}
    mejor = {q: 0.53 for q in actual}
    assert p17.aplicar_reglas(actual, mejor, 0.01, 0.80, 0.795)["pasa"]
    assert not p17.aplicar_reglas(actual, {q: 0.51 for q in actual}, 0.01, 0.8, 0.8)["reglas"]["1_promedio_de_7_sube_al_menos_0.02"]
    una_baja = {**mejor, "q0": 0.46}
    r = p17.aplicar_reglas(actual, una_baja, 0.01, 0.8, 0.8)
    assert not r["pasa"] and not r["reglas"]["2_ninguna_persona_baja_mas_de_0.03"]
    assert not p17.aplicar_reglas(actual, mejor, 0.03, 0.8, 0.8)["pasa"]
    assert not p17.aplicar_reglas(actual, mejor, 0.01, 0.80, 0.789)["pasa"]


def test_elegir():
    assert p17.elegir([], {}) == "actual"
    assert p17.elegir(["mitad"], {"mitad": 0.5}) == "mitad"
    assert p17.elegir(["sin_lineal", "mitad"], {"sin_lineal": 0.500, "mitad": 0.504}) == "sin_lineal"
    assert p17.elegir(["sin_lineal", "mitad"], {"sin_lineal": 0.50, "mitad": 0.52}) == "mitad"
