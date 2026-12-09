"""Inspiración y guardrails del texto en pantalla (Día 4).

El texto que va sobre un reel o una foto lo escribe el modelo (Hermes),
inspirado en dos fuentes:

    1. Tendencias (trends.json): temas y audios del momento, CURADOS A
       MANO, cada uno con su fecha de captura y su fuente. Por ahora no hay
       scraping ni API de Instagram. Una tendencia de más de 14 días se
       marca como posiblemente caducada.
    2. Escritos de la artista (writings.json): letras, notas y textos
       suyos, para que el texto suene a ella.

Antes de que un texto llegue a una edición, review_text() lo revisa con
reglas deterministas (las mismas entradas dan siempre el mismo resultado):

    BLOQUEA (el texto no se puede usar):
      - texto vacío, o con más líneas de las que caben;
      - menciona un tag o un material bloqueado por un límite del perfil;
      - copia 8 o más palabras seguidas de una frase en tendencia
        (anti-plagio: inspirarse sí, copiar no).
    ADVIERTE (la artista decide):
      - copia 8 o más palabras seguidas de un escrito de la propia
        artista (puede ser intencional, p. ej. citar su coro).
    REVISIÓN HUMANA (la máquina no lo puede asegurar):
      - posibles nombres propios o menciones con @: podrían ser otro
        artista o una persona que no dio su consentimiento;
      - los límites del perfil que solo están escritos en texto.

Cómo está organizado este archivo:
    1. Constantes y modelo (Trend, TrendAudio, Writing, TextReport).
    2. Lectura y validación de trends.json y writings.json.
    3. Revisión del texto: review_text().
    4. Informes en texto.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# re: separar un texto en palabras y buscar nombres propios.
import re

# unicodedata: normalizar acentos (NFC), igual que los tags.
import unicodedata

# dataclass: clases de datos con constructor y comparación automáticos.
from dataclasses import dataclass

# date: fecha de captura de una tendencia y "hoy".
from datetime import date

# Path representa una ruta de archivo.
from pathlib import Path

# Any: lo que llega del JSON antes de validarlo.
from typing import Any

from genevieve.artist import ArtistProfile
from genevieve.edits import MAX_TEXT_LINES
from genevieve.paths import REPO_ROOT
from genevieve.validation import (
    ValidationError,
    check_keys,
    join_path,
    object_list,
    optional_text,
    read_json_file,
    require_text,
    text_list,
)
from genevieve.vocabulary import normalize_tag

# --- 1. Constantes y modelo -------------------------------------------------

# Archivos sintéticos por defecto (los reales irán en data/private/).
DEFAULT_TRENDS = REPO_ROOT / "data" / "synthetic" / "trends.json"
DEFAULT_WRITINGS = REPO_ROOT / "data" / "synthetic" / "writings.json"

# Una tendencia con más días que estos se marca como posiblemente caducada.
TREND_MAX_AGE_DAYS = 14

# Palabras seguidas copiadas a partir de las cuales se considera copia.
# 8 palabras es más que una expresión común ("en el muelle al atardecer")
# y menos que una frase completa copiada.
COPY_RUN_WORDS = 8

# Palabras que pueden ir con mayúscula sin ser un nombre propio
# (p. ej. al inicio de un verso). Se comparan en minúsculas.
COMMON_CAPITALIZED = frozenset({"i", "ok", "dj"})


@dataclass(frozen=True)
class Trend:
    """Un tema en tendencia, curado a mano."""

    id: str                              # p. ej. "T-01".
    topic: str                           # El tema, en pocas palabras.
    description: str                     # Qué es y cómo se usa.
    example_phrases: tuple[str, ...]     # Frases típicas (para detectar copias).
    captured_at: date                    # Cuándo se registró.
    source: str                          # De dónde se tomó.


@dataclass(frozen=True)
class TrendAudio:
    """Un audio en tendencia. Se elige al publicar, dentro de Instagram."""

    id: str                 # p. ej. "A-01".
    name: str               # Cómo buscarlo en Instagram.
    description: str        # Qué tipo de audio es.
    mood: str               # Ánimo o estilo, p. ej. "melancólico".
    captured_at: date
    source: str


@dataclass(frozen=True)
class Writing:
    """Un escrito de la artista: letra, nota o texto propio."""

    id: str                     # p. ej. "W-01".
    kind: str                   # "letra", "nota", "poema"... (texto libre).
    title: str
    text: str
    project_id: str | None = None


@dataclass(frozen=True)
class TextReport:
    """Resultado de revisar un texto. allowed = no hay bloqueos."""

    text: str
    blocking: tuple[str, ...]
    warnings: tuple[str, ...]
    needs_human_review: tuple[str, ...]

    @property
    def allowed(self) -> bool:
        return not self.blocking


# --- 2. Lectura y validación ------------------------------------------------


def _require_date(data: dict, key: str, path: str) -> date:
    """Lee una fecha AAAA-MM-DD obligatoria."""
    value = require_text(data, key, path)
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise ValidationError(f"{join_path(path, key)}: se esperaba una fecha AAAA-MM-DD") from error


def _parse_trend(data: Any, path: str) -> Trend:
    check_keys(data, path, frozenset({"id", "topic", "description", "captured_at", "source"}),
               frozenset({"example_phrases"}))
    return Trend(
        id=require_text(data, "id", path), topic=require_text(data, "topic", path),
        description=require_text(data, "description", path),
        example_phrases=text_list(data, "example_phrases", path),
        captured_at=_require_date(data, "captured_at", path), source=require_text(data, "source", path),
    )


def _parse_audio(data: Any, path: str) -> TrendAudio:
    check_keys(data, path, frozenset({"id", "name", "description", "mood", "captured_at", "source"}))
    return TrendAudio(
        id=require_text(data, "id", path), name=require_text(data, "name", path),
        description=require_text(data, "description", path), mood=require_text(data, "mood", path),
        captured_at=_require_date(data, "captured_at", path), source=require_text(data, "source", path),
    )


def _parse_writing(data: Any, path: str) -> Writing:
    check_keys(data, path, frozenset({"id", "kind", "title", "text"}), frozenset({"project_id"}))
    return Writing(
        id=require_text(data, "id", path), kind=require_text(data, "kind", path),
        title=require_text(data, "title", path), text=require_text(data, "text", path),
        project_id=optional_text(data, "project_id", path),
    )


def load_trends(path: str | Path = DEFAULT_TRENDS) -> tuple[tuple[Trend, ...], tuple[TrendAudio, ...]]:
    """Lee trends.json y devuelve (temas, audios). Lanza ValidationError si está mal."""
    data = read_json_file(path)
    check_keys(data, "", frozenset({"data_origin", "topics", "audios"}))
    return (object_list(data, "topics", "", _parse_trend),
            object_list(data, "audios", "", _parse_audio))


def load_writings(path: str | Path = DEFAULT_WRITINGS) -> tuple[Writing, ...]:
    """Lee writings.json. Si el archivo no existe, la artista no ha compartido escritos."""
    if not Path(path).exists():
        return ()
    data = read_json_file(path)
    check_keys(data, "", frozenset({"data_origin", "writings"}))
    return object_list(data, "writings", "", _parse_writing)


# --- 3. Revisión del texto --------------------------------------------------


def words(text: str) -> list[str]:
    """Separa un texto en palabras normalizadas (minúsculas, acentos en forma NFC).

    \\w+ toma letras y números de cualquier idioma (con acentos y eñes) y
    descarta la puntuación: "¡Hola, mar!" -> ["hola", "mar"].
    """
    return re.findall(r"\w+", normalize_tag(text))


def longest_shared_run(a: list[str], b: list[str]) -> list[str]:
    """La secuencia más larga de palabras SEGUIDAS que aparece en a y en b.

    Programación dinámica: run[i][j] = largo de la racha común que termina
    en a[i-1] y b[j-1]. Si las palabras coinciden, la racha crece en 1; si
    no, vuelve a 0. Los textos son cortos, así que es instantáneo.
    """
    best_len, best_end = 0, 0
    run = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            if a[i - 1] == b[j - 1]:
                run[i][j] = run[i - 1][j - 1] + 1
                if run[i][j] > best_len:
                    best_len, best_end = run[i][j], i
    return a[best_end - best_len:best_end]


def _contains_phrase(text_words: list[str], phrase: str) -> bool:
    """¿Aparece la frase (como palabras completas y seguidas) dentro del texto?"""
    target = words(phrase)
    n = len(target)
    return n > 0 and any(text_words[i:i + n] == target for i in range(len(text_words) - n + 1))


def _possible_names(text: str, known: set[str]) -> list[str]:
    """Palabras que parecen nombres propios o menciones, para revisión humana.

    Se marcan:
      - las menciones con @ (p. ej. "@alguien");
      - las palabras con mayúscula inicial que NO empiezan una frase o un
        verso, y que no son vocabulario conocido de la artista (su nombre,
        sus proyectos, sus materiales y sus escritos).
    Es una heurística: puede marcar de más. Por eso solo pide revisión,
    nunca bloquea.
    """
    found = re.findall(r"@\w[\w.]*", text)
    # Divide en frases o versos: después de . ! ? ¡ ¿ o un salto de línea.
    for sentence in re.split(r"[.!?¡¿\n]+", text):
        for word in re.findall(r"\w+", sentence)[1:]:  # [1:]: se salta la primera palabra.
            if word[0].isupper() and normalize_tag(word) not in known | COMMON_CAPITALIZED:
                found.append(word)
    # dict.fromkeys quita duplicados conservando el orden.
    return list(dict.fromkeys(found))


def review_text(
    text: str,
    profile: ArtistProfile,
    trends: tuple[Trend, ...] = (),
    writings: tuple[Writing, ...] = (),
    max_lines: int | None = MAX_TEXT_LINES,
) -> TextReport:
    """Revisa un texto con los guardrails. Reúne TODOS los problemas.

    max_lines: líneas máximas. Para el texto EN PANTALLA es MAX_TEXT_LINES
    (lo que cabe en la zona segura); para el pie de la publicación
    (caption) es None, porque Instagram admite textos largos.
    """
    blocking: list[str] = []
    warnings: list[str] = []
    review: list[str] = []
    text_words = words(text)

    # 1. Forma: no vacío y con las líneas que caben.
    if not text_words:
        blocking.append("el texto está vacío")
    lines = [line for line in text.splitlines() if line.strip()]
    if max_lines is not None and len(lines) > max_lines:
        blocking.append(f"tiene {len(lines)} líneas; caben {max_lines} como máximo")

    # 2. Límites del perfil: tags bloqueados y títulos de materiales bloqueados.
    materials = {m.id: m for m in profile.materials}
    for boundary in profile.boundaries:
        for tag in boundary.blocked_tags:
            if _contains_phrase(text_words, tag):
                blocking.append(f"menciona '{tag}', bloqueado por el límite {boundary.id} (\"{boundary.description}\")")
        for material_id in boundary.blocked_material_ids:
            material = materials.get(material_id)
            if material is not None and _contains_phrase(text_words, material.title):
                blocking.append(f"menciona el material bloqueado {material_id} ('{material.title}') "
                                f"del límite {boundary.id}")

    # 3. Anti-plagio: frases en tendencia (bloquea) y escritos propios (advierte).
    for trend in trends:
        for phrase in trend.example_phrases:
            shared = longest_shared_run(text_words, words(phrase))
            if len(shared) >= COPY_RUN_WORDS:
                blocking.append(f"copia {len(shared)} palabras seguidas de una frase en tendencia "
                                f"({trend.id}): \"{' '.join(shared)}\". Inspírate, no copies.")
    for writing in writings:
        shared = longest_shared_run(text_words, words(writing.text))
        if len(shared) >= COPY_RUN_WORDS:
            warnings.append(f"cita literalmente {len(shared)} palabras de tu escrito {writing.id} "
                            f"('{writing.title}'): está bien si es intencional")

    # 4. Posibles nombres propios: a revisión humana.
    # Vocabulario conocido: palabras del nombre de la artista, de sus
    # proyectos, de sus materiales y de sus escritos.
    known: set[str] = set(words(profile.name))
    for item in (*profile.projects, *profile.materials):
        known.update(words(item.title))
    for writing in writings:
        known.update(words(writing.text))
        known.update(words(writing.title))
    for name in _possible_names(text, known):
        review.append(f"'{name}' parece un nombre propio o una mención: confirma que no es otro artista "
                      "ni una persona que no dio su consentimiento")

    # 5. Límites que la máquina no puede comprobar: siempre a revisión humana.
    review.extend(f"{b.id}: \"{b.description}\" (no comprobable automáticamente)"
                  for b in profile.boundaries if not b.is_machine_checkable)

    return TextReport(text=text, blocking=tuple(blocking), warnings=tuple(warnings),
                      needs_human_review=tuple(review))


# --- 4. Informes en texto ---------------------------------------------------


def describe_text_review(report: TextReport) -> str:
    """El resultado de review_text() en texto legible (mismo estilo que los guardrails)."""
    status = "PERMITIDO" if report.allowed else "BLOQUEADO"
    lines = [f"Texto \"{report.text}\": {status}"]
    if report.blocking:
        lines.append("  Bloqueos:")
        lines.extend(f"    ✗ {b}" for b in report.blocking)
    if report.warnings:
        lines.append("  Advertencias (la artista decide):")
        lines.extend(f"    ⚠ {w}" for w in report.warnings)
    if report.needs_human_review:
        lines.append("  Requiere revisión humana:")
        lines.extend(f"    ? {r}" for r in report.needs_human_review)
    return "\n".join(lines)


def describe_trends(topics: tuple[Trend, ...], audios: tuple[TrendAudio, ...], today: date) -> str:
    """Las tendencias en texto, marcando las que pueden estar caducadas."""
    def age(captured: date, source: str) -> str:
        """Fecha, antigüedad y fuente; marca lo que pasa de TREND_MAX_AGE_DAYS."""
        days = (today - captured).days
        stale = " · POSIBLEMENTE CADUCADA" if days > TREND_MAX_AGE_DAYS else ""
        unit = "día" if days == 1 else "días"  # "hace 1 día", "hace 3 días".
        return f"capturada el {captured.isoformat()} (hace {days} {unit}, fuente: {source}){stale}"

    lines = ["Temas en tendencia (inspírate, no copies las frases):"]
    for t in topics:
        lines.append(f"  {t.id}: {t.topic} — {t.description} · {age(t.captured_at, t.source)}")
        lines.extend(f"      ej.: \"{p}\"" for p in t.example_phrases)
    lines.append("Audios en tendencia (se eligen al publicar, dentro de Instagram):")
    for a in audios:
        lines.append(f"  {a.id}: \"{a.name}\" — {a.description} ({a.mood}) · {age(a.captured_at, a.source)}")
    return "\n".join(lines)


def describe_writings(writings: tuple[Writing, ...]) -> str:
    """Los escritos de la artista, para inspirar textos con su voz."""
    if not writings:
        return "La artista todavía no ha compartido escritos."
    lines = ["Escritos de la artista (inspírate en su voz; si citas, que sea a propósito):"]
    for w in writings:
        project = f", proyecto {w.project_id}" if w.project_id else ""
        lines.append(f"  {w.id} ({w.kind}{project}): '{w.title}'")
        lines.extend(f"      {line}" for line in w.text.splitlines())
    return "\n".join(lines)
