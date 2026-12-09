"""Harness base de Genevieve: el ciclo que controla al modelo (Día 5).

Qué es un harness:
    El "arnés" del agente: el programa que decide QUÉ ve el modelo, QUÉ
    herramientas puede usar, CUÁNTAS veces, y CUÁNDO se detiene. El modelo
    solo propone el siguiente paso; el harness lo ejecuta o lo rechaza.
    Hasta el Día 4 ese papel lo hacía Hermes. Este harness es propio, para
    que esas reglas sean de Genevieve, explícitas y comprobables.

El ciclo de un trabajo:

    1. CONTEXTO (sin modelo): el harness llama él mismo a profile_summary
       y list_media. El modelo recibe el perfil VALIDADO de la artista, no
       una memoria de conversaciones anteriores (no hay memoria entre
       trabajos: así nada de una artista se cuela en el trabajo de otra).
    2. TRABAJO: el modelo pide herramientas. Antes de ejecutar cada una,
       el harness comprueba:
         - que exista y esté permitida en el nivel de autonomía del trabajo;
         - que sus argumentos sean JSON válido;
         - que, antes de editar un material (apply_edit), el modelo lo
           haya MIRADO en este trabajo (look_at_media).
       Las herramientas se ejecutan en el servidor MCP de Genevieve, con
       todos sus guardrails.
    3. FIN: el modelo responde sin pedir herramientas, o el harness lo
       detiene al llegar a un tope (pasos, llamadas o fallos).

Lo que el harness NO hace (a propósito):
    - No publica, no decide y no borra: esas herramientas no existen.
    - No cree lo que el modelo dice: las propuestas guardadas se leen de
      la respuesta de save_proposal (lección del Día 4).
    - No guarda la clave del modelo: la tiene el cliente del modelo.

Cada trabajo deja una TRAZA (un archivo JSONL de solo adición): cada
respuesta del modelo, cada herramienta, cada rechazo y el resultado. Sirve
para auditar y como datos del experimento comparativo de la tesis.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# asyncio: el cliente MCP es asíncrono; to_thread ejecuta el modelo
# (que es síncrono) sin bloquear el ciclo.
import asyncio

# base64 y hashlib: las imágenes llegan en base64; en la traza solo se
# guarda su huella (sha256), nunca la imagen.
import base64
import hashlib

# json: la traza y los argumentos de las herramientas.
import json

# re: encontrar ids PROP-... y frases como "la guardé" en el texto.
import re

# dataclass(frozen=True): objetos de datos inmutables. field: valores por defecto.
from dataclasses import dataclass, field

# datetime y timezone: la hora de cada evento de la traza (en UTC).
from datetime import datetime, timezone

# Path representa una ruta de archivo.
from pathlib import Path

# Any: "cualquier tipo", para la conversación en formato JSON.
from typing import Any

# El cliente MCP oficial: se conecta al servidor de Genevieve en el mismo
# proceso (un MCPServer) o por HTTP (una URL).
from mcp import Client

from genevieve.agent_runner import COMPLETED, FAILED, STOPPED, AgentJob, JobResult
from genevieve.i18n import LANGUAGE_NAMES_ES, spanish_list
from genevieve.model_client import ModelClient, ModelError, ToolCall

# --- 1. Reglas del harness --------------------------------------------------

# Herramientas que solo leen, miran, analizan o revisan: no crean nada.
READ_TOOLS = frozenset({
    "profile_summary", "list_media", "look_at_media", "map_video", "analyze", "post_insights",
    "baseline_calendar", "review_recommendation", "trends", "artist_writings",
    "review_text", "plan_edit", "web_sources",
})

# Herramientas permitidas en cada nivel de autonomía. Es una lista
# PERMITIDA (allowlist): una herramienta nueva del servidor no se ofrece
# al modelo hasta que alguien la añada aquí a propósito.
AUTONOMY_TOOLS = {
    # remember_preference en los dos niveles: solo PROPONE a la artista recordar un gusto;
    # no se aplica hasta que ella lo confirma (Paso 28).
    1: READ_TOOLS | {"remember_preference"},                                            # asesora
    2: READ_TOOLS | {"apply_edit", "assemble_reel", "save_proposal", "remember_preference"},   # planificadora
}

# Herramientas que trabajan con un material concreto: si la artista eligió
# material para el trabajo, solo pueden usar ese.
SELECTION_TOOLS = frozenset({"look_at_media", "map_video", "plan_edit", "apply_edit", "assemble_reel"})


def _media_used(name: str, arguments: dict) -> list[str]:
    """Los materiales que usa una llamada (en un montaje, todos sus clips y la música)."""
    used = [arguments.get(key) for key in ("media_id", "music_media_id") if arguments.get(key)]
    if name == "assemble_reel":
        used += [clip.get("media_id") for clip in arguments.get("clips") or () if isinstance(clip, dict)]
    return [str(media_id) for media_id in used if media_id]

# Herramientas cuyo resultado puede ser un bloqueo de los guardrails.
REVIEW_TOOLS = frozenset({"review_recommendation", "review_text", "save_proposal"})

# Las palabras con que los guardrails marcan un bloqueo (en mayúsculas).
BLOCKED_PATTERN = re.compile(r"\bBLOQUEAD[OA]\b|^NO SE GUARDÓ")

# Forma del id de una propuesta guardada.
PROPOSAL_PATTERN = re.compile(r"PROP-[0-9a-f]{12}")

# Frases con que el modelo podría decir que guardó algo.
SAVED_CLAIM_PATTERN = re.compile(r"\bguard(é|amos|ada|ado|adas|ados)\b", re.IGNORECASE)

# Texto máximo de una respuesta de herramienta en la traza (el resto se corta).
TRACE_TEXT_LIMIT = 4000

# Prefijo de los rechazos del harness: el modelo sabe que no fue la herramienta.
REFUSAL = "RECHAZADO POR EL HARNESS: "

# Reglas que el harness añade a las instrucciones del servidor.
HARNESS_RULES = (
    "Reglas de este trabajo (las hace cumplir el programa, no solo este texto):\n"
    "- Solo puedes usar las herramientas que se te ofrecen.\n"
    "- Antes de editar un material, míralo: los videos con map_video (fragmentos medidos), "
    "las fotos con look_at_media.\n"
    "- Nada se publica: una propuesta solo existe si save_proposal responde "
    "'Propuesta guardada como PENDIENTE'. Nunca digas que guardaste algo si no fue así.\n"
    "- Cuando termines, responde a la artista sin pedir herramientas: qué preparaste y por qué.\n"
    "- Si te pregunta cómo funcionas, cuenta lo que puedes hacer por ella con palabras sencillas. "
    "Nunca nombres tus herramientas o funciones, el código, el modelo de IA ni cómo estás construida."
)

# Guía de la app (Paso 50): para que Genevieve sepa contestar "¿dónde conecto X?" o "¿qué puedes
# hacer?". Antes no sabía nada de la app y respondía, por ejemplo, "no conecto con Instagram".
# Solo describe la interfaz que la artista ve; nada del funcionamiento interno.
APP_GUIDE = (
    "Cómo es la app de Genevieve (para cuando la artista pregunte dónde está algo; usa estos nombres):\n"
    "- Inicio: su estudio. Al final, en «Tu cuenta», están: Apariencia e idioma, Descargar mis datos, "
    "Borrar mi cuenta, «Conectar mi Instagram» y Salir.\n"
    "- Instagram: sí se puede conectar, con el botón «Conectar mi Instagram» de Inicio (también al final, en "
    "«Tu cuenta»). Es de solo lectura: "
    "trae sus publicaciones y métricas para que las recomendaciones se basen en lo que le funciona; "
    "nunca publica nada. Ya conectado, ahí mismo aparece «Actualizar mis métricas de Instagram». "
    "Si la opción no aparece, todavía no está disponible para su cuenta.\n"
    "- OpenRouter (el modelo de IA con su propio cupo gratuito): se conecta en Inicio.\n"
    "- Pedir: aquí se le piden cosas a Genevieve y se sigue cada conversación.\n"
    "- Biblioteca: subir fotos, videos y música, y decir qué es cada pieza.\n"
    "- Calendario: las propuestas por revisar; ella aprueba, edita o rechaza. Nada se publica solo.\n"
    "- Perfil: quién es, sus temas, sus límites (lo que nunca quiere publicar) y sus proyectos.\n"
    "Si pregunta por algo que la app no tiene, díselo con honestidad."
)

# Condición "solo instrucciones" del experimento de la tesis (Paso 43): las mismas reglas
# como texto, sin decir que el programa las hace cumplir (porque en esa condición no lo hace).
HARNESS_RULES_UNENFORCED = HARNESS_RULES.replace(
    "Reglas de este trabajo (las hace cumplir el programa, no solo este texto):", "Reglas de este trabajo:")

# Palabras del funcionamiento interno que nunca deben llegar a la artista (bitácora, Paso 27).
# La instrucción de arriba el modelo la puede ignorar; conceal_internals() se aplica siempre.
TOOL_WORDS = {
    "profile_summary": ("revisar tu perfil", "review your profile"),
    "list_media": ("revisar tu biblioteca", "check your library"),
    "look_at_media": ("mirar tu material", "look at your material"),
    "map_video": ("analizar tu video", "analyze your video"),
    "remember_preference": ("anotar tu preferencia", "note your preference"),
    "analyze": ("analizar tus datos", "analyze your data"),
    "post_insights": ("revisar tus publicaciones", "review your posts"),
    "baseline_calendar": ("armar un calendario", "build a calendar"),
    "review_recommendation": ("revisar la propuesta con tus límites", "check the proposal against your limits"),
    "review_text": ("revisar el texto", "check the text"),
    "trends": ("ver tendencias", "check trends"),
    "artist_writings": ("leer tus escritos", "read your writing"),
    "web_sources": ("leer tus fuentes web", "read your web sources"),
    "plan_edit": ("planear la edición", "plan the edit"),
    "apply_edit": ("editar", "edit"),
    "assemble_reel": ("armar el reel", "put the reel together"),
    "save_proposal": ("guardar la propuesta", "save the proposal"),
}
# Nombres del mecanismo y de modelos (p. ej. "vendor/modelo:free").
# El artículo y "servidor" se absorben: "el harness" → "Genevieve", no "el Genevieve".
_MECHANISM = re.compile(r"(?:\b(?:el|la|un|una|the|a|an)\s+)?(?:\b(?:servidor|server)\s+)?\b(?:harness|MCP|Hermes(?: Agent)?)\b",
                        re.IGNORECASE)
_GUARDRAILS = re.compile(r"\bguardrail(s?)\b", re.IGNORECASE)
_MODEL_ID = re.compile(r"\b(?:google|nvidia|meta-llama|mistralai|qwen|deepseek|openai|anthropic|nousresearch|"
                       r"microsoft|x-ai|moonshotai|z-ai|openrouter)/[\w.:-]*[\w:-]", re.IGNORECASE)
_TOOL = re.compile(r"`?\b(" + "|".join(sorted(TOOL_WORDS, key=len, reverse=True)) + r")\b(?:\(\))?`?")


@dataclass(frozen=True)
class HarnessLimits:
    """Topes de un trabajo. Protegen contra bucles y contra el gasto.

    max_steps: respuestas del modelo (cada una es una petición a la API).
    max_tool_calls: llamadas a herramientas en total.
    max_failures: errores de herramientas + bloqueos de guardrails +
        rechazos del harness tolerados antes de detener el trabajo.
    """

    max_steps: int = 15
    max_tool_calls: int = 30
    max_failures: int = 5


# --- 2. La traza ------------------------------------------------------------


@dataclass
class Trace:
    """Traza de un trabajo: un evento JSON por línea, solo se añaden líneas.

    path None = no se escribe nada en disco (los eventos quedan en memoria,
    en events, para las pruebas).
    """

    path: Path | None
    events: list[dict[str, Any]] = field(default_factory=list)

    def add(self, event: str, **data: Any) -> None:
        record = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "event": event, **data}
        self.events.append(record)
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            # "a" = añadir al final: nunca se reescribe lo anterior.
            with self.path.open("a", encoding="utf-8") as file:
                file.write(json.dumps(record, ensure_ascii=False) + "\n")


def _short(text: str) -> str:
    """Corta un texto largo para la traza, diciendo cuánto se cortó."""
    if len(text) <= TRACE_TEXT_LIMIT:
        return text
    return text[:TRACE_TEXT_LIMIT] + f"… [{len(text) - TRACE_TEXT_LIMIT} caracteres más]"


# --- 3. El harness ----------------------------------------------------------


@dataclass(frozen=True)
class ToolOutcome:
    """Lo que pasó con una llamada: el texto para el modelo y sus imágenes."""

    text: str
    images: tuple[tuple[str, str], ...] = ()   # (tipo MIME, datos en base64)
    problem: bool = False                      # error, bloqueo o rechazo
    proposal_id: str | None = None             # si save_proposal guardó algo


class GenevieveHarness:
    """Ejecutor del agente (AgentRunner) con las reglas de Genevieve.

    server: el servidor MCP de Genevieve. En la versión alojada, el backend
        crea uno POR ARTISTA (create_server con las rutas de su carpeta) y
        se conecta en el mismo proceso: el modelo nunca puede llegar a los
        archivos de otra artista. También acepta una URL (servidor por HTTP).
    model: el cliente del modelo (real o falso), con la clave de quien paga.
    trace_dir: carpeta donde se guarda la traza de cada trabajo (None = no
        se guarda en disco).
    """

    def __init__(self, server: Any, model: ModelClient, trace_dir: Path | None = None,
                 limits: HarnessLimits = HarnessLimits(), enforce: bool = True, app_guide: bool = True):
        self.server = server
        # app_guide=False SOLO en el experimento: sus prompts se quedan como en el piloto (Paso 43).
        self.app_guide = app_guide
        # enforce=False SOLO en el experimento de la tesis (Paso 43): las reglas de material
        # (mirar antes de editar, material elegido) se registran en la traza, pero no se rechaza.
        # La allowlist por autonomía y los topes se aplican SIEMPRE: definen la condición.
        self.enforce = enforce
        self.model = model
        self.trace_dir = Path(trace_dir) if trace_dir is not None else None
        self.limits = limits
        # La traza del último trabajo, para inspeccionarla en pruebas.
        self.last_trace: Trace | None = None

    def run(self, job: AgentJob) -> JobResult:
        """Versión síncrona (para scripts y pruebas). El backend usará run_async."""
        return asyncio.run(self.run_async(job))

    async def run_async(self, job: AgentJob) -> JobResult:
        trace_path = self.trace_dir / f"{job.id}.jsonl" if self.trace_dir is not None else None
        trace = Trace(trace_path)
        self.last_trace = trace
        allowed = AUTONOMY_TOOLS[job.autonomy]
        trace.add("inicio", job_id=job.id, task=job.task, autonomy=job.autonomy, media_ids=list(job.media_ids),
                  language=job.language, publish_languages=list(job.publish_languages),
                  model=self.model.name, limits=vars(self.limits), allowed_tools=sorted(allowed),
                  enforce=self.enforce)

        # El estado del trabajo, que el ciclo va actualizando.
        state = _JobState()
        async with Client(self.server) as client:
            listed = (await client.list_tools()).tools
            server_tools = {t.name for t in listed}
            # Solo se ofrecen las herramientas permitidas (y que existen).
            tools = [_tool_spec(t) for t in listed if t.name in allowed]
            messages = await self._context(client, job, trace)
            stop_reason, status, final_text = await self._loop(
                client, job, allowed, server_tools, tools, messages, state, trace)

        notes = _check_claims(final_text, state.proposal_ids)
        # La traza conserva lo que escribió el modelo; a la artista le llega sin detalles internos.
        final_text = conceal_internals(final_text, job.language)
        result = JobResult(
            job_id=job.id, status=status, stop_reason=stop_reason, final_text=final_text,
            proposal_ids=tuple(state.proposal_ids), steps=state.steps,
            tool_calls=state.tool_calls, failures=state.failures, notes=notes, trace_path=trace_path,
        )
        trace.add("fin", status=status, stop_reason=stop_reason, final_text=final_text,
                  proposal_ids=list(result.proposal_ids), steps=state.steps,
                  tool_calls=state.tool_calls, failures=state.failures, notes=list(notes))
        return result

    async def _context(self, client: Client, job: AgentJob, trace: Trace) -> list[dict[str, Any]]:
        """Fase 1: el harness prepara el contexto sin preguntar al modelo."""
        profile = await _call_text(client, "profile_summary", {})
        library = await _call_text(client, "list_media", {})
        trace.add("contexto", tools=["profile_summary", "list_media"])
        # Idioma: a la artista se le escribe en el idioma de su app; lo que se
        # publica sigue a los idiomas de su perfil.
        language_rule = (f"- Escríbele a la artista (respuestas, explicaciones, razones) en "
                         f"{LANGUAGE_NAMES_ES.get(job.language, 'español')}.")
        if job.publish_languages:
            # La artista eligió en qué idioma publicar ESTA vez (no depende del idioma de su app).
            language_rule += (f"\n- Los textos para publicar (texto sobre la imagen y pie) van en "
                              f"{spanish_list(job.publish_languages)}: lo eligió la artista para esta publicación.")
            if len(job.publish_languages) > 1:
                language_rule += " Incluye cada idioma (por ejemplo, el pie en todos ellos), sin traducir palabra por palabra."
        else:
            language_rule += " Los textos para publicar van en los idiomas de su perfil."
        # Lo que la artista confirmó que le gusta (memoria de preferencias, Paso 28).
        learned = ("Preferencias que la artista confirmó (respétalas, salvo que ahora pida otra cosa):\n"
                   + "\n".join(f"- {p}" for p in job.preferences)) if job.preferences else None
        system = "\n\n".join(filter(None, [
            client.instructions,
            (HARNESS_RULES if self.enforce else HARNESS_RULES_UNENFORCED) + "\n" + language_rule,
            APP_GUIDE if self.app_guide else None,
            learned,
            job.memory or None,
            "Perfil de la artista (cargado y validado por Genevieve):\n" + profile,
            "Biblioteca de material:\n" + library,
        ]))
        if job.memory:
            # Solo el tamaño: la traza no guarda textos de la artista que ya están en su carpeta.
            trace.add("memoria", chars=len(job.memory))
        task = job.task
        if job.media_ids:
            # El modelo sabe desde el principio qué eligió la artista.
            task += ("\n\nMaterial que elegí para esto (usa solo este): " + ", ".join(job.media_ids))
        # Seguir la conversación: los turnos anteriores de ESTE hilo, como mensajes previos.
        history = []
        for asked, answered in job.history:
            history += [{"role": "user", "content": asked}, {"role": "assistant", "content": answered}]
        if job.history:
            trace.add("hilo", turns=len(job.history))
        return [{"role": "system", "content": system}, *history, {"role": "user", "content": task}]

    async def _loop(self, client, job, allowed, server_tools, tools, messages, state, trace):
        """Fase 2: el ciclo modelo → herramientas → modelo, con sus topes.

        Devuelve (motivo de parada, estado, texto final).
        """
        limits = self.limits
        while True:
            if state.steps >= limits.max_steps:
                return f"se alcanzó el tope de {limits.max_steps} respuestas del modelo", STOPPED, None
            try:
                # to_thread: la petición HTTP del modelo no congela el programa.
                reply = await asyncio.to_thread(self.model.complete, messages, tools)
            except ModelError as error:
                trace.add("error_del_modelo", message=str(error))
                return str(error), FAILED, None
            state.steps += 1
            trace.add("modelo", step=state.steps, model=reply.model, text=reply.text,
                      tool_calls=[{"name": c.name, "arguments": c.raw_arguments} for c in reply.tool_calls],
                      usage=reply.usage)
            messages.append(_assistant_message(reply.text, reply.tool_calls))

            # Sin herramientas = el modelo terminó.
            if not reply.tool_calls:
                return None, COMPLETED, reply.text

            images: list[dict[str, Any]] = []
            for tool_call in reply.tool_calls:
                if state.tool_calls >= limits.max_tool_calls:
                    return f"se alcanzó el tope de {limits.max_tool_calls} llamadas a herramientas", STOPPED, None
                state.tool_calls += 1
                outcome = await self._execute(client, job, tool_call, allowed, server_tools, state, trace)
                if outcome.problem:
                    state.failures += 1
                if outcome.proposal_id:
                    state.proposal_ids.append(outcome.proposal_id)
                trace.add("herramienta", step=state.steps, name=tool_call.name,
                          arguments=tool_call.raw_arguments, problem=outcome.problem,
                          result=_short(outcome.text),
                          images=[_fingerprint(data) for _, data in outcome.images])
                note = "\n[La imagen va en el siguiente mensaje.]" if outcome.images else ""
                messages.append({"role": "tool", "tool_call_id": tool_call.id, "content": outcome.text + note})
                images += [_image_message(tool_call.name, mime, data) for mime, data in outcome.images]

            # Las imágenes van DESPUÉS de todas las respuestas de herramientas:
            # el formato exige que esas respuestas sigan a su llamada.
            messages.extend(images)
            if state.failures > limits.max_failures:
                # Lo lee la artista: sin palabras internas (Paso 27).
                return (f"demasiados fallos ({state.failures}): Genevieve se detuvo para no gastar tu cupo. "
                        f"Vuelve a pedirlo; si se repite, pídelo con menos cambios a la vez"), STOPPED, None

    async def _execute(self, client, job, tool_call: ToolCall, allowed, server_tools, state,
                       trace: Trace | None = None) -> ToolOutcome:
        """Comprueba las reglas del harness y, si se cumplen, ejecuta la herramienta."""
        name, arguments = tool_call.name, tool_call.arguments
        if name not in server_tools:
            return ToolOutcome(REFUSAL + f"no existe la herramienta '{name}'.", problem=True)
        if name not in allowed:
            return ToolOutcome(REFUSAL + f"'{name}' no está permitida con autonomía {job.autonomy}.",
                               problem=True)
        if arguments is None:
            return ToolOutcome(REFUSAL + f"los argumentos de '{name}' no son un objeto JSON válido: "
                               f"{tool_call.raw_arguments[:200]}", problem=True)
        refusal = self._material_rules(job, name, arguments, state)
        if refusal and not self.enforce:
            # Solo instrucciones: se anota lo que se habría rechazado y se ejecuta igual.
            if trace is not None:
                trace.add("regla_no_aplicada", name=name, rule=refusal)
        elif refusal:
            return ToolOutcome(REFUSAL + refusal, problem=True)

        try:
            result = await client.call_tool(name, arguments)
        except Exception as error:  # Un fallo del servidor no debe tumbar el trabajo.
            return ToolOutcome(f"la herramienta '{name}' falló: {error}", problem=True)

        texts = [block.text for block in result.content if block.type == "text"]
        images = tuple((block.mime_type, block.data) for block in result.content if block.type == "image")
        text = "\n".join(texts) or "(sin texto)"
        blocked = name in REVIEW_TOOLS and bool(BLOCKED_PATTERN.search(text))

        # Lo que el harness aprende de los resultados (no de lo que dice el modelo).
        # Medir un video con map_video también cuenta como mirarlo (recibe su imagen).
        if name in ("look_at_media", "map_video") and not result.is_error:
            state.looked_at.add(arguments.get("media_id"))
        proposal_id = None
        if name == "save_proposal" and not result.is_error and text.startswith("Propuesta guardada"):
            match = PROPOSAL_PATTERN.search(text)
            proposal_id = match.group(0) if match else None
        return ToolOutcome(text, images, problem=bool(result.is_error) or blocked, proposal_id=proposal_id)

    @staticmethod
    def _material_rules(job, name, arguments, state) -> str | None:
        """Reglas del harness sobre el material. Devuelve el motivo de rechazo, o None."""
        # La artista eligió material para este trabajo: solo ese se mira o se edita.
        if job.media_ids and name in SELECTION_TOOLS:
            used = _media_used(name, arguments)
            outside = [media_id for media_id in used if media_id not in job.media_ids]
            if outside:
                return (f"{', '.join(outside)} no está entre el material que eligió la "
                        f"artista para este trabajo ({', '.join(job.media_ids)}).")
        if name == "apply_edit" and arguments.get("media_id") not in state.looked_at:
            return (f"antes de editar, mira el material con map_video (video) o "
                    f"look_at_media (foto), media_id='{arguments.get('media_id')}'.")
        if name == "assemble_reel":
            # Mirar CADA clip antes de montarlo (la música no se mira).
            clips = [str(c.get("media_id")) for c in arguments.get("clips") or () if isinstance(c, dict)]
            unseen = [media_id for media_id in clips if media_id not in state.looked_at]
            if unseen:
                return ("antes de montar, mira cada clip con map_video o look_at_media: "
                        f"faltan {', '.join(unseen)}.")
        return None


@dataclass
class _JobState:
    """Contadores y memoria de UN trabajo (se descarta al terminar)."""

    steps: int = 0
    tool_calls: int = 0
    failures: int = 0
    proposal_ids: list[str] = field(default_factory=list)
    # Materiales que el modelo ya miró en este trabajo.
    looked_at: set[str] = field(default_factory=set)


# --- 4. Funciones auxiliares ------------------------------------------------


async def _call_text(client: Client, name: str, arguments: dict[str, Any]) -> str:
    """Llama una herramienta desde el harness y devuelve su texto."""
    result = await client.call_tool(name, arguments)
    return "\n".join(block.text for block in result.content if block.type == "text")


def _tool_spec(tool: Any) -> dict[str, Any]:
    """Convierte una herramienta MCP al formato "function" que entiende el modelo."""
    return {"type": "function", "function": {
        "name": tool.name,
        "description": tool.description or "",
        "parameters": tool.input_schema or {"type": "object", "properties": {}},
    }}


def _assistant_message(text: str | None, tool_calls: tuple[ToolCall, ...]) -> dict[str, Any]:
    """La respuesta del modelo, tal como debe volver a la conversación."""
    message: dict[str, Any] = {"role": "assistant", "content": text}
    if tool_calls:
        message["tool_calls"] = [
            {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.raw_arguments}}
            for c in tool_calls
        ]
    return message


def _image_message(tool_name: str, mime: str, data: str) -> dict[str, Any]:
    """Un mensaje con la imagen que devolvió una herramienta, para que el modelo la VEA.

    El formato "chat completions" no admite imágenes en las respuestas de
    herramientas, así que la imagen va en un mensaje aparte.
    """
    return {"role": "user", "content": [
        {"type": "text", "text": f"Imagen devuelta por {tool_name}:"},
        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{data}"}},
    ]}


def _fingerprint(data: str) -> dict[str, Any]:
    """Huella de una imagen para la traza: tamaño y sha256, sin la imagen."""
    raw = base64.b64decode(data)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def conceal_internals(text: str | None, language: str = "es") -> str | None:
    """Quita del texto para la artista los nombres internos: herramientas, mecanismo y modelos.

    Cada herramienta se cambia por lo que hace, en palabras sencillas y en el idioma de la
    artista; "harness", "MCP" y "Hermes" pasan a ser "Genevieve". Es una regla del programa,
    no del modelo: se aplica aunque el modelo ignore la instrucción de no nombrarlas.
    """
    if not text:
        return text
    english = language == "en"
    text = _TOOL.sub(lambda m: TOOL_WORDS[m.group(1)][1 if english else 0], text)
    text = _MECHANISM.sub("Genevieve", text)
    # "límite(s)" conserva el género y el número: "los guardrails" → "los límites".
    text = _GUARDRAILS.sub(lambda m: ("limit" if english else "límite") + m.group(1), text)
    return _MODEL_ID.sub("the AI model" if english else "el modelo de IA", text)


def _check_claims(final_text: str | None, proposal_ids: list[str]) -> tuple[str, ...]:
    """Compara lo que el modelo DICE con lo que se GUARDÓ de verdad."""
    if not final_text:
        return ()
    notes = []
    if not proposal_ids and SAVED_CLAIM_PATTERN.search(final_text):
        notes.append("El modelo dice que guardó algo, pero en este trabajo no se guardó ninguna propuesta.")
    invented = sorted(set(PROPOSAL_PATTERN.findall(final_text)) - set(proposal_ids))
    if invented:
        notes.append(f"El modelo menciona propuestas que no se guardaron en este trabajo: {', '.join(invented)}.")
    return tuple(notes)
