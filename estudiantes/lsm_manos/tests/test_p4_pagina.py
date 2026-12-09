"""P4 con el modelo de la página (N3): las métricas y la curva, con una capa de salida falsa."""

import json
from types import SimpleNamespace

import numpy as np
import pytest

from lsm.palabras.adaptar import adaptar_salida_pagina
from lsm.palabras.conjunto import Secuencias
from lsm.palabras.experimentos import p4_adaptacion as p4


def test_solo_sus_glosas_quita_a_las_demas_de_la_competencia():
    params = {"V": np.eye(3), "c": np.zeros(3)}
    R = np.array([[0.0, 1.0, 0.9], [0.0, 0.2, 1.0]])  # la 1.ª gana la glosa 1; la 2.ª, la 2
    y = np.array([2, 2])
    assert p4.aciertos_pagina(params, R, y)[0] == 0.5
    assert p4.aciertos_pagina(params, R, y, columnas=[0, 2])[0] == 1.0


def test_la_curva_parte_del_modelo_sin_tocar_y_adaptar_ayuda():
    rng = np.random.default_rng(0)
    K, D, por_glosa = 6, 4, 10
    y = np.repeat([1, 3, 4], por_glosa)
    R = rng.normal(0, 1, (len(y), D)) + 3 * np.eye(D)[y % D]  # cada glosa en su dirección
    modelo = {"glosas": [f"G{k}" for k in range(K)], "grus": [], "tcns": [],
              "params": {"V": rng.normal(0, 0.1, (K, D)).tolist(), "c": [0.0] * K}}
    curva, evaluadas, celdas = p4.curva_de_persona_pagina(modelo, R, y)
    assert evaluadas == 3 * (por_glosa - p4.K_MAXIMO)
    for k in curva:
        assert curva[k]["top1_solo_sus_glosas"] >= curva[k]["top1"]
    assert curva["5"]["top1"] > curva["0"]["top1"]
    # Una celda por glosa de la persona, y su media sobre las celdas es la del top-1 entre sus glosas
    # (todas las celdas tienen las mismas señas evaluadas).
    for k in p4.KS:
        assert sorted(celdas[k]) == [1, 3, 4]
        assert np.isclose(np.mean(list(celdas[k].values())), curva[str(k)]["top1_solo_sus_glosas"])


def _modelo_falso(K, D, rng):
    return {"glosas": [f"G{k}" for k in range(K)], "grus": [], "tcns": [],
            "params": {"V": rng.normal(0, 0.1, (K, D)).tolist(), "c": [0.0] * K}}


def test_celdas_contra_k0_cuenta_cada_persona_por_glosa():
    por_glosa = {"propio-a": {0: {1: 0.2, 3: 0.5}, 1: {1: 0.8, 3: 0.5}, 2: {1: 0.9, 3: 0.4}, 5: {1: 1.0, 3: 1.0}},
                 "propio-b": {0: {1: 0.0}, 1: {1: 1.0}, 2: {1: 1.0}, 5: {1: 1.0}}}
    celdas = p4.celdas_contra_k0(por_glosa)
    assert sorted(celdas) == ["1", "2", "5"]
    assert celdas["1"]["celdas"] == 3
    assert (celdas["1"]["celdas_que_mejoran"], celdas["1"]["celdas_que_empeoran"]) == (2, 0)
    assert (celdas["2"]["celdas_que_mejoran"], celdas["2"]["celdas_que_empeoran"]) == (2, 1)
    assert np.isclose(celdas["5"]["diferencia_media"], (0.8 + 0.5 + 1.0) / 3)


def test_transferencia_adapta_con_una_persona_y_evalua_a_otra_en_sus_glosas_comunes():
    rng = np.random.default_rng(1)
    K, D = 6, 4
    modelo = _modelo_falso(K, D, rng)
    centro = 3 * np.eye(D)
    y_de = np.repeat([1, 2, 3], 10)  # quien adapta: glosas 1, 2 y 3
    R_de = rng.normal(0, 1, (len(y_de), D)) + centro[y_de % D]
    y_a = np.repeat([2, 3, 5], 10)  # la otra persona comparte 2 y 3; la 5 no cuenta
    R_a = rng.normal(0, 1, (len(y_a), D)) + centro[y_a % D]
    t = p4.transferencia_pagina(modelo, R_de, y_de, R_a, y_a)
    assert t["glosas_comunes"] == 2 and t["senas_evaluadas"] == 20
    assert t["top1_adaptado_solo_glosas_adaptadas"] > t["top1_sin_adaptar_solo_glosas_adaptadas"]
    assert t["top1_adaptado_solo_glosas_adaptadas"] >= t["top1_adaptado"]
    assert t["celdas_solo_glosas_adaptadas"]["celdas"] == 2
    assert p4.transferencia_pagina(modelo, R_de, y_de, R_a[y_a == 5], y_a[y_a == 5]) is None
    # La 5 no se adaptó: se reporta aparte, con sus 10 señas.
    n = t["glosas_no_adaptadas"]
    assert (n["glosas"], n["senas_evaluadas"]) == (1, 10)
    assert 0 <= n["fraccion_contestada_con_glosa_adaptada"] <= 1
    solo_comunes = p4.transferencia_pagina(modelo, R_de, y_de, R_a[y_a != 5], y_a[y_a != 5])
    assert solo_comunes["glosas_no_adaptadas"] is None


