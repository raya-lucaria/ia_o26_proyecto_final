"""Modelo de artista de Genevieve.

Define la representación estructurada de la artista (identidad, idiomas,
objetivos, límites, preferencias, proyectos y materiales) y la valida a
partir de un diccionario, por ejemplo el resultado de leer un JSON.

La validación es deliberadamente explícita: cada regla es código que se
puede leer, probar y defender. Si algo no cumple el modelo, se lanza
ProfileValidationError con la ruta exacta del campo problemático.

Cómo está organizado este archivo:
    1. Constantes: valores permitidos.
    2. Modelo: las clases que guardan los datos.
    3. API pública: las dos funciones que se usan desde fuera de este
       archivo. load_artist_profile() lee un archivo JSON y
       parse_artist_profile() valida un diccionario.
    4. Lectores de cada tipo de objeto (_parse_goal, _parse_material, ...).

Desde la Fase 5, objetivos, límites y preferencias tienen además una
parte ESTRUCTURADA opcional que la máquina puede comprobar (qué proyectos
sirven a un objetivo, qué materiales o tags bloquea un límite, qué regla
sigue una preferencia). El texto de la artista se conserva siempre.

Las comprobaciones genéricas (textos, listas, campos obligatorios...)
viven en validation.py, porque también las usa posts.py.

Convención: los nombres que empiezan con "_" son internos de este
archivo. Nadie de fuera debería llamarlos directamente.
"""

# Permite escribir anotaciones de tipo como `str | None` sin que Python
# las evalúe al cargar el archivo. Es una práctica estándar y segura.
from __future__ import annotations

# re: expresiones regulares (patrones de texto). Lo usamos para comprobar
#     el formato de los códigos de idioma.
import re

# dataclass: decorador que genera automáticamente el constructor
#     (__init__), la comparación (==) y la representación en texto de una
#     clase a partir de sus campos.
from dataclasses import dataclass

# Path representa una ruta de archivo de forma independiente del sistema
# operativo. Aquí solo se usa en la anotación de tipo de load_artist_profile.
from pathlib import Path

# Herramienta de anotación de tipos. No cambia cómo se ejecuta el
# código; documenta qué tipo de dato se espera.
#   Any: cualquier tipo (usado cuando aún no sabemos qué nos llega).
from typing import Any

# Comprobaciones compartidas con otros módulos (ver validation.py).
from genevieve.validation import (
    ValidationError,
    check_keys,
    object_list,
    optional_text,
    read_json_file,
    require_text,
    tag_list,
    text_list,
)

# Formatos y días válidos, para las reglas de preferencia (ver vocabulary.py).
from genevieve.vocabulary import POST_FORMATS, WEEKDAYS_ES

# --- 1. Constantes ----------------------------------------------------------
# frozenset es un conjunto que no se puede modificar. Lo usamos para que
# ninguna parte del programa cambie por error los valores permitidos.
# Para añadir un tipo de material nuevo (por ejemplo "3d"), se añade aquí
# y se escribe una prueba que lo cubra.

# Tipos de material que Genevieve reconoce.
MATERIAL_KINDS = frozenset({"image", "video", "audio", "text"})

# Origen de los datos: "synthetic" (inventados para pruebas) o "real".
# Es obligatorio para no confundir nunca unos con otros en el análisis.
# posts.py también lo usa.
DATA_ORIGINS = frozenset({"synthetic", "real"})

# Patrón de un código de idioma ISO 639-1: exactamente dos letras
# minúsculas ("es", "en"). re.compile() prepara el patrón una sola vez
# para poder reutilizarlo. [a-z] significa "una letra de la a a la z" y
# {2} significa "exactamente dos veces".
_LANGUAGE_CODE = re.compile(r"[a-z]{2}")

# Reglas de preferencia que la máquina sabe comprobar:
#   {tipo de regla: valores permitidos}.
# Ejemplos: {"kind": "avoid_weekday", "value": "lunes"}
#           {"kind": "prefer_format", "value": "carousel"}
# Para añadir un tipo de regla nuevo, se añade aquí, se escribe su
# comprobación en recommendations.py y se prueba.
PREFERENCE_RULE_KINDS: dict[str, tuple[str, ...]] = {
    "avoid_weekday": WEEKDAYS_ES,
    "prefer_format": tuple(sorted(POST_FORMATS)),
}


