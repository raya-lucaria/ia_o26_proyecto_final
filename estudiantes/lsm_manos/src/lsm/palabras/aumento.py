"""Aumento de datos para secuencias: variaciones que una persona nueva o
una cámara distinta producirían sin cambiar la seña.

- Tiempo: unos hacen la seña más rápido al inicio o al final, así que se
  deforma el eje del tiempo con una curva monótona al azar.
- Posición: el cuerpo de otra persona, o la cámara a otra altura, mueve y
  escala la muñeca en el marco de los hombros (±10 %).
- Forma: un giro pequeño de la mano en el plano de la imagen (±10°) más un
  ruido chico en cada punto, como el error de MediaPipe.
- Cuadros perdidos (opcional, `apagar`): cada mano desaparece de cada cuadro
  con esa probabilidad, como cuando MediaPipe no la ve (en UAEMex no ve
  ninguna mano en el 15 % de los cuadros; ver P7 y P8).

- Cortes corridos (opcional, `corrimiento`, N7): en vivo la página corta cada
  seña sola y a veces empieza o termina uno o dos cuadros antes o después que
  el corte a mano del dataset (resultados/simulacion_vivo.json). El inicio y
  el fin se corren cada uno una fracción al azar del largo de la seña.

- Tapar la forma (opcional, N15, `tapar`): con esa probabilidad, una seña pierde la forma y la
  orientación de sus manos (los 60 puntos de cada mano visible pasan a ser la mano media del
  lote). En esas señas la red solo puede atinar con el lugar y el movimiento.

- Reemplazo (opcional, P9): con probabilidad `prob` una seña toma, de otra
  seña de la misma glosa hecha por otra persona, la mano no dominante o
  todo lo que sigue de un corte al azar. Combina personas sin salirse de la
  glosa: más variedad que la que hay en ~8 ejemplos por glosa.

`intensidad` multiplica los rangos de tiempo, posición y giro (1 = los de
arriba; P8 probó 2, como los aumentos más fuertes de los ganadores de GISLR).

Una mano ausente (presencia 0) se queda en ceros.
"""

import numpy as np

from .secuencias import POR_MANO

GIRO_MAXIMO = np.deg2rad(10)


def deformar_tiempo(X, rng, intensidad=1.0):
    """t' = t + a·sen(πt): los extremos quedan fijos y el medio se adelanta o atrasa.
    Interpolación lineal de todas las columnas a la vez."""
    T = X.shape[0]
    t = np.linspace(0, 1, T)
    nuevo = np.clip(t + rng.uniform(-0.15 * intensidad, 0.15 * intensidad) * np.sin(np.pi * t), 0, 1) * (T - 1)
    i = np.minimum(nuevo.astype(int), T - 2)
    f = (nuevo - i)[:, None]
    return X[i] * (1 - f) + X[i + 1] * f


def recortar(X, inicio, fin):
    """Corre el inicio y el fin de una seña (T, D), en fracciones de su largo.

    inicio < 0: empieza antes (se repite el primer cuadro, el reposo, como en la
    página); inicio > 0: empieza tarde (se pierde ese pedazo). Igual con fin:
    fin > 0 termina después y fin < 0 termina antes. Se vuelve a muestrear a T
    cuadros por interpolación lineal, como secuencias.remuestrear."""
    T = X.shape[0]
    nuevo = np.clip(np.linspace(inicio, 1 + fin, T), 0, 1) * (T - 1)
    i = np.minimum(nuevo.astype(int), T - 2)
    f = (nuevo - i)[:, None]
    return X[i] * (1 - f) + X[i + 1] * f


def correr_cortes(X, rng, maximo):
    """recortar con inicio y fin al azar, cada uno uniforme en [−maximo, maximo]."""
    inicio, fin = rng.uniform(-maximo, maximo, 2)
    return recortar(X, inicio, fin)


