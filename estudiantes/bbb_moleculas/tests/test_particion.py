"""Butina y el reparto de clusters en folds externos.

Lo que se protege aquí: que ningún cluster se parta entre folds. Si dos moléculas
con Tanimoto ≥ 0.6 caen una en train y otra en test, el modelo ve en
entrenamiento un análogo casi idéntico al de prueba. El número sale mejor y no
mide generalización, que es justo lo que el proyecto dice medir.
"""
import numpy as np
import pytest

from src import comun, particion

# Cuatro análogos de aspirina, cuatro de cafeína y cuatro moléculas sueltas.
SMILES = [
    "CC(=O)Oc1ccccc1C(=O)O",
    "CC(=O)Oc1ccccc1C(=O)OC",
    "CC(=O)Oc1ccc(C)cc1C(=O)O",
    "CC(=O)Oc1ccccc1C(=O)N",
    "Cn1cnc2c1c(=O)n(C)c(=O)n2C",
    "Cn1cnc2c1c(=O)[nH]c(=O)n2C",
    "Cn1cnc2c1c(=O)n(CC)c(=O)n2C",
    "Cn1cnc2c1c(=O)n(C)c(=O)n2CC",
    "CCO",
    "c1ccccc1",
    "OCC1OC(O)C(O)C(O)C1O",
    "CC(C)Cc1ccc(cc1)C(C)C(=O)O",
]


def test_butina_agrupa_analogos_y_separa_el_resto():
    clusters = particion.clusters_butina(SMILES)
    por_indice = {i: k for k, c in enumerate(clusters) for i in c}

    # Los tres análogos de cafeína 4, 6 y 7 comparten esqueleto: mismo cluster.
    assert por_indice[4] == por_indice[6] == por_indice[7]
    # Etanol y benceno no se parecen a nada de aquí ni entre sí.
    assert por_indice[8] != por_indice[9]
    # Y los clusters son una partición de las 12.
    comun.validar_particion([sorted(c) for c in clusters], len(SMILES))


def test_ningun_cluster_se_parte_entre_folds():
    """El invariante central del split. Se comprueba sobre clusters sintéticos
    grandes, para que el reparto tenga que tomar decisiones de verdad."""
    rng = np.random.default_rng(3)
    # 40 clusters de tamaños muy desiguales, 600 moléculas.
    tamanos = rng.integers(1, 45, size=40)
    clusters, siguiente = [], 0
    for t in tamanos:
        clusters.append(list(range(siguiente, siguiente + int(t))))
        siguiente += int(t)
    n = siguiente
    y = rng.integers(0, 2, size=n)

    folds = particion.repartir_clusters(clusters, y, comun.N_FOLDS_EXTERNOS)
    comun.validar_particion(folds, n)

    fold_de = {i: k for k, f in enumerate(folds) for i in f}
    for c in clusters:
        destinos = {fold_de[i] for i in c}
        assert len(destinos) == 1, (
            f"el cluster de {len(c)} moléculas quedó repartido entre los folds "
            f"{sorted(destinos)}"
        )


def test_un_fold_de_una_sola_clase_es_un_error():
    """Con una sola clase en un fold el ROC-AUC es indefinido. Tiene que fallar
    al construir el split, no horas después dentro de 04_base.py."""
    # Dos clusters, y todas las positivas en uno: el reparto no puede arreglarlo.
    clusters = [list(range(0, 10)), list(range(10, 20))]
    y = np.array([1] * 10 + [0] * 10)
    with pytest.raises(ValueError, match="una sola clase"):
        particion.repartir_clusters(clusters, y, n_folds=2)


def test_el_reparto_no_deja_un_fold_vacio_ni_desbalanceado_de_tamano():
    rng = np.random.default_rng(11)
    clusters = [list(range(i * 20, i * 20 + 20)) for i in range(15)]
    y = rng.integers(0, 2, size=300)
    folds = particion.repartir_clusters(clusters, y, 5)
    tamanos = [len(f) for f in folds]
    assert min(tamanos) > 0
    # Con 15 clusters iguales entre 5 folds el reparto tiene que ser exacto.
    assert max(tamanos) - min(tamanos) == 0, tamanos
