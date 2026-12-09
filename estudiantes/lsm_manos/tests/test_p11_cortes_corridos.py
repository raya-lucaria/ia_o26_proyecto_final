"""P11 (N7): la receta corrida, la regla de selección y la confirmación de una sola vez,
con log P falsos en un directorio temporal (sin entrenar ni cargar UAEMex)."""

import dataclasses
import json

import numpy as np
import pytest

from lsm.palabras.experimentos import p11_cortes_corridos as p11
from lsm.palabras.experimentos import p9_confirmacion as p9

K = 5


@pytest.fixture
def entorno_falso(tmp_path, monkeypatch):
    """P9 congelado con dos miembros, etiquetas de 4 señas por persona y cachés vacíos."""
    salida_p9 = tmp_path / "p9.json"
    salida_p9.write_text(json.dumps({"candidato_congelado": {
        "pesos": [["gru_a", "normal", 0.5], ["tcn_b", "normal", 0.5]], "miembros": ["gru_a", "tcn_b"]}}))
    monkeypatch.setattr(p9, "SALIDA", salida_p9)
    monkeypatch.setattr(p9, "CACHE", tmp_path / "p9_cache")
    monkeypatch.setattr(p11, "CACHE", tmp_path / "p11_cache")
    monkeypatch.setattr(p11, "SALIDA", tmp_path / "p11.json")
    y = np.array([0, 1, 2, 3])
    monkeypatch.setattr(p9, "etiquetas", lambda pliegues: ({p: y for p in pliegues}, K))
    return y


def escribir(nombre, persona, aciertos, y):
    """log P de un miembro que acierta las primeras `aciertos` señas de la persona."""
    L = np.full((len(y), K), -5.0)
    for i, clase in enumerate(y):
        L[i, clase if i < aciertos else (clase + 1) % K] = 0.0
    ruta = p11.archivo(nombre, persona)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    np.savez(ruta, normal=L)


def llenar(y, aciertos_p9, aciertos_corr, pliegues):
    for p, a, b in zip(pliegues, aciertos_p9, aciertos_corr):
        for m in ("gru_a", "tcn_b"):
            escribir(m, p, a, y)
            escribir(m + p11.SUFIJO, p, b, y)


def test_el_miembro_corrido_solo_cambia_el_corrimiento():
    nombre = "tres_aumgru_s0"
    original = p9.MIEMBROS[nombre].modelo().config
    corrido = p11.MiembroCorrido(nombre).modelo().config
    assert corrido.corrimiento == p11.CORRIMIENTO > 0
    assert dataclasses.replace(corrido, corrimiento=0.0) == original


def test_receta_corrida_usa_los_mismos_pesos(entorno_falso):
    assert p11.receta_corrida() == [("gru_a_corr", "normal", 0.5), ("tcn_b_corr", "normal", 0.5)]


def test_pasa_si_sube_y_mejoran_cuatro_de_seis(entorno_falso):
    llenar(entorno_falso, [2] * 6, [3, 3, 3, 3, 2, 2], p11.SELECCION)
    p11.seleccionar()
    s = json.loads(p11.SALIDA.read_text())["seleccion"]
    assert s["pasa"] and s["candidato_congelado"]
    assert s["cortes_corridos"]["contra_p9"]["personas_que_mejoran"] == 4


def test_no_pasa_si_solo_mejoran_tres(entorno_falso):
    llenar(entorno_falso, [2] * 6, [4, 4, 4, 2, 2, 2], p11.SELECCION)
    p11.seleccionar()
    assert not json.loads(p11.SALIDA.read_text())["seleccion"]["pasa"]
    with pytest.raises(SystemExit, match="no pasó"):
        p11.confirmar()


def test_la_confirmacion_se_hace_una_sola_vez(entorno_falso):
    llenar(entorno_falso, [2] * 6, [3] * 6, p11.SELECCION)
    p11.seleccionar()
    llenar(entorno_falso, [2] * 3, [3] * 3, p11.CONFIRMACION)
    p11.confirmar()
    assert json.loads(p11.SALIDA.read_text())["confirmacion"]["confirmado"]
    with pytest.raises(SystemExit, match="no se repite"):
        p11.confirmar()


def test_avisa_si_faltan_miembros(entorno_falso):
    with pytest.raises(SystemExit, match="faltan miembros"):
        p11.seleccionar()


def escribir_robustez(nombre, persona, aciertos_por_corte, y):
    datos = {}
    for corte in ((0.0, 0.0),) + p11.CORTES_DE_PRUEBA:
        a = aciertos_por_corte(p11.clave(corte))
        L = np.full((len(y), K), -5.0)
        for i, clase in enumerate(y):
            L[i, clase if i < a else (clase + 1) % K] = 0.0
        datos[f"normal|{p11.clave(corte)}"] = L
    ruta = p11.archivo_robustez(nombre, persona)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    np.savez(ruta, **datos)


def test_robustez_compara_la_media_de_los_ocho_cortes(entorno_falso, monkeypatch, tmp_path):
    monkeypatch.setattr(p11, "CACHE_ROBUSTEZ", tmp_path / "robustez")
    y = entorno_falso
    for i, p in enumerate(p11.SELECCION):
        for m in ("gru_a", "tcn_b"):
            # Con el corte exacto los dos aciertan 3; con cortes corridos P9 baja a 1 y el
            # aumento aguanta 2, salvo en las dos últimas personas.
            escribir_robustez(m, p, lambda c: 3 if c == "exacto" else 1, y)
            escribir_robustez(m + p11.SUFIJO, p, lambda c, i=i: 3 if c == "exacto" else (2 if i < 4 else 1), y)
    p11.robustez()
    r = json.loads(p11.SALIDA.read_text())["robustez"]
    assert r["mas_robusto"]
    assert r["cortes_corridos_media_de_cortes"]["contra_p9"]["personas_que_mejoran"] == 4
    assert r["top1_por_corte"]["p9"]["exacto"] == r["top1_por_corte"]["cortes_corridos"]["exacto"] == 0.75
