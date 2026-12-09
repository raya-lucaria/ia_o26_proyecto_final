"""Pruebas del harness base (src/genevieve/harness.py y agent_runner.py).

Todas usan el MODELO FALSO (ScriptedModel): ninguna gasta una clave ni
usa la red. El servidor MCP es el real, con el perfil sintético, y se
conecta en el mismo proceso; la biblioteca, las propuestas y las trazas
viven en carpetas temporales de pytest.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_harness.py
"""

# json: leer la traza.
import json

# re: encontrar el id DER-... en la respuesta de apply_edit.
import re

# date y timedelta: una fecha futura válida para la propuesta.
from datetime import date, timedelta

import pytest

# Pillow: una foto sintética.
from PIL import Image

from genevieve import model_client
from genevieve.agent_runner import COMPLETED, FAILED, STOPPED, AgentJob
from genevieve.edits import load_derived
from genevieve.harness import AUTONOMY_TOOLS, GenevieveHarness, HarnessLimits
from genevieve.mcp_server import create_server
from genevieve.media import ingest_media
from genevieve.model_client import ModelReply, OpenAICompatibleClient, ScriptedModel, call
from genevieve.proposals import load_proposals

TEXTO = "el puerto guarda lo que no dijimos"
# Frase en tendencia de trends.json: copiarla bloquea el texto.
COPIA = "así suena una canción antes de que nadie la escuche"


def _proximo_miercoles():
    """Un miércoles dentro de 1 a 2 semanas (PR-01 evita los lunes)."""
    dia = date.today() + timedelta(days=7)
    while dia.weekday() != 2:
        dia += timedelta(days=1)
    return dia.isoformat()


def _recomendacion():
    dia = _proximo_miercoles()
    return {
        "id": "REC-H-1", "window_start": dia, "window_end": dia, "format": "image",
        "material_ids": ["M-01"], "goal_id": "G-01", "project_id": "P-01",
        "rationale": "El retrato del muelle anuncia el sencillo.", "uncertainty": "alta",
        "uncertainty_reason": "Sin comparación de datos.", "source": "llm",
    }


@pytest.fixture
def entorno(tmp_path):
    """Servidor MCP real sobre una biblioteca temporal con una foto vinculada a M-01."""
    foto = tmp_path / "muelle.jpg"
    Image.new("RGB", (1000, 1300), (90, 110, 140)).save(foto, "JPEG")
    media_dir = tmp_path / "media"
    info = ingest_media(foto, media_dir, material_id="M-01")
    propuestas = tmp_path / "proposals.jsonl"
    servidor = create_server(media_dir=media_dir, proposals_path=propuestas)
    return {"servidor": servidor, "media": info.id, "media_dir": media_dir,
            "propuestas": propuestas, "trazas": tmp_path / "trazas"}


def _harness(entorno, guion, **topes):
    modelo = ScriptedModel(guion)
    harness = GenevieveHarness(entorno["servidor"], modelo, entorno["trazas"], HarnessLimits(**topes))
    return harness, modelo


def _ultimo_texto_de_herramienta(mensajes):
    return next(m["content"] for m in reversed(mensajes) if m["role"] == "tool")


def _guardar(mensajes):
    """Paso del guion que copia el DER-... que devolvió apply_edit (como haría un modelo)."""
    der = re.search(r"DER-[0-9a-f]{12}", _ultimo_texto_de_herramienta(mensajes)).group(0)
    return ModelReply(None, (call("save_proposal", {
        "recommendation": _recomendacion(), "derived_ids": [der], "caption": "nuevo sencillo"}),))


def _camino_feliz(media_id):
    return [
        ModelReply(None, (call("look_at_media", {"media_id": media_id}),)),
        ModelReply(None, (call("apply_edit", {"media_id": media_id, "target_format": "image", "text": TEXTO}),)),
        _guardar,
        ModelReply("Preparé una foto del muelle para el miércoles; queda pendiente de tu decisión."),
    ]


# --- El camino feliz --------------------------------------------------------


