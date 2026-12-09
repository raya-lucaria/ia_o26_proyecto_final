"""N16: el modelo de la página con el CICESE, revisado solo con validación."""

import json
import re
from pathlib import Path

import numpy as np

from lsm.descargar_modelos import HUELLAS
from lsm.palabras.exportar import calibracion, ruta_no_se
from lsm.palabras.revisar_modelo_pagina import no_se, umbral_efectivo

RAIZ = Path(__file__).resolve().parents[1]
RESULTADOS = RAIZ / "resultados"


def test_no_se_como_la_pagina():
    P = np.array([[0.6, 0.3, 0.1], [0.25, 0.4, 0.35], [0.2, 0.2, 0.6], [0.5, 0.25, 0.25]])
    y = np.array([0, 1, 1, 1])
    r = no_se(P, y, umbral=0.45)  # responde la 0, la 2 y la 3; acierta solo la 0
    assert r["top1"] == 0.5 and r["responde"] == 0.75
    assert np.isclose(r["acierta_al_responder"], 1 / 3)
    assert r["no_se_cuando_fallaria"] == 0.0  # falla en la 2 y la 3, y responde en las dos


def test_el_modelo_de_n16_es_el_de_p14_cicese_y_la_pagina_da_lo_mismo():
    """El modelo de N16 (publicado hasta N25; desde N25 el publicado es otro, ver test_n25_pagina_a)."""
    n16 = json.loads((RESULTADOS / "n16_modelo_pagina.json").read_text(encoding="utf-8"))
    p14 = json.loads((RESULTADOS / "p14_cicese.json").read_text(encoding="utf-8"))["decision"]["webcam"]
    nuevo = n16["nuevo"]
    assert np.isclose(nuevo["top1"], p14["cicese"]["top1"])
    assert all(n16["armado"]["mismos_datos_que_entrenar_final"].values())
    assert n16["armado"]["objeto_contra_p14_cicese"]["misma_glosa"] == 1.0
    assert nuevo["paridad_js"]["misma_glosa"] == 1.0 and nuevo["paridad_js"]["max_diferencia"] < 1e-5
    assert nuevo["bytes"] == 6_371_828 and nuevo["sha256"].startswith("82e90217ee2b7b3c")
    assert n16["anterior"]["sha256"].startswith("70eae6361b4dde1a")


def test_solo_validacion():
    n16 = json.loads((RESULTADOS / "n16_modelo_pagina.json").read_text(encoding="utf-8"))
    assert set(n16["nuevo"]["top1_por_persona"]) == {"propio-p1", "propio-p2"}
    assert n16["senas"] == 220
    texto = json.dumps(n16)
    assert "uaemex-10" not in texto and "uaemex-11" not in texto and "p4" not in texto


def test_el_no_se_sale_del_p5_con_el_cicese():
    """La temperatura y el umbral del modelo nuevo son los de P5 corrido con la misma receta."""
    n16 = json.loads((RESULTADOS / "n16_modelo_pagina.json").read_text(encoding="utf-8"))
    tau, umbral = calibracion(RESULTADOS / "p5_no_se_pagina_cicese.json")
    assert (n16["nuevo"]["temperatura"], n16["nuevo"]["umbral"]) == (tau, umbral)
    viejo = n16["nuevo_con_p5_anterior"]  # la misma red con el «no sé» de antes
    assert (viejo["temperatura"], viejo["umbral"]) == calibracion(RESULTADOS / "p5_no_se_pagina.json")
    assert viejo["top1"] == n16["nuevo"]["top1"]  # la temperatura no cambia qué seña elige
    # P5 con el CICESE da umbral 0 → la página usa su 0.3, el mismo de antes: no cambia nada
    assert n16["nuevo"]["umbral_efectivo"] == viejo["umbral_efectivo"] == 0.3
    for k in ("responde", "acierta_al_responder", "no_se_cuando_fallaria"):
        assert n16["nuevo"][k] == viejo[k]


def test_umbral_efectivo_como_la_pagina():
    """web/en_vivo.js usa el umbral del modelo si es > 0; si no, UMBRAL_NO_SE."""
    js = (RAIZ / "web" / "en_vivo.js").read_text(encoding="utf-8")
    respaldo = float(re.search(r"export const UMBRAL_NO_SE = ([0-9.]+);", js).group(1))
    assert "modeloPalabras.umbral > 0 ? modeloPalabras.umbral : UMBRAL_NO_SE" in js
    assert umbral_efectivo(0.0) == umbral_efectivo(None) == respaldo == 0.3
    assert umbral_efectivo(0.45) == 0.45


def test_la_regla_de_operacion_de_p5_con_el_cicese_da_0():
    """Ningún umbral de la curva cumple exactitud ≥ 0.55 y cobertura ≥ 0.40 (en 0.3 la cobertura es 0.399)."""
    p5 = json.loads((RESULTADOS / "p5_no_se_pagina_cicese.json").read_text(encoding="utf-8"))
    curva = p5["calibrado"]["curva"]
    assert not [c for c in curva if c["exactitud"] >= 0.55 and c["cobertura"] >= 0.40]
    assert p5["umbral_operacion"]["umbral"] == p5["umbral_elegido"]["umbral"] == 0.0
    en_03 = next(c for c in curva if abs(c["umbral"] - 0.3) < 1e-9)
    assert 0.39 < en_03["cobertura"] < 0.40 and en_03["exactitud"] >= 0.55


def test_p5_con_el_cicese_valida_a_las_mismas_personas():
    antes = json.loads((RESULTADOS / "p5_no_se_pagina.json").read_text(encoding="utf-8"))
    ahora = json.loads((RESULTADOS / "p5_no_se_pagina_cicese.json").read_text(encoding="utf-8"))
    assert ahora["modelo"] == antes["modelo"] == "pagina"
    assert any("cicese" in d for d in ahora["datos"]) and not any("cicese" in d for d in antes["datos"])
    assert ahora["personas_validadas"] == sorted(antes["calibrado"]["temperatura_por_persona"])
    assert sorted(ahora["calibrado"]["temperatura_por_persona"]) == ahora["personas_validadas"]
    assert ahora["criterio"] == antes["criterio"]
    assert ahora["umbral_operacion"]["criterio"] == antes["umbral_operacion"]["criterio"]


def test_exportar_con_cicese_usa_su_p5():
    assert ruta_no_se(None, cicese=Path("datos/secuencias_cicese.npz")).name == "p5_no_se_pagina_cicese.json"
    assert ruta_no_se(None, cicese=None).name == "p5_no_se_pagina.json"
    assert ruta_no_se(Path("otro.json"), cicese=Path("x")) == Path("otro.json")
