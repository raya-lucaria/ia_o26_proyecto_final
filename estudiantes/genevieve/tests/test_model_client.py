"""Pruebas del cliente del modelo (src/genevieve/model_client.py).

Ninguna prueba usa la red ni una clave real: la petición HTTP se
sustituye por una respuesta fija (monkeypatch), y la "clave" es un texto
inventado.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_model_client.py
"""

# json: leer el cuerpo de la petición capturada.
import json

import pytest

from genevieve import model_client
from genevieve.model_client import (
    ModelError,
    OpenAICompatibleClient,
    ScriptedModel,
    ModelReply,
    call,
    parse_reply,
    parse_tool_calls,
)

# Clave inventada: si aparece donde no debe, la prueba lo detecta.
CLAVE_FALSA = "sk-or-v1-" "CLAVE-FALSA-NO-DEBE-APARECER"


class _RespuestaFalsa:
    """Imita la respuesta de urlopen: se usa con "with" y tiene read()."""

    def __init__(self, cuerpo):
        self.cuerpo = json.dumps(cuerpo).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.cuerpo


def test_llamadas_sin_id_con_objeto_y_json_roto():
    llamadas = parse_tool_calls([
        {"function": {"name": "trends", "arguments": "{}"}},
        {"id": "x", "function": {"name": "analyze", "arguments": {"attribute": "format"}}},
        {"function": {"name": "review_text", "arguments": "{roto"}},
    ])
    assert [c.id for c in llamadas] == ["call_1", "x", "call_3"]
    assert llamadas[1].arguments == {"attribute": "format"}
    # JSON roto: sin argumentos, pero con el texto original para explicar el error.
    assert llamadas[2].arguments is None and llamadas[2].raw_arguments == "{roto"


def test_respuesta_con_error_o_sin_choices():
    with pytest.raises(ModelError, match="devolvió un error"):
        parse_reply({"error": {"code": 429, "message": "saturado"}})
    with pytest.raises(ModelError, match="sin 'choices'"):
        parse_reply({"choices": []})


def test_candado_de_gasto():
    with pytest.raises(ModelError, match="no son gratuitos"):
        OpenAICompatibleClient(CLAVE_FALSA, model="google/gemini-3.6-flash")
    with pytest.raises(ModelError, match="no son gratuitos"):
        OpenAICompatibleClient(CLAVE_FALSA, fallbacks=("modelo-de-pago",))
    # Con un servidor propio (p. ej. Ollama) el candado de OpenRouter no aplica.
    OpenAICompatibleClient(CLAVE_FALSA, model="gemma3", fallbacks=(), base_url="http://localhost:11434/v1")


def test_sin_clave_no_arranca():
    with pytest.raises(ModelError, match="falta la clave"):
        OpenAICompatibleClient("")


def test_la_clave_no_aparece_al_imprimir():
    cliente = OpenAICompatibleClient(CLAVE_FALSA)
    assert CLAVE_FALSA not in repr(cliente) and CLAVE_FALSA not in str(cliente)


def test_peticion_completa_sin_red(monkeypatch):
    capturada = {}

    def urlopen_falso(peticion, timeout):
        capturada["url"] = peticion.full_url
        capturada["cabeceras"] = dict(peticion.header_items())
        capturada["cuerpo"] = json.loads(peticion.data)
        return _RespuestaFalsa({"model": "google/gemma-4-31b-it:free", "usage": {"total_tokens": 9},
                                "choices": [{"message": {"content": None, "tool_calls": [
                                    {"id": "a", "function": {"name": "trends", "arguments": "{}"}}]}}]})

    monkeypatch.setattr(model_client.urllib.request, "urlopen", urlopen_falso)
    herramientas = [{"type": "function", "function": {"name": "trends", "parameters": {}}}]
    respuesta = OpenAICompatibleClient(CLAVE_FALSA).complete([{"role": "user", "content": "hola"}], herramientas)

    assert capturada["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert capturada["cabeceras"]["Authorization"] == f"Bearer {CLAVE_FALSA}"
    # El respaldo gratuito va en "models", en orden.
    assert capturada["cuerpo"]["models"] == ["google/gemma-4-31b-it:free", "nvidia/nemotron-3.5-super-vl:free"]
    assert capturada["cuerpo"]["tools"] == herramientas
    assert respuesta.tool_calls[0].name == "trends" and respuesta.usage == {"total_tokens": 9}


def test_error_http_no_muestra_la_clave(monkeypatch):
    import io
    import urllib.error

    def urlopen_falso(peticion, timeout):
        raise urllib.error.HTTPError(peticion.full_url, 401, "no autorizado", {}, io.BytesIO(b"clave invalida"))

    monkeypatch.setattr(model_client.urllib.request, "urlopen", urlopen_falso)
    with pytest.raises(ModelError) as error:
        OpenAICompatibleClient(CLAVE_FALSA).complete([], [])
    assert "401" in str(error.value) and CLAVE_FALSA not in str(error.value)


def test_modelo_falso_sigue_su_guion_y_se_acaba():
    modelo = ScriptedModel([ModelReply(None, (call("trends"),)), ModelReply("listo")])
    primera = modelo.complete([{"role": "user", "content": "a"}], [])
    assert primera.tool_calls[0].id == "call_1_1"
    assert modelo.complete([], []).text == "listo"
    with pytest.raises(ModelError, match="guion"):
        modelo.complete([], [])
    assert modelo.seen[0] == [{"role": "user", "content": "a"}]
