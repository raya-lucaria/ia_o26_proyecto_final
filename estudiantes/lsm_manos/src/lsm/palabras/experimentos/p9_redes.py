"""P9 · Redes nuevas para palabras, desde cero en NumPy (experimento, no la página).

Misma convención que redneuronal/recurrente.py: X de forma T × d × m
(tiempo, columnas, observaciones). Todas terminan igual que la GRU de la
página, ŷ = softmax(V r + c), con r un resumen de la secuencia: así cualquiera
entra como un miembro más de la capa softmax única del ensamble
(modelos.combinar) y la página la podría correr con poco código nuevo.

Arquitecturas (`ARQUITECTURAS`):
- "gru": una GRU, r = [h_T; h̄]. Es la de recurrente.py reescrita como capa con
  retropropagación separada (sirve para comprobar que la capa es la misma).
- "bigru": dos GRU entrenadas juntas, una lee la seña hacia adelante y otra al
  revés; r = [h→_T; h̄→; h←_T; h̄←]. Para la página son dos GRU de las que ya
  corre (una con invertir) que comparten la capa de salida.
- "gru2": dos GRU apiladas (la segunda lee los estados de la primera).
- "tcn": convolución temporal no causal (núcleo 3, dilataciones 1, 2, 4 con
  conexiones residuales y ReLU); r = [media en t; máximo en t].
- "tcn_mitades": la misma TCN, y además la media de cada mitad de la seña en r
  (como los tramos de la cabeza lineal: dice qué pasa primero y qué después).
- "densa": red densa de dos capas ReLU (la segunda residual) sobre un vector
  por seña (T = 1; el modelo le pasa el resumen temporal de la cabeza lineal);
  r = la salida de la segunda capa.

Las pruebas de gradientes por diferencias finitas están en tests/test_p9_redes.py.
"""

import numpy as np

from redneuronal.convolucional import desplazar
from redneuronal.recurrente import sigma

COMPUERTAS = ("z", "r", "h")
DILATACIONES = (1, 2, 4)


def softmax_columnas(S):
    S = S - S.max(axis=0, keepdims=True)
    E = np.exp(S)
    return E / E.sum(axis=0, keepdims=True)


# ---------------------------------------------------------------- GRU como capa

def gru_capa_inicial(rng, d, n, prefijo):
    p = {}
    for g in COMPUERTAS:
        p[f"{prefijo}W_{g}"] = rng.standard_normal((n, d)) * np.sqrt(1.0 / d)
        p[f"{prefijo}U_{g}"] = np.linalg.qr(rng.standard_normal((n, n)))[0]
        p[f"{prefijo}b_{g}"] = np.zeros(n)
    p[f"{prefijo}b_z"][:] = -1.0
    return p


def gru_adelante(p, prefijo, X):
    """X: T × d × m → H: (T+1) × n × m con H[0] = 0, y la caché."""
    W = {g: p[f"{prefijo}W_{g}"] for g in COMPUERTAS}
    U = {g: p[f"{prefijo}U_{g}"] for g in COMPUERTAS}
    b = {g: p[f"{prefijo}b_{g}"][:, None] for g in COMPUERTAS}
    T, _, m = X.shape
    n = U["z"].shape[0]
    H = np.zeros((T + 1, n, m))
    Z, R, C = (np.zeros((T, n, m)) for _ in range(3))
    for t in range(T):
        h = H[t]
        Z[t] = sigma(W["z"] @ X[t] + U["z"] @ h + b["z"])
        R[t] = sigma(W["r"] @ X[t] + U["r"] @ h + b["r"])
        C[t] = np.tanh(W["h"] @ X[t] + U["h"] @ (R[t] * h) + b["h"])
        H[t + 1] = (1 - Z[t]) * h + Z[t] * C[t]
    return H, (X, H, Z, R, C)


def gru_atras(p, prefijo, cache, dH, g):
    """dH: T × n × m, gradiente respecto a h_1..h_T. Suma los gradientes de los
    parámetros en g y devuelve dX (T × d × m)."""
    X, H, Z, R, C = cache
    T = X.shape[0]
    dX = np.zeros_like(X)
    dh = np.zeros_like(H[0])
    for t in range(T - 1, -1, -1):
        dh = dh + dH[t]
        h_prev = H[t]
        dz = dh * (C[t] - h_prev)
        dac = dh * Z[t] * (1 - C[t] ** 2)
        dh_prev = dh * (1 - Z[t])
        g[f"{prefijo}W_h"] += dac @ X[t].T
        g[f"{prefijo}U_h"] += dac @ (R[t] * h_prev).T
        g[f"{prefijo}b_h"] += dac.sum(axis=1)
        d_rh = p[f"{prefijo}U_h"].T @ dac
        dh_prev += d_rh * R[t]
        dX[t] = p[f"{prefijo}W_h"].T @ dac
        for nombre, da in (("z", dz * Z[t] * (1 - Z[t])), ("r", d_rh * h_prev * R[t] * (1 - R[t]))):
            g[f"{prefijo}W_{nombre}"] += da @ X[t].T
            g[f"{prefijo}U_{nombre}"] += da @ h_prev.T
            g[f"{prefijo}b_{nombre}"] += da.sum(axis=1)
            dh_prev += p[f"{prefijo}U_{nombre}"].T @ da
            dX[t] += p[f"{prefijo}W_{nombre}"].T @ da
        dh = dh_prev
    return dX


