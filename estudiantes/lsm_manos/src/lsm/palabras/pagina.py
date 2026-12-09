"""El modelo de palabras.json tal como lo lee la página: formato compacto y pase hacia adelante.

Formato compacto (`"pesos": "float16"`, ver docs/FORMATOS.md): cada matriz de `params`
(las W y U de las GRU, las de las TCN y la V de salida) se guarda en base64 como
float16 little-endian, fila tras fila. Los vectores (sesgos, medias, desviaciones) se
quedan como listas: son pocos números y la estandarización es sensible a ellos.
web/gru.js (`descompactar`) lo decodifica a los mismos números exactos.
resultados/compresion_modelo.json compara este formato con int8 por fila.

`probabilidades` corre el JSON con NumPy y las mismas ecuaciones que web/gru.js: sirve
para medir qué cambia al compactar sin tener que reentrenar el ensamble.
"""

import base64

import numpy as np

from .modelos import resumen_temporal
from .secuencias import con_geometria

FORMATO = "float16"
DILATACIONES = (1, 2, 4)
MITAD = np.dtype("<f2")


def compactar_matriz(M):
    M = np.asarray(M, dtype=float)
    if np.abs(M).max() > np.finfo(MITAD).max:
        raise ValueError("un peso no cabe en float16")
    return {"forma": list(M.shape), "float16": base64.b64encode(M.astype(MITAD).tobytes()).decode()}


def descompactar_matriz(m):
    return np.frombuffer(base64.b64decode(m["float16"]), dtype=MITAD).reshape(m["forma"]).astype(float)


def es_matriz(v):
    return (isinstance(v, list) and len(v) > 0 and isinstance(v[0], list)) or getattr(v, "ndim", 0) == 2


def con_params(modelo, transformar):
    """Copia del modelo con transformar(v) en cada valor de los `params` (salida, GRU y TCN)."""
    def red(r):
        return {**r, "params": {k: transformar(v) for k, v in r["params"].items()}}
    return {**red(modelo), "grus": [red(r) for r in modelo["grus"]], "tcns": [red(r) for r in modelo.get("tcns", [])]}


def compactar(modelo):
    """palabras.json con listas → el mismo modelo en formato compacto."""
    if modelo.get("pesos") == FORMATO:
        return modelo
    return {**con_params(modelo, lambda v: compactar_matriz(v) if es_matriz(v) else v), "pesos": FORMATO}


def descompactar(modelo):
    """El modelo con todos los params como arreglos de NumPy, venga compacto o no."""
    formato = modelo.get("pesos", "listas")
    if formato not in ("listas", FORMATO):
        raise ValueError(f"formato de pesos desconocido: {formato}")
    nuevo = con_params(modelo, lambda v: descompactar_matriz(v) if isinstance(v, dict) else np.asarray(v, dtype=float))
    nuevo.pop("pesos", None)
    return nuevo


def _sigma(x):
    return 0.5 * (1 + np.tanh(0.5 * x))


def _estandarizar(X, estandar):
    return (X - np.asarray(estandar["media"])) / np.asarray(estandar["desv"])


def _resumen_gru(p, X):
    """(n, T, d) → (n, 2·oculta): [h_T; h̄], como estadosGRU en web/gru.js."""
    h = np.zeros((X.shape[0], p["U_z"].shape[0]))
    suma = np.zeros_like(h)
    for t in range(X.shape[1]):
        x = X[:, t]
        z = _sigma(x @ p["W_z"].T + p["b_z"] + h @ p["U_z"].T)
        r = _sigma(x @ p["W_r"].T + p["b_r"] + h @ p["U_r"].T)
        c = np.tanh(x @ p["W_h"].T + p["b_h"] + (r * h) @ p["U_h"].T)
        h = (1 - z) * h + z * c
        suma += h
    return np.hstack([h, suma / X.shape[1]])


def _resumen_tcn(p, X):
    """(n, T, d) → (n, 2·oculta): [media; máximo] de la última capa, como resumenTCN en web/gru.js."""
    H, T = X, X.shape[1]
    for i, dil in enumerate(DILATACIONES):
        A = np.broadcast_to(p[f"c{i}.b"], (X.shape[0], T, p[f"c{i}.b"].shape[0])).copy()
        for j in range(3):
            corrimiento = (j - 1) * dil
            a, b = max(0, -corrimiento), min(T, T - corrimiento)
            if a < b:
                A[:, a:b] += H[:, a + corrimiento:b + corrimiento] @ p[f"c{i}.W{j}"].T
        S = np.maximum(A, 0)
        H = S if i == 0 else H + S
    return np.hstack([H.mean(axis=1), H.max(axis=1)])


def _resumen(modelo, X):
    """(n, T, D) → (n, R): la entrada de la capa de salida (resumenDe en web/gru.js)."""
    Xg = con_geometria(X)

    def entrada(red):
        x = Xg if red["geometria"] else X
        return _estandarizar(x[:, ::-1] if red["invertir"] else x, red["estandar"])

    partes = [_resumen_gru(g["params"], entrada(g)) for g in modelo["grus"]]
    partes += [_resumen_tcn(t["params"], entrada(t)) for t in modelo["tcns"]]
    if modelo.get("lineal"):
        lineal = modelo["lineal"]
        F = resumen_temporal(Xg if lineal["geometria"] else X, lineal["tramos"])
        partes.append(_estandarizar(F, lineal["estandar"]))
    return np.hstack(partes)


def resumen(modelo, X):
    """modelo: palabras.json (compacto o no); X: (n, E, T, D), una x por extracción.
    Como adelanteExtracciones en web/gru.js, promedia los resúmenes de las E extracciones:
    es lo que lee la capa de salida y lo que adapta la página."""
    modelo = descompactar(modelo)
    return np.mean([_resumen(modelo, X[:, e]) for e in range(X.shape[1])], axis=0)


def logits(modelo, X):
    """Como `resumen`; devuelve V·resumen + c, sin dividir entre la temperatura."""
    p = descompactar(modelo)["params"]
    return resumen(modelo, X) @ p["V"].T + p["c"]


def probabilidades(modelo, X):
    z = logits(modelo, X) / modelo.get("temperatura", 1.0)
    e = np.exp(z - z.max(axis=1, keepdims=True))
    return e / e.sum(axis=1, keepdims=True)
