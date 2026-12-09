"""Calendario de propuestas y detalle de cada una, a partir de lo GUARDADO (Día 10).

Qué arma:
    - El calendario: las propuestas pendientes de la artista, agrupadas por
      el día propuesto, con la versión editada de cada una.
    - El detalle de una propuesta: su versión editada (foto o video), el
      texto en pantalla, el pie, el audio y por qué, el razonamiento y los
      límites que la artista debe revisar ella misma.

De dónde salen los datos (nunca del modelo):
    proposals.jsonl (propuestas guardadas) + derived/ (recetas y archivos
    editados) + el perfil. Así la artista ve exactamente lo que se
    publicaría, no el resumen del modelo (lección del Día 4).

Límites que revisa la artista:
    Un límite que la máquina no puede comprobar (solo texto, como "no
    mostrar a mi familia") nunca se da por cumplido: se muestra en cada
    propuesta para que lo revise ella.

No usa ningún modelo de lenguaje: armar el calendario no gasta tokens.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# dataclass(frozen=True): lo que reciben las plantillas.
from dataclasses import dataclass

# date: el día de cada propuesta.
from datetime import date

from genevieve.artist import ArtistProfile, Boundary, load_artist_profile
from genevieve.decisions import PROPOSED, current_status, load_decisions
from genevieve.edits import DerivedMedia, load_derived
from genevieve.proposals import PENDING, Proposal, load_proposals
from genevieve.vocabulary import WEEKDAYS_ES
from genevieve.workspace import Workspace

# Nombres legibles de los formatos de Instagram.
FORMAT_NAMES = {"image": "Foto del feed", "carousel": "Carrusel", "reel": "Reel", "story": "Historia"}

# Nombres legibles de los modos de audio.
AUDIO_NAMES = {
    "original": "su sonido original", "music_mix": "tu música mezclada con el sonido original",
    "music_replace": "tu música", "trending": "un audio en tendencia (lo eliges al publicar)",
    "none": "sin sonido",
}


@dataclass(frozen=True)
class ProposalView:
    """Una propuesta lista para mostrarse."""

    proposal: Proposal
    derived: tuple[DerivedMedia, ...]   # Sus versiones editadas que existen.
    missing: tuple[str, ...]            # Ids DER-… que ya no existen (se avisa).
    review: tuple[Boundary, ...]        # Límites que la artista debe revisar ella.
    # Su decisión (Día 11): "proposed" (por revisar), "approved", "edited" o "rejected".
    status: str = PROPOSED

    @property
    def day(self) -> date:
        return self.proposal.recommendation.window_start

    @property
    def weekday(self) -> str:
        return WEEKDAYS_ES[self.day.weekday()]

    @property
    def format_name(self) -> str:
        fmt = self.proposal.recommendation.format
        return FORMAT_NAMES.get(fmt, fmt)

    @property
    def cover(self) -> DerivedMedia | None:
        """La primera versión editada, para la miniatura del calendario."""
        return self.derived[0] if self.derived else None


@dataclass(frozen=True)
class CalendarDay:
    day: date
    weekday: str
    proposals: tuple[ProposalView, ...]


def _view(proposal: Proposal, derived: dict[str, DerivedMedia], profile: ArtistProfile | None,
          decisions=()) -> ProposalView:
    review = tuple(b for b in profile.boundaries if not b.is_machine_checkable) if profile else ()
    return ProposalView(
        proposal=proposal,
        derived=tuple(derived[i] for i in proposal.derived_ids if i in derived),
        missing=tuple(i for i in proposal.derived_ids if i not in derived),
        review=review,
        status=current_status(decisions, proposal.id),
    )


def _load(workspace: Workspace):
    proposals = load_proposals(workspace.proposals_path) if workspace.proposals_path.exists() else ()
    derived = {d.id: d for d in load_derived(workspace.media_dir)}
    profile = load_artist_profile(workspace.profile_path) if workspace.has_profile else None
    return proposals, derived, profile, load_decisions(workspace.decisions_path)


def build_calendar(workspace: Workspace, today: date) -> tuple[tuple[CalendarDay, ...], tuple[ProposalView, ...]]:
    """(días próximos con propuestas pendientes, propuestas pendientes cuya fecha ya pasó)."""
    proposals, derived, profile, decisions = _load(workspace)
    # Por revisar = guardadas como pendientes y SIN decisión de la artista todavía.
    views = [_view(p, derived, profile, decisions) for p in proposals if p.status == PENDING]
    pending = [v for v in views if v.status == PROPOSED]
    upcoming = sorted((v for v in pending if v.day >= today), key=lambda v: (v.day, v.proposal.created_at))
    past = tuple(sorted((v for v in pending if v.day < today), key=lambda v: v.day))
    days: dict[date, list[ProposalView]] = {}
    for view in upcoming:
        days.setdefault(view.day, []).append(view)
    calendar = tuple(CalendarDay(day, WEEKDAYS_ES[day.weekday()], tuple(views)) for day, views in days.items())
    return calendar, past


def proposal_view(workspace: Workspace, proposal_id: str) -> ProposalView | None:
    """Una propuesta de ESTA artista, o None si no existe en su registro."""
    proposals, derived, profile, decisions = _load(workspace)
    for proposal in proposals:
        if proposal.id == proposal_id:
            return _view(proposal, derived, profile, decisions)
    return None


def approved_views(workspace: Workspace) -> tuple[ProposalView, ...]:
    """Las propuestas que la artista aprobó, listas para descargar, por fecha."""
    proposals, derived, profile, decisions = _load(workspace)
    views = (_view(p, derived, profile, decisions) for p in proposals)
    return tuple(sorted((v for v in views if v.status == "approved"), key=lambda v: v.day))


def find_derived(workspace: Workspace, derived_id: str) -> DerivedMedia | None:
    """Una versión editada de ESTA artista, o None."""
    return next((d for d in load_derived(workspace.media_dir) if d.id == derived_id), None)


def derived_thumbnail(workspace: Workspace, derived: DerivedMedia, side: int = 480) -> bytes:
    """Miniatura JPEG de una versión editada (foto, o un fotograma del video).

    El fotograma del video se calcula con ffmpeg una sola vez y se guarda
    junto a la versión editada (derived/DER-…_poster.jpg).
    """
    # Importaciones locales: solo se cargan si hace falta una miniatura.
    import io

    from PIL import Image

    from genevieve.media import run_ffmpeg

    source = workspace.media_dir / derived.output_path
    if derived.recipe.output_kind != "image":
        poster = workspace.media_dir / "derived" / f"{derived.id}_poster.jpg"
        if not poster.exists():
            # Un fotograma del primer medio segundo, ya con el texto y el encuadre aplicados.
            run_ffmpeg(["-ss", "0.5", "-i", str(source), "-frames:v", "1", "-q:v", "3", str(poster)])
        source = poster
    with Image.open(source) as image:
        small = image.convert("RGB")
        small.thumbnail((side, side))
    buffer = io.BytesIO()
    small.save(buffer, "JPEG", quality=80)
    return buffer.getvalue()


# --- Antes y después (Paso 39) ----------------------------------------------------------
# Para que la artista VEA qué hizo Genevieve con su obra: el original y la versión editada,
# en el MISMO momento del video, lado a lado con un deslizador. Y una lista sencilla de lo
# que cambió. Nada nuevo se calcula con IA: todo sale de la receta guardada.

COMPARE_SIDE = 960   # lado mayor de las dos imágenes de la comparación
AFTER_SECOND = 0.5   # el segundo del video editado que se compara (como la miniatura)


def _before_source(derived: DerivedMedia) -> tuple[str, str, float]:
    """(copia de trabajo, tipo, segundo) del original que corresponde al segundo comparado."""
    recipe = derived.recipe
    if recipe.segments:
        first = recipe.segments[0]
        return first.source_path, first.source_kind, first.trim.start + AFTER_SECOND
    start = recipe.trim.start if recipe.trim is not None else 0.0
    return recipe.source_path, recipe.source_kind, start + AFTER_SECOND


def compare_frame(workspace: Workspace, derived: DerivedMedia, which: str) -> bytes:
    """JPEG de "antes" (el original) o "despues" (lo editado), del mismo momento.

    Se calcula una vez y se guarda junto a la versión editada (DER-…_antes.jpg).
    """
    import io

    from PIL import Image, ImageOps

    from genevieve.media import run_ffmpeg

    if which not in ("antes", "despues"):
        raise ValueError(which)
    media_dir = workspace.media_dir
    cached = media_dir / "derived" / f"{derived.id}_{which}.jpg"
    if not cached.exists():
        if which == "antes":
            path, kind, second = _before_source(derived)
        else:
            path, kind, second = derived.output_path, derived.recipe.output_kind, AFTER_SECOND
        source = media_dir / path
        if kind in ("video",):
            frame = media_dir / "derived" / f"{derived.id}_{which}_cuadro.jpg"
            run_ffmpeg(["-ss", f"{second:.2f}", "-i", str(source), "-frames:v", "1", "-q:v", "2", str(frame)])
            source = frame
        with Image.open(source) as image:
            small = ImageOps.exif_transpose(image).convert("RGB")
            small.thumbnail((COMPARE_SIDE, COMPARE_SIDE))
            small.save(cached, "JPEG", quality=85)
        if kind == "video":
            frame.unlink(missing_ok=True)
    return cached.read_bytes()


@dataclass(frozen=True)
class EditChange:
    """Un cambio de la edición, en dos tamaños (Paso 41): la etiqueta corta del chip y la
    frase completa que se lee al abrir "Ver detalles". El ícono es de iconos.svg."""

    icon: str
    short: str
    text: str
    values: dict


def edit_changes(derived: DerivedMedia) -> tuple[EditChange, ...]:
    """Lo que cambió, en palabras sencillas para la artista (sale de la receta, no de la IA)."""
    recipe = derived.recipe
    changes: list[EditChange] = []
    if recipe.segments:
        changes.append(EditChange("biblioteca", "{n} clips", "Unió {n} clips en uno solo", {"n": len(recipe.segments)}))
    elif recipe.framing.mode == "crop":
        changes.append(EditChange("biblioteca", "Reencuadre", "Lo reencuadró al formato de {formato}",
                                  {"formato": FORMAT_NAMES.get(recipe.target_format, recipe.target_format)}))
    else:
        changes.append(EditChange("biblioteca", "Completa, sin recortar",
                                  "Lo encajó completo sobre un fondo difuminado, sin recortar tu obra", {}))
    if recipe.trim is not None and recipe.output_kind == "video" and not recipe.segments:
        changes.append(EditChange("calendario", "{s} s", "Usa {s} segundos, desde el segundo {a}",
                                  {"s": f"{recipe.trim.duration:.0f}", "a": f"{recipe.trim.start:.0f}"}))
    if recipe.tone is not None:
        changes.append(EditChange("apariencia", "Luz", "Corrigió la luz", {}))
    if recipe.grade is not None or any(s.grade is not None for s in recipe.segments):
        changes.append(EditChange("apariencia", "Color", "Emparejó el color", {}))
    enhances = [e for e in (recipe.enhance, *(s.enhance for s in recipe.segments)) if e is not None]
    if any(e.describe() for e in enhances):
        changes.append(EditChange("hecho", "Mejoras", "Mejoró nitidez, estabilidad o sonido, sin inventar nada", {}))
    if recipe.loudness and recipe.audio is not None and recipe.audio.mode != "none":
        changes.append(EditChange("conoce", "Volumen", "Normalizó el volumen", {}))
    if recipe.text is not None:
        changes.append(EditChange("pedir", "Texto", "Puso texto en pantalla", {}))
    if recipe.captions:
        changes.append(EditChange("pedir", "Subtítulos · {n}", "Agregó subtítulos de tu voz ({n} frases)",
                                  {"n": len(recipe.captions)}))
    return tuple(changes)
