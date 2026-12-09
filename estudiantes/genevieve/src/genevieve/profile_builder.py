"""Construir y editar el perfil de la artista desde formularios sencillos (Día 8).

Por qué existe:
    El perfil (artist.py) es un contrato estricto en JSON. Una artista no
    debe escribir JSON: llena unos pocos campos, y este módulo arma el
    perfil, le pone ids (G-01, B-01, P-01, M-01...) y lo valida con las
    MISMAS reglas de siempre (parse_artist_profile) antes de guardarlo.
    Si algo no es válido, no se guarda nada y el error explica por qué.

Qué se pide al empezar (lo mínimo para que Genevieve funcione):
    - nombre, de qué trata su obra, disciplinas, temas e idiomas;
    - UN objetivo (para qué quiere usar Instagram ahora);
    - UN límite (algo que nunca quiere que se publique). Los límites son
      el guardrail principal: el perfil no existe sin al menos uno.
    Todo lo demás (más objetivos, límites, proyectos, fichas de material,
    voz y estilo) se añade cuando ella quiera.

Lo que todavía NO hace (a propósito):
    Borrar límites. Quitar un límite debilita los guardrails; esa acción
    tendrá su propia pantalla con confirmación (pendiente).

No usa ningún modelo de lenguaje: armar el perfil no gasta tokens.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# copy.deepcopy: trabajar sobre una copia, para no tocar el original si algo falla.
import copy

# json: leer y escribir el perfil. os.replace: escribirlo de golpe.
import json
import os

# Any: "cualquier tipo", para el diccionario JSON del perfil.
from typing import Any

from genevieve.artist import ArtistProfile, parse_artist_profile
from genevieve.validation import ValidationError
from genevieve.workspace import Workspace

# Tipos de proyecto que ofrece el formulario (texto libre en el modelo).
PROJECT_KINDS = ("song", "album", "ep", "series", "exhibition", "video", "other")


def split_list(text: str | None) -> list[str]:
    """ "fotografía, canto,  escritura" → ["fotografía", "canto", "escritura"] (sin vacíos)."""
    return [part.strip() for part in (text or "").split(",") if part.strip()]


def _clean(text: str | None) -> str | None:
    """Texto sin espacios sobrantes; None si quedó vacío."""
    text = (text or "").strip()
    return text or None


def _next_id(items: list[dict[str, Any]], prefix: str) -> str:
    """El siguiente id libre: con G-01 y G-02 ya usados, devuelve "G-03"."""
    used = {item.get("id") for item in items}
    number = 1
    while f"{prefix}-{number:02d}" in used:
        number += 1
    return f"{prefix}-{number:02d}"


# --- 1. Leer y guardar ------------------------------------------------------


def load_profile_data(workspace: Workspace) -> dict[str, Any] | None:
    """El perfil tal como está guardado (diccionario), o None si aún no existe."""
    if not workspace.has_profile:
        return None
    return json.loads(workspace.profile_path.read_text(encoding="utf-8"))


def save_profile_data(workspace: Workspace, data: dict[str, Any]) -> ArtistProfile:
    """Valida el perfil COMPLETO y solo entonces lo guarda, de golpe.

    Devuelve el perfil validado. Si no es válido, lanza ValidationError y
    el archivo anterior queda intacto.
    """
    profile = parse_artist_profile(data)
    temporary = workspace.profile_path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, workspace.profile_path)
    return profile


def _change(workspace: Workspace, edit) -> tuple[ArtistProfile, str | None]:
    """Aplica un cambio sobre una COPIA del perfil, la valida y la guarda.

    edit: función que recibe la copia, la modifica y devuelve el id creado (o None).
    """
    current = load_profile_data(workspace)
    if current is None:
        raise ValidationError("la artista todavía no ha creado su perfil")
    data = copy.deepcopy(current)
    new_id = edit(data)
    return save_profile_data(workspace, data), new_id


# --- 2. Crear y editar ------------------------------------------------------


def create_profile(workspace: Workspace, *, name: str, description: str, disciplines: str,
                   themes: str, languages: str, goal: str, boundary: str,
                   voice: str | None = None, visual_style: str | None = None,
                   target_audience: str | None = None) -> ArtistProfile:
    """Crea el perfil con lo mínimo. Las listas llegan como texto separado por comas."""
    if workspace.has_profile:
        raise ValidationError("el perfil ya existe; usa update_identity() para cambiarlo")
    data: dict[str, Any] = {
        "id": workspace.artist_id,
        "name": (name or "").strip(),
        "description": (description or "").strip(),
        "disciplines": split_list(disciplines),
        "themes": split_list(themes),
        # Los códigos de idioma se escriben en minúsculas ("ES" → "es").
        "languages": [code.lower() for code in split_list(languages)],
        "goals": [{"id": "G-01", "description": (goal or "").strip()}],
        "boundaries": [{"id": "B-01", "description": (boundary or "").strip()}],
        # Lo crea una persona real desde la aplicación.
        "data_origin": "real",
    }
    for field, value in (("voice", voice), ("visual_style", visual_style), ("target_audience", target_audience)):
        if _clean(value):
            data[field] = _clean(value)
    return save_profile_data(workspace, data)


def update_identity(workspace: Workspace, *, name: str, description: str, disciplines: str,
                    themes: str, languages: str, voice: str | None = None,
                    visual_style: str | None = None, target_audience: str | None = None) -> ArtistProfile:
    """Cambia los datos generales del perfil (no toca objetivos, límites ni fichas)."""
    def edit(data):
        data.update({
            "name": (name or "").strip(), "description": (description or "").strip(),
            "disciplines": split_list(disciplines), "themes": split_list(themes),
            "languages": [code.lower() for code in split_list(languages)],
        })
        for field, value in (("voice", voice), ("visual_style", visual_style),
                             ("target_audience", target_audience)):
            if _clean(value):
                data[field] = _clean(value)
            else:
                data.pop(field, None)
    return _change(workspace, edit)[0]


def add_goal(workspace: Workspace, description: str, project_id: str | None = None) -> str:
    """Añade un objetivo y devuelve su id (G-xx)."""
    def edit(data):
        goals = data.setdefault("goals", [])
        goal = {"id": _next_id(goals, "G"), "description": (description or "").strip()}
        if _clean(project_id):
            goal["project_ids"] = [_clean(project_id)]
        goals.append(goal)
        return goal["id"]
    return _change(workspace, edit)[1]


def add_boundary(workspace: Workspace, description: str, blocked_tags: str | None = None) -> str:
    """Añade un límite y devuelve su id (B-xx).

    blocked_tags: etiquetas que este límite bloquea, separadas por comas
    (p. ej. "familia, infancia"). Con ellas, la máquina puede comprobarlo;
    sin ellas, cada propuesta pedirá revisión humana de este límite.
    """
    def edit(data):
        boundaries = data.setdefault("boundaries", [])
        boundary = {"id": _next_id(boundaries, "B"), "description": (description or "").strip()}
        if split_list(blocked_tags):
            boundary["blocked_tags"] = split_list(blocked_tags)
        boundaries.append(boundary)
        return boundary["id"]
    return _change(workspace, edit)[1]


def add_project(workspace: Workspace, title: str, kind: str, description: str,
                status: str = "in_progress") -> str:
    """Añade un proyecto (canción, serie, exposición...) y devuelve su id (P-xx)."""
    if kind not in PROJECT_KINDS:
        raise ValidationError(f"tipo de proyecto inválido: {kind!r}")

    def edit(data):
        projects = data.setdefault("projects", [])
        project = {"id": _next_id(projects, "P"), "title": (title or "").strip(), "kind": kind,
                   "status": status, "description": (description or "").strip()}
        projects.append(project)
        return project["id"]
    return _change(workspace, edit)[1]


def add_material(workspace: Workspace, *, kind: str, title: str, description: str,
                 provenance: str, project_id: str | None = None, tags: str | None = None) -> str:
    """Añade una ficha de material (lo que una foto o un video ES) y devuelve su id (M-xx).

    provenance: de dónde viene (quién lo hizo, cuándo, con qué derechos).
    Lo exige el modelo: sin procedencia no hay ficha.
    """
    def edit(data):
        materials = data.setdefault("materials", [])
        material = {"id": _next_id(materials, "M"), "kind": kind, "title": (title or "").strip(),
                    "provenance": (provenance or "").strip(), "description": (description or "").strip()}
        if _clean(project_id):
            material["project_id"] = _clean(project_id)
        if split_list(tags):
            material["tags"] = split_list(tags)
        materials.append(material)
        return material["id"]
    return _change(workspace, edit)[1]
