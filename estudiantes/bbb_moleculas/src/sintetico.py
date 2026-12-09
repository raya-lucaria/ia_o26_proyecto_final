"""Genera un sandbox sintético completo en `sintetico/`.

Para qué: permite correr 04, 05, 06 y las figuras hoy, antes de que existan los
embeddings reales. El sábado sólo se cambia la raíz de `sintetico/` a `datos/` y
los mismos scripts corren contra las matrices de verdad.

Por qué en `sintetico/` y no en `datos/`: el invariante dice que
`datos/splits.json` NUNCA se regenera. Un generador que escribiera ahí lo
violaría cada vez que se corriera. Con una raíz aparte, el invariante queda
intacto y los scripts aceptan `--raiz sintetico`.

Las matrices son aleatorias, pero NO todas puro ruido: unas llevan señal y otras
no, porque si todas fueran ruido el stacking no tendría nada que repartir y las
figuras saldrían vacías. `chemberta_aleatorio` sí es puro ruido a propósito: es la
fila de control del probing y del test de azar.
"""
from __future__ import annotations

from . import hilos  # noqa: F401  DEBE importarse antes que numpy (ver src/hilos.py)

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from . import comun  # noqa: E402

# Dimensiones realistas: son las que tendrán las matrices de verdad, para que el
# sábado no cambie nada más que el contenido.
DIMENSIONES = {
    "ecfp4": comun.ECFP4_BITS,  # 2048 bits de huella contada
    "mordred_sin_nan": 1200,  # Mordred tras descartar columnas con NaN
    "mordred_imputado": 1613,  # Mordred completo (lo que registra la 2.1.0)
    "chemberta": 384,  # ancho oculto de ChemBERTa-77M-MTR
    "chemberta_aleatorio": 384,  # control: mismo ancho, ninguna señal
}

# Cuánta señal lleva cada representación. 0.0 es puro ruido. Elegido para que el
# orden esperado sea ecfp4 > mordred > chemberta > aleatorio, que es la hipótesis
# del proyecto: lo clásico no pierde.
SENAL = {
    "ecfp4": 1.30,
    "mordred_sin_nan": 1.00,
    "mordred_imputado": 0.95,
    "chemberta": 0.70,
    "chemberta_aleatorio": 0.0,
}

N_MOLECULAS = 400
N_CLUSTERS = 60
N_DESCRIPTORES = 20

# Nombres de los descriptores del probing. Los siete primeros son los que pidió
# el protocolo; el resto rellena hasta ~20 como en el plan.
NOMBRES_DESCRIPTORES = [
    "TPSA", "MolLogP", "MolWt", "HBD", "HBA", "RotB", "Aromatic",
    "Rings", "HeavyAtoms", "FracCSP3", "NumHetero", "FormalCharge",
    "BalabanJ", "BertzCT", "Chi0v", "Kappa2", "LabuteASA", "PEOE_VSA1",
    "SlogP_VSA2", "MaxPartialCharge",
]
assert len(NOMBRES_DESCRIPTORES) == N_DESCRIPTORES


def _inchikey_falsa(i: int, rng: np.random.Generator) -> str:
    """Una cadena con la FORMA de una InChIKey: 14-10-1, mayúsculas.

    No es una InChIKey válida ni pretende serlo. Importa la forma porque el orden
    canónico es alfabético sobre estas cadenas y el checksum depende del orden.
    """
    letras = np.array(list("ABCDEFGHIJKLMNOPQRSTUVWXYZ"))
    bloque1 = "".join(rng.choice(letras, 14))
    bloque2 = "".join(rng.choice(letras, 10))
    return f"{bloque1}-{bloque2}-N"


