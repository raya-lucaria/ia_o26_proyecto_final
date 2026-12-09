"""La suma de los folds externos es el dataset completo, sin intersecciones.

Si esto se rompe hay moléculas que nunca se evalúan, o que se evalúan dos veces.
En los dos casos la media entre folds deja de significar lo que dice significar,
y no hay nada en los números que lo delate.
"""
import json

import pytest

from src import comun


def test_particion_valida_pasa():
    folds = [[0, 1, 2], [3, 4], [5, 6, 7, 8], [9]]
    comun.validar_particion(folds, 10)  # no debe levantar nada


def test_particion_con_solape_falla():
    # el 2 está en el primer fold y en el segundo
    folds = [[0, 1, 2], [2, 3], [4]]
    with pytest.raises(ValueError, match="solapa"):
        comun.validar_particion(folds, 5)


def test_particion_con_hueco_falla():
    # falta el 3: nunca se evaluaría
    folds = [[0, 1], [2], [4]]
    with pytest.raises(ValueError, match="no cubren"):
        comun.validar_particion(folds, 5)


def test_particion_con_indice_repetido_dentro_de_un_fold_falla():
    folds = [[0, 0, 1], [2]]
    with pytest.raises(ValueError, match="repetidos"):
        comun.validar_particion(folds, 3)


def test_particion_con_indice_fuera_de_rango_falla():
    folds = [[0, 1], [2, 99]]
    with pytest.raises(ValueError, match="no cubren"):
        comun.validar_particion(folds, 3)


def test_los_splits_no_se_pueden_sobrescribir(tmp_path):
    """El invariante central: los splits se escriben una vez y nunca más.

    Volver a correr 02_splits.py por costumbre tiene que estrellarse, no
    sobrescribir en silencio el archivo del que dependen todos los números ya
    reportados.
    """
    rutas = comun.Rutas(tmp_path)
    splits = {"checksum_moleculas": "abc", "folds_externos": [[0], [1]]}

    comun.escribir_splits(rutas, splits)  # la primera vez sí
    assert rutas.splits.is_file()

    with pytest.raises(FileExistsError, match="NUNCA se regeneran"):
        comun.escribir_splits(rutas, splits)  # la segunda no

    # y el archivo sigue intacto
    assert json.loads(rutas.splits.read_text(encoding="utf-8")) == splits


def test_orden_canonico_rechaza_desorden_y_repetidos():
    comun.verificar_orden_canonico(["AAA", "BBB", "CCC"])

    with pytest.raises(ValueError, match="ordenadas"):
        comun.verificar_orden_canonico(["CCC", "AAA"])

    with pytest.raises(ValueError, match="repetidas"):
        comun.verificar_orden_canonico(["AAA", "AAA"])
