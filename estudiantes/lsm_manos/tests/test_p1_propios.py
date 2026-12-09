"""P1 con el dataset propio y el modelo de la página (N3): pliegues elegidos y comparación por celdas."""

import json
import sys

import numpy as np
import pytest

from lsm.palabras.conjunto import Secuencias
from lsm.palabras.experimentos import comun
from lsm.palabras.experimentos import p1_reconocimiento as p1
from lsm.palabras.experimentos.p1_reconocimiento import comparar_con_referencia
from lsm.palabras.modelos import MODELOS

PERSONAS = ["uaemex-01", "uaemex-02", "iteso-0", "propio-p1", "propio-p2"]


def _ident(p, k):
    return f"sesion_{p.split('-')[1]}_2026-12-01-10-00/{k:04d}" if p.startswith("propio-") else f"{p}/{k}"


def _datos(rng, personas=PERSONAS):
    persona = np.repeat(personas, 6)
    y = np.tile(np.arange(3), 2 * len(personas))
    X = rng.normal(0, 1, (len(y), 4, 2)) + y[:, None, None]
    dataset = np.array([p.split("-")[0] for p in persona])
    ident = np.array([_ident(p, k) for k, p in enumerate(persona)])
    datos = Secuencias(X, np.array([f"G{k}" for k in y]), persona, dataset, ident)
    return datos, y


def test_dejando_fuera_solo_los_pliegues_pedidos():
    datos, y = _datos(np.random.default_rng(0))
    por_persona, salidas = comun.dejando_una_persona_fuera(MODELOS["knn"], datos, datos.X, y, 3, procesos=1,
                                                           personas=["propio-p2", "propio-p1"])
    assert sorted(por_persona) == sorted(salidas) == ["propio-p1", "propio-p2"]
    assert len(salidas["propio-p1"][1]) == 6
    todos, _ = comun.dejando_una_persona_fuera(MODELOS["knn"], datos, datos.X, y, 3, procesos=1)
    assert sorted(todos) == ["propio-p1", "propio-p2", "uaemex-01", "uaemex-02"]
    assert todos["propio-p1"] == por_persona["propio-p1"]


def test_no_acepta_pliegues_que_no_son_de_validacion():
    datos, y = _datos(np.random.default_rng(0))
    for ajena in ("iteso-0", "uaemex-03"):  # ITESO solo entrena; uaemex-03 no viene en los datos
        with pytest.raises(ValueError, match="no son personas de validación"):
            comun.dejando_una_persona_fuera(MODELOS["knn"], datos, datos.X, y, 3, procesos=1, personas=[ajena])


@pytest.mark.parametrize("reservada", ["uaemex-10", "uaemex-11", "propio-p4"])
@pytest.mark.parametrize("pliegues", [None, "la reservada", "otro"])
def test_falla_si_los_datos_traen_a_alguien_reservado(reservada, pliegues):
    """Aunque los datos no hayan pasado por preparar: la reservada entraría a entrenar en todos los pliegues."""
    datos, y = _datos(np.random.default_rng(0), PERSONAS + [reservada])
    personas = {None: None, "la reservada": [reservada], "otro": ["propio-p1"]}[pliegues]
    with pytest.raises(ValueError, match="reservados"):
        comun.dejando_una_persona_fuera(MODELOS["knn"], datos, datos.X, y, 3, procesos=1, personas=personas)


def test_rechazar_reservadas_reconoce_una_sesion_p4_con_otro_alias():
    datos, _ = _datos(np.random.default_rng(0))
    comun.rechazar_reservadas(datos)  # sin reservadas no pasa nada
    datos.ident[datos.persona == "propio-p2"] = [f"sesion_p4_2026-12-06-10-00/{k:04d}" for k in range(6)]
    with pytest.raises(ValueError, match="sesion_p4_2026-12-06-10-00"):
        comun.rechazar_reservadas(datos)


def test_preparar_quita_uaemex_10_y_11_pero_falla_con_p4(monkeypatch):
    con_prueba, _ = _datos(np.random.default_rng(0), PERSONAS + ["uaemex-10", "uaemex-11"])
    monkeypatch.setattr(comun, "cargar", lambda *a, **k: con_prueba)
    datos, _, _, prueba = comun.preparar(["falso.npz"])
    assert prueba == ["uaemex-10", "uaemex-11"] and not set(prueba) & set(datos.persona)
    con_p4, _ = _datos(np.random.default_rng(0), PERSONAS + ["uaemex-10", "uaemex-11", "propio-p4"])
    monkeypatch.setattr(comun, "cargar", lambda *a, **k: con_p4)
    with pytest.raises(ValueError, match="propio-p4"):
        comun.preparar(["falso.npz"])


