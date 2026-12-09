"""B1 con datos falsos: las guardias y las cuentas, sin abrir la prueba final real."""

import sys

import numpy as np
import pytest

from lsm.palabras.conjunto import Secuencias
from lsm.palabras.experimentos import b1_prueba_final as b1


def _datos(personas, idents, glosas):
    n = len(personas)
    return Secuencias(np.zeros((n, 3, 4, 2)), np.array(glosas), np.array(personas), np.array(["x"] * n),
                      np.array(idents))


def test_sin_la_opcion_no_abre_la_prueba(tmp_path, monkeypatch, capsys):
    salida = tmp_path / "b1.json"
    monkeypatch.setattr(sys, "argv", ["b1", str(tmp_path / "palabras.json"), "--salida", str(salida)])
    with pytest.raises(SystemExit):
        b1.main()
    assert "--ejecutar-final" in capsys.readouterr().err
    assert not salida.exists()


def test_no_sobrescribe_una_prueba_ya_corrida(tmp_path, monkeypatch, capsys):
    salida = tmp_path / "b1.json"
    salida.write_text("{}")
    monkeypatch.setattr(sys, "argv", ["b1", str(tmp_path / "palabras.json"), "--ejecutar-final",
                                      "--salida", str(salida)])
    with pytest.raises(SystemExit):
        b1.main()
    assert "no se sobrescribe" in capsys.readouterr().err
    assert salida.read_text() == "{}"


def test_solo_mide_el_modelo_publicado(tmp_path):
    otro = tmp_path / "palabras.json"
    otro.write_text('{"glosas": []}')
    with pytest.raises(ValueError, match="publicado"):
        b1.comprobar_publicado(otro)


def test_de_p4_solo_entra_la_sesion_limpia():
    datos = _datos(["uaemex-10", "uaemex-11", "propio-p4", "propio-p4", "uaemex-01"],
                   ["u10", "u11", f"{b1.SESION_LIMPIA}/0", "sesion_p4_2026-12-06-20-32/0", "u01"],
                   ["A", "B", "A", "B", "A"])
    prueba, excluidas = b1.elegir_prueba(datos)
    assert prueba.tolist() == [True, True, True, False, False]
    assert excluidas == 1


def test_falla_si_falta_una_persona_reservada():
    datos = _datos(["uaemex-10", "propio-p4"], ["u10", f"{b1.SESION_LIMPIA}/0"], ["A", "A"])
    with pytest.raises(ValueError, match="uaemex-11"):
        b1.elegir_prueba(datos)


def test_mide_por_persona_con_el_no_se_de_la_pagina(monkeypatch):
    modelo = {"glosas": ["A", "B", "C"], "umbral": 0}
    datos = _datos(["uaemex-10", "uaemex-10", "uaemex-11", "propio-p4"], ["a", "b", "c", "d"], ["A", "B", "C", "A"])
    P = np.array([[0.8, 0.1, 0.1],   # acierta y responde
                  [0.5, 0.4, 0.1],   # falla y responde
                  [0.2, 0.2, 0.6],   # acierta
                  [0.25, 0.5, 0.25]])  # falla
    monkeypatch.setattr(b1, "probabilidades", lambda m, X: P)
    r = b1.medir(modelo, datos)
    assert r["umbral_efectivo"] == 0.3  # umbral 0 en el modelo: la página usa su 0.3 de respaldo
    assert r["por_persona"]["uaemex-10"]["top1"] == 0.5
    assert r["por_persona"]["uaemex-10"]["top5"] == 1.0
    assert r["por_persona"]["propio-p4"]["top1"] == 0.0
    assert r["top1_media_uaemex_10_11"] == 0.75
    assert r["top1_media_personas"] == pytest.approx(0.5)


def test_falla_si_la_prueba_trae_glosas_que_el_modelo_no_conoce():
    with pytest.raises(ValueError, match="ZORRO"):
        b1.medir({"glosas": ["A"]}, _datos(["uaemex-10"], ["a"], ["ZORRO"]))