def resumen_gru(H):
    """[h_T; h̄] de H ((T+1) × n × m)."""
    return np.vstack([H[-1], H[1:].mean(axis=0)])


def resumen_gru_atras(d_r, T):
    """Del gradiente de [h_T; h̄] al de h_1..h_T."""
    n = d_r.shape[0] // 2
    dH = np.repeat((d_r[n:] / T)[None], T, axis=0)
    dH[-1] += d_r[:n]
    return dH


# ---------------------------------------------------------------- convolución temporal

def conv_inicial(rng, d, c, prefijo):
    """He: varianza 2 / (3 d), tres desplazamientos por núcleo."""
    p = {f"{prefijo}W{j}": rng.standard_normal((c, d)) * np.sqrt(2.0 / (3 * d)) for j in range(3)}
    p[f"{prefijo}b"] = np.zeros(c)
    return p


def conv_adelante(p, prefijo, X, dil):
    """Pre-activación A[t] = Σ_j W_j X[t + (j−1)·dil] + b."""
    desplazadas = [desplazar(X, (j - 1) * dil) for j in range(3)]
    A = sum(p[f"{prefijo}W{j}"] @ Xj for j, Xj in enumerate(desplazadas))
    return A + p[f"{prefijo}b"][None, :, None], desplazadas


def conv_atras(p, prefijo, desplazadas, dA, dil, g):
    g[f"{prefijo}b"] += dA.sum(axis=(0, 2))
    dX = 0
    for j, Xj in enumerate(desplazadas):
        g[f"{prefijo}W{j}"] += np.tensordot(dA, Xj, axes=([0, 2], [0, 2]))
        dX = dX + desplazar(p[f"{prefijo}W{j}"].T @ dA, -(j - 1) * dil)
    return dX


# ---------------------------------------------------------------- redes completas

def red_inicial(arquitectura, d, n, K, semilla=0):
    rng = np.random.default_rng(semilla)
    if arquitectura == "gru":
        p, r = gru_capa_inicial(rng, d, n, "a."), 2 * n
    elif arquitectura == "bigru":
        p, r = {**gru_capa_inicial(rng, d, n, "a."), **gru_capa_inicial(rng, d, n, "b.")}, 4 * n
    elif arquitectura == "gru2":
        p, r = {**gru_capa_inicial(rng, d, n, "a."), **gru_capa_inicial(rng, n, n, "b.")}, 2 * n
    elif arquitectura in ("tcn", "tcn_mitades"):
        p = {}
        for i, _ in enumerate(DILATACIONES):
            p.update(conv_inicial(rng, d if i == 0 else n, n, f"c{i}."))
        r = 2 * n if arquitectura == "tcn" else 4 * n
    elif arquitectura == "densa":
        p = {"d0.W": rng.standard_normal((n, d)) * np.sqrt(2.0 / d), "d0.b": np.zeros(n),
             "d1.W": rng.standard_normal((n, n)) * np.sqrt(2.0 / n), "d1.b": np.zeros(n)}
        r = n
    else:
        raise ValueError(arquitectura)
    p["V"] = rng.standard_normal((K, r)) * np.sqrt(1.0 / r)
    p["c"] = np.zeros(K)
    return p


