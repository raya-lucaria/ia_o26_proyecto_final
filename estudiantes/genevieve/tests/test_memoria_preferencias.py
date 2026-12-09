"""Pruebas de la memoria de preferencias (Paso 28).

Comprueban las promesas de "aprende de tus decisiones, no de tu obra":
    - empieza activada (Paso 51), y apagada no aprende ni usa nada;
    - una sugerencia no se usa hasta que ella la confirma;
    - el motivo de un rechazo se vuelve sugerencia;
    - ella puede escribir, borrar y descartar;
    - las reglas confirmadas llegan a los trabajos y solo de SU cuenta;
    - todo exige el token del formulario.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_memoria_preferencias.py
"""

import re

from genevieve import preference_memory as memoria
from genevieve.agent_runner import AgentJob
from genevieve.model_client import ModelReply
from genevieve.workspace import Workspace

from test_harness import _harness, entorno  # noqa: F401  (entorno es un fixture)
from test_jobs import artista  # noqa: F401  (fixture)
from test_review import propuesta  # noqa: F401  (fixture)
from test_web import _cliente, _csrf, _entrar, app  # noqa: F401  (app es un fixture)


def _carpeta(tmp_path):
    return Workspace("ART-000000000000", tmp_path)


def test_empieza_activada_y_apagada_no_aprende(tmp_path):
    carpeta = _carpeta(tmp_path)
    # Paso 51: una cuenta nueva empieza con el aprendizaje activado.
    assert memoria.load(carpeta).enabled is True
    memoria.set_enabled(carpeta, False)
    assert memoria.load(carpeta).enabled is False  # su decisión se guarda y se respeta
    assert memoria.suggest(carpeta, "cortes rápidos", "genevieve") is None
    assert memoria.load(carpeta).active == ()


def test_una_sugerencia_se_usa_solo_al_confirmarla(tmp_path):
    carpeta = _carpeta(tmp_path)
    memoria.set_enabled(carpeta, True)
    sugerencia = memoria.suggest(carpeta, "  cortes   al ritmo  ", "genevieve")
    assert sugerencia.text == "cortes al ritmo" and memoria.load(carpeta).active == ()
    assert memoria.suggest(carpeta, "Cortes al ritmo", "genevieve") is None  # repetida
    assert memoria.accept(carpeta, sugerencia.id)
    assert memoria.load(carpeta).active == ("cortes al ritmo",)
    # Apagada, las reglas se conservan pero no se usan.
    memoria.set_enabled(carpeta, False)
    assert memoria.load(carpeta).active == () and memoria.load(carpeta).rules


def test_escribir_borrar_y_descartar(tmp_path):
    carpeta = _carpeta(tmp_path)
    memoria.set_enabled(carpeta, True)
    regla = memoria.add_rule(carpeta, "sin texto largo sobre la pintura")
    sugerencia = memoria.suggest(carpeta, "tonos cálidos", "rechazo")
    assert memoria.forget(carpeta, sugerencia.id) and memoria.load(carpeta).suggestions == ()
    assert memoria.forget(carpeta, regla.id) and memoria.load(carpeta).rules == ()
    assert not memoria.forget(carpeta, "PREF-noexiste")


def test_los_topes(tmp_path):
    carpeta = _carpeta(tmp_path)
    memoria.set_enabled(carpeta, True)
    for i in range(memoria.MAX_SUGGESTIONS + 3):
        memoria.suggest(carpeta, f"gusto {i}", "genevieve")
    assert len(memoria.load(carpeta).suggestions) == memoria.MAX_SUGGESTIONS
    assert len(memoria.add_rule(carpeta, "x" * 500).text) == memoria.MAX_TEXT


def test_un_archivo_danado_no_tumba_nada(tmp_path):
    (tmp_path / memoria.FILE_NAME).write_text("{no es json")
    assert memoria.load(_carpeta(tmp_path)) == memoria.Memory()


def test_las_reglas_confirmadas_llegan_al_trabajo(entorno):
    harness, modelo = _harness(entorno, [ModelReply("Listo.")])
    harness.run(AgentJob("Hola.", preferences=("cortes al ritmo", "tonos cálidos")))
    sistema = modelo.seen[0][0]["content"]
    assert "Preferencias que la artista confirmó" in sistema and "- tonos cálidos" in sistema


def test_sin_preferencias_no_hay_seccion(entorno):
    harness, modelo = _harness(entorno, [ModelReply("Listo.")])
    harness.run(AgentJob("Hola."))
    assert "Preferencias que la artista confirmó" not in modelo.seen[0][0]["content"]


# --- En la web ------------------------------------------------------------------------------


def test_el_perfil_permite_activar_escribir_y_borrar(app):
    cliente = _cliente(app)
    _entrar(cliente)
    artista = re.search(r"ART-[0-9a-f]{12}", cliente.get("/").text).group(0)
    carpeta = Workspace(artista, app.state.settings.data_root / artista)
    # Sin token, nada cambia.
    assert cliente.post("/preferencias/activar", data={"enabled": "1"}).status_code == 403
    assert cliente.post("/preferencias/activar", data={"csrf_token": _csrf(cliente), "enabled": "1"}).status_code == 303
    cliente.post("/preferencias/agregar", data={"csrf_token": _csrf(cliente), "text": "cortes al ritmo"})
    assert memoria.load(carpeta).active == ("cortes al ritmo",)
    regla = memoria.load(carpeta).rules[0]
    cliente.post(f"/preferencias/{regla.id}/borrar", data={"csrf_token": _csrf(cliente)})
    assert memoria.load(carpeta).rules == ()


def test_el_motivo_de_un_rechazo_se_vuelve_sugerencia(app, artista, propuesta):  # noqa: F811
    cliente, carpeta = artista["cliente"], artista["carpeta"]
    memoria.set_enabled(carpeta, True)
    cliente.post(f"/propuestas/{propuesta}/rechazar",
                 data={"csrf_token": _csrf(cliente), "reason": "el texto tapa la pintura"})
    sugerencias = memoria.load(carpeta).suggestions
    assert [(p.text, p.source) for p in sugerencias] == [("Evitar: el texto tapa la pintura", "rechazo")]
    assert memoria.load(carpeta).active == ()  # todavía no la confirma


def test_con_el_aprendizaje_apagado_un_rechazo_no_deja_nada(app, artista, propuesta):  # noqa: F811
    cliente, carpeta = artista["cliente"], artista["carpeta"]
    memoria.set_enabled(carpeta, False)
    cliente.post(f"/propuestas/{propuesta}/rechazar", data={"csrf_token": _csrf(cliente), "reason": "no me gusta"})
    assert memoria.load(carpeta).suggestions == ()
