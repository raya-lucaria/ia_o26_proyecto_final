"""Las cifras empíricas del README deben poder rastrearse a resultados guardados."""

import json
import re

from lsm.publicar_demo import RAIZ


def _numeros(objeto):
    if isinstance(objeto, bool):
        return
    if isinstance(objeto, (int, float)):
        yield float(objeto)
    elif isinstance(objeto, dict):
        for valor in objeto.values():
            yield from _numeros(valor)
    elif isinstance(objeto, list):
        for valor in objeto:
            yield from _numeros(valor)


def _coincide(cifra, valores, porcentaje=False):
    decimales = len(cifra.partition(".")[2]) + (2 if porcentaje else 0)
    tolerancia = 0.5 * 10 ** -decimales
    esperado = float(cifra) / 100 if porcentaje else float(cifra)
    return any(abs(esperado - valor) <= tolerancia for valor in valores)


def test_cifras_de_evaluacion_tienen_json():
    texto = (RAIZ / "README.md").read_text(encoding="utf-8")
    evaluacion = texto.split("## Evaluación\n", 1)[1].split("### Comparación con trabajos publicados", 1)[0]
    resultados = RAIZ / "resultados"
    valores = [numero for ruta in resultados.glob("*.json")
               for numero in _numeros(json.loads(ruta.read_text(encoding="utf-8")))]
    assert valores
    porcentajes = re.findall(r"(?<![\w.])(\d+(?:\.\d+)?)\s*%", evaluacion)
    for cifra in porcentajes:
        assert _coincide(cifra, valores, porcentaje=True), f"{cifra} % sin respaldo en resultados/"
    sin_porcentajes = re.sub(r"\d+(?:\.\d+)?\s*%", "", evaluacion)
    for cifra in re.findall(r"(?<![\w.])\d+\.\d+(?![\w.])", sin_porcentajes):
        assert _coincide(cifra, valores), f"{cifra} sin respaldo en resultados/"


def test_cifras_clave_tienen_la_fuente_correcta():
    resultados = RAIZ / "resultados"
    p5 = json.loads((resultados / "p5_no_se_pagina.json").read_text())
    p6 = json.loads((resultados / "p6_personas_conocidas.json").read_text())
    b7 = json.loads((resultados / "b7_recortes.json").read_text())
    assert round(p5["sin_calibrar"]["curva"][0]["exactitud"], 3) == 0.350
    assert round(p5["sin_calibrar"]["ece"], 3) == 0.052
    assert round(p6["resultados"]["iteso"]["resumen"]["top1"]["media"], 3) == 0.974
    assert round(b7["media"]["camara_x2_actual"]["tuberia_completa"]["top1"], 3) == 0.408