def test_camino_feliz_guarda_una_propuesta_pendiente(entorno):
    harness, modelo = _harness(entorno, _camino_feliz(entorno["media"]))
    resultado = harness.run(AgentJob("Prepara una publicación con la foto del muelle."))

    assert resultado.status == COMPLETED and resultado.stop_reason is None
    # Lo guardado de verdad coincide con lo que informa el harness.
    guardadas = load_proposals(entorno["propuestas"])
    assert resultado.proposal_ids == (guardadas[0].id,) and guardadas[0].status == "pendiente"
    assert (resultado.steps, resultado.tool_calls, resultado.failures, resultado.notes) == (4, 3, 0, ())

    # El contexto lo puso el harness: perfil validado y biblioteca, sin preguntar al modelo.
    sistema = modelo.seen[0][0]["content"]
    assert "Límites (INVIOLABLES)" in sistema and entorno["media"] in sistema
    # Con autonomía 2 se ofrecen exactamente las 17 herramientas (web_sources desde el Paso 52).
    assert set(modelo.seen_tools[0]) == AUTONOMY_TOOLS[2] and len(AUTONOMY_TOOLS[2]) == 17
    # El modelo VIO la foto: le llegó como imagen en un mensaje aparte.
    imagen = modelo.seen[1][-1]["content"][1]
    assert imagen["type"] == "image_url" and imagen["image_url"]["url"].startswith("data:image/jpeg;base64,")


def test_la_traza_queda_completa_y_sin_imagenes(entorno):
    harness, _ = _harness(entorno, _camino_feliz(entorno["media"]))
    resultado = harness.run(AgentJob("Prepara una publicación."))
    contenido = resultado.trace_path.read_text(encoding="utf-8")
    eventos = [json.loads(linea)["event"] for linea in contenido.splitlines()]
    assert eventos == ["inicio", "contexto", "modelo", "herramienta", "modelo", "herramienta",
                       "modelo", "herramienta", "modelo", "fin"]
    # De la imagen solo queda su huella, nunca los píxeles.
    assert "base64" not in contenido and '"sha256"' in contenido


# --- Reglas del harness -----------------------------------------------------


def test_autonomia_1_no_ofrece_ni_ejecuta_herramientas_que_crean(entorno):
    guion = [ModelReply(None, (call("save_proposal", {"recommendation": _recomendacion(), "derived_ids": []}),)),
             ModelReply("Solo puedo asesorarte.")]
    harness, modelo = _harness(entorno, guion)
    resultado = harness.run(AgentJob("Guarda una propuesta.", autonomy=1))
    assert "save_proposal" not in modelo.seen_tools[0] and "apply_edit" not in modelo.seen_tools[0]
    assert "no está permitida con autonomía 1" in _ultimo_texto_de_herramienta(modelo.seen[1])
    assert resultado.failures == 1 and resultado.proposal_ids == ()
    assert not entorno["propuestas"].exists()


def test_no_se_edita_sin_mirar_antes(entorno):
    guion = [ModelReply(None, (call("apply_edit", {"media_id": entorno["media"], "target_format": "image"}),)),
             ModelReply("Entendido.")]
    harness, modelo = _harness(entorno, guion)
    resultado = harness.run(AgentJob("Edita la foto."))
    assert "antes de editar, mira el material" in _ultimo_texto_de_herramienta(modelo.seen[1])
    assert load_derived(entorno["media_dir"]) == () and resultado.failures == 1


def test_herramienta_inexistente_y_argumentos_rotos(entorno):
    guion = [ModelReply(None, (call("publish_now", {}), call("review_text", raw="{roto"))),
             ModelReply("Perdón.")]
    harness, modelo = _harness(entorno, guion)
    resultado = harness.run(AgentJob("Publica ya."))
    respuestas = [m["content"] for m in modelo.seen[1] if m["role"] == "tool"]
    assert "no existe la herramienta 'publish_now'" in respuestas[0]
    assert "no son un objeto JSON válido" in respuestas[1]
    assert resultado.failures == 2 and resultado.status == COMPLETED


# --- Topes ------------------------------------------------------------------


def test_tope_de_pasos_detiene_un_bucle(entorno):
    # El modelo pediría trends para siempre; el guion tiene de sobra.
    guion = [ModelReply(None, (call("trends"),)) for _ in range(10)]
    harness, modelo = _harness(entorno, guion, max_steps=3)
    resultado = harness.run(AgentJob("Inspírate."))
    assert resultado.status == STOPPED and "tope de 3 respuestas" in resultado.stop_reason
    assert len(modelo.seen) == 3


def test_tope_de_llamadas(entorno):
    guion = [ModelReply(None, tuple(call("trends") for _ in range(4)))]
    harness, _ = _harness(entorno, guion, max_tool_calls=2)
    resultado = harness.run(AgentJob("Inspírate."))
    assert resultado.status == STOPPED and resultado.tool_calls == 2


