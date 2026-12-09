"""Entrada de métricas de Instagram, opcional y sin LLM (Día 6).

Por qué existe:
    Las métricas son OPCIONALES: sin ellas Genevieve ve, edita y propone
    igual. Cuando existan, llegarán solas, sin formularios para la artista,
    desde una de estas fuentes (cada una será un "importador"):
      - "instagram_api": la API de Instagram (cuando la artista conecte su cuenta).
      - "instagram_export": el archivo de datos que Instagram deja descargar.

    Hoy solo existe la ENTRADA común: cualquier importador entrega una
    lista de publicaciones en el mismo formato JSON que posts.json, y esta
    función las valida con las reglas de siempre (posts.py) y las guarda.
    Así los importadores futuros no pueden saltarse la validación.

No usa ningún modelo de lenguaje: importar métricas no gasta tokens.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# json: leer y escribir posts.json.
import json

# os: reemplazar el archivo de golpe (os.replace) para no dejarlo a medias.
import os

# dataclass(frozen=True): el informe de la importación.
from dataclasses import dataclass

# Any: "cualquier tipo", para los diccionarios JSON.
# Protocol: describe la interfaz de un importador sin herencia.
from typing import Any, Protocol

from genevieve.artist import load_artist_profile
from genevieve.posts import check_posts_against_profile, parse_posts
from genevieve.validation import ValidationError
from genevieve.workspace import Workspace

# Fuentes que se aceptan. Una fuente nueva se añade aquí a propósito.
SOURCES = frozenset({"instagram_api", "instagram_export"})


class MetricsSource(Protocol):
    """Lo que debe tener cualquier importador de métricas."""

    # Una de SOURCES.
    name: str

    def fetch(self) -> list[dict[str, Any]]:
        """Publicaciones en el formato de posts.json (con data_origin "real")."""
        ...


@dataclass(frozen=True)
class ImportReport:
    """Qué cambió al importar."""

    source: str
    added: int     # publicaciones nuevas
    updated: int   # publicaciones que ya existían (p. ej. métricas más recientes)
    total: int     # publicaciones guardadas después de importar


def import_posts(workspace: Workspace, source: str, incoming: list[dict[str, Any]]) -> ImportReport:
    """Mezcla publicaciones importadas con las que ya había y las guarda.

    Reglas:
      - La fuente debe ser una de SOURCES.
      - Si una publicación ya existía (mismo id), la importada la reemplaza:
        así se actualizan sus métricas.
      - TODO el resultado se valida con parse_posts() y, si la artista ya
        tiene perfil, contra su perfil. Si algo falla, NO se guarda nada.
      - El archivo se escribe de golpe (archivo temporal + os.replace):
        nunca queda un posts.json a medio escribir.
    """
    if source not in SOURCES:
        raise ValidationError(f"fuente de métricas desconocida: {source!r}")
    if not isinstance(incoming, list):
        raise ValidationError("el importador debe entregar una lista de publicaciones")

    existing: list[dict[str, Any]] = []
    if workspace.posts_path.exists():
        existing = json.loads(workspace.posts_path.read_text(encoding="utf-8"))

    # Un diccionario por id mantiene el orden y permite reemplazar.
    merged = {post.get("id"): post for post in existing}
    added = sum(1 for post in incoming if isinstance(post, dict) and post.get("id") not in merged)
    for post in incoming:
        if not isinstance(post, dict):
            raise ValidationError("cada publicación importada debe ser un objeto JSON")
        merged[post.get("id")] = post
    result = list(merged.values())

    # Validación completa ANTES de escribir (lanza ValidationError si algo está mal).
    posts = parse_posts(result)
    if workspace.has_profile:
        check_posts_against_profile(posts, load_artist_profile(workspace.profile_path))

    temporary = workspace.posts_path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, workspace.posts_path)
    return ImportReport(source, added, len(incoming) - added, len(result))
