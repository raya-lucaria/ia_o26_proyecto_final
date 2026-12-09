"""P10 · Variantes de los miembros del ensamble de P9 (experimento, no la página).

- `ModeloTCNAum`: la TCN de P9 con la receta de entrenamiento que subió a las
  GRU (aumento por reemplazo y paso coseno).
- `ModeloGRUMascara`: la GRU de aumento de P9 más una máscara temporal: un
  tramo seguido de cuadros sin ninguna mano (como el «time masking» del 2.º
  lugar de la competencia GISLR de Kaggle; aquí se escribe desde cero).
- `ModeloGRUDestilado`: la misma GRU entrenada contra etiquetas suaves (las
  probabilidades del ensamble maestro mezcladas con el one-hot). Con softmax y
  entropía cruzada el error de la salida sigue siendo ŷ − y aunque y no sea
  one-hot, así que recurrente.gradiente sirve sin cambios.
- `ajustar_bias_de_clase` / `logit_ajustado`: corrección del sesgo por clase
  (logit adjustment) con la probabilidad media que el ensamble da a cada clase.
"""

from dataclasses import dataclass

import numpy as np

from redneuronal import convolucional, recurrente

from ..aumento import aumentar, candidatos_misma_glosa, reemplazar
from ..modelos import ConfigGRU, ConfigTCN, Estandar, ModeloGRU, ModeloTCN, paso_coseno, softmax_filas
from ..secuencias import POR_MANO


def enmascarar_tiempo(X, rng, prob, largo_maximo):
    """Con probabilidad `prob`, cada seña pierde las dos manos (presencia 0) en
    un tramo seguido de 1 a `largo_maximo` cuadros. Devuelve una copia."""
    X = X.copy()
    T = X.shape[1]
    for i in np.flatnonzero(rng.random(len(X)) < prob):
        largo = rng.integers(1, largo_maximo + 1)
        inicio = rng.integers(0, T - largo + 1)
        X[i, inicio:inicio + largo, :2 * POR_MANO] = 0
    return X


@dataclass
class ConfigTCNAum(ConfigTCN):
    reemplazo: float = 0.8
    coseno: bool = True
    eta_final: float = 0.02


class ModeloTCNAum(ModeloTCN):
    def ajustar(self, X, y, K, al_terminar_epoca=None, persona=None):
        c = self.config
        self.estandar = Estandar.ajustar(self.entrada(X))
        p = convolucional.tcn_inicial(self.estandar.media.size, c.oculta, K, c.semilla)
        rng = np.random.default_rng(c.semilla)
        opt = recurrente.Adam(eta=c.eta)
        Y = np.eye(K)[:, y]
        candidatos = candidatos_misma_glosa(y, persona) if c.reemplazo else None
        promedio, n_promedio = None, 0
        for epoca in range(c.epocas):
            if c.coseno:
                opt.eta = paso_coseno(c, epoca)
            Xa = reemplazar(X, candidatos, rng, c.reemplazo) if candidatos is not None else X
            Xe = np.transpose(self.estandar(self.entrada(aumentar(Xa, rng, c.apagar))), (1, 2, 0))
            orden = rng.permutation(len(y))
            for i in range(0, len(y), c.lote):
                idx = orden[i:i + c.lote]
                mascara = (rng.random((2 * c.oculta, len(idx))) >= c.abandono) / (1 - c.abandono)
                _, g = convolucional.gradiente(p, Xe[:, :, idx], Y[:, idx], c.mu, mascara)
                opt.paso(p, g)
            if 0 <= c.swa_desde <= epoca:
                n_promedio += 1
                promedio = {k: v.copy() for k, v in p.items()} if promedio is None else {
                    k: promedio[k] + (p[k] - promedio[k]) / n_promedio for k in p}
        self.p = promedio if promedio is not None else p
        return self


@dataclass
class ConfigGRUMascara(ConfigGRU):
    mascara: float = 0.5
    largo_mascara: int = 4  # un cuarto de los 16 cuadros


class ModeloGRUMascara(ModeloGRU):
    def _aumentar(self, X, rng, candidatos):
        c = self.config
        return enmascarar_tiempo(super()._aumentar(X, rng, candidatos), rng, c.mascara, c.largo_mascara)


class ModeloGRUDestilado(ModeloGRU):
    """`ajustar` recibe `objetivo` (n, K): la etiqueta suave de cada seña."""

    def ajustar(self, X, y, K, al_terminar_epoca=None, persona=None, objetivo=None):
        c = self.config
        Y = (np.eye(K)[y] if objetivo is None else objetivo).T
        self.estandar = Estandar.ajustar(self.entrada(X))
        rng = np.random.default_rng(c.semilla)
        red = recurrente.gru_inicial(self.estandar.media.size, c.oculta, K, c.semilla)
        opt = recurrente.Adam(eta=c.eta)
        candidatos = candidatos_misma_glosa(y, persona) if c.reemplazo else None
        for epoca in range(c.epocas):
            if c.coseno:
                opt.eta = paso_coseno(c, epoca)
            # El reemplazo mezcla señas de la misma glosa: la seña conserva su etiqueta suave.
            Xe = self.entrada(self._aumentar(X, rng, candidatos) if c.aumentar else X)
            Xe = np.transpose(self.estandar(Xe), (1, 2, 0))
            orden = rng.permutation(len(y))
            for i in range(0, len(y), c.lote):
                idx = orden[i:i + c.lote]
                mascara = None
                if c.abandono:
                    mascara = (rng.random((2 * c.oculta, len(idx))) >= c.abandono) / (1 - c.abandono)
                _, g = recurrente.gradiente(red, Xe[:, :, idx], Y[:, idx], c.mu, mascara)
                opt.paso(red.p, g)
        self.red = red
        return self


def etiquetas_suaves(logits_maestro, y, alfa, temperatura):
    """α·one-hot + (1 − α)·softmax(logits / T): lo que aprende el estudiante."""
    K = logits_maestro.shape[1]
    return alfa * np.eye(K)[y] + (1 - alfa) * softmax_filas(logits_maestro / temperatura)


def ajustar_bias_de_clase(logits):
    """log de la probabilidad media que el ensamble da a cada clase en señas de
    validación (sin mirar etiquetas). Restarla, multiplicada por τ, castiga las
    clases que el ensamble propone de más."""
    return np.log(softmax_filas(logits).mean(axis=0))


def logit_ajustado(logits, log_prior, tau):
    return logits - tau * log_prior
