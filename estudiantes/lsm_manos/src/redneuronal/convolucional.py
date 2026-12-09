"""Red convolucional temporal (TCN) para secuencias, escrita desde cero (extensión del curso).

Misma convención que recurrente.py: X de forma T × d × m (tiempo, columnas,
observaciones). En vez de leer la seña un momento a la vez como la GRU, cada
capa mira una ventana de tres momentos alrededor de t, separados por la
dilatación `dil`:

    A_l[t] = W_l0 H_{l−1}[t − dil] + W_l1 H_{l−1}[t] + W_l2 H_{l−1}[t + dil] + b_l
    H_l = ReLU(A_l)            en la primera capa (H_0 = X)
    H_l = H_{l−1} + ReLU(A_l)  en las demás (conexión residual)

con ceros fuera de la seña. Con dilataciones 1, 2 y 4 la última capa ve 15
momentos (casi toda la seña de T = 16). La salida es como la de la GRU:

    r = [media_t H_L[t]; max_t H_L[t]],   ŷ = softmax(V r + c)

así que una TCN entra a la capa softmax única del ensamble igual que una GRU.
El máximo deja pasar el gradiente solo por el momento que lo alcanzó.
`mascara` es el abandono (dropout invertido) de r al entrenar, como en
recurrente.gradiente. Prueba de diferencias finitas: tests/test_convolucional.py.
"""

import numpy as np

DILATACIONES = (1, 2, 4)


def _softmax(S):
    S = S - S.max(axis=0, keepdims=True)
    E = np.exp(S)
    return E / E.sum(axis=0, keepdims=True)


def desplazar(X, o):
    """Y[t] = X[t + o], con ceros fuera de la secuencia."""
    Y = np.zeros_like(X)
    T = X.shape[0]
    if o >= 0:
        Y[:T - o] = X[o:]
    else:
        Y[-o:] = X[:T + o]
    return Y


def tcn_inicial(d, n, K, semilla=0):
    """Pesos de He (varianza 2 / (3 · entradas), tres desplazamientos por núcleo);
    la capa de salida V con escala √(1/R) como en la GRU."""
    rng = np.random.default_rng(semilla)
    p = {}
    for i, _ in enumerate(DILATACIONES):
        entradas = d if i == 0 else n
        p.update({f"c{i}.W{j}": rng.standard_normal((n, entradas)) * np.sqrt(2.0 / (3 * entradas)) for j in range(3)})
        p[f"c{i}.b"] = np.zeros(n)
    p["V"] = rng.standard_normal((K, 2 * n)) * np.sqrt(1.0 / (2 * n))
    p["c"] = np.zeros(K)
    return p


def _capa_adelante(p, i, X, dil):
    desplazadas = [desplazar(X, (j - 1) * dil) for j in range(3)]
    A = sum(p[f"c{i}.W{j}"] @ Xj for j, Xj in enumerate(desplazadas))
    return A + p[f"c{i}.b"][None, :, None], desplazadas


def _capa_atras(p, i, desplazadas, dA, dil, g):
    g[f"c{i}.b"] += dA.sum(axis=(0, 2))
    dX = 0
    for j, Xj in enumerate(desplazadas):
        g[f"c{i}.W{j}"] += np.tensordot(dA, Xj, axes=([0, 2], [0, 2]))
        dX = dX + desplazar(p[f"c{i}.W{j}"].T @ dA, -(j - 1) * dil)
    return dX


def resumen(p, X):
    """r (2n × m) y la caché para retropropagar."""
    caches, H = [], X
    for i, dil in enumerate(DILATACIONES):
        A, desplazadas = _capa_adelante(p, i, H, dil)
        S = np.maximum(A, 0)
        caches.append((A, desplazadas))
        H = S if i == 0 else H + S
    return np.vstack([H.mean(axis=0), H.max(axis=0)]), (caches, H.shape, H.argmax(axis=0))


def _resumen_atras(p, cache, d_r, g):
    caches, (T, n, m), arg = cache
    dH = np.repeat((d_r[:n] / T)[None], T, axis=0)
    np.add.at(dH, (arg, np.arange(n)[:, None], np.arange(m)[None, :]), d_r[n:])
    for i in range(len(DILATACIONES) - 1, -1, -1):
        A, desplazadas = caches[i]
        dX = _capa_atras(p, i, desplazadas, dH * (A > 0), DILATACIONES[i], g)
        dH = dX if i == 0 else dH + dX


def predecir(p, X):
    """Ŷ (K × m)."""
    return _softmax(p["V"] @ resumen(p, X)[0] + p["c"][:, None])


def gradiente(p, X, Y, mu=0.0, mascara=None):
    """Entropía cruzada media + μ Σ w² (solo pesos). Devuelve (pérdida, {nombre: ∇})."""
    r, cache = resumen(p, X)
    rm = r if mascara is None else r * mascara
    Y_gorro = _softmax(p["V"] @ rm + p["c"][:, None])
    m = X.shape[2]
    g = {k: np.zeros_like(v) for k, v in p.items()}
    delta = (Y_gorro - Y) / m
    g["V"] = delta @ rm.T
    g["c"] = delta.sum(axis=1)
    d_r = p["V"].T @ delta
    _resumen_atras(p, cache, d_r if mascara is None else d_r * mascara, g)
    perdida = float(-np.mean(np.sum(Y * np.log(np.clip(Y_gorro, 1e-300, None)), axis=0)))
    if mu:
        for k in p:
            if k.split(".")[-1][0] in "WV":
                perdida += mu * float(np.sum(p[k] ** 2))
                g[k] += 2 * mu * p[k]
    return perdida, g
