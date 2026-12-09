"""El formato compacto de palabras.json y el pase hacia adelante de la página en NumPy."""

import json
from pathlib import Path

import numpy as np
import pytest

from lsm.palabras.pagina import (FORMATO, compactar, compactar_matriz, descompactar, descompactar_matriz,
                                 probabilidades)

PARIDAD = json.loads((Path(__file__).resolve().parent.parent / "web" / "fixtures" / "paridad_palabras.json").read_text())


def test_numpy_reproduce_las_probabilidades_de_los_modelos_de_python():
    """Con el modelo en listas da lo que dio Python con los objetos entrenados (ModeloExtracciones)."""
    X = np.array([caso["x"] for caso in PARIDAD["casos"]])[:, None]
    esperadas = np.array([caso["probabilidades"] for caso in PARIDAD["casos"]])
    np.testing.assert_allclose(probabilidades(PARIDAD["modelo"], X), esperadas, atol=1e-6)
    tres = X[PARIDAD["extracciones"]["casos"], 0][None]
    np.testing.assert_allclose(probabilidades(PARIDAD["modelo"], tres)[0], PARIDAD["extracciones"]["probabilidades"],
                               atol=1e-6)


def test_float16_de_ida_y_vuelta():
    M = np.random.default_rng(0).normal(0, 0.3, (5, 7))
    m = compactar_matriz(M)
    assert m["forma"] == [5, 7]
    np.testing.assert_array_equal(descompactar_matriz(m), M.astype(np.float16).astype(float))


def test_un_peso_enorme_no_se_compacta_en_silencio():
    with pytest.raises(ValueError, match="float16"):
        compactar_matriz([[1e6, 0.0]])


def test_compactar_solo_toca_las_matrices():
    compacto = compactar(PARIDAD["modelo"])
    assert compacto["pesos"] == FORMATO
    assert isinstance(compacto["params"]["V"], dict) and compacto["params"]["c"] == PARIDAD["modelo"]["params"]["c"]
    assert compacto["grus"][0]["estandar"] == PARIDAD["modelo"]["grus"][0]["estandar"]
    assert compactar(compacto) is compacto
    assert "pesos" not in PARIDAD["modelo"]


def test_descompactar_rechaza_un_formato_desconocido():
    with pytest.raises(ValueError, match="desconocido"):
        descompactar({**PARIDAD["modelo"], "pesos": "int4"})
