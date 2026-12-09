"""Cliente del modelo de lenguaje para el harness de Genevieve (Día 5).

Qué hace:
    El harness (harness.py) necesita "hablar" con un modelo: le manda la
    conversación y la lista de herramientas, y recibe texto o llamadas a
    herramientas. Este archivo define ESA conversación con dos clientes:

    1. OpenAICompatibleClient: un modelo real por HTTP, con el formato
       "chat completions" que usan casi todos los proveedores (OpenRouter,
       Ollama, vLLM, LM Studio...). Cambiar de proveedor es cambiar
       base_url y la clave, no el código. Eso permite, por ejemplo, pasar
       de OpenRouter a un modelo alojado en un servidor propio por
       privacidad.
    2. ScriptedModel: un modelo FALSO con respuestas escritas de antemano.
       Las pruebas lo usan para no gastar ninguna clave, no depender de la
       red y obtener siempre el mismo resultado.

Reglas de seguridad de este archivo:
    - La clave API vive solo dentro del cliente: nunca se imprime, nunca
      se devuelve y no aparece en repr() (así no se cuela en una traza ni
      en un mensaje de error).
    - Con free_only=True (por defecto), el cliente se niega a usar un
      modelo de OpenRouter que no termine en ":free": es el mismo candado
      de gasto que auxiliary.free_only en Hermes (bitácora, Paso 9).
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# json: convertir mensajes a texto JSON y leer las respuestas del proveedor.
import json

# urllib.request: peticiones HTTP con la biblioteca estándar, sin añadir
# dependencias nuevas al proyecto.
import urllib.error
import urllib.request

# dataclass(frozen=True): objetos de datos inmutables. field: valores por defecto mutables.
from dataclasses import dataclass, field

# Any: "cualquier tipo", para los diccionarios JSON de la conversación.
# Callable: una función; Protocol: describe una interfaz sin herencia.
from typing import Any, Callable, Protocol

# Dirección de la API de OpenRouter (formato compatible con OpenAI).
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

# Modelos gratuitos que ya se probaron con Genevieve (bitácora, Pasos 9 y 10).
DEFAULT_MODEL = "google/gemma-4-31b-it:free"
DEFAULT_FALLBACKS = ("nvidia/nemotron-3.5-super-vl:free",)

# Segundos máximos de espera por respuesta del modelo.
DEFAULT_TIMEOUT = 120


class ModelError(Exception):
    """El modelo no respondió o respondió algo que no se puede usar."""


@dataclass(frozen=True)
class ToolCall:
    """Una llamada a herramienta que pide el modelo.

    arguments es None si el modelo mandó argumentos que no son JSON
    válido; en ese caso raw_arguments guarda el texto tal cual, para que
    el harness le explique al modelo qué estuvo mal.
    """

    id: str
    name: str
    arguments: dict[str, Any] | None
    raw_arguments: str


@dataclass(frozen=True)
class ModelReply:
    """Una respuesta del modelo: texto, llamadas a herramientas, o ambas."""

    text: str | None
    tool_calls: tuple[ToolCall, ...] = ()
    # Tokens usados (si el proveedor los informa). Sirve para medir costo.
    usage: dict[str, Any] | None = None
    # Qué modelo respondió de verdad (con respaldo puede ser otro).
    model: str | None = None


class ModelClient(Protocol):
    """Lo que el harness necesita de cualquier modelo (real o falso).

    Protocol significa "cualquier objeto que tenga estos atributos y
    métodos sirve", sin tener que heredar de esta clase.
    """

    # Nombre legible del modelo, para la traza.
    name: str

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> ModelReply:
        """Manda la conversación y las herramientas; devuelve la respuesta."""
        ...


# --- 1. Modelo real por HTTP ------------------------------------------------


def parse_tool_calls(raw_calls: list[dict[str, Any]] | None) -> tuple[ToolCall, ...]:
    """Convierte las llamadas a herramientas del formato del proveedor a ToolCall.

    Algunos modelos gratuitos no ponen id a sus llamadas: se les da uno
    ("call_1", "call_2"...) porque la respuesta de cada herramienta debe
    citar el id de su llamada.
    """
    calls = []
    for number, raw in enumerate(raw_calls or (), start=1):
        function = raw.get("function") or {}
        raw_arguments = function.get("arguments") or "{}"
        # Unos proveedores mandan los argumentos como texto JSON y otros
        # como objeto: se aceptan ambos.
        if isinstance(raw_arguments, dict):
            arguments, raw_arguments = raw_arguments, json.dumps(raw_arguments, ensure_ascii=False)
        else:
            try:
                arguments = json.loads(raw_arguments)
            except json.JSONDecodeError:
                arguments = None
            if not isinstance(arguments, dict):
                arguments = None
        calls.append(ToolCall(
            id=raw.get("id") or f"call_{number}",
            name=function.get("name") or "",
            arguments=arguments,
            raw_arguments=raw_arguments,
        ))
    return tuple(calls)


@dataclass(frozen=True)
class OpenAICompatibleClient:
    """Un modelo real, por HTTP, con el formato "chat completions".

    base_url: dirección de la API (OpenRouter por defecto; también sirve un
        servidor propio, p. ej. Ollama en http://localhost:11434/v1).
    api_key: la clave de QUIEN paga el uso: en la versión alojada, la de
        cada artista. repr=False la oculta al imprimir el objeto.
    fallbacks: modelos de respaldo si el principal está saturado. Solo
        OpenRouter entiende este campo ("models"); con otro proveedor se
        deja vacío.
    free_only: si es True y el proveedor es OpenRouter, solo se aceptan
        modelos ":free" (candado de gasto).
    """

    api_key: str = field(repr=False)
    model: str = DEFAULT_MODEL
    fallbacks: tuple[str, ...] = DEFAULT_FALLBACKS
    base_url: str = OPENROUTER_BASE_URL
    free_only: bool = True
    timeout: float = DEFAULT_TIMEOUT

    def __post_init__(self) -> None:
        if not self.api_key:
            raise ModelError("falta la clave del modelo")
        if self.free_only and self.base_url == OPENROUTER_BASE_URL:
            paid = [m for m in (self.model, *self.fallbacks) if not m.endswith(":free")]
            if paid:
                raise ModelError(f"free_only está activo y estos modelos no son gratuitos: {', '.join(paid)}")

    @property
    def name(self) -> str:
        return self.model

    def request_body(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> dict[str, Any]:
        """El cuerpo JSON de la petición (separado para poder probarlo sin red)."""
        body: dict[str, Any] = {"model": self.model, "messages": messages}
        if tools:
            body["tools"] = tools
        if self.fallbacks:
            # OpenRouter prueba la lista en orden si el primero falla.
            body["models"] = [self.model, *self.fallbacks]
        return body

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> ModelReply:
        data = json.dumps(self.request_body(messages, tools), ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=data,
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            # Solo el código y un trozo del cuerpo; la clave nunca está ahí.
            detail = error.read().decode("utf-8", errors="replace")[:300]
            raise ModelError(f"el proveedor respondió {error.code}: {detail}") from None
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            raise ModelError(f"no se pudo hablar con el modelo: {error}") from None
        return parse_reply(payload)


def parse_reply(payload: dict[str, Any]) -> ModelReply:
    """Convierte la respuesta JSON del proveedor en ModelReply."""
    if "error" in payload:
        raise ModelError(f"el proveedor devolvió un error: {str(payload['error'])[:300]}")
    try:
        message = payload["choices"][0]["message"]
    except (KeyError, IndexError, TypeError):
        raise ModelError("respuesta del modelo sin 'choices'") from None
    return ModelReply(
        text=message.get("content") or None,
        tool_calls=parse_tool_calls(message.get("tool_calls")),
        usage=payload.get("usage"),
        model=payload.get("model"),
    )


# --- 2. Modelo falso para las pruebas ---------------------------------------


# Un paso del guion: una respuesta fija, o una función que mira la
# conversación hasta ese momento y decide la respuesta (p. ej. para
# copiar el id DER-... que devolvió apply_edit).
ScriptStep = ModelReply | Callable[[list[dict[str, Any]]], ModelReply]


def call(name: str, arguments: dict[str, Any] | None = None, raw: str | None = None) -> ToolCall:
    """Atajo para escribir guiones: una llamada a herramienta.

    raw permite simular argumentos rotos (que no son JSON).
    """
    raw_arguments = raw if raw is not None else json.dumps(arguments or {}, ensure_ascii=False)
    return ToolCall(id="", name=name, arguments=None if raw is not None else (arguments or {}),
                    raw_arguments=raw_arguments)


@dataclass
class ScriptedModel:
    """Modelo falso: devuelve las respuestas de su guion, en orden.

    Guarda una copia de cada conversación que recibe (seen), para que las
    pruebas comprueben qué vio el "modelo" (p. ej. que le llegó la imagen).
    Si el harness le pide más respuestas de las que tiene el guion, falla:
    eso en una prueba significa que el ciclo no se detuvo cuando debía.
    """

    script: list[ScriptStep]
    name: str = "modelo-falso"
    seen: list[list[dict[str, Any]]] = field(default_factory=list)
    seen_tools: list[list[str]] = field(default_factory=list)

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> ModelReply:
        # json.loads(json.dumps(...)) hace una copia profunda: los cambios
        # posteriores de la conversación no alteran lo que se guardó.
        self.seen.append(json.loads(json.dumps(messages)))
        self.seen_tools.append([t["function"]["name"] for t in tools])
        if not self.script:
            raise ModelError("el guion del modelo falso se terminó")
        step = self.script.pop(0)
        reply = step(messages) if callable(step) else step
        # Ids como los de un modelo real, para que el harness los cite.
        number = len(self.seen)
        calls = tuple(
            ToolCall(c.id or f"call_{number}_{i}", c.name, c.arguments, c.raw_arguments)
            for i, c in enumerate(reply.tool_calls, start=1)
        )
        return ModelReply(text=reply.text, tool_calls=calls, usage=reply.usage, model=self.name)
