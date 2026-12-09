"""Pruebas de la mejora continua en modo seguro (Paso 33).

Comprueban las promesas:
    - los parámetros nunca salen de sus topes (ni a mano ni por la búsqueda);
    - sin versión aprobada se usan los de fábrica, y un archivo dañado no rompe nada;
    - el banco es determinista (mismos números siempre);
    - la compuerta rechaza una "mejora" que empeora un caso protegido;
    - proponer NUNCA cambia la versión activa; solo aprobar;
    - aprobar crea una versión nueva; siempre se puede volver atrás;
    - una propuesta hecha sobre otra versión ya no se aprueba a ciegas;
    - la edición usa la versión activa;
    - el panel solo existe para la administradora.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_mejora_continua.py
"""

import json

import pytest

from genevieve import self_improve, tuning
from genevieve.color_grade import Look, current_strength, plan_grade, standard


@pytest.fixture
def carpeta(tmp_path, monkeypatch):
    """Una carpeta compartida vacía para cada prueba (y la que lee la edición)."""
    monkeypatch.setenv("GENEVIEVE_SHARED_ROOT", str(tmp_path))
    return tmp_path


@pytest.fixture(scope="module")
def banco():
    return self_improve.Benchmark()


# --- Parámetros y versiones ---------------------------------------------------------------


def test_los_topes_no_se_pueden_cruzar(carpeta):
    with pytest.raises(tuning.TuningError, match="topes"):
        tuning.adopt({"color.strength": 0.99}, "a mano", "yo", carpeta)
    with pytest.raises(tuning.TuningError, match="desconocidos"):
        tuning.adopt({"color.inventado": 1}, "a mano", "yo", carpeta)
    assert tuning.versions(carpeta) == []


def test_sin_version_aprobada_se_usan_los_de_fabrica(carpeta):
    assert tuning.active_values(carpeta) == tuning.defaults()
    (carpeta / "tuning").mkdir()
    (carpeta / "tuning" / "active.json").write_text("{dañado")
    assert tuning.active_values(carpeta) == tuning.defaults()


def test_aprobar_crea_version_y_siempre_se_puede_volver(carpeta):
    v1 = tuning.adopt({"color.strength": 0.7}, "prueba", "yo", carpeta)
    v2 = tuning.adopt({"color.strength": 0.5}, "prueba", "yo", carpeta)
    assert (v1, v2) == ("v0001", "v0002") and tuning.value("color.strength", carpeta) == 0.5
    tuning.activate(v1, carpeta)
    assert tuning.value("color.strength", carpeta) == 0.7 and len(tuning.versions(carpeta)) == 2
    tuning.factory_reset(carpeta)
    assert tuning.active_values(carpeta) == tuning.defaults() and len(tuning.versions(carpeta)) == 2
    with pytest.raises(tuning.TuningError):
        tuning.activate("v0099", carpeta)


def test_la_edicion_usa_la_version_activa(carpeta):
    lavada = Look(brightness=0.5, low=0.3, high=0.7, red=0.6, green=0.5, blue=0.4, saturation=0.3)
    antes = plan_grade(lavada)
    tuning.adopt({"color.strength": 0.3, "color.target_warmth": 0.0}, "prueba", "yo", carpeta)
    despues = plan_grade(lavada)
    assert current_strength() == 0.3 and standard().warmth == 0.0
    assert abs(despues.red_gain - 1) < abs(antes.red_gain - 1)   # corrige menos


# --- Banco y compuerta ----------------------------------------------------------------------


def test_el_banco_es_determinista(banco):
    assert banco.evaluate(tuning.defaults()) == self_improve.Benchmark().evaluate(tuning.defaults())


def test_la_busqueda_nunca_sale_de_los_topes(banco):
    mejor = self_improve.search(banco, tuning.defaults())
    assert tuning.check(mejor) == mejor


