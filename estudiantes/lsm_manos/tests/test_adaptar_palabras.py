"""Adaptar la salida de la GRU: aprende lo confirmado y no toca las capas recurrentes."""

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from lsm.palabras import pagina
from lsm.palabras.adaptar import adaptar_salida, adaptar_salida_pagina
from lsm.palabras.conjunto import EXTRACCIONES
from lsm.palabras.exportar import ensamble_de_prueba, modelo_a_json
from lsm.palabras.modelos import ConfigGRU, ModeloGRU
from lsm.palabras.secuencias import D, T


def test_adaptar_sube_la_glosa_confirmada_y_deja_fija_la_gru():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(40, 6, 126))
    X[:, :, 62] = X[:, :, 125] = 1
    y = rng.integers(0, 4, 40)
    base = ModeloGRU(ConfigGRU(oculta=8, epocas=2, aumentar=False)).ajustar(X, y, 4)
    nuevos = np.full(10, 3)
    antes = base.probabilidades(X[:10])[:, 3].mean()
    adaptado = adaptar_salida(base, X[:10], nuevos)
    assert adaptado.probabilidades(X[:10])[:, 3].mean() > antes + 0.1
    for k in base.red.p:
        if k not in ("V", "c"):
            np.testing.assert_array_equal(adaptado.red.p[k], base.red.p[k])
    assert not np.allclose(adaptado.red.p["V"], base.red.p["V"])


@pytest.fixture(scope="module")
def pagina_chica():
    """palabras.json de un ensamble chico (GRU, TCN y lineal, 3 extracciones) y señas al azar."""
    rng = np.random.default_rng(0)
    como_json = modelo_a_json(ensamble_de_prueba(rng), [f"G{k}" for k in range(5)])
    X = rng.normal(0, 1, (12, len(EXTRACCIONES), T, D))
    # Presencias de 0 o 1, como en el ensamble: si fueran todas 1 la cabeza lineal daría
    # resúmenes enormes, la adaptación acabaría en el primer paso y la paridad no notaría
    # un paso de más o de menos.
    X[..., [62, D - 1]] = rng.integers(0, 2, (12, len(EXTRACCIONES), T, 2))
    return como_json, X


def test_la_pagina_adaptada_sube_la_glosa_confirmada_y_deja_fijas_las_redes(pagina_chica):
    modelo, X = pagina_chica
    R = pagina.resumen(modelo, X)
    y = np.full(len(X), 3)
    adaptado = adaptar_salida_pagina(modelo, R, y)
    assert pagina.probabilidades(adaptado, X)[:, 3].mean() > pagina.probabilidades(modelo, X)[:, 3].mean() + 0.1
    original = pagina.descompactar(modelo)
    for antes, despues in zip(original["grus"] + original["tcns"], adaptado["grus"] + adaptado["tcns"]):
        for k in antes["params"]:
            np.testing.assert_array_equal(despues["params"][k], antes["params"][k])
    assert not np.allclose(adaptado["params"]["V"], original["params"]["V"])


def test_sin_ejemplos_la_pagina_queda_igual(pagina_chica):
    modelo, X = pagina_chica
    sin = adaptar_salida_pagina(modelo, np.zeros((0, 1)), np.zeros(0, int))
    np.testing.assert_array_equal(pagina.probabilidades(sin, X), pagina.probabilidades(modelo, X))


CARPETA = Path(__file__).resolve().parent.parent

# Corre la página de verdad (web/gru.js y web/adaptar.js) sobre los mismos ejemplos.
LA_PAGINA = """
import { readFileSync, writeFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
const [entrada, salida, web] = process.argv.slice(1);
const { adelanteExtracciones, descompactar } = await import(pathToFileURL(web + "/gru.js"));
const { adaptarSalida } = await import(pathToFileURL(web + "/adaptar.js"));
const { modelo, senas, glosas } = JSON.parse(readFileSync(entrada, "utf8"));
const m = descompactar(modelo);
const ejemplos = senas.map((xs, i) => ({ resumen: adelanteExtracciones(m, xs).resumen, k: glosas[i] }));
writeFileSync(salida, JSON.stringify({ resumenes: ejemplos.map((e) => e.resumen), ...adaptarSalida(m, ejemplos) }));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node no está instalado")
def test_python_adapta_igual_que_la_pagina(pagina_chica, tmp_path):
    """Mismos ejemplos (3 extracciones distintas por seña, glosas mezcladas) en Python y en la
    página: los resúmenes y la V y la c adaptadas salen iguales."""
    modelo, X = pagina_chica
    y = np.array([0, 1, 1, 2, 3, 3, 4, 0, 2, 2, 4, 1])
    entrada, salida = tmp_path / "entrada.json", tmp_path / "salida.json"
    entrada.write_text(json.dumps({"modelo": modelo, "senas": X.tolist(), "glosas": y.tolist()}))
    corrida = subprocess.run(["node", "--input-type=module", "-e", LA_PAGINA, str(entrada), str(salida),
                              str(CARPETA / "web")], capture_output=True, text=True)
    assert corrida.returncode == 0, corrida.stderr
    js = json.loads(salida.read_text())

    R = pagina.resumen(modelo, X)
    np.testing.assert_allclose(R, js["resumenes"], rtol=1e-9, atol=1e-9)
    adaptado = adaptar_salida_pagina(modelo, R, y)["params"]
    np.testing.assert_allclose(adaptado["V"], js["V"], rtol=1e-9, atol=1e-9)
    np.testing.assert_allclose(adaptado["c"], js["c"], rtol=1e-9, atol=1e-9)
    # Y la adaptación sí movió algo: si no, la comparación no probaría nada.
    assert not np.allclose(adaptado["V"], pagina.descompactar(modelo)["params"]["V"])