def test_glosas_de_las_demas_son_las_de_la_otra_persona():
    datos, _ = _datos(np.random.default_rng(0))
    datos.glosa[datos.persona == "propio-p1"] = "P1"  # (los arreglos falsos son de 2 caracteres)
    datos.glosa[datos.persona == "uaemex-01"] = "UA"  # no es del dataset propio: no cuenta
    otras = p1.glosas_de_las_demas(datos, ["propio-p1", "propio-p2"])
    assert otras["propio-p2"] == {"P1"}
    assert otras["propio-p1"] == {"G0", "G1", "G2"}


def test_main_entrena_con_recortes_solo_los_pliegues_pedidos_y_guarda_las_sesiones(tmp_path, monkeypatch):
    datos, y = _datos(np.random.default_rng(0))
    llamadas = []
    def preparar_falso(rutas, recortes=None):
        llamadas.append((rutas, recortes))
        return datos, y, ["G0", "G1", "G2"], ["uaemex-10", "uaemex-11"]
    monkeypatch.setattr(p1, "preparar", preparar_falso)
    rutas = {n: tmp_path / f"{n}.npz" for n in ("uaemex", "iteso", "propios", "recortes")}
    for r in rutas.values():
        r.write_bytes(r.name.encode())
    salida = tmp_path / "p1.json"
    monkeypatch.setattr(sys, "argv", ["p1", str(rutas["uaemex"]), "--iteso", str(rutas["iteso"]),
                                      "--propios", str(rutas["propios"]), "--recortes", str(rutas["recortes"]),
                                      "--modelos", "knn", "--personas", "propio-p2", "--procesos", "1",
                                      "--salida", str(salida)])
    p1.main()
    assert llamadas == [([rutas["uaemex"], rutas["iteso"], rutas["propios"]], rutas["recortes"])]
    d = json.loads(salida.read_text())
    assert d["datos"]["recortes"] == str(rutas["recortes"])
    assert sorted(d["datos"]["huellas_sha256"]) == sorted(map(str, rutas.values()))
    assert d["datos"]["personas_validacion"] == ["propio-p2"]
    assert list(d["modelos"]["knn"]["por_persona"]) == ["propio-p2"]
    assert d["datos"]["sesiones_propias"] == {"sesion_p1_2026-12-01-10-00": 6, "sesion_p2_2026-12-01-10-00": 6}


def _uno(k, K=3):
    return np.eye(K)[k]


def test_comparar_con_referencia_por_celdas_y_glosas_vistas():
    glosas = ["A", "B", "C"]
    y1 = np.array([0, 0, 1, 1])  # p1: A y B; la otra persona solo grabó A
    y2 = np.array([0, 0])
    salidas = {"propio-p1": (_uno([0, 0, 1, 2]), y1),  # acierta A, A, B; falla una B
               "propio-p2": (_uno([0, 0]), y2),
               "uaemex-01": (_uno([2]), np.array([2]))}  # no viene en la referencia: no cuenta
    referencia = {"P": np.concatenate([_uno([1, 1, 1, 1]), _uno([0, 1])]),  # p1 solo acierta B; p2, una A
                  "y": np.concatenate([y1, y2]), "persona": np.array(["propio-p1"] * 4 + ["propio-p2"] * 2)}
    otras = {"propio-p1": {"A"}, "propio-p2": {"A", "B"}}
    c = comparar_con_referencia(salidas, glosas, referencia, otras)
    assert sorted(c["por_persona"]) == ["propio-p1", "propio-p2"]
    assert np.isclose(c["top1"], 5 / 6) and np.isclose(c["top1_referencia"], 3 / 6)
    p1 = c["por_persona"]["propio-p1"]
    assert (p1["glosas_vistas_con_webcam"], p1["glosas_no_vistas_con_webcam"]) == (1, 1)
    assert (p1["top1_glosas_vistas"], p1["top1_glosas_vistas_referencia"]) == (1.0, 0.0)
    assert (p1["top1_glosas_no_vistas"], p1["top1_glosas_no_vistas_referencia"]) == (0.5, 1.0)
    assert c["por_persona"]["propio-p2"]["top1_glosas_no_vistas"] is None
    celdas = c["prueba_por_celdas"]  # (p1, A) +1, (p1, B) −0.5, (p2, A) +0.5
    assert (celdas["celdas"], celdas["celdas_que_mejoran"], celdas["celdas_que_empeoran"]) == (3, 2, 1)
    assert np.isclose(celdas["diferencia_media"], (1 - 0.5 + 0.5) / 3)


def test_comparar_con_referencia_exige_las_mismas_senas_en_el_mismo_orden():
    y = np.array([0, 1])
    referencia = {"P": _uno([0, 1]), "y": y[::-1], "persona": np.array(["propio-p1"] * 2)}
    with pytest.raises(ValueError):
        comparar_con_referencia({"propio-p1": (_uno([0, 1]), y)}, ["A", "B", "C"], referencia, {})
    assert comparar_con_referencia({"uaemex-01": (_uno([0]), y[:1])}, ["A", "B", "C"], referencia, {}) is None