def resumen_adelante(p, X, arquitectura):
    """r (R × m) y la caché para retropropagar."""
    if arquitectura == "gru":
        H, ca = gru_adelante(p, "a.", X)
        return resumen_gru(H), (ca,)
    if arquitectura == "bigru":
        Ha, ca = gru_adelante(p, "a.", X)
        Hb, cb = gru_adelante(p, "b.", X[::-1])
        return np.vstack([resumen_gru(Ha), resumen_gru(Hb)]), (ca, cb)
    if arquitectura == "gru2":
        Ha, ca = gru_adelante(p, "a.", X)
        Hb, cb = gru_adelante(p, "b.", Ha[1:])
        return resumen_gru(Hb), (ca, cb)
    if arquitectura == "densa":
        A0 = p["d0.W"] @ X[0] + p["d0.b"][:, None]
        H0 = np.maximum(A0, 0)
        A1 = p["d1.W"] @ H0 + p["d1.b"][:, None]
        return H0 + np.maximum(A1, 0), (X, A0, H0, A1)
    caches, Hl = [], X
    for i, dil in enumerate(DILATACIONES):
        A, desplazadas = conv_adelante(p, f"c{i}.", Hl, dil)
        S = np.maximum(A, 0)
        caches.append((A, desplazadas))
        Hl = S if i == 0 else Hl + S
    arg = Hl.argmax(axis=0)
    r = [Hl.mean(axis=0), Hl.max(axis=0)]
    if arquitectura == "tcn_mitades":
        mitad = Hl.shape[0] // 2
        r += [Hl[:mitad].mean(axis=0), Hl[mitad:].mean(axis=0)]
    return np.vstack(r), (caches, Hl.shape, arg)


def resumen_atras(p, cache, d_r, arquitectura, g):
    if arquitectura in ("gru", "bigru", "gru2"):
        ca = cache[0]
        T = ca[0].shape[0]
    if arquitectura == "gru":
        gru_atras(p, "a.", ca, resumen_gru_atras(d_r, T), g)
    elif arquitectura == "bigru":
        n2 = d_r.shape[0] // 2
        gru_atras(p, "a.", ca, resumen_gru_atras(d_r[:n2], T), g)
        gru_atras(p, "b.", cache[1], resumen_gru_atras(d_r[n2:], T), g)
    elif arquitectura == "gru2":
        dHa = gru_atras(p, "b.", cache[1], resumen_gru_atras(d_r, T), g)
        gru_atras(p, "a.", ca, dHa, g)
    elif arquitectura == "densa":
        X, A0, H0, A1 = cache
        dA1 = d_r * (A1 > 0)
        g["d1.W"] += dA1 @ H0.T
        g["d1.b"] += dA1.sum(axis=1)
        dA0 = (d_r + p["d1.W"].T @ dA1) * (A0 > 0)
        g["d0.W"] += dA0 @ X[0].T
        g["d0.b"] += dA0.sum(axis=1)
    else:
        caches, forma, arg = cache
        T, n, m = forma
        dH = np.repeat((d_r[:n] / T)[None], T, axis=0)
        np.add.at(dH, (arg, np.arange(n)[:, None], np.arange(m)[None, :]), d_r[n:2 * n])
        if arquitectura == "tcn_mitades":
            mitad = T // 2
            dH[:mitad] += d_r[2 * n:3 * n] / mitad
            dH[mitad:] += d_r[3 * n:] / (T - mitad)
        for i in range(len(DILATACIONES) - 1, -1, -1):
            A, desplazadas = caches[i]
            dA = dH * (A > 0)
            dX = conv_atras(p, f"c{i}.", desplazadas, dA, DILATACIONES[i], g)
            dH = dX if i == 0 else dH + dX


def adelante(p, X, arquitectura, mascara=None):
    """Ŷ (K × m). `mascara` (R × m) es el abandono (dropout) del resumen al entrenar."""
    r, cache = resumen_adelante(p, X, arquitectura)
    rm = r if mascara is None else r * mascara
    return softmax_columnas(p["V"] @ rm + p["c"][:, None]), (rm, cache)


def predecir(p, X, arquitectura):
    return adelante(p, X, arquitectura)[0]


def resumen(p, X, arquitectura):
    return resumen_adelante(p, X, arquitectura)[0]


def es_peso(nombre):
    return nombre.split(".")[-1][0] in "WUV"


def gradiente(p, X, Y, arquitectura, mu=0.0, mascara=None):
    """Entropía cruzada media + μ Σ w² (solo pesos). Devuelve (pérdida, {nombre: ∇})."""
    Y_gorro, (rm, cache) = adelante(p, X, arquitectura, mascara)
    m = X.shape[2]
    g = {k: np.zeros_like(v) for k, v in p.items()}
    delta = (Y_gorro - Y) / m
    g["V"] = delta @ rm.T
    g["c"] = delta.sum(axis=1)
    d_r = p["V"].T @ delta
    if mascara is not None:
        d_r = d_r * mascara
    resumen_atras(p, cache, d_r, arquitectura, g)
    perdida = float(-np.mean(np.sum(Y * np.log(np.clip(Y_gorro, 1e-300, None)), axis=0)))
    if mu:
        for k in p:
            if es_peso(k):
                perdida += mu * float(np.sum(p[k] ** 2))
                g[k] += 2 * mu * p[k]
    return perdida, g


ARQUITECTURAS = ("gru", "bigru", "gru2", "tcn", "tcn_mitades", "densa")