def apagar_cuadros(x, prob, rng):
    """Pone en ceros (con presencia 0) cada mano de cada cuadro con probabilidad `prob`."""
    for mano in range(2):
        b = mano * POR_MANO
        x[rng.random(len(x)) < prob, b:b + POR_MANO] = 0
    return x


def aumentar_una(x, rng, apagar=0.0, intensidad=1.0, corrimiento=0.0):
    k = intensidad
    if corrimiento:  # sin corrimiento no se pide ningún número al azar: lo demás queda igual que antes
        x = correr_cortes(x, rng, corrimiento)
    x = deformar_tiempo(x, rng, k)
    for mano in range(2):
        b = mano * POR_MANO
        presente = x[:, b + 62] > 0.5
        x[:, b:b + 2] = x[:, b:b + 2] * rng.uniform(1 - 0.1 * k, 1 + 0.1 * k) + rng.uniform(-0.1 * k, 0.1 * k, 2)
        forma = x[:, b + 2:b + 62].reshape(-1, 20, 3)
        a = rng.uniform(-GIRO_MAXIMO * k, GIRO_MAXIMO * k)
        c, s = np.cos(a), np.sin(a)
        xy = forma[..., :2] @ np.array([[c, s], [-s, c]])
        forma = np.concatenate([xy, forma[..., 2:]], axis=-1) + rng.normal(0, 0.02, forma.shape)
        x[:, b + 2:b + 62] = forma.reshape(-1, 60)
        x[~presente, b:b + POR_MANO] = 0
        x[presente, b + 62] = 1
    return apagar_cuadros(x, apagar, rng) if apagar else x


def tapar_forma(X, prob, rng):
    """X: (n, T, D). Copia en que cada seña, con probabilidad `prob`, tiene en cada cuadro con mano
    los 60 puntos de la mano media del lote (por mano). Al estandarizar quedan cerca de 0: «no sé
    qué forma tiene». La geometría, que se calcula de esos puntos, también queda la de la mano media."""
    X = X.copy()
    elegidas = rng.random(len(X)) < prob
    for b in (0, POR_MANO):
        presente = X[:, :, b + 62] > 0.5
        if presente.any():
            X[elegidas[:, None] & presente, b + 2:b + 62] = X[:, :, b + 2:b + 62][presente].mean(axis=0)
    return X


def aumentar(X, rng, apagar=0.0, intensidad=1.0, corrimiento=0.0, tapar=0.0):
    """X: (n, T, D). Devuelve una copia aumentada. Sin `tapar` no toca el generador de más: da lo
    mismo que antes de N15."""
    X = np.stack([aumentar_una(x.copy(), rng, apagar, intensidad, corrimiento) for x in X])
    return tapar_forma(X, tapar, rng) if tapar else X


def candidatos_misma_glosa(y, persona):
    """Para cada seña, los índices de las señas de la misma glosa hechas por otra persona."""
    return [np.flatnonzero((y == y[i]) & (persona != persona[i])) for i in range(len(y))]


def reemplazar(X, candidatos, rng, prob):
    """Aumento por reemplazo: con probabilidad `prob`, cada seña toma de otra de
    `candidatos` (elegida al azar), con probabilidad 1/2 cada cosa, el bloque
    completo de la mano no dominante o todo desde un corte t ∈ [T/4, 3T/4]."""
    X = X.copy()
    T = X.shape[1]
    for i in np.flatnonzero(rng.random(len(X)) < prob):
        if len(candidatos[i]) == 0:
            continue
        j = rng.choice(candidatos[i])
        if rng.integers(2) == 0:  # solo la mano: las columnas extra (la nariz de N15) son de la persona
            X[i, :, POR_MANO:2 * POR_MANO] = X[j, :, POR_MANO:2 * POR_MANO]
        else:
            corte = rng.integers(T // 4, 3 * T // 4 + 1)
            X[i, corte:] = X[j, corte:]
    return X
