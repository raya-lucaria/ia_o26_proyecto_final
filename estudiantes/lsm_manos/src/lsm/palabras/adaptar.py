"""Adaptación de la capa de salida a una persona: solo se reentrenan V y c.

Las redes de adentro quedan fijas; con su resumen fijo, reentrenar V y c es una
regresión logística multinomial (convexa). Mismos valores que en las letras (E8):
lote completo, η = 0.05, 100 pasos, sin castigo.

- `adaptar_salida_pagina`: lo que hace la página (web/adaptar.js). El modelo es el
  ensamble de palabras.json (GRU, TCN y cabeza lineal con UNA capa de salida sobre sus
  resúmenes puestos uno tras otro) y cada seña entra con sus extracciones promediadas.
- `adaptar_salida`: una sola GRU, como era la página antes del ensamble de P8.
"""

import numpy as np

from redneuronal.recurrente import adelante

from ..adaptar import ETA, PASOS
from .pagina import descompactar


def resumenes(modelo, X):
    """[h_T; h̄] de cada seña: (2n, m)."""
    Xe = np.transpose(modelo.estandar(X), (1, 2, 0))
    return adelante(modelo.red, Xe)[1][5]


def adaptar_salida(modelo, X, y, eta=ETA, pasos=PASOS):
    """Devuelve una copia del modelo con V y c reentrenados en (X, y)."""
    R = resumenes(modelo, X)
    red = modelo.red.copia()
    V, c = red.p["V"], red.p["c"]
    Y = np.eye(red.K)[:, y]
    m = len(y)
    for _ in range(pasos):
        Z = V @ R + c[:, None]
        Z -= Z.max(axis=0)
        P = np.exp(Z) / np.exp(Z).sum(axis=0)
        delta = (P - Y) / m  # softmax con entropía cruzada: ŷ − y
        V -= eta * delta @ R.T
        c -= eta * delta.sum(axis=1)
    nuevo = type(modelo)(modelo.config)
    nuevo.red, nuevo.estandar = red, modelo.estandar
    return nuevo


def adaptar_salida_pagina(modelo, R, y, eta=ETA, pasos=PASOS):
    """Como adaptarSalida en web/adaptar.js. modelo: palabras.json (compacto o no);
    R: (m, D) resúmenes de las señas de la persona (`pagina.resumen`); y: (m,) índices
    de sus glosas. Devuelve una copia del modelo con V y c nuevos; lo demás no cambia.

    La página no divide entre la temperatura al adaptar, así que aquí tampoco."""
    nuevo = descompactar(modelo)
    V, c = nuevo["params"]["V"].copy(), nuevo["params"]["c"].copy()
    R, y = np.asarray(R, dtype=float), np.asarray(y)
    m = len(y)
    if m:
        Y = np.eye(len(c))[y]
        for _ in range(pasos):
            Z = R @ V.T + c
            Z -= Z.max(axis=1, keepdims=True)
            P = np.exp(Z) / np.exp(Z).sum(axis=1, keepdims=True)
            delta = (P - Y) / m  # softmax con entropía cruzada: ŷ − y
            V -= eta * delta.T @ R
            c -= eta * delta.sum(axis=0)
    nuevo["params"] = {**nuevo["params"], "V": V, "c": c}
    return nuevo
