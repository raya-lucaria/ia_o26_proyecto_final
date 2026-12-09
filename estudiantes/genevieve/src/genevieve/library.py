"""La biblioteca como archivo creativo: estado de cada pieza y filtros.

Qué añade al catálogo (media.py):
    - El ESTADO de cada pieza, calculado de lo guardado:
        "disponible":   subida y lista para cuando la artista quiera usarla;
        "editada":      Genevieve ya preparó alguna versión con ella;
        "en_propuesta": forma parte de una propuesta pendiente de decisión.
      Nada se "gasta": una pieza usada sigue en la biblioteca para siempre.
    - El proyecto de cada pieza, a través de su ficha (MED → M → P).
    - Filtros por tipo, estado y proyecto.

No usa ningún modelo de lenguaje.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# dataclass(frozen=True): cada pieza tal como la ve la biblioteca.
from dataclasses import dataclass

from genevieve.artist import load_artist_profile
from genevieve.decisions import current_status, load_decisions
from genevieve.edits import load_derived
from genevieve.media import MediaInfo, load_catalog
from genevieve.proposals import PENDING, load_proposals
from genevieve.workspace import Workspace

AVAILABLE, EDITED, IN_PROPOSAL = "disponible", "editada", "en_propuesta"
STATE_NAMES = {AVAILABLE: "Disponible", EDITED: "Editada", IN_PROPOSAL: "En una propuesta"}
KIND_NAMES = {"image": "Fotos", "video": "Videos", "audio": "Música"}


@dataclass(frozen=True)
class Piece:
    media: MediaInfo
    state: str
    project_id: str | None
    material_title: str | None


def pieces(workspace: Workspace) -> tuple[Piece, ...]:
    """Todas las piezas de la biblioteca, con su estado y su proyecto."""
    catalog = load_catalog(workspace.media_dir)
    derived = {d.id: d for d in load_derived(workspace.media_dir)}
    edited = {media_id for d in derived.values() for media_id in d.recipe.source_media_ids}
    # Una pieza también está "en propuesta" si es la música de una versión editada.
    in_proposal: set[str] = set()
    decisions = load_decisions(workspace.decisions_path)
    if workspace.proposals_path.exists():
        for proposal in load_proposals(workspace.proposals_path):
            # Cuentan las que esperan su decisión o que ella aprobó (no las rechazadas ni las ya editadas).
            if proposal.status != PENDING or current_status(decisions, proposal.id) not in ("proposed", "approved"):
                continue
            for derived_id in proposal.derived_ids:
                if derived_id in derived:
                    recipe = derived[derived_id].recipe
                    in_proposal.update(recipe.source_media_ids)
                    if recipe.audio and recipe.audio.music_media_id:
                        in_proposal.add(recipe.audio.music_media_id)
    materials = {}
    if workspace.has_profile:
        materials = {m.id: m for m in load_artist_profile(workspace.profile_path).materials}

    result = []
    for item in catalog:
        state = IN_PROPOSAL if item.id in in_proposal else EDITED if item.id in edited else AVAILABLE
        material = materials.get(item.material_id) if item.material_id else None
        result.append(Piece(item, state, material.project_id if material else None,
                            material.title if material else None))
    return tuple(result)


def filter_pieces(all_pieces: tuple[Piece, ...], kind: str = "", state: str = "",
                  project_id: str = "") -> tuple[Piece, ...]:
    """Las piezas que cumplen los filtros (un filtro vacío no filtra)."""
    return tuple(p for p in all_pieces
                 if (not kind or p.media.kind == kind)
                 and (not state or p.state == state)
                 and (not project_id or p.project_id == project_id))