class ProfileValidationError(ValidationError):
    """El perfil no cumple el modelo. El mensaje indica dónde y por qué.

    Hereda de ValidationError (validation.py), que a su vez hereda de
    ValueError, el error estándar de Python para "valor incorrecto".
    Tener un tipo de error propio permite que quien use Genevieve
    distinga un perfil inválido de cualquier otro fallo.
    """


# --- 2. Modelo --------------------------------------------------------------
# Cada clase representa una parte del perfil.
#
# @dataclass(frozen=True) significa:
#   - dataclass: Python escribe el constructor por nosotros. Por ejemplo,
#     Goal(id="G-01", description="...") funciona sin definir __init__.
#   - frozen=True: el objeto no se puede modificar después de crearlo.
#     Intentar `perfil.name = "otro"` lanza FrozenInstanceError.
#     Así nadie altera el perfil de la artista por accidente.
#
# Las listas se guardan como tuplas (tuple). frozen impide reasignar un
# campo, pero una lista se podría modificar por dentro (por ejemplo, con
# .append()); una tupla no se puede modificar.
#
# Notación de tipos usada en los campos:
#   str               -> texto
#   str | None        -> texto, o None si no se proporcionó
#   tuple[str, ...]   -> tupla con cualquier cantidad de textos
#   = None, = ()      -> valor por defecto si el campo no viene en el JSON


# Varias clases tienen dos partes:
#   - description: el texto en palabras de la artista, para las personas.
#   - campos estructurados opcionales, que la MÁQUINA puede comprobar.
# El texto nunca se reemplaza: la parte estructurada lo complementa.


@dataclass(frozen=True)
class Goal:
    """Objetivo actual de la artista."""

    id: str  # Identificador único dentro del perfil, p. ej. "G-01".
    description: str  # Qué quiere lograr, en sus palabras.
    # Proyectos relacionados con este objetivo. Permite que el generador
    # de recomendaciones sepa qué materiales sirven para él.
    project_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class Boundary:
    """Límite creativo inviolable: ninguna recomendación puede contradecirlo."""

    id: str  # p. ej. "B-01".
    description: str  # p. ej. "No mostrar a mi familia."
    # Lo que este límite bloquea, de forma que la máquina lo pueda comprobar.
    blocked_material_ids: tuple[str, ...] = ()  # p. ej. ("M-03",)
    blocked_tags: tuple[str, ...] = ()  # p. ej. ("familia",)

    @property
    def is_machine_checkable(self) -> bool:
        """¿Puede la máquina comprobar este límite?

        Solo si declara algo que bloquear. Un límite solo en texto NO se
        ignora: las recomendaciones mostrarán que requiere revisión humana.

        @property hace que se use como un campo, sin paréntesis:
        `boundary.is_machine_checkable`, no `boundary.is_machine_checkable()`.
        """
        # bool(...) convierte en True/False: una tupla vacía es False.
        return bool(self.blocked_material_ids or self.blocked_tags)


@dataclass(frozen=True)
class PreferenceRule:
    """Parte de una preferencia que la máquina sabe comprobar."""

    kind: str  # Tipo de regla: una clave de PREFERENCE_RULE_KINDS.
    value: str  # Valor, p. ej. "lunes" o "carousel".


@dataclass(frozen=True)
class Preference:
    """Preferencia flexible: se puede contradecir, pero hay que señalarlo."""

    id: str  # p. ej. "PR-01".
    description: str  # p. ej. "Prefiero no publicar los lunes."
    # Regla comprobable, opcional: p. ej. PreferenceRule("avoid_weekday", "lunes").
    rule: PreferenceRule | None = None


@dataclass(frozen=True)
class Project:
    """Canción, serie u obra de la artista."""

    id: str  # p. ej. "P-01". Los materiales lo usan para enlazarse.
    title: str  # Nombre del proyecto.
    kind: str  # Tipo, en texto libre: "song", "series", "ep"...
    status: str  # Estado, en texto libre: "in_progress", "released"...
    description: str  # De qué trata.