def test_transferencia_adapta_solo_con_las_senas_de_quien_adapta():
    """Las dos personas hacen las glosas 1 y 2 en direcciones cruzadas: adaptar con quien adapta
    hace fallar a la otra; adaptar con las señas de la evaluada la haría acertar."""
    rng = np.random.default_rng(2)
    K, D = 4, 4
    modelo = _modelo_falso(K, D, rng)
    centro = 3 * np.eye(D)
    y = np.repeat([1, 2], 10)
    R_de = rng.normal(0, 0.3, (len(y), D)) + centro[y]
    R_a = rng.normal(0, 0.3, (len(y), D)) + centro[3 - y]  # la 1 donde la otra hace la 2, y al revés
    t = p4.transferencia_pagina(modelo, R_de, y, R_a, y)
    con_quien_adapta = adaptar_salida_pagina(modelo, R_de, y)["params"]
    con_la_evaluada = adaptar_salida_pagina(modelo, R_a, y)["params"]
    assert t["top1_adaptado"] == p4.aciertos_pagina(con_quien_adapta, R_a, y)[0]
    assert t["top1_adaptado"] < 0.5 < p4.aciertos_pagina(con_la_evaluada, R_a, y)[0]
    # Cambiar las señas de la evaluada no cambia lo adaptado: solo depende de R_de y y_de.
    otra = p4.transferencia_pagina(modelo, R_de, y, R_a[::-1].copy(), y[::-1].copy())
    assert otra["top1_adaptado"] == t["top1_adaptado"]


def test_entre_personas_nunca_compara_a_una_persona_consigo_misma():
    rng = np.random.default_rng(3)
    K, D = 6, 4
    modelo = _modelo_falso(K, D, rng)
    def resumen(glosas):
        y = np.repeat(glosas, 5)
        return rng.normal(0, 1, (len(y), D)) + 3 * np.eye(D)[y % D], y
    resumenes = {"propio-a": resumen([1, 2]), "propio-b": resumen([2, 3]), "propio-c": resumen([5])}
    entre = p4.entre_personas(modelo, resumenes)
    assert sorted(entre) == ["propio-a->propio-b", "propio-b->propio-a"]  # c no comparte glosas


def _datos_propios(personas, rng, sesion=None):
    persona = np.repeat(personas, 16)  # 8 por glosa: quedan señas para evaluar tras las K_MAXIMO
    glosa = np.array([f"G{k}" for k in np.tile(np.repeat([1, 2], 8), len(personas))])
    ident = np.array([f"{sesion or 'sesion_' + p.split('-')[1] + '_2026-12-01-10-00'}/{k:04d}"
                      for k, p in enumerate(persona)])
    return Secuencias(rng.normal(0, 1, (len(persona), 4, 2)), glosa, persona, np.full(len(persona), "propio"), ident)


def _correr_main_pagina(tmp_path, monkeypatch, datos):
    rng = np.random.default_rng(4)
    K, D = 4, 4
    ruta_modelo, ruta_propios = tmp_path / "palabras.json", tmp_path / "propios.npz"
    ruta_modelo.write_text(json.dumps(_modelo_falso(K, D, rng)))
    ruta_propios.write_bytes(b"falso")
    monkeypatch.setattr(p4, "cargar", lambda rutas: datos)
    centro = 3 * np.eye(D)
    monkeypatch.setattr(p4.pagina, "resumen", lambda modelo, X: rng.normal(0, 1, (len(X), D)) + centro[1])
    return p4.main_pagina(SimpleNamespace(pagina=ruta_modelo), ruta_propios)


def test_main_pagina_guarda_las_sesiones_y_compara_entre_personas_distintas(tmp_path, monkeypatch):
    datos = _datos_propios(["propio-p1", "propio-p2"], np.random.default_rng(5))
    salida = _correr_main_pagina(tmp_path, monkeypatch, datos)
    assert sorted(salida["entre_personas"]) == ["propio-p1->propio-p2", "propio-p2->propio-p1"]
    assert salida["procedencia"]["sesiones_propias"] == {"sesion_p1_2026-12-01-10-00": 16,
                                                         "sesion_p2_2026-12-01-10-00": 16}
    assert len(salida["modelo_sha256"]) == 64


@pytest.mark.parametrize("personas, sesion", [(["propio-p1", "propio-p4"], None),  # el alias p4
                                              (["propio-p1", "propio-x"], "sesion_p4_2026-12-06-10-00")])
def test_main_pagina_falla_con_sesiones_p4(tmp_path, monkeypatch, personas, sesion):
    datos = _datos_propios(personas, np.random.default_rng(6))
    if sesion:  # una sesión p4 importada con otro alias: la delata su nombre
        datos.ident[datos.persona == "propio-x"] = [f"{sesion}/{k:04d}" for k in range(16)]
    with pytest.raises(ValueError, match="reservados"):
        _correr_main_pagina(tmp_path, monkeypatch, datos)
