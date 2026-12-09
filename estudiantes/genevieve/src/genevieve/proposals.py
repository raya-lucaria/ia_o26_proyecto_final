"""Propuestas completas listas para que la artista decida (Día 4).

Una PROPUESTA junta todo lo que la artista necesita para decidir una
publicación:

    - la recomendación: cuándo, en qué formato, para qué objetivo y por qué;
    - las versiones editadas (DER-...), ya generadas con apply_edit;
    - el pie de la publicación (caption), opcional.

Genevieve (a través de Hermes) puede GUARDAR propuestas, pero no
decidirlas: toda propuesta se guarda con estado "pendiente", y solo la
artista la aprueba, la edita o la rechaza desde la interfaz (Días 5 y 6).

Antes de guardar, check_proposal() revisa TODO:
    1. La recomendación, con todos los guardrails de recommendations.py.
    2. Que cada versión editada exista y venga de un material de la
       propuesta. Para eso, el archivo de la biblioteca (MED-...) debe
       estar vinculado a su ficha del perfil (M-...): así los límites del
       perfil también protegen las fotos y videos subidos.
    3. Que el formato de cada versión editada coincida con el de la recomendación.
    4. El texto en pantalla de cada versión y el pie, con review_text().
    5. Que cada video con audio explique por qué se eligió ese audio.
Si hay un solo bloqueo, NO se guarda nada.

Registro "append-only" (solo de adición), como el de las decisiones:
cada propuesta es una línea JSON en data/private/proposals.jsonl.

Cómo está organizado este archivo:
    1. Constantes y modelo (Proposal).
    2. Revisión: check_proposal().
    3. Registro: save_proposal() y load_proposals().
    4. Informe en texto.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# hashlib: la huella que da el id de la propuesta.
import hashlib

# json: guardar y leer cada propuesta como una línea JSON.
import json

# dataclass: clase de datos con constructor y comparación automáticos.
from dataclasses import dataclass

# date y datetime: "hoy" para los guardrails y la hora de creación.
from datetime import date, datetime, timezone

# Path representa una ruta de archivo.
from pathlib import Path

from genevieve.artist import ArtistProfile
from genevieve.creative import Trend, Writing, review_text
from genevieve.edits import DerivedMedia
from genevieve.media import MediaInfo
from genevieve.paths import PRIVATE_DIR
from genevieve.posts import Post
from genevieve.recommendations import (
    GuardrailReport,
    Recommendation,
    parse_recommendation,
    recommendation_to_dict,
    review_recommendation,
)
from genevieve.validation import ValidationError

# --- 1. Constantes y modelo -------------------------------------------------

DEFAULT_PROPOSALS_PATH = PRIVATE_DIR / "proposals.jsonl"

# El único estado con el que Genevieve puede guardar una propuesta.
PENDING = "pendiente"


@dataclass(frozen=True)
class Proposal:
    """Una propuesta guardada, en espera de la decisión de la artista."""

    id: str                          # "PROP-" + huella del contenido.
    created_at: datetime             # Cuándo se guardó (con zona horaria).
    status: str                      # Siempre "pendiente" al guardarse.
    recommendation: Recommendation
    derived_ids: tuple[str, ...]     # Versiones editadas (DER-...).
    caption: str | None              # Pie de la publicación, si hay.


def proposal_id(recommendation: Recommendation, derived_ids: tuple[str, ...], caption: str | None) -> str:
    """Id que depende solo del CONTENIDO: la misma propuesta no se guarda dos veces."""
    content = {"recommendation": recommendation_to_dict(recommendation),
               "derived_ids": list(derived_ids), "caption": caption}
    text = json.dumps(content, sort_keys=True, ensure_ascii=False)
    return "PROP-" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


# --- 2. Revisión ------------------------------------------------------------


def check_proposal(
    recommendation: Recommendation,
    derived_ids: tuple[str, ...],
    caption: str | None,
    *,
    profile: ArtistProfile,
    posts: tuple[Post, ...],
    catalog: tuple[MediaInfo, ...],
    derived: tuple[DerivedMedia, ...],
    today: date,
    trends: tuple[Trend, ...] = (),
    writings: tuple[Writing, ...] = (),
) -> GuardrailReport:
    """Revisa una propuesta completa. Reúne TODOS los problemas; no se detiene en el primero.

    Devuelve un GuardrailReport (el mismo tipo que las recomendaciones),
    así que describe_guardrails() sirve para mostrarlo.
    """
    report = review_recommendation(recommendation, profile, posts, today)
    blocking = list(report.blocking)
    warnings = list(report.warnings)
    review = list(report.needs_human_review)

    media_by_id = {m.id: m for m in catalog}
    derived_by_id = {d.id: d for d in derived}

    if not derived_ids:
        blocking.append("la propuesta no incluye ninguna versión editada (DER-...)")

    for der_id in derived_ids:
        item = derived_by_id.get(der_id)
        if item is None:
            blocking.append(f"no existe la versión editada {der_id}: créala antes con apply_edit")
            continue
        recipe = item.recipe

        # 2. Procedencia: la versión editada debe venir de materiales de la propuesta.
        #    En un montaje se revisa CADA clip: ninguno puede esconderse dentro.
        for media_id in recipe.source_media_ids:
            source = media_by_id.get(media_id)
            if source is None:
                blocking.append(f"{der_id} viene de {media_id}, que ya no está en la biblioteca")
            elif source.material_id is None:
                blocking.append(f"{der_id} viene de {source.id}, que no está vinculado a ninguna ficha "
                                "del perfil: vincúlalo para que se puedan comprobar sus límites")
            elif source.material_id not in recommendation.material_ids:
                blocking.append(f"{der_id} viene de {source.id} (ficha {source.material_id}), que no está "
                                f"entre los materiales de la propuesta ({', '.join(recommendation.material_ids)})")

        # 3. Formato.
        if recipe.target_format != recommendation.format:
            blocking.append(f"{der_id} está editada como '{recipe.target_format}', pero la propuesta "
                            f"es '{recommendation.format}'")

        # 4. Texto en pantalla.
        if recipe.text is not None:
            text_report = review_text(recipe.text.text, profile, trends, writings)
            blocking += [f"texto en pantalla de {der_id}: {b}" for b in text_report.blocking]
            warnings += [f"texto en pantalla de {der_id}: {w}" for w in text_report.warnings]
            review += text_report.needs_human_review

        # 5. Razón del audio en los videos con audio.
        audio = recipe.audio
        if audio is not None and audio.mode != "none" and not audio.reason:
            blocking.append(f"{der_id}: falta explicar por qué se eligió el audio ('{audio.mode}'); "
                            "vuelve a editar con audio_reason")

    # 4. Pie de la publicación (sin límite de líneas).
    if caption is not None:
        caption_report = review_text(caption, profile, trends, writings, max_lines=None)
        blocking += [f"pie de la publicación: {b}" for b in caption_report.blocking]
        warnings += [f"pie de la publicación: {w}" for w in caption_report.warnings]
        review += caption_report.needs_human_review

    # dict.fromkeys quita repetidos conservando el orden (p. ej. B-01, que
    # aparece en la recomendación, en el texto y en el pie).
    return GuardrailReport(
        recommendation_id=recommendation.id,
        blocking=tuple(dict.fromkeys(blocking)),
        warnings=tuple(dict.fromkeys(warnings)),
        needs_human_review=tuple(dict.fromkeys(review)),
    )


# --- 3. Registro ------------------------------------------------------------


def proposal_to_dict(proposal: Proposal) -> dict:
    """La propuesta como diccionario JSON (fechas en texto ISO)."""
    return {
        "id": proposal.id,
        "created_at": proposal.created_at.isoformat(),
        "status": proposal.status,
        "recommendation": recommendation_to_dict(proposal.recommendation),
        "derived_ids": list(proposal.derived_ids),
        "caption": proposal.caption,
    }


def save_proposal(
    recommendation: Recommendation,
    derived_ids: tuple[str, ...],
    caption: str | None,
    report: GuardrailReport,
    path: str | Path = DEFAULT_PROPOSALS_PATH,
    now: datetime | None = None,
    enforce: bool = True,
) -> Proposal:
    """Guarda una propuesta YA REVISADA con check_proposal(), con estado "pendiente".

    report: el resultado de check_proposal(). Si tiene bloqueos, no se
        guarda nada (ValidationError): así es imposible guardar una
        propuesta bloqueada, aunque alguien se salte la revisión.
    now: la hora de creación. Se puede pasar para pruebas reproducibles.
    enforce: False SOLO en la condición "solo instrucciones" del experimento
        de la tesis (Paso 43), sobre una carpeta temporal: guarda aunque el
        informe tenga bloqueos. La app nunca lo usa.
    Si la misma propuesta ya estaba guardada, la devuelve sin duplicarla.
    """
    if enforce and not report.allowed:
        raise ValidationError("la propuesta está BLOQUEADA por los guardrails; no se guarda")
    if report.recommendation_id != recommendation.id:
        raise ValidationError("el informe de guardrails no corresponde a esta recomendación")

    caption = caption.strip() if caption and caption.strip() else None
    new_id = proposal_id(recommendation, derived_ids, caption)
    for existing in load_proposals(path):
        if existing.id == new_id:
            return existing

    proposal = Proposal(
        id=new_id, created_at=now or datetime.now(timezone.utc), status=PENDING,
        recommendation=recommendation, derived_ids=tuple(derived_ids), caption=caption,
    )
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Igual que record_decision(): si la última línea quedó sin salto de
    # línea (editada a mano), se añade uno para no pegar dos objetos JSON.
    needs_newline = False
    if path.exists() and path.stat().st_size > 0:
        with path.open("rb") as file:
            file.seek(-1, 2)
            needs_newline = file.read(1) != b"\n"
    # Modo "a": añade al final, sin tocar lo anterior.
    with path.open("a", encoding="utf-8") as file:
        if needs_newline:
            file.write("\n")
        file.write(json.dumps(proposal_to_dict(proposal), ensure_ascii=False) + "\n")
    return proposal


def load_proposals(path: str | Path = DEFAULT_PROPOSALS_PATH) -> tuple[Proposal, ...]:
    """Lee todas las propuestas, en el orden en que se guardaron. Sin archivo, ninguna."""
    path = Path(path)
    if not path.exists():
        return ()
    proposals = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        where = f"{path.name}:línea {number}"
        try:
            data = json.loads(line)
            proposals.append(Proposal(
                id=data["id"], created_at=datetime.fromisoformat(data["created_at"]),
                status=data["status"],
                recommendation=parse_recommendation(data["recommendation"], path=f"{where}.recommendation"),
                derived_ids=tuple(data["derived_ids"]), caption=data.get("caption"),
            ))
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
            raise ValidationError(f"{where}: propuesta dañada ({error})") from error
    return tuple(proposals)


# --- 4. Informe en texto ----------------------------------------------------


def describe_proposal(proposal: Proposal) -> str:
    """Resumen legible de una propuesta guardada."""
    rec = proposal.recommendation
    window = rec.window_start.isoformat()
    if rec.window_end != rec.window_start:
        window += f" a {rec.window_end.isoformat()}"
    lines = [
        f"{proposal.id} · {proposal.status.upper()} · {rec.format} el {window} · objetivo {rec.goal_id}",
        f"  Versiones editadas: {', '.join(proposal.derived_ids)}",
        f"  Por qué: {rec.rationale}",
    ]
    if proposal.caption:
        lines.append(f"  Pie: {proposal.caption}")
    lines.append("  Solo la artista puede aprobarla, editarla o rechazarla.")
    return "\n".join(lines)