@dataclass(frozen=True)
class Material:
    """Material creativo disponible, con su procedencia."""

    id: str  # p. ej. "M-01".
    kind: str  # Uno de MATERIAL_KINDS: image, video, audio o text.
    title: str  # Nombre corto del material.
    provenance: str  # De dónde viene: quién lo hizo, cuándo, con qué derechos.
    description: str  # Qué contiene.
    project_id: str | None = None  # Proyecto al que pertenece, si alguno.
    tags: tuple[str, ...] = ()  # Etiquetas manuales, p. ej. ("retrato", "mar").


@dataclass(frozen=True)
class ArtistProfile:
    """Representación estructurada de la artista.

    Primero van los campos obligatorios y después los opcionales: Python
    exige que los campos con valor por defecto vayan al final.
    """

    # Obligatorios.
    id: str
    name: str
    description: str
    disciplines: tuple[str, ...]  # p. ej. ("cantautora", "fotografía").
    themes: tuple[str, ...]  # Temas y motivos recurrentes.
    languages: tuple[str, ...]  # Códigos de idioma, p. ej. ("es", "en").
    goals: tuple[Goal, ...]  # Al menos uno.
    boundaries: tuple[Boundary, ...]  # Al menos uno: son los guardrails.
    data_origin: str  # "synthetic" o "real".

    # Opcionales.
    target_audience: str | None = None  # A quién quiere llegar (intención, no dato medido).
    visual_style: str | None = None
    voice: str | None = None  # Cómo escribe: tono, longitud, estilo.
    preferences: tuple[Preference, ...] = ()
    projects: tuple[Project, ...] = ()
    materials: tuple[Material, ...] = ()


# --- 3. API pública ---------------------------------------------------------

# Campos que el JSON del perfil DEBE traer.
_PROFILE_REQUIRED = frozenset(
    {"id", "name", "description", "disciplines", "themes", "languages", "goals", "data_origin"}
)
# Campos que el JSON PUEDE traer. Cualquier otro campo se rechaza.
# "boundaries" es obligatorio, pero se comprueba aparte (dentro de
# _parse_profile) para dar un mensaje específico: los límites son el
# guardrail principal del modelo.
_PROFILE_OPTIONAL = frozenset(
    {"boundaries", "target_audience", "visual_style", "voice", "preferences", "projects", "materials"}
)


def load_artist_profile(path: str | Path) -> ArtistProfile:
    """Lee un perfil desde un archivo JSON, lo valida y lo devuelve.

    path: ruta del archivo, como texto ("data/x.json") o como Path.

    Errores posibles:
      - FileNotFoundError: el archivo no existe. No lo convertimos en
        ProfileValidationError porque no es un problema del perfil, sino
        de la ruta.
      - ProfileValidationError: el archivo no es JSON válido o el perfil
        no cumple el modelo.
    """
    # read_json_file() (validation.py) lee el archivo como UTF-8 y lo
    # convierte en diccionario. Si el JSON está mal formado lanza
    # ValidationError, que convertimos en ProfileValidationError.
    try:
        data = read_json_file(path)
    except ValidationError as error:
        raise ProfileValidationError(str(error)) from error

    # Toda la validación del contenido la hace parse_artist_profile().
    return parse_artist_profile(data)


def parse_artist_profile(data: Any) -> ArtistProfile:
    """Valida un diccionario y lo convierte en ArtistProfile.

    Lanza ProfileValidationError con la ruta del campo problemático,
    por ejemplo ``materials[2].project_id``.
    """
    # Las utilidades de validation.py lanzan el error genérico
    # ValidationError. Aquí lo atrapamos y lo volvemos a lanzar como
    # ProfileValidationError, con el mismo mensaje, para que quien llame
    # sepa que el problema está en el perfil.
    try:
        return _parse_profile(data)
    except ValidationError as error:
        raise ProfileValidationError(str(error)) from error


