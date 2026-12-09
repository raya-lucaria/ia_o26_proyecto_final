"""Decisiones de la artista sobre las recomendaciones, y su registro.

Principio central: SOLO LA ARTISTA DECIDE.
    Genevieve propone (nivel 2 de autonomía: planificadora). Cada
    recomendación queda "propuesta" hasta que la artista la aprueba, la
    edita o la rechaza. Genevieve no puede aprobar sus propias
    propuestas: una decisión con decided_by distinto de "artist" se
    rechaza. Y no existe ninguna función para publicar.

Registro de decisiones "append-only" (solo de adición):
    Cada decisión se AÑADE como una línea nueva al final de un archivo
    JSON Lines (.jsonl): un objeto JSON por línea. Nunca se reescribe ni
    se borra una línea. Si la artista cambia de opinión, se añade otra
    decisión; la más reciente es la que vale, y el historial completo se
    conserva.

    Por qué importa para la tesis: este registro es la evidencia para
    medir cuántas recomendaciones se aprobaron, editaron o rechazaron, y
    cuánta intervención humana hizo falta (Fase 7).

Dónde se guarda:
    Los datos reales van en data/private/decisions.jsonl, que Git ignora.
    Las pruebas usan carpetas temporales.

Cómo está organizado este archivo:
    1. Constantes.
    2. Modelo: Edit y Decision.
    3. Lectura y validación: parse_decision() y decision_to_dict().
    4. Registro: record_decision() y load_decisions().
    5. Consultas: current_status(), decision_history() y decision_summary().
    6. Ediciones: apply_edits().
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# json: convierte entre texto JSON y diccionarios/listas de Python.
import json

# dataclass: genera constructor, comparación y representación en texto.
from dataclasses import dataclass

# datetime: fecha y hora con zona horaria.
from datetime import datetime

# Path: rutas de archivo.
from pathlib import Path

# Any: cualquier tipo (lo que llega antes de validarlo).
from typing import Any

from genevieve.recommendations import (
    Recommendation,
    parse_recommendation,
    recommendation_to_dict,
)
# Carpeta de datos privados de la artista, como ruta absoluta (ver paths.py).
from genevieve.paths import PRIVATE_DIR

from genevieve.validation import (
    ValidationError,
    check_keys,
    join_path,
    optional_text,
    require_aware_datetime,
    require_text,
    text_list,
)

# --- 1. Constantes ----------------------------------------------------------

# Decisiones posibles de la artista.
DECISIONS = ("approved", "edited", "rejected")

# Estado de una recomendación sin ninguna decisión todavía.
PROPOSED = "proposed"

# Única persona que puede decidir. No es un nombre: es un rol. Así la
# regla "Genevieve no aprueba sus propias propuestas" queda en el código.
ARTIST = "artist"

# Campos de una recomendación que la artista puede editar.
# Los campos de texto se editan con un texto; material_ids, con una lista.
EDITABLE_TEXT_FIELDS = (
    "window_start", "window_end", "format", "goal_id", "project_id", "rationale",
)
EDITABLE_LIST_FIELDS = ("material_ids",)

# Campos de una PROPUESTA completa (Día 11) que la artista puede editar antes
# de aprobarla: el pie y el texto sobre la imagen. No son campos de la
# recomendación: se registran en la decisión, pero apply_edits() no los aplica.
PROPOSAL_EDIT_FIELDS = ("caption", "screen_text")

# Ubicación por defecto del registro real. Está dentro de data/private/,
# que el .gitignore excluye: las decisiones reales nunca entran en Git.
# Es una ruta ABSOLUTA (ver paths.py): con una relativa, el registro
# acabaría en otra carpeta según desde dónde se ejecute el programa.
DEFAULT_DECISIONS_PATH = PRIVATE_DIR / "decisions.jsonl"


class DecisionValidationError(ValidationError):
    """Una decisión no cumple el modelo, o el registro está dañado."""


# --- 2. Modelo --------------------------------------------------------------


@dataclass(frozen=True)
class Edit:
    """Un cambio que la artista hizo a un campo de la recomendación."""

    field: str  # Campo editado, p. ej. "window_start".
    value: str | tuple[str, ...]  # Nuevo valor: texto, o tupla para material_ids.


@dataclass(frozen=True)
class Decision:
    """Lo que la artista decidió sobre una recomendación, y cuándo."""

    recommendation_id: str  # p. ej. "REC-001".
    decision: str  # "approved", "edited" o "rejected".
    decided_at: datetime  # Fecha y hora con zona horaria.
    decided_by: str  # Siempre "artist".
    feedback: str | None = None  # Comentario libre de la artista.
    edits: tuple[Edit, ...] = ()  # Solo en "edited": qué cambió.


# --- 3. Lectura y validación ------------------------------------------------

_REQUIRED = frozenset({"recommendation_id", "decision", "decided_at", "decided_by"})
_OPTIONAL = frozenset({"feedback", "edits"})


def parse_decision(data: Any, path: str = "decision") -> Decision:
    """Valida un diccionario y lo convierte en Decision."""
    try:
        return _parse_decision(data, path)
    except ValidationError as error:
        raise DecisionValidationError(str(error)) from error


def _parse_decision(data: Any, path: str) -> Decision:
    check_keys(data, path, _REQUIRED, _OPTIONAL)

    decision = require_text(data, "decision", path)
    if decision not in DECISIONS:
        raise ValidationError(
            f"{path}.decision: '{decision}' no es válido; se esperaba uno de: {', '.join(DECISIONS)}"
        )

    # Autonomía: solo la artista decide.
    decided_by = require_text(data, "decided_by", path)
    if decided_by != ARTIST:
        raise ValidationError(
            f"{path}.decided_by: '{decided_by}' no puede decidir; solo la artista "
            f"('{ARTIST}') aprueba, edita o rechaza"
        )

    edits = _parse_edits(data, path)
    # "edited" necesita al menos un cambio; las otras decisiones, ninguno.
    if decision == "edited" and not edits:
        raise ValidationError(f"{path}.edits: una decisión 'edited' debe incluir al menos un cambio")
    if decision != "edited" and edits:
        raise ValidationError(f"{path}.edits: solo una decisión 'edited' puede incluir cambios")

    return Decision(
        recommendation_id=require_text(data, "recommendation_id", path),
        decision=decision,
        decided_at=require_aware_datetime(data, "decided_at", path),
        decided_by=decided_by,
        feedback=optional_text(data, "feedback", path),
        edits=edits,
    )


def _parse_edits(data: dict, path: str) -> tuple[Edit, ...]:
    """Lee {"campo": nuevo_valor, ...}. Solo se aceptan campos editables."""
    field = join_path(path, "edits")
    value = data.get("edits", {})
    if not isinstance(value, dict):
        raise ValidationError(f"{field}: se esperaba un objeto {{campo: nuevo valor}}")

    edits = []
    for name in value:
        if name in EDITABLE_TEXT_FIELDS or name in PROPOSAL_EDIT_FIELDS:
            edits.append(Edit(name, require_text(value, name, field)))
        elif name in EDITABLE_LIST_FIELDS:
            edits.append(Edit(name, text_list(value, name, field, min_items=1)))
        else:
            editable = ", ".join(EDITABLE_TEXT_FIELDS + EDITABLE_LIST_FIELDS + PROPOSAL_EDIT_FIELDS)
            raise ValidationError(f"{field}.{name}: no es un campo editable; se puede editar: {editable}")
    return tuple(edits)


def decision_to_dict(decision: Decision) -> dict:
    """Convierte una decisión en diccionario para JSON (inversa de parse_decision)."""
    data = {
        "recommendation_id": decision.recommendation_id,
        "decision": decision.decision,
        "decided_at": decision.decided_at.isoformat(),
        "decided_by": decision.decided_by,
    }
    if decision.feedback is not None:
        data["feedback"] = decision.feedback
    if decision.edits:
        # Las tuplas se escriben como listas en JSON.
        data["edits"] = {
            e.field: list(e.value) if isinstance(e.value, tuple) else e.value
            for e in decision.edits
        }
    return data


# --- 4. Registro (append-only) ----------------------------------------------


def record_decision(decision: Decision, path: str | Path = DEFAULT_DECISIONS_PATH) -> None:
    """Añade una decisión al final del registro. Nunca modifica lo anterior.

    Antes de escribir, la decisión se vuelve a validar desde su forma de
    diccionario, para que nunca entre al registro algo inválido.
    """
    data = decision_to_dict(decision)
    parse_decision(data)  # Si fuera inválida, lanza el error y no se escribe nada.

    path = Path(path)
    # Crea la carpeta si no existe (p. ej. data/private/ la primera vez).
    path.parent.mkdir(parents=True, exist_ok=True)

    # Si alguien editó el archivo a mano y la última línea quedó sin salto
    # de línea, la nueva decisión se pegaría a ella ("{...}{...}") y el
    # registro entero dejaría de poder leerse. Para evitarlo, se mira el
    # último byte: si no es "\n", se añade uno antes de escribir.
    # Modo "rb": leer en bytes. seek(-1, 2) se coloca en el último byte.
    needs_newline = False
    if path.exists() and path.stat().st_size > 0:
        with path.open("rb") as file:
            file.seek(-1, 2)
            needs_newline = file.read(1) != b"\n"

    # Modo "a" (append): escribe AL FINAL del archivo, sin tocar lo que ya
    # había. Es lo que hace que el registro sea solo de adición.
    # ensure_ascii=False guarda los acentos tal cual.
    with path.open("a", encoding="utf-8") as file:
        if needs_newline:
            file.write("\n")
        file.write(json.dumps(data, ensure_ascii=False) + "\n")


def load_decisions(path: str | Path = DEFAULT_DECISIONS_PATH) -> tuple[Decision, ...]:
    """Lee todas las decisiones del registro, en el orden en que se registraron.

    Si el archivo no existe, devuelve una tupla vacía: todavía no hay decisiones.
    Si una línea está dañada, lanza DecisionValidationError con su número.
    """
    path = Path(path)
    if not path.exists():
        return ()

    decisions = []
    # enumerate(..., start=1) numera las líneas desde 1, como un editor de texto.
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue  # Se ignoran las líneas vacías.
        try:
            data = json.loads(line)
        except json.JSONDecodeError as error:
            raise DecisionValidationError(f"{path}, línea {number}: JSON inválido ({error.msg})") from error
        decisions.append(parse_decision(data, path=f"{path.name}:línea {number}"))
    return tuple(decisions)


# --- 5. Consultas -----------------------------------------------------------


def decision_history(decisions: tuple[Decision, ...], recommendation_id: str) -> tuple[Decision, ...]:
    """Todas las decisiones sobre una recomendación, de la más antigua a la más reciente."""
    return tuple(d for d in decisions if d.recommendation_id == recommendation_id)


def current_status(decisions: tuple[Decision, ...], recommendation_id: str) -> str:
    """Estado actual de una recomendación: la decisión más reciente, o "proposed".

    "Más reciente" significa la última registrada en el archivo (el orden
    del registro), no la de fecha más tardía.
    """
    history = decision_history(decisions, recommendation_id)
    # history[-1] es el último elemento de la tupla.
    return history[-1].decision if history else PROPOSED


def decision_summary(decisions: tuple[Decision, ...]) -> dict[str, int]:
    """Cuántas recomendaciones están aprobadas, editadas o rechazadas.

    Cuenta el ESTADO ACTUAL de cada recomendación (su última decisión),
    no el número de decisiones: si una se rechazó y luego se aprobó,
    cuenta una sola vez, como aprobada.
    """
    # dict.fromkeys(DECISIONS, 0) crea {"approved": 0, "edited": 0, "rejected": 0}.
    summary = dict.fromkeys(DECISIONS, 0)
    # Conjunto de recomendaciones con al menos una decisión.
    for rec_id in {d.recommendation_id for d in decisions}:
        summary[current_status(decisions, rec_id)] += 1
    return summary


# --- 6. Ediciones -----------------------------------------------------------


def apply_edits(recommendation: Recommendation, decision: Decision) -> Recommendation:
    """Devuelve la versión editada por la artista. La original no cambia.

    La versión editada pasa por parse_recommendation(), así que debe
    cumplir el mismo contrato (p. ej. la ventana no puede terminar antes
    de empezar). Su origen pasa a ser "artist".

    Importante: aplicar ediciones NO pasa por los guardrails. Si la
    artista elige un material bloqueado por uno de sus propios límites,
    review_recommendation() lo señalará, y es ella quien decide. Genevieve
    informa; no anula la decisión de la artista.
    """
    if decision.recommendation_id != recommendation.id:
        raise ValueError(
            f"la decisión es sobre '{decision.recommendation_id}', no sobre '{recommendation.id}'"
        )
    if decision.decision != "edited":
        raise ValueError(f"solo se aplican cambios de una decisión 'edited', no '{decision.decision}'")

    data = recommendation_to_dict(recommendation)
    for edit in decision.edits:
        if edit.field in PROPOSAL_EDIT_FIELDS:
            continue  # El pie y el texto en pantalla son de la propuesta, no de la recomendación.
        data[edit.field] = list(edit.value) if isinstance(edit.value, tuple) else edit.value
    data["source"] = "artist"
    return parse_recommendation(data)
