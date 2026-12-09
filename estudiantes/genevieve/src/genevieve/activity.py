"""Qué hizo Genevieve en un trabajo, contado en palabras sencillas.

De dónde sale:
    De la TRAZA del harness (traces/JOB-….jsonl), no de lo que el modelo
    dice que hizo. Cada herramienta se traduce a una frase ("Miró tu
    foto", "Revisó el texto con tus límites"). Los bloqueos y rechazos
    también se cuentan: la artista ve cuándo un guardrail la protegió.

Así la artista entiende qué hizo la IA y por qué, sin leer JSON.
No usa ningún modelo de lenguaje: contar la actividad no gasta tokens.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# json: leer la traza, una línea por evento.
import json

# dataclass(frozen=True): cada paso que se muestra.
from dataclasses import dataclass

# Path representa una ruta de archivo.
from pathlib import Path

# Frase de cada herramienta cuando sale bien.
DONE = {
    "profile_summary": "Volvió a leer tu perfil",
    "list_media": "Revisó tu biblioteca",
    "look_at_media": "Miró tu material",
    "analyze": "Comparó tus publicaciones",
    "post_insights": "Revisó cómo le fue a cada publicación",
    "baseline_calendar": "Consultó el calendario base, sin IA",
    "review_recommendation": "Revisó la idea con tus límites",
    "trends": "Consultó las tendencias",
    "artist_writings": "Leyó tus escritos para escribir con tu voz",
    "web_sources": "Leyó las páginas sobre ti que aprobaste",
    "review_text": "Revisó el texto con tus límites",
    "plan_edit": "Planeó una edición",
    "apply_edit": "Preparó una versión editada (tu original sigue intacto)",
    "assemble_reel": "Unió tus clips en un reel (tus originales siguen intactos)",
    "save_proposal": "Guardó una propuesta para que tú decidas",
}

# Frase cuando un guardrail bloqueó algo, o la herramienta falló.
BLOCKED = {
    "review_text": "Un texto no pasó tus límites y lo descartó",
    "review_recommendation": "Una idea no pasó tus límites",
    "save_proposal": "Una propuesta no pasó tus límites y no se guardó",
}


@dataclass(frozen=True)
class Step:
    # La frase en español: también es la clave para traducirla (ver i18n.py).
    text: str
    kind: str   # "hecho", "protegido" (guardrail o regla del harness) o "error"
    count: int = 1   # cuántas veces seguidas pasó ("Miró tu material ×2")


def read_activity(trace_path: Path) -> tuple[Step, ...]:
    """Los pasos de un trabajo, en orden, leídos de su traza (vacío si no hay traza)."""
    if not trace_path.exists():
        return ()
    steps: list[Step] = []
    for line in trace_path.read_text(encoding="utf-8").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("event") == "contexto":
            steps.append(Step("Leyó tu perfil y tu biblioteca", "hecho"))
        elif event.get("event") == "herramienta":
            name, result = event.get("name", ""), event.get("result", "")
            if result.startswith("RECHAZADO POR EL HARNESS"):
                steps.append(Step("Intentó algo que no le corresponde y se le negó", "protegido"))
            elif event.get("problem"):
                if name in BLOCKED:
                    steps.append(Step(BLOCKED[name], "protegido"))
                else:
                    steps.append(Step("Algo no funcionó y lo corrigió o lo dejó", "error"))
            else:
                steps.append(Step(DONE.get(name, name), "hecho"))
    # Pasos repetidos seguidos se cuentan una vez ("Miró tu material ×3").
    merged: list[Step] = []
    for step in steps:
        if merged and (merged[-1].text, merged[-1].kind) == (step.text, step.kind):
            merged[-1] = Step(step.text, step.kind, merged[-1].count + 1)
        else:
            merged.append(step)
    return tuple(merged)