def _parse_profile(data: Any) -> ArtistProfile:
    """Hace la validación real del perfil (ver parse_artist_profile).

    El orden de las comprobaciones importa: se detiene en el primer
    error que encuentra.
    """
    # Paso 1: que `data` sea un diccionario, que no falten campos
    # obligatorios y que no haya campos desconocidos (erratas o campos
    # prohibidos, como "references"). El "" significa que estamos en la
    # raíz del perfil; root_label="perfil" es el nombre que se usa en los
    # mensajes para la raíz.
    check_keys(data, "", _PROFILE_REQUIRED, _PROFILE_OPTIONAL, root_label="perfil")

    # Paso 2: guardrail. Sin al menos un límite creativo, el perfil no
    # se acepta. `not boundaries` es verdadero si la tupla está vacía,
    # lo que cubre tanto "no vino el campo" como "vino vacío".
    boundaries = object_list(data, "boundaries", "", _parse_boundary)
    if not boundaries:
        raise ValidationError("boundaries: el perfil debe declarar al menos un límite creativo")

    # Paso 3: idiomas. Al menos uno y todos con formato de dos letras.
    # enumerate() recorre la tupla y da a la vez la posición (i) y el
    # valor (code); la posición sirve para el mensaje de error.
    languages = text_list(data, "languages", "", min_items=1)
    for i, code in enumerate(languages):
        # fullmatch exige que TODO el texto cumpla el patrón, no solo una parte.
        if not _LANGUAGE_CODE.fullmatch(code):
            raise ValidationError(
                f"languages[{i}]: '{code}' no es un código de idioma de dos letras "
                "minúsculas (p. ej. 'es')"
            )

    # Paso 4: origen de los datos, solo "synthetic" o "real".
    data_origin = require_text(data, "data_origin", "")
    if data_origin not in DATA_ORIGINS:
        raise ValidationError(
            # sorted() ordena los valores para que el mensaje sea siempre igual.
            f"data_origin: '{data_origin}' no es válido; se esperaba uno de: "
            f"{', '.join(sorted(DATA_ORIGINS))}"
        )

    # Paso 5: integridad referencial. Cada material solo puede apuntar
    # a un proyecto que exista en el perfil. Así una recomendación nunca
    # podrá citar un proyecto inventado.
    projects = object_list(data, "projects", "", _parse_project)
    materials = object_list(data, "materials", "", _parse_material)
    # Conjunto con los id de todos los proyectos, p. ej. {"P-01", "P-02"}.
    # Buscar en un conjunto es muy rápido.
    project_ids = {project.id for project in projects}
    for i, material in enumerate(materials):
        # project_id es opcional: solo se comprueba si el material lo trae.
        if material.project_id is not None and material.project_id not in project_ids:
            raise ValidationError(
                f"materials[{i}].project_id: el proyecto '{material.project_id}' no existe"
            )

    # Paso 6: las partes estructuradas también deben apuntar a cosas que
    # existen. Si un límite bloqueara un material inexistente (p. ej. por
    # una errata "M-30" en vez de "M-03"), el material real quedaría SIN
    # proteger sin que nadie lo notara.
    material_ids = {material.id for material in materials}
    for i, boundary in enumerate(boundaries):
        for j, material_id in enumerate(boundary.blocked_material_ids):
            if material_id not in material_ids:
                raise ValidationError(
                    f"boundaries[{i}].blocked_material_ids[{j}]: el material "
                    f"'{material_id}' no existe"
                )

    goals = object_list(data, "goals", "", _parse_goal, min_items=1)
    for i, goal in enumerate(goals):
        for j, project_id in enumerate(goal.project_ids):
            if project_id not in project_ids:
                raise ValidationError(
                    f"goals[{i}].project_ids[{j}]: el proyecto '{project_id}' no existe"
                )

    # Paso 7: construir el objeto final. Los campos que ya validamos
    # arriba se reutilizan; el resto se valida aquí mismo al leerlo.
    return ArtistProfile(
        id=require_text(data, "id", ""),
        name=require_text(data, "name", ""),
        description=require_text(data, "description", ""),
        disciplines=text_list(data, "disciplines", "", min_items=1),
        themes=text_list(data, "themes", "", min_items=1),
        languages=languages,
        goals=goals,
        boundaries=boundaries,
        data_origin=data_origin,
        target_audience=optional_text(data, "target_audience", ""),
        visual_style=optional_text(data, "visual_style", ""),
        voice=optional_text(data, "voice", ""),
        preferences=object_list(data, "preferences", "", _parse_preference),
        projects=projects,
        materials=materials,
    )


# --- 4. Lectores de cada tipo de objeto -------------------------------------
# Todos reciben:
#   data: el diccionario de ese objeto, tal como vino del JSON.
#   path: dónde está ese objeto dentro del perfil, p. ej. "materials[2]".
#         Solo se usa para que los mensajes de error digan dónde falló.
# Y devuelven el objeto del modelo ya validado.


