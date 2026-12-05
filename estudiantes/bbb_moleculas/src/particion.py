"""Clustering de Butina y reparto de clusters en folds externos. Importable.

El punto delicado está documentado en CLAUDE.md y repetido aquí porque es el que
invalida los splits si se equivoca: `Butina.ClusterData` recibe un cutoff de
DISTANCIA, no de similitud. "Tanimoto 0.6" es `cutoff = 1 - 0.6 = 0.4`.
"""
from __future__ import annotations

import numpy as np
from rdkit import Chem, DataStructs
from rdkit.Chem import rdFingerprintGenerator
from rdkit.ML.Cluster import Butina

from . import comun


def huellas_ecfp4_bits(smiles_lista) -> list:
    """ECFP4 como bitvectors, SÓLO para clustering.

    Ojo con no confundirlas con las del benchmark: `03_embed.py` usa huellas
    CONTADAS (cuántas veces aparece cada subestructura). Para Tanimoto hacen
    falta bitvectors, y mezclar las dos cosas cambiaría las distancias.
    """
    gen = rdFingerprintGenerator.GetMorganGenerator(
        radius=comun.ECFP4_RADIO, fpSize=comun.ECFP4_BITS
    )
    huellas = []
    for s in smiles_lista:
        mol = Chem.MolFromSmiles(s)
        if mol is None:
            raise ValueError(f"SMILES no parseable en 02_splits: {s!r}")
        huellas.append(gen.GetFingerprint(mol))
    return huellas


def distancias_tanimoto(huellas) -> list[float]:
    """Matriz de distancias en el formato que Butina espera: triangular inferior
    aplanada, sin la diagonal, fila por fila."""
    dist: list[float] = []
    for i in range(1, len(huellas)):
        # BulkTanimotoSimilarity devuelve SIMILITUDES; la distancia es 1 - s.
        sims = DataStructs.BulkTanimotoSimilarity(huellas[i], huellas[:i])
        dist.extend(1.0 - s for s in sims)
    return dist


def clusters_butina(smiles_lista) -> list[list[int]]:
    """Clusters de Butina al corte congelado. Devuelve listas de índices."""
    huellas = huellas_ecfp4_bits(smiles_lista)
    dist = distancias_tanimoto(huellas)
    crudos = Butina.ClusterData(
        dist,
        len(huellas),
        comun.BUTINA_CORTE_DISTANCIA,  # DISTANCIA = 1 - 0.6 = 0.4
        isDistData=True,
    )
    return [sorted(int(i) for i in c) for c in crudos]


def repartir_clusters(
    clusters: list[list[int]],
    y: np.ndarray,
    n_folds: int = comun.N_FOLDS_EXTERNOS,
) -> list[list[int]]:
    """Reparte CLUSTERS ENTEROS en folds, equilibrando tamaño y clase positiva.

    Por qué clusters enteros: si dos moléculas del mismo cluster (Tanimoto ≥ 0.6)
    cayeran en folds distintos, el modelo vería en entrenamiento un análogo casi
    idéntico al de prueba. El número saldría mejor y no mediría generalización.

    Heurística: clusters de mayor a menor, cada uno al fold que vaya más vacío.
    El desempate usa el desequilibrio de clase, así que ningún fold se queda sin
    positivos; con 5 folds y un ROC-AUC por fold, un fold de una sola clase haría
    la métrica indefinida.
    """
    y = np.asarray(y)
    orden = sorted(clusters, key=len, reverse=True)

    folds: list[list[int]] = [[] for _ in range(n_folds)]
    n_pos = [0] * n_folds

    for cluster in orden:
        pos_cluster = int(y[cluster].sum())
        # Criterio: primero el fold con menos moléculas; a igualdad de tamaño, el
        # que tenga menos positivos si este cluster aporta positivos, y al revés
        # si no aporta ninguno.
        k = min(
            range(n_folds),
            key=lambda i: (len(folds[i]), n_pos[i] if pos_cluster else -n_pos[i]),
        )
        folds[k].extend(cluster)
        n_pos[k] += pos_cluster

    folds = [sorted(f) for f in folds]
    comun.validar_particion(folds, len(y))

    # Un fold de una sola clase deja el ROC-AUC INDEFINIDO. scikit-learn levanta
    # ahí mismo, pero el error llega a mitad de 04_base.py, después de horas de
    # cómputo y con los splits ya congelados en disco. Se detecta aquí, antes de
    # escribir nada.
    #
    # Si esto salta con datos reales, el arreglo NO es tocar la heurística hasta
    # que pase: es mirar por qué un cluster enorme se llevó todas las positivas,
    # y decidir el reparto a mano y documentarlo.
    malos = [
        (k, len(f), int(y[f].sum()))
        for k, f in enumerate(folds)
        if len(set(y[f].tolist())) < 2
    ]
    if malos:
        detalle = ", ".join(f"fold {k}: {n} moléculas, {p} positivas" for k, n, p in malos)
        raise ValueError(
            f"hay folds externos con una sola clase ({detalle}). "
            "El ROC-AUC de esos folds sería indefinido."
        )
    return folds