def test_la_compuerta_protege_lo_hecho_a_proposito():
    antes = {"azulada": 0.05, "escenario_rojo": 0.05, "total": 0.05}
    mucho_mejor_pero_borra_el_rojo = {"azulada": 0.01, "escenario_rojo": 0.06, "total": 0.035}
    ok, motivo = self_improve.passes_gate(antes, mucho_mejor_pero_borra_el_rojo)
    assert not ok and "escenario_rojo" in motivo
    poco = {"azulada": 0.0495, "escenario_rojo": 0.05, "total": 0.0498}
    assert self_improve.passes_gate(antes, poco) == (False, "no mejora lo suficiente el total")
    assert self_improve.passes_gate(antes, {"azulada": 0.04, "escenario_rojo": 0.05, "total": 0.045})[0]


# --- Proponer y decidir ---------------------------------------------------------------------


def test_proponer_no_cambia_nada_y_aprobar_si(carpeta):
    propuesta = self_improve.propose(carpeta)
    assert propuesta is not None and propuesta["status"] == "pendiente"
    assert tuning.active_version(carpeta) is None and tuning.active_values(carpeta) == tuning.defaults()
    version = self_improve.decide(propuesta["id"], True, "genevieve@ejemplo.mx", carpeta)
    assert version == "v0001" and tuning.active_values(carpeta) == propuesta["values"]
    guardada = json.loads((carpeta / "tuning" / "proposals" / f"{propuesta['id']}.json").read_text())
    assert guardada["status"] == "aprobada" and guardada["decided_by"] == "genevieve@ejemplo.mx"
    with pytest.raises(tuning.TuningError, match="ya se decidió"):
        self_improve.decide(propuesta["id"], True, "yo", carpeta)


def test_una_propuesta_vieja_no_se_aprueba_a_ciegas(carpeta):
    propuesta = self_improve.propose(carpeta)
    tuning.adopt({"color.strength": 0.4}, "otro cambio", "yo", carpeta)
    with pytest.raises(tuning.TuningError, match="cambió"):
        self_improve.decide(propuesta["id"], True, "yo", carpeta)
    assert self_improve.decide(propuesta["id"], False, "yo", carpeta) is None
    assert self_improve.list_proposals(carpeta) == []


def test_un_id_raro_no_lee_otros_archivos(carpeta):
    with pytest.raises(tuning.TuningError):
        self_improve.decide("../../etc/passwd", True, "yo", carpeta)


# --- Panel ----------------------------------------------------------------------------------


def test_el_panel_solo_existe_para_la_administradora(tmp_path, monkeypatch):
    from test_lista_de_espera import ADMIN, _app
    from test_web import _cliente, _csrf, _entrar
    monkeypatch.setenv("GENEVIEVE_SHARED_ROOT", str(tmp_path / "shared"))
    app = _app(tmp_path, activa=False)
    app.state.settings.shared_root = tmp_path / "shared"
    otra = _cliente(app)
    _entrar(otra, "artista@ejemplo.mx")
    assert otra.get("/admin/mejoras").status_code == 404
    assert otra.post("/admin/mejoras/buscar", data={"csrf_token": _csrf(otra)}).status_code == 404
    admin = _cliente(app)
    _entrar(admin, ADMIN)
    assert "Mejora continua" in admin.get("/admin/mejoras").text
    assert admin.post("/admin/mejoras/buscar").status_code == 403          # sin token
    hallazgo = admin.post("/admin/mejoras/buscar", data={"csrf_token": _csrf(admin)})
    assert hallazgo.status_code == 200 and "Propuesta PROP-" in hallazgo.text
    (pendiente,) = self_improve.list_proposals(tmp_path / "shared")
    admin.post("/admin/mejoras/aprobar", data={"csrf_token": _csrf(admin), "target": pendiente["id"]})
    assert tuning.active_version(tmp_path / "shared") == "v0001"
    admin.post("/admin/mejoras/fabrica", data={"csrf_token": _csrf(admin)})
    assert tuning.active_version(tmp_path / "shared") is None