# Nota: antes Goal, Boundary y Preference compartían un mismo lector
# (_parse_described), porque solo tenían id y descripción. Desde la
# Fase 5 cada uno tiene campos estructurados propios, así que cada uno
# tiene su lector.


def _parse_goal(data: Any, path: str) -> Goal:
    """Lee un objetivo. project_ids es opcional.

    Que los proyectos existan se comprueba en _parse_profile(), que es la
    única que conoce todos los proyectos.
    """
    check_keys(data, path, frozenset({"id", "description"}), frozenset({"project_ids"}))
    return Goal(
        id=require_text(data, "id", path),
        description=require_text(data, "description", path),
        project_ids=text_list(data, "project_ids", path),
    )


def _parse_boundary(data: Any, path: str) -> Boundary:
    """Lee un límite. Lo que bloquea (materiales y tags) es opcional.

    Que los materiales existan se comprueba en _parse_profile().
    """
    check_keys(
        data,
        path,
        frozenset({"id", "description"}),
        frozenset({"blocked_material_ids", "blocked_tags"}),
    )
    return Boundary(
        id=require_text(data, "id", path),
        description=require_text(data, "description", path),
        blocked_material_ids=text_list(data, "blocked_material_ids", path),
        blocked_tags=tag_list(data, "blocked_tags", path),
    )


def _parse_preference(data: Any, path: str) -> Preference:
    """Lee una preferencia y, si la trae, su regla comprobable."""
    check_keys(data, path, frozenset({"id", "description"}), frozenset({"rule"}))
    rule = None
    if "rule" in data:
        rule = _parse_preference_rule(data["rule"], f"{path}.rule")
    return Preference(
        id=require_text(data, "id", path),
        description=require_text(data, "description", path),
        rule=rule,
    )


def _parse_preference_rule(data: Any, path: str) -> PreferenceRule:
    """Lee una regla de preferencia: {"kind": "...", "value": "..."}.

    El tipo debe estar en PREFERENCE_RULE_KINDS y el valor, en la lista
    de valores permitidos para ese tipo. Así "Lunes" o "monday" se
    rechazan: si se aceptaran, la regla nunca coincidiría y no protegería nada.
    """
    check_keys(data, path, frozenset({"kind", "value"}))
    kind = require_text(data, "kind", path)
    if kind not in PREFERENCE_RULE_KINDS:
        raise ValidationError(
            f"{path}.kind: '{kind}' no es válido; se esperaba uno de: "
            f"{', '.join(sorted(PREFERENCE_RULE_KINDS))}"
        )
    value = require_text(data, "value", path)
    allowed = PREFERENCE_RULE_KINDS[kind]
    if value not in allowed:
        raise ValidationError(
            f"{path}.value: '{value}' no es válido para '{kind}'; se esperaba uno de: "
            f"{', '.join(allowed)}"
        )
    return PreferenceRule(kind=kind, value=value)


def _parse_project(data: Any, path: str) -> Project:
    """Lee un proyecto. Todos sus campos son obligatorios."""
    check_keys(data, path, frozenset({"id", "title", "kind", "status", "description"}))
    return Project(
        id=require_text(data, "id", path),
        title=require_text(data, "title", path),
        kind=require_text(data, "kind", path),
        status=require_text(data, "status", path),
        description=require_text(data, "description", path),
    )


def _parse_material(data: Any, path: str) -> Material:
    """Lee un material: comprueba campos, tipo de material, proyecto y tags.

    Lo único que no comprueba es que el proyecto exista: eso se hace en
    _parse_profile(), que es la única que conoce todos los proyectos.
    """
    check_keys(
        data,
        path,
        frozenset({"id", "kind", "title", "provenance", "description"}),  # obligatorios
        frozenset({"project_id", "tags"}),  # opcionales
    )
    kind = require_text(data, "kind", path)
    if kind not in MATERIAL_KINDS:
        raise ValidationError(
            f"{path}.kind: '{kind}' no es válido; se esperaba uno de: "
            f"{', '.join(sorted(MATERIAL_KINDS))}"
        )
    return Material(
        id=require_text(data, "id", path),
        kind=kind,
        title=require_text(data, "title", path),
        provenance=require_text(data, "provenance", path),
        description=require_text(data, "description", path),
        project_id=optional_text(data, "project_id", path),
        tags=tag_list(data, "tags", path),
    )
