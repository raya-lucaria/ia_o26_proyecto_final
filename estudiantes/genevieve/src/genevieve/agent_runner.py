"""Interfaz del "ejecutor del agente" (Día 5).

Por qué existe:
    La futura PWA y su backend NUNCA deben hablar con un agente concreto
    (Hermes, el harness de Genevieve u otro). Hablan con esta interfaz:
    le dan un trabajo (AgentJob) y reciben un resultado (JobResult).
    Así se puede cambiar el agente que hace el trabajo sin tocar la
    interfaz de la artista, las cuentas ni los guardrails.

    PWA ─► backend ─► AgentRunner.run(trabajo) ─► JobResult
                          │
                          ├─ hoy: GenevieveHarness (harness.py)
                          └─ alternativa: Hermes por MCP (demo local)

Regla importante (lección del Día 4):
    JobResult.proposal_ids sale de lo que Genevieve GUARDÓ de verdad
    (la respuesta de save_proposal), nunca de lo que el modelo DICE que
    hizo. La interfaz muestra siempre lo guardado.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# secrets: ids aleatorios para cada trabajo.
import secrets

# dataclass(frozen=True): objetos de datos inmutables. field: valores por defecto calculados.
from dataclasses import dataclass, field

# Path representa una ruta de archivo (la traza del trabajo).
from pathlib import Path

# Protocol: describe una interfaz sin obligar a heredar de ella.
from typing import Protocol

# Autonomía máxima permitida en el MVP (bitácora, Paso 7): planificadora.
MAX_AUTONOMY = 2

# Estados posibles de un trabajo terminado.
COMPLETED = "completado"   # el modelo terminó por sí mismo
STOPPED = "detenido"       # el harness lo detuvo (topes de pasos o de fallos)
FAILED = "error"           # el modelo o la conexión fallaron


def new_job_id() -> str:
    """Id aleatorio de un trabajo: "JOB-" + 12 caracteres hexadecimales."""
    return "JOB-" + secrets.token_hex(6)


@dataclass(frozen=True)
class AgentJob:
    """Un encargo para el agente, escrito como lo pediría la artista.

    task: qué hacer (p. ej. "Prepara una publicación con la foto del muelle").
    media_ids: el material elegido por la artista (ver abajo).
    autonomy: 1 = asesora (lee, mira y revisa; no crea nada);
              2 = planificadora (además edita copias y guarda propuestas PENDIENTES).
    """

    task: str
    autonomy: int = MAX_AUTONOMY
    id: str = field(default_factory=new_job_id)
    # Material que eligió la artista para este trabajo (MED-…). Si no está
    # vacío, es el ÚNICO que Genevieve puede mirar o editar (lo hace cumplir
    # el harness). Vacío = puede usar toda su biblioteca.
    media_ids: tuple[str, ...] = ()
    # Idioma de la app de la artista: Genevieve le escribe en ese idioma.
    language: str = "es"
    # Idiomas en que la artista quiere PUBLICAR esta vez (códigos ISO, ver
    # i18n.PUBLISH_LANGUAGES). Vacío = los idiomas de su perfil.
    publish_languages: tuple[str, ...] = ()
    # La conversación hasta aquí, si este trabajo sigue un hilo: pares (lo que pidió la
    # artista, lo que respondió Genevieve). Solo de ESE hilo; vacío = trabajo nuevo.
    history: tuple[tuple[str, str], ...] = ()
    # Reglas que la artista confirmó en su memoria de preferencias (vacío si está apagada).
    preferences: tuple[str, ...] = ()
    # Lo que Genevieve sabe de la artista por su uso (learning.py, Paso 51): su voz,
    # sus correcciones, sus decisiones y sus pedidos en otros hilos. "" = nada.
    memory: str = ""

    def __post_init__(self) -> None:
        if not self.task.strip():
            raise ValueError("el trabajo no tiene descripción")
        if not 1 <= self.autonomy <= MAX_AUTONOMY:
            raise ValueError(f"la autonomía debe estar entre 1 y {MAX_AUTONOMY}")


@dataclass(frozen=True)
class JobResult:
    """Lo que devuelve cualquier ejecutor al terminar un trabajo."""

    job_id: str
    status: str
    # Por qué se detuvo o falló (None si terminó bien).
    stop_reason: str | None
    # Último mensaje del modelo para la artista (puede no existir).
    final_text: str | None
    # Propuestas que Genevieve guardó DE VERDAD en este trabajo.
    proposal_ids: tuple[str, ...]
    # Cuántas respuestas del modelo, llamadas a herramientas y fallos hubo.
    steps: int
    tool_calls: int
    failures: int
    # Avisos para la artista (p. ej. "el modelo dice que guardó algo, pero no").
    notes: tuple[str, ...] = ()
    # Dónde quedó la traza completa del trabajo (None si no se guardó).
    trace_path: Path | None = None


class AgentRunner(Protocol):
    """Lo único que el backend necesita de un agente."""

    def run(self, job: AgentJob) -> JobResult:
        """Ejecuta el trabajo de principio a fin y devuelve su resultado."""
        ...
