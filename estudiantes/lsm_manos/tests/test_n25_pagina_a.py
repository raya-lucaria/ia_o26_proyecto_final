"""N25 con datos falsos: qué entrena el modelo final (la receta A de P18 más p5–p9, nunca el corpus22 ni la
prueba final), que P5 valida con las mismas 9 personas que el P5 con el CICESE y que el modelo final lleva la
temperatura y el umbral de su P5. Nada de esto toca datos reales."""

import json
from functools import partial

import numpy as np
import pytest

from lsm.palabras.conjunto import Secuencias
from lsm.palabras.experimentos import n25_pagina_a as n25
from lsm.palabras.experimentos import p18_mas_datos as p18
from lsm.palabras.experimentos import validacion
from lsm.palabras.modelos import ModeloExtracciones
from lsm.palabras.secuencias import D, T


def test_lo_que_entrena_y_lo_que_no():
    assert set(validacion.PERSONAS_P5P9) <= set(n25.PERSONAS_EXTRA)
    assert set(p18.PERSONAS_NUEVAS) <= set(n25.PERSONAS_EXTRA)
    assert not set(validacion.PERSONAS_CORPUS22) & set(n25.PERSONAS_EXTRA)
    assert validacion.CORPUS22 not in n25.ARCHIVOS and validacion.CORPUS22 not in n25.HUELLAS
    assert set(n25.HUELLAS) == {*n25.ARCHIVOS, n25.RECORTES}
    assert all(n25.HUELLAS[r] == p18.HUELLAS[r] for r in n25.HUELLAS)  # los mismos archivos que P18


def test_mascaras():
    dataset = np.array(["uaemex", "iteso", "cicese", "propio", "propio", "canal", "conadis"])
    persona = np.array(["uaemex-01", "iteso-x", "cicese-1", "propio-p1", "propio-p7", "canal-C", "conadis-A"])
    es_base, es_extra = n25.mascaras(dataset, persona)
    assert es_base.tolist() == [True] * 3 + [False] * 4
    assert es_extra.tolist() == [False] * 3 + [True] * 4
    for d, p in (("corpus22", "corpus22-c22_01"), ("propio", "propio-p4"), ("uaemex", "uaemex-10"), ("propio", "propio-p3")):
        with pytest.raises(ValueError):
            n25.mascaras(np.array([d]), np.array([p]))


def test_los_pliegues_de_p5_son_los_del_p5_con_el_cicese():
    assert list(n25.PLIEGUES_P5) == json.loads(n25.P5_CICESE.read_text())["personas_validadas"]


def test_las_glosas_deben_ser_las_de_p18():
    glosas = json.loads(n25.P18.read_text())["decision"]["congelado"]["glosas_webcam"]
    assert len(glosas) == 280
    n25.comprobar_contra_p18(glosas)
    with pytest.raises(SystemExit):
        n25.comprobar_contra_p18(glosas[:-1])


def secuencias_falsas():
    """UAEMex 01–11, ITESO, CICESE y lo nuevo; ESTAR (del canal) no está en la base."""
    filas = [(f"uaemex-{i:02d}", "uaemex", g) for i in range(1, 12) for g in ("A", "B", "C", "D")]
    filas += [("iteso-1", "iteso", g) for g in "ABCD"] + [("cicese-3", "cicese", g) for g in "ABCD"]
    filas += [("propio-p1", "propio", g) for g in "AB"] + [("propio-p6", "propio", g) for g in "CD"]
    filas += [("canal-B", "canal", "A"), ("canal-B", "canal", "ESTAR")]
    persona, dataset, glosa = (np.array(c) for c in zip(*filas))
    X = np.random.default_rng(0).normal(size=(len(filas), 3, T, D)).astype(np.float32)
    ident = np.array([f"{p}/{i:04d}" for i, p in enumerate(persona)])
    return Secuencias(X, glosa, persona, dataset, ident)


