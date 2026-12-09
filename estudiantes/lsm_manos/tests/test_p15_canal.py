"""P15: las piezas del experimento con el canal (mismas reglas que P14, base = la variante cicese de P14)."""

import numpy as np

from lsm.palabras.experimentos import p14_cicese as p14
from lsm.palabras.experimentos import p15_canal as p15


def test_mismas_reglas_que_p14_y_base_de_p14():
    assert (p15.MEJORA_WEBCAM, p15.P_MAXIMA, p15.TOLERANCIA_UAEMEX) == (p14.MEJORA_WEBCAM, p14.P_MAXIMA, p14.TOLERANCIA_UAEMEX)
    assert p15.BASE == p14.CACHE / "cicese", "la base es la receta de hoy: la variante cicese de P14"
    assert set(p15.tareas()) <= {p15.WEBCAM, *p15.SELECCION}, "solo se entrena la variante canal"


def _leido(bien, persona, glosa, glosas):
    P = np.full((len(bien), len(glosas)), 0.1, np.float32)
    P[np.arange(len(bien)), np.where(bien, glosa, (glosa + 1) % len(glosas))] = 0.9
    salida = {"P": P, "y": glosa, "persona": persona, "glosas": np.array(glosas),
              "P_anterior": P[:2], "y_anterior": glosa[:2]}
    for q in set(persona):
        salida[f"importancia_{q}"] = np.full((len(p15.PARTES), p15.REPETICIONES), 0.0)
    return salida


def test_resumen_separa_las_glosas_con_muchas_senas_del_canal():
    glosas = ["GRACIAS", "NOS-VEMOS", "SORDO"]
    persona = np.array(["p1", "p1", "p1", "p2", "p2", "p2"])
    glosa = np.array([0, 1, 2, 0, 1, 2])
    base = _leido(np.array([0, 0, 0, 0, 0, 1], bool), persona, glosa, glosas)
    canal = _leido(np.array([1, 1, 0, 0, 1, 1], bool), persona, glosa, glosas)
    r = p15.resumen_webcam(canal, base, ["GRACIAS", "NOS-VEMOS"])
    assert np.isclose(r["diferencia"], 3 / 6)
    assert np.isclose(r["diferencia_por_persona"]["p1"], 2 / 3) and np.isclose(r["diferencia_por_persona"]["p2"], 1 / 3)
    assert np.isclose(r["top1_glosas_con_muchas_del_canal"], 3 / 4) and np.isclose(r["top1_otras_glosas"], 1 / 2)
