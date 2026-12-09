"""P14: la prueba por celdas (en comun) y las piezas del experimento con el CICESE."""

import numpy as np

from lsm.palabras.experimentos import p14_cicese as p14
from lsm.palabras.experimentos.comun import prueba_por_celdas


def test_una_celda_no_basta_y_muchas_si():
    persona = np.repeat(np.array(["p1"] * 11 + ["p2"] * 11), 10)
    glosa = np.repeat(np.tile(np.arange(11), 2), 10)
    base = np.zeros(220, bool)
    una = base.copy()
    una[:10] = True
    assert prueba_por_celdas(base, una, persona, glosa, volteos=2000)["p"] == 1.0
    muchas = base.copy()
    muchas[::10] = True  # una seña más en cada una de las 22 celdas
    r = prueba_por_celdas(base, muchas, persona, glosa, volteos=2000)
    assert r["celdas"] == 22 and r["celdas_que_mejoran"] == 22 and r["p"] < 0.01


def test_tareas_y_permutacion_fija():
    assert ("base", p14.WEBCAM) in p14.tareas() or p14.archivo("base", p14.WEBCAM).exists()
    assert not any(v == "base" and p != p14.WEBCAM for v, p in p14.tareas()), "base de UAEMex es el caché de P9"
    a = p14.permutacion_fija("propio-p1", 0, 40)
    assert np.array_equal(a, p14.permutacion_fija("propio-p1", 0, 40)) and (a != np.arange(40)).all()


def test_las_glosas_de_t5_que_tiene_el_cicese():
    glosas = ["ALTO", "BONITO", "GRACIAS", "GORDO", "NOS-VEMOS", "POR-FAVOR", "SORDO", "BUENOS-DIAS"]
    assert p14.glosas_t5_en_cicese(glosas) == ["BONITO", "GRACIAS", "NOS-VEMOS", "POR-FAVOR", "SORDO"]
