"""Pruebas de que Genevieve no revela cómo funciona por dentro (Paso 27).

Al preguntarle por sí misma, el modelo nombraba sus funciones internas
(look_at_media, save_proposal…). Eso le da a cualquiera un mapa del sistema.
La instrucción de no hacerlo el modelo la puede ignorar, así que el harness
limpia SIEMPRE el texto que llega a la artista; la traza conserva el original.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_sin_detalles_internos.py
"""

import json

import pytest

from genevieve.agent_runner import AgentJob
from genevieve.harness import TOOL_WORDS, conceal_internals
from genevieve.model_client import ModelReply

from test_harness import _harness, entorno  # noqa: F401  (entorno es un fixture)


def test_las_herramientas_se_cambian_por_lo_que_hacen():
    texto = conceal_internals("Primero uso `look_at_media` y después save_proposal().")
    assert texto == "Primero uso mirar tu material y después guardar la propuesta."


def test_en_ingles_se_explica_en_ingles():
    assert conceal_internals("I call review_text first.", "en") == "I call check the text first."


@pytest.mark.parametrize("interno, esperado", [
    ("Funciono con un harness propio.", "Funciono con Genevieve propio."),
    ("El servidor MCP y Hermes Agent me ayudan.", "Genevieve y Genevieve me ayudan."),
    ("Los guardrails la bloquearon; el guardrail avisa.", "Los límites la bloquearon; el límite avisa."),
    ("Uso nvidia/nemotron-3.5-super-vl:free.", "Uso el modelo de IA."),
])
def test_el_mecanismo_y_los_modelos_no_se_nombran(interno, esperado):
    assert conceal_internals(interno) == esperado


def test_lo_que_no_es_interno_no_cambia():
    texto = "Tu web sonder.art/obra, abierta 24/7, con 1/2 hora de video: un reel para analizarlo juntas."
    assert conceal_internals(texto) == texto


def test_ninguna_herramienta_sobrevive():
    texto = " ".join(TOOL_WORDS)
    limpio = conceal_internals(texto)
    assert not any(nombre in limpio for nombre in TOOL_WORDS)


def test_el_harness_limpia_la_respuesta_pero_la_traza_guarda_el_original(entorno):
    guion = [ModelReply("Para ayudarte uso profile_summary, look_at_media y save_proposal en mi harness.")]
    harness, _ = _harness(entorno, guion)
    resultado = harness.run(AgentJob("¿Cómo funcionas?"))
    assert "profile_summary" not in resultado.final_text and "harness" not in resultado.final_text
    assert "revisar tu perfil" in resultado.final_text
    eventos = [json.loads(linea) for linea in resultado.trace_path.read_text(encoding="utf-8").splitlines()]
    assert any("profile_summary" in (e.get("text") or "") for e in eventos if e["event"] == "modelo")
