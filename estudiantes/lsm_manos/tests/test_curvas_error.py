"""Curvas de error (N22): las métricas, que la última época sea el modelo de P14 y la gráfica."""

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

from lsm.palabras.curvas_error import grafica, metricas

RESULTADOS = Path(__file__).resolve().parents[1] / "resultados"


def test_metricas_error_y_entropia_cruzada():
    logp = np.log(np.array([[0.7, 0.2, 0.1], [0.1, 0.3, 0.6]]))
    m = metricas(logp, np.array([0, 1]))
    assert m["error"] == 0.5
    assert np.isclose(m["perdida"], -(np.log(0.7) + np.log(0.3)) / 2)


def test_la_ultima_epoca_es_el_modelo_de_p14():
    curvas = json.loads((RESULTADOS / "curvas_error.json").read_text(encoding="utf-8"))
    p14 = json.loads((RESULTADOS / "p14_cicese.json").read_text(encoding="utf-8"))["decision"]["webcam"]
    for nombre, variante in (("sin_cicese", "base"), ("con_cicese", "cicese")):
        r = curvas[nombre]
        assert np.isclose(curvas["resumen"][nombre]["top1_validacion"], p14[variante]["top1"], atol=1e-4)
        assert r["comprobacion_p14"]["misma_glosa_elegida"] == 1.0
        assert r["comprobacion_p14"]["max_diferencia_probabilidad"] < 1e-5
        epocas = r["por_fraccion"]["1.0"]["por_epoca"]
        assert len(epocas["validacion"]) == len(epocas["entrenamiento"]) == 20


def test_solo_entrenamiento_y_validacion():
    texto = (RESULTADOS / "curvas_error.json").read_text(encoding="utf-8")
    assert "uaemex-10" not in texto and "uaemex-11" not in texto and "p4" not in texto
    for nombre in ("sin_cicese", "con_cicese"):
        assert set(json.loads(texto)[nombre]["por_fraccion"]["1.0"]["por_epoca"]) == {
            "entrenamiento", "validacion", "miembros_entrenamiento", "miembros_validacion"}


def test_grafica_es_svg_valido_y_coincide_con_el_json():
    curvas = json.loads((RESULTADOS / "curvas_error.json").read_text(encoding="utf-8"))
    svg = grafica(curvas["sin_cicese"], curvas["con_cicese"])
    ET.fromstring(svg)
    assert svg == (RESULTADOS / "curvas_error.svg").read_text(encoding="utf-8")
    for texto in ("Error contra época", "Pérdida", "Curva de aprendizaje", "Validation, con CICESE"):
        assert texto in svg