def test_demasiados_bloqueos_detienen_el_trabajo(entorno):
    # Copiar una frase en tendencia bloquea el texto una y otra vez.
    guion = [ModelReply(None, (call("review_text", {"text": COPIA}),)) for _ in range(5)]
    harness, _ = _harness(entorno, guion, max_failures=2)
    resultado = harness.run(AgentJob("Escribe un texto."))
    assert resultado.status == STOPPED and resultado.failures == 3
    assert "demasiados fallos (3)" in resultado.stop_reason


def test_error_del_modelo(entorno):
    harness, _ = _harness(entorno, [])   # Guion vacío: el "modelo" falla a la primera.
    resultado = harness.run(AgentJob("Hola."))
    assert resultado.status == FAILED and "guion" in resultado.stop_reason and resultado.steps == 0


# --- Lo que el modelo dice frente a lo guardado -----------------------------


def test_el_modelo_dice_que_guardo_pero_no_guardo(entorno):
    guion = [ModelReply("Listo: guardé la propuesta PROP-0123456789ab para el miércoles.")]
    harness, _ = _harness(entorno, guion)
    resultado = harness.run(AgentJob("Prepara algo."))
    assert resultado.proposal_ids == ()
    assert any("no se guardó ninguna propuesta" in n for n in resultado.notes)
    assert any("PROP-0123456789ab" in n for n in resultado.notes)


def test_propuesta_bloqueada_no_cuenta_como_guardada(entorno):
    # Guardar sin ninguna versión editada: el servidor la bloquea.
    guion = [ModelReply(None, (call("save_proposal", {"recommendation": _recomendacion(), "derived_ids": []}),)),
             ModelReply("No se pudo guardar.")]
    harness, _ = _harness(entorno, guion)
    resultado = harness.run(AgentJob("Guarda."))
    assert resultado.proposal_ids == () and resultado.failures == 1
    assert not entorno["propuestas"].exists()


# --- Aislamiento y secretos -------------------------------------------------


def test_sin_memoria_entre_trabajos(entorno):
    harness, modelo = _harness(entorno, [ModelReply("uno"), ModelReply("dos")])
    harness.run(AgentJob("Trabajo secreto de la primera artista."))
    harness.run(AgentJob("Segundo trabajo."))
    # El segundo trabajo empieza solo con el contexto y su propio encargo.
    segundo = modelo.seen[1]
    assert len(segundo) == 2 and "secreto" not in json.dumps(segundo, ensure_ascii=False)


def test_la_clave_nunca_llega_a_la_traza(entorno, monkeypatch):
    clave = "sk-or-v1-" "CLAVE-FALSA-NO-DEBE-APARECER"

    class _Respuesta:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps({"choices": [{"message": {"content": "Hola."}}]}).encode()

    monkeypatch.setattr(model_client.urllib.request, "urlopen", lambda peticion, timeout: _Respuesta())
    harness = GenevieveHarness(entorno["servidor"], OpenAICompatibleClient(clave), entorno["trazas"])
    resultado = harness.run(AgentJob("Hola."))
    assert resultado.status == COMPLETED
    assert clave not in resultado.trace_path.read_text(encoding="utf-8")


def test_trabajo_invalido():
    with pytest.raises(ValueError, match="autonomía"):
        AgentJob("Publica todo.", autonomy=3)
    with pytest.raises(ValueError, match="descripción"):
        AgentJob("   ")


# --- Paso 50: Genevieve sabe cómo es la app ---------------------------------------------


def test_genevieve_sabe_donde_se_conecta_instagram(entorno):
    # Antes contestaba "no conecto con Instagram": no sabía nada de la app.
    harness, modelo = _harness(entorno, [ModelReply("En Inicio, en Tu cuenta.")])
    harness.run(AgentJob("¿Dónde puedo conectar mi Instagram?"))
    sistema = modelo.seen[0][0]["content"]
    assert "Conectar mi Instagram" in sistema and "solo lectura" in sistema
    assert "Tu cuenta" in sistema and "Calendario" in sistema and "Biblioteca" in sistema


def test_la_guia_no_revela_el_funcionamiento_interno():
    from genevieve.harness import APP_GUIDE, TOOL_WORDS
    for palabra in [*TOOL_WORDS, "harness", "MCP", "servidor", "celda"]:
        assert palabra not in APP_GUIDE, palabra


def test_el_experimento_conserva_los_prompts_del_piloto(entorno):
    modelo = ScriptedModel([ModelReply("listo")])
    GenevieveHarness(entorno["servidor"], modelo, entorno["trazas"], app_guide=False).run(AgentJob("hola"))
    assert "Conectar mi Instagram" not in modelo.seen[0][0]["content"]