def generar(semilla: int = 20261204) -> comun.Rutas:
    rng = np.random.default_rng(semilla)
    rutas = comun.rutas_sinteticas()
    rutas.raiz.mkdir(parents=True, exist_ok=True)

    # --- moléculas, en orden canónico ---------------------------------------
    claves = sorted({_inchikey_falsa(i, rng) for i in range(N_MOLECULAS)})
    n = len(claves)  # puede ser < N_MOLECULAS si hubo colisión; da igual
    comun.verificar_orden_canonico(claves)
    checksum = comun.checksum_moleculas(claves)

    # Variable latente: es lo que el problema "sabe". La etiqueta sale de ella,
    # y las representaciones son proyecciones ruidosas de ella.
    latente = rng.normal(size=n)
    etiqueta = (latente + rng.normal(scale=0.6, size=n) > 0).astype(np.int8)

    # Estrato de incertidumbre: en B3DB real marca compuestos de medición dudosa.
    estrato = rng.choice(["cierto", "dudoso"], size=n, p=[0.8, 0.2])

    # Cluster de Butina simulado. Los splits se hacen POR CLUSTER, así que esta
    # columna es la que gobierna la partición.
    cluster = rng.integers(0, N_CLUSTERS, size=n)

    tabla = pd.DataFrame({
        "inchikey": claves,
        "smiles": [f"C{'C' * (i % 7)}O" for i in range(n)],  # SMILES de relleno
        "etiqueta": etiqueta,
        "estrato_incertidumbre": estrato,
        "cluster": cluster,
    })
    tabla.to_parquet(rutas.moleculas, index=False)

    # --- splits: 5 folds externos por cluster -------------------------------
    # Los clusters se reparten enteros a un fold: ninguna molécula de un cluster
    # queda en dos folds distintos. Es el punto de todo el diseño: si un scaffold
    # aparece en train y test, el modelo memoriza en lugar de generalizar.
    clusters_unicos = np.unique(cluster)
    rng.shuffle(clusters_unicos)
    asignacion = {c: i % comun.N_FOLDS_EXTERNOS for i, c in enumerate(clusters_unicos)}
    folds: list[list[int]] = [[] for _ in range(comun.N_FOLDS_EXTERNOS)]
    for idx, c in enumerate(cluster):
        folds[asignacion[c]].append(int(idx))

    comun.validar_particion(folds, n)

    comun.escribir_splits(
        rutas,
        {
            "checksum_moleculas": checksum,
            "n_moleculas": n,
            "metodo": "sintetico: clusters simulados repartidos enteros a 5 folds",
            "tanimoto_corte": comun.TANIMOTO_CORTE,
            "butina_corte_distancia": comun.BUTINA_CORTE_DISTANCIA,
            "n_folds_externos": comun.N_FOLDS_EXTERNOS,
            "n_folds_internos": comun.N_FOLDS_INTERNOS,
            "folds_externos": folds,
        },
        permitir_sobrescribir=True,  # sólo en el sandbox; en datos/ jamás
    )

    # --- matrices ------------------------------------------------------------
    rutas.embeddings.mkdir(parents=True, exist_ok=True)
    for nombre, n_col in DIMENSIONES.items():
        fuerza = SENAL[nombre]
        # Cada columna es ruido más, en una fracción de las columnas, algo de la
        # latente. Sólo una parte de las columnas lleva señal: así se parece a un
        # embedding real, donde la información útil no está en todas las
        # dimensiones.
        X = rng.normal(size=(n, n_col)).astype(np.float32)
        if fuerza > 0:
            cuantas = max(1, n_col // 10)
            columnas = rng.choice(n_col, cuantas, replace=False)
            pesos = rng.normal(scale=fuerza, size=cuantas).astype(np.float32)
            X[:, columnas] += np.outer(latente.astype(np.float32), pesos)
        if nombre == "mordred_imputado":
            # NaN A PROPÓSITO. Mordred real devuelve NaN (158 de 1613 en la
            # aspirina), y la matriz se guarda CON ellos porque el protocolo
            # exige que la mediana se calcule dentro del loop interno. Si el
            # sandbox no los tuviera, el camino de imputación del pipeline nunca
            # se ejecutaría hasta el sábado, con datos reales y sin margen.
            #
            # Patrón realista: columnas enteras vacías (descriptores que fallan
            # para toda molécula) más celdas sueltas (los que fallan según la
            # molécula).
            cols_vacias = rng.choice(n_col, max(1, n_col // 20), replace=False)
            X[:, cols_vacias] = np.nan
            mascara = rng.random(X.shape) < 0.01
            X[mascara] = np.nan
            print(
                f"  {nombre}: {len(cols_vacias)} columnas enteras en NaN y "
                f"{int(mascara.sum())} celdas sueltas"
            )
        if nombre == "ecfp4":
            # ECFP4 contada: enteros no negativos, casi todo cero, como una
            # huella de verdad. El tipo importa: una matriz de bits en float64
            # pesa 8 veces más por nada.
            X = (np.clip(X, 0, None) * 1.5).astype(np.uint8)
        np.save(rutas.matriz(nombre), X)
        # Un manifest por matriz, igual que en la corrida de verdad.
        comun.escribir_manifest(rutas, nombre, comun.entrada_manifest(
            checksum=checksum,
            n_moleculas=n,
            n_columnas=n_col,
            revision_modelo="sintetico",
            pooling="mean" if nombre in ("chemberta", "chemberta_aleatorio") else None,
            capa="ultima" if nombre in ("chemberta", "chemberta_aleatorio") else None,
            nota=f"matriz sintetica, fuerza de senal {fuerza}",
        ))

    # --- descriptores para el probing ---------------------------------------
    # Los 10 primeros dependen de la latente, así que una representación
    # informativa debería predecirlos. Los 10 últimos son ruido: nadie debería
    # predecirlos, y si alguien lo hace, el probing tiene un bug.
    D = np.empty((n, N_DESCRIPTORES), dtype=np.float32)
    for j in range(N_DESCRIPTORES):
        if j < 10:
            D[:, j] = 2.0 * latente + rng.normal(scale=0.8, size=n)
        else:
            D[:, j] = rng.normal(size=n)
    # Por `comun.escribir_descriptores` y no a mano, para que el sandbox escriba
    # el checksum al lado igual que la corrida real y 06_probe.py no tenga dos
    # caminos de carga distintos.
    comun.escribir_descriptores(rutas, claves, NOMBRES_DESCRIPTORES, D)

    return rutas


if __name__ == "__main__":
    rutas = generar()
    print(f"sandbox sintetico en {rutas.raiz}")
    for nombre in DIMENSIONES:
        print(f"  {nombre:20} {rutas.matriz(nombre).stat().st_size / 2**20:6.2f} MB")
