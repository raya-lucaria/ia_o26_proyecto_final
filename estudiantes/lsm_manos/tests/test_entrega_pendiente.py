import sys

import numpy as np
import pytest

from lsm.descargar_modelos import verificar
from lsm.palabras.experimentos.p8_holm import holm
from lsm.palabras.experimentos.p9_prueba_final import main, separar, wilson
from lsm.palabras.exportar import calibracion, recalibrar_modelo


def test_modelo_incorrecto_no_pasa_verificacion(tmp_path):
    ruta = tmp_path / "palabras.json"
    ruta.write_text("modelo viejo")
    with pytest.raises(ValueError, match="tamaño"):
        verificar(ruta, "palabras.json")


def test_umbral_operativo_del_resultado_p5():
    temperatura, umbral = calibracion("resultados/p5_no_se_pagina.json")
    assert temperatura > 0
    assert umbral == 0.3


def test_recalibrar_conserva_pesos_y_exige_resultado(tmp_path):
    original = {"tipo": "ensamble", "pesos": "float16", "params": {"V": {"float16": "AA=="}}, "umbral": 0}
    nuevo = recalibrar_modelo(original, "resultados/p5_no_se_pagina.json")
    assert nuevo["umbral"] == 0.3
    assert nuevo["params"] is original["params"]
    assert original["umbral"] == 0
    with pytest.raises(FileNotFoundError):
        recalibrar_modelo(original, tmp_path / "ausente.json")
    with pytest.raises(ValueError, match="no parece"):
        recalibrar_modelo({"params": {}}, "resultados/p5_no_se_pagina.json")


def test_holm_es_monotono_y_controla_familia():
    salida = holm({"a": 0.01, "b": 0.02, "c": 0.5})
    assert salida == {"a": 0.03, "b": 0.04, "c": 0.5}


def test_prueba_final_separa_personas_y_exige_ambas():
    entrena, prueba = separar(np.array(["uaemex-01", "uaemex-10", "uaemex-11"]),
                              ("uaemex-10", "uaemex-11"))
    assert entrena.tolist() == [True, False, False]
    assert prueba.tolist() == [False, True, True]
    with pytest.raises(ValueError, match="faltan"):
        separar(np.array(["uaemex-01", "uaemex-10"]), ("uaemex-10", "uaemex-11"))


def test_intervalo_descriptivo_y_guardia_cli(tmp_path, monkeypatch, capsys):
    bajo, alto = wilson(5, 10)
    assert 0 < bajo < 0.5 < alto < 1
    monkeypatch.setattr(sys, "argv", ["p9_prueba_final", "--salida", str(tmp_path / "final.json")])
    with pytest.raises(SystemExit):
        main()
    assert "--ejecutar-final" in capsys.readouterr().err
    assert not (tmp_path / "final.json").exists()
