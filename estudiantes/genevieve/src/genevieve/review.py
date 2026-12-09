"""La artista decide: aprobar, rechazar o editar una propuesta (Día 11).

Es el momento central de la tesis: Genevieve propone y SOLO la artista
decide. Cada decisión se añade al registro de decisiones de su carpeta
(decisions.py, solo de adición), con decided_by="artist":

    aprobar  → "approved" (queda lista para descargar y publicar ELLA)
    rechazar → "rejected", con su motivo si quiere darlo
    editar   → la propuesta original queda "edited" (con lo que cambió) y
               se guarda una propuesta NUEVA con su versión, ya "approved"

Editar el texto no gasta tokens:
    El texto en pantalla se vuelve a dibujar con la misma receta (mismo
    encuadre, mismo recorte, mismo audio), solo con el texto nuevo. La
    versión nueva y el pie pasan por los MISMOS guardrails (check_proposal):
    si su texto cruza uno de sus límites o copia una tendencia, no se
    guarda y se le explica por qué.

Nada aquí publica: no existe ninguna función para publicar.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# replace: copia de la receta con el texto cambiado.
from dataclasses import replace

# date y datetime: "hoy" para los guardrails y la hora de cada decisión.
from datetime import date, datetime, timezone

# Path representa una ruta de archivo.
from pathlib import Path

from genevieve import preference_memory
from genevieve.artist import load_artist_profile
from genevieve.creative import load_trends, load_writings
from genevieve.decisions import ARTIST, PROPOSED, Decision, Edit, current_status, load_decisions, record_decision
from genevieve.edits import EditError, TextOverlay, apply_recipe, find_font, load_derived
from genevieve.media import MediaError, load_catalog
from genevieve.posts import load_posts
from genevieve.proposals import check_proposal, load_proposals, save_proposal
from genevieve.recommendations import describe_guardrails
from genevieve.validation import ValidationError
from genevieve.workspace import Workspace

# Estados que ve la artista (los de decisions.py).
APPROVED, REJECTED, EDITED = "approved", "rejected", "edited"

# Largo máximo del motivo de un rechazo (texto libre de la artista).
MAX_FEEDBACK = 500


def _now(now: datetime | None) -> datetime:
    return now or datetime.now(timezone.utc)


def status_of(workspace: Workspace, proposal_id: str) -> str:
    """Estado actual de una propuesta: "proposed", "approved", "edited" o "rejected"."""
    return current_status(load_decisions(workspace.decisions_path), proposal_id)


def _proposal(workspace: Workspace, proposal_id: str):
    proposals = load_proposals(workspace.proposals_path) if workspace.proposals_path.exists() else ()
    for proposal in proposals:
        if proposal.id == proposal_id:
            return proposal
    raise ValidationError("no existe esa propuesta")


def _record(workspace: Workspace, proposal_id: str, decision: str, now: datetime,
            feedback: str | None = None, edits: tuple[Edit, ...] = ()) -> None:
    record_decision(Decision(recommendation_id=proposal_id, decision=decision, decided_at=now,
                             decided_by=ARTIST, feedback=feedback, edits=edits), workspace.decisions_path)


def approve(workspace: Workspace, proposal_id: str, now: datetime | None = None) -> None:
    """La artista aprueba la propuesta tal como está."""
    _proposal(workspace, proposal_id)
    _record(workspace, proposal_id, APPROVED, _now(now))


def reject(workspace: Workspace, proposal_id: str, reason: str | None = None,
           now: datetime | None = None) -> None:
    """La artista la rechaza; su motivo (opcional) es información valiosa para la tesis."""
    _proposal(workspace, proposal_id)
    reason = (reason or "").strip()[:MAX_FEEDBACK] or None
    _record(workspace, proposal_id, REJECTED, _now(now), feedback=reason)
    # Su motivo puede ser un gusto que dura: queda como sugerencia (si activó el aprendizaje).
    if reason:
        preference_memory.suggest(workspace, f"Evitar: {reason}", "rechazo")


def edit_and_approve(workspace: Workspace, proposal_id: str, *, caption: str | None,
                     screen_text: str | None, trends_path: Path, today: date | None = None,
                     now: datetime | None = None) -> str:
    """La artista cambia el pie y/o el texto en pantalla, y aprueba SU versión.

    Devuelve el id de la propuesta nueva. Si algo no pasa los guardrails,
    lanza ValidationError con los motivos y no se guarda nada.
    """
    now, today = _now(now), today or date.today()
    original = _proposal(workspace, proposal_id)
    if status_of(workspace, proposal_id) != PROPOSED:
        raise ValidationError("esta propuesta ya tiene una decisión")
    caption = (caption or "").strip() or None
    screen_text = (screen_text or "").strip() or None

    # 1. Versiones editadas: el texto nuevo, con la MISMA receta en todo lo demás.
    derived = {d.id: d for d in load_derived(workspace.media_dir)}
    new_ids, edits = [], []
    old_texts = {d.recipe.text.text if d.recipe.text else None for i in original.derived_ids if (d := derived.get(i))}
    for derived_id in original.derived_ids:
        if derived_id not in derived:
            raise ValidationError(f"la versión editada {derived_id} ya no existe")
        recipe = derived[derived_id].recipe
        current_text = recipe.text.text if recipe.text else None
        if screen_text != current_text:
            overlay = TextOverlay(text=screen_text, font_path=find_font(screen_text)) if screen_text else None
            recipe = replace(recipe, text=overlay)
            try:
                new_ids.append(apply_recipe(recipe, workspace.media_dir).id)
            except (EditError, MediaError) as error:
                raise ValidationError(str(error)) from None
        else:
            new_ids.append(derived_id)
    if screen_text not in old_texts and screen_text:
        edits.append(Edit("screen_text", screen_text))
    if caption != original.caption and caption:
        edits.append(Edit("caption", caption))
    if tuple(new_ids) == original.derived_ids and caption == original.caption:
        raise ValidationError("no cambiaste nada; si te gusta así, apruébala")

    # 2. Los mismos guardrails de siempre, sobre SU versión.
    trends = load_trends(trends_path)[0] if Path(trends_path).exists() else ()
    report = check_proposal(
        original.recommendation, tuple(new_ids), caption,
        profile=load_artist_profile(workspace.profile_path),
        posts=load_posts(workspace.posts_path) if workspace.posts_path.exists() else (),
        catalog=load_catalog(workspace.media_dir), derived=load_derived(workspace.media_dir),
        today=today, trends=trends, writings=load_writings(workspace.writings_path),
    )
    if not report.allowed:
        raise ValidationError(describe_guardrails(report))

    # 3. Guardar su versión y registrar las dos decisiones.
    new = save_proposal(original.recommendation, tuple(new_ids), caption, report, workspace.proposals_path)
    feedback = None if edits else "quitó el texto o el pie"
    _record(workspace, proposal_id, EDITED, now, feedback=feedback, edits=tuple(edits))
    _record(workspace, new.id, APPROVED, now, feedback=f"su versión editada de {proposal_id}")
    return new.id