def test_preparar_quita_la_prueba_y_las_glosas_fuera_de_la_red():
    datos, y, glosas, quitadas = n25.preparar(secuencias_falsas())
    assert glosas == ["A", "B", "C", "D"] and quitadas == {"ESTAR": 1}
    assert not set(datos.persona) & {"uaemex-10", "uaemex-11"}
    assert {"propio-p1", "propio-p6", "canal-B"} <= set(datos.persona)
    np.testing.assert_array_equal(np.array(glosas)[y], datos.glosa)


def test_correr_de_punta_a_punta_con_datos_falsos(tmp_path):
    preparados = n25.preparar(secuencias_falsas())
    lineal = partial(ModeloExtracciones, p18.FABRICA_HUMO)
    n25.correr(tmp_path, tmp_path / "p5.json", tmp_path / "resumen.json", fabrica_modelo=p18.FABRICA_HUMO,
               fabrica_p5=lineal, paralelo=False, preparados=preparados, revisar_huellas=False)
    p5 = json.loads((tmp_path / "p5.json").read_text())
    assert p5["personas_validadas"] == list(n25.PLIEGUES_P5)
    claves = list(p5)  # las mismas claves, en el mismo orden, que el json de p5_no_se
    i = claves.index("sin_calibrar")
    assert claves[i:] == ["sin_calibrar", "calibrado", "temperatura_final", "umbral_elegido", "umbral_operacion",
                          "criterio", "senas_desconocidas", "personas_validadas", "entorno"]
    modelo = json.loads((tmp_path / "palabras.json").read_text())
    operativo = p5["umbral_operacion"]["umbral"]
    assert modelo["temperatura"] == p5["temperatura_final"] and modelo["umbral"] == operativo
    assert modelo["glosas"] == ["A", "B", "C", "D"]
    resumen = json.loads((tmp_path / "resumen.json").read_text())
    assert resumen["senas_extra_por_persona"] == {"canal-B": 1, "propio-p1": 2, "propio-p6": 2}
    assert resumen["modelo"]["sha256"] == n25.huella(tmp_path / "palabras.json")
    assert "corpus22" not in json.dumps(resumen["senas_base_por_dataset"])
    # Se retoma: con todo guardado, volver a correr no entrena nada y da el mismo modelo.
    antes = (tmp_path / "palabras.json").read_bytes()
    n25.correr(tmp_path, tmp_path / "p5.json", tmp_path / "resumen.json", fabrica_modelo=None, fabrica_p5=None,
               paralelo=False, preparados=preparados, revisar_huellas=False)
    assert (tmp_path / "palabras.json").read_bytes() == antes


def test_el_modelo_publicado_es_el_de_n25_y_la_pagina_da_lo_mismo():
    """Lo que verifica make modelos (descargar_modelos.HUELLAS) es el modelo que salió de N25, con la temperatura y el
    umbral de su P5, y la página (web/gru.js) da lo mismo que Python."""
    from lsm.descargar_modelos import HUELLAS
    from lsm.publicar_demo import RAIZ
    r = json.loads((RAIZ / "resultados" / "n25_modelo_pagina.json").read_text(encoding="utf-8"))
    p5 = json.loads((RAIZ / "resultados" / "p5_no_se_pagina_a.json").read_text(encoding="utf-8"))
    paridad = json.loads((RAIZ / "resultados" / "n25_paridad_pagina.json").read_text(encoding="utf-8"))
    tamano, prefijo = HUELLAS["palabras.json"]
    assert r["modelo"]["bytes"] == tamano and r["modelo"]["sha256"].startswith(prefijo)
    assert paridad["modelo_sha256"] == r["modelo"]["sha256"]
    assert paridad["paridad_js"]["misma_glosa"] == 1.0 and paridad["paridad_js"]["max_diferencia"] < 1e-5
    assert r["modelo"]["temperatura"] == p5["temperatura_final"]
    assert r["modelo"]["umbral"] == p5["umbral_operacion"]["umbral"]
    assert p5["personas_validadas"] == list(n25.PLIEGUES_P5)
    assert set(r["senas_base_por_dataset"]) == {"uaemex", "iteso", "cicese"}
    assert set(r["senas_extra_por_persona"]) == set(n25.PERSONAS_EXTRA)
    assert r["datos_sha256"] == {str(k): v for k, v in n25.HUELLAS.items()}
