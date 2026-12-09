"""Publicaciones de Instagram y sus métricas.

Separa dos cosas que no deben confundirse:
    - Post:        el CONTENIDO publicado (qué, cuándo, en qué formato,
                   con qué material).
    - PostMetrics: el DESEMPEÑO observado (qué números obtuvo y cuándo
                   se midieron).

Regla central: un dato faltante NO es cero. Todas las métricas son
opcionales; None significa "no disponible" y nunca se reemplaza por 0.

Cómo está organizado este archivo:
    1. Constantes: formatos y métricas permitidas.
    2. Modelo: puntos de retención y de likes, audiencia, PostMetrics y Post.
    3. API pública: load_posts() (lee un archivo JSON), parse_posts(),
       parse_post() y check_posts_against_profile() (comprueba que las
       publicaciones usen proyectos y materiales que existen en el perfil).
    4. Lectores internos (_parse_post, _parse_metrics, _parse_timeline,
       _parse_audience, _parse_shares).

Las comprobaciones genéricas viven en validation.py.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# re: expresiones regulares, para comprobar los códigos de país.
import re

# dataclass: genera constructor, comparación y representación en texto.
from dataclasses import dataclass

# datetime: fecha y hora con zona horaria.
from datetime import datetime

# Path: ruta de archivo (solo para la anotación de tipo de load_posts).
from pathlib import Path

# Any: cualquier tipo (lo que llega del JSON antes de validarlo).
# Callable: algo que se puede llamar, como una función o una clase.
from typing import Any, Callable

# Del modelo de artista usamos:
#   DATA_ORIGINS:  los valores permitidos de data_origin, para que ambos
#                  módulos usen exactamente los mismos.
#   ArtistProfile: para comprobar las publicaciones contra el perfil.
from genevieve.artist import DATA_ORIGINS, ArtistProfile

# Formatos válidos: viven en vocabulary.py para evitar una importación
# circular. Al importarlo aquí, `posts.POST_FORMATS` sigue existiendo.
from genevieve.vocabulary import POST_FORMATS

# Comprobaciones compartidas (ver validation.py).
from genevieve.validation import (
    ValidationError,
    check_keys,
    check_unique_ids,
    join_path,
    optional_count,
    optional_number,
    optional_text,
    read_json_file,
    require_aware_datetime,
    require_bool,
    require_count,
    require_number,
    require_text,
    text_list,
)

# --- 1. Constantes ----------------------------------------------------------

# Formatos de publicación que Genevieve reconoce. Se definen en
# vocabulary.py (ver allí por qué) y se importan al inicio del archivo.

# Métricas de conteo generales (la mayoría aplica a todos los formatos;
# ver METRIC_FORMATS para el detalle).
# Son tuplas (con orden) porque las estadísticas las recorren en este
# mismo orden para que los informes salgan siempre igual.
GENERAL_COUNT_METRICS = ("reach", "views", "follows", "likes", "comments", "shares", "saves")

# Métricas que solo existen en historias.
STORY_COUNT_METRICS = (
    "story_replies",  # Respuestas a la historia.
    "story_exits",  # Veces que alguien salió de las historias.
    "story_taps_forward",  # Toques para pasar a la siguiente.
    "story_taps_back",  # Toques para volver a la anterior.
    "story_rewatches",  # Veces que se volvió a ver.
)

# Métricas numéricas que solo existen en reels.
REEL_ONLY_METRICS = ("avg_watch_time_seconds",)

# --- En qué formatos aplica cada métrica numérica ---------------------------
# Esta tabla es la ÚNICA fuente de verdad sobre qué métrica tiene sentido
# en qué formato. La usan:
#   - la validación (_parse_metrics): un número en un formato donde la
#     métrica no aplica se rechaza.
#   - las estadísticas (stats.py): una métrica que no aplica a un formato
#     no se cuenta como faltante en ese formato.
#
# Las historias no tienen follows, comments ni saves (decisión basada en
# lo que la artista ve en sus Insights, 27 de octubre de 2026).

_ALL_FORMATS = POST_FORMATS
_NOT_STORIES = POST_FORMATS - {"story"}  # Resta de conjuntos: todos menos historias.
_ONLY_REELS = frozenset({"reel"})
_ONLY_STORIES = frozenset({"story"})

METRIC_FORMATS: dict[str, frozenset[str]] = {
    # Generales.
    "reach": _ALL_FORMATS,
    "views": _ALL_FORMATS,
    "follows": _NOT_STORIES,
    "likes": _ALL_FORMATS,
    "comments": _NOT_STORIES,
    "shares": _ALL_FORMATS,
    "saves": _NOT_STORIES,
    # Solo reels.
    "avg_watch_time_seconds": _ONLY_REELS,
    # Solo historias.
    "story_replies": _ONLY_STORIES,
    "story_exits": _ONLY_STORIES,
    "story_taps_forward": _ONLY_STORIES,
    "story_taps_back": _ONLY_STORIES,
    "story_rewatches": _ONLY_STORIES,
}

# Nombre en español (en plural) de cada formato, para los mensajes.
# Es público porque analysis.py también lo usa.
FORMAT_NAMES_ES = {"image": "imágenes", "carousel": "carruseles", "reel": "reels", "story": "historias"}

# Series temporales (listas de puntos a lo largo del video) que solo
# existen en reels.
REEL_ONLY_SERIES = ("retention_curve", "like_moments")

# Código de país ISO 3166-1 alfa-2: exactamente dos letras MAYÚSCULAS
# ("MX", "AR"). Los idiomas usan minúsculas ("es"); los países, mayúsculas.
_COUNTRY_CODE = re.compile(r"[A-Z]{2}")

# Margen de error al sumar proporciones. Las computadoras guardan los
# decimales de forma aproximada: en Python, 0.33 + 0.56 + 0.11 da
# 1.0000000000000002 y no 1.0. Sin este margen, rechazaríamos datos
# correctos por un error de redondeo de la propia computadora.
_SHARE_TOLERANCE = 1e-9  # 0.000000001


class PostValidationError(ValidationError):
    """Una publicación no cumple el modelo. El mensaje indica dónde y por qué."""


# --- 2. Modelo --------------------------------------------------------------
# Igual que en artist.py: frozen=True impide modificar los objetos y las
# listas se guardan como tuplas.


@dataclass(frozen=True)
class RetentionPoint:
    """Un punto de la curva de retención de un reel.

    "En el segundo `second`, seguía viendo el `percent` % de la audiencia."
    El porcentaje puede subir de un punto a otro: las plataformas cuentan
    las repeticiones del reel, así que la curva no siempre baja.
    """

    second: float  # Momento del video, en segundos desde el inicio.
    percent: float  # Porcentaje de audiencia que seguía viendo.


@dataclass(frozen=True)
class LikeMoment:
    """Cuántos likes se dieron en un momento concreto del reel."""

    second: float  # Momento del video, en segundos desde el inicio.
    likes: int  # Likes dados en ese momento.


@dataclass(frozen=True)
class AudienceShare:
    """Proporción de la audiencia alcanzada que tiene una característica.

    Ejemplos: AudienceShare("MX", 0.71) = el 71 % era de México.
              AudienceShare("female", 0.58) = el 58 % con esa etiqueta de género.
    """

    label: str  # Etiqueta tal como la reporta la plataforma.
    share: float  # Proporción entre 0 y 1 (0.71 = 71 %).


@dataclass(frozen=True)
class Audience:
    """Audiencia alcanzada por una publicación, en datos agregados.

    Genevieve nunca deduce el género ni el país de nadie: solo guarda las
    proporciones agregadas que reporta la plataforma, con sus etiquetas.
    Las proporciones pueden sumar menos de 1, porque la plataforma suele
    mostrar solo las categorías principales.
    """

    gender: tuple[AudienceShare, ...] = ()
    country: tuple[AudienceShare, ...] = ()


@dataclass(frozen=True)
class PostMetrics:
    """Desempeño observado de una publicación en un momento concreto.

    Todas las métricas son opcionales: None = "no disponible", nunca 0.
    """

    # Cuándo se midieron. Obligatorio: las métricas cambian con el tiempo,
    # y solo es justo comparar publicaciones medidas en momentos parecidos.
    collected_at: datetime

    # Métricas generales. Casi todas aplican a cualquier formato; follows,
    # comments y saves no aplican a historias (ver METRIC_FORMATS).
    reach: int | None = None  # Cuentas únicas que la vieron.
    views: int | None = None  # Veces que se vio (una cuenta puede contar varias).
    follows: int | None = None  # Seguimientos atribuidos a la publicación.
    likes: int | None = None
    comments: int | None = None
    shares: int | None = None
    saves: int | None = None

    # Solo reels.
    avg_watch_time_seconds: float | None = None  # Tiempo medio de reproducción.
    retention_curve: tuple[RetentionPoint, ...] | None = None  # Cuándo dejan de ver.
    like_moments: tuple[LikeMoment, ...] | None = None  # Cuándo dan like.

    # Cualquier formato.
    audience: Audience | None = None  # Género y país de la audiencia alcanzada.

    # Solo historias.
    story_replies: int | None = None  # Respuestas a la historia.
    story_exits: int | None = None  # Veces que alguien salió de las historias.
    story_taps_forward: int | None = None  # Toques para pasar a la siguiente.
    story_taps_back: int | None = None  # Toques para volver a la anterior.
    story_rewatches: int | None = None  # Veces que se volvió a ver.


@dataclass(frozen=True)
class Post:
    """Contenido publicado en Instagram."""

    # Obligatorios.
    id: str  # Identificador único, p. ej. "POST-001".
    published_at: datetime  # Fecha y hora con zona horaria.
    format: str  # Uno de POST_FORMATS.
    is_collaboration: bool  # ¿Se publicó en colaboración con otra cuenta?
    data_origin: str  # "synthetic" o "real".

    # Opcionales.
    caption: str | None = None  # Las historias no suelen tener caption.
    hashtags: tuple[str, ...] = ()
    project_id: str | None = None  # Proyecto del perfil de la artista.
    material_ids: tuple[str, ...] = ()  # Materiales del perfil usados.
    tags: tuple[str, ...] = ()  # Categoría o serie, etiquetas libres.
    metrics: PostMetrics | None = None  # None si aún no hay métricas.


# --- 3. API pública ---------------------------------------------------------


def load_posts(path: str | Path) -> tuple[Post, ...]:
    """Lee un archivo JSON con una lista de publicaciones y las valida.

    El archivo debe contener una lista: [ {publicación}, {publicación}, ... ].

    Errores posibles:
      - FileNotFoundError: el archivo no existe.
      - PostValidationError: el JSON está mal formado o alguna
        publicación no cumple el modelo.

    No comprueba el perfil de la artista: para eso, llama después a
    check_posts_against_profile().
    """
    # Igual que load_artist_profile(): leemos con read_json_file() y
    # convertimos su error genérico en PostValidationError.
    try:
        data = read_json_file(path)
    except ValidationError as error:
        raise PostValidationError(str(error)) from error
    return parse_posts(data)


def check_posts_against_profile(posts: tuple[Post, ...], profile: ArtistProfile) -> None:
    """Comprueba que las publicaciones sean coherentes con el perfil de la artista.

    Reglas:
      1. Mismo origen de datos: no se mezclan publicaciones sintéticas con
         un perfil real (ni al revés).
      2. Cada project_id existe en el perfil.
      3. Cada material_id existe en el perfil.

    No devuelve nada si todo está bien; si no, lanza PostValidationError.

    Es una función aparte (y no parte de parse_posts) para que las
    publicaciones se puedan validar sin tener un perfil, y para que la
    comprobación cruzada entre dos archivos quede explícita.
    """
    # Conjuntos con los id del perfil: buscar en un conjunto es rápido.
    project_ids = {project.id for project in profile.projects}
    material_ids = {material.id for material in profile.materials}

    for i, post in enumerate(posts):
        path = f"posts[{i}]"

        # Regla 1: mismo origen de datos.
        if post.data_origin != profile.data_origin:
            raise PostValidationError(
                f"{path}.data_origin: la publicación es '{post.data_origin}' pero el "
                f"perfil es '{profile.data_origin}'; no se mezclan datos sintéticos y reales"
            )

        # Regla 2: el proyecto existe (si la publicación indica uno).
        if post.project_id is not None and post.project_id not in project_ids:
            raise PostValidationError(
                f"{path}.project_id: el proyecto '{post.project_id}' no existe en el perfil"
            )

        # Regla 3: cada material existe.
        for j, material_id in enumerate(post.material_ids):
            if material_id not in material_ids:
                raise PostValidationError(
                    f"{path}.material_ids[{j}]: el material '{material_id}' no existe en el perfil"
                )


def parse_post(data: Any, path: str = "post") -> Post:
    """Valida un diccionario y lo convierte en Post.

    path: nombre que aparece en los mensajes de error. parse_posts() pasa
    "posts[0]", "posts[1]", etc.
    """
    # Convertimos el error genérico en PostValidationError, igual que
    # parse_artist_profile() hace con ProfileValidationError.
    try:
        return _parse_post(data, path)
    except ValidationError as error:
        raise PostValidationError(str(error)) from error


def parse_posts(data: Any) -> tuple[Post, ...]:
    """Valida una lista de publicaciones y comprueba que sus id sean únicos."""
    try:
        if not isinstance(data, list):
            raise ValidationError("posts: se esperaba una lista de publicaciones")
        # Cada publicación recibe su ruta para los mensajes: "posts[3]".
        posts = tuple(_parse_post(item, f"posts[{i}]") for i, item in enumerate(data))
        check_unique_ids(posts, "posts")
        return posts
    except ValidationError as error:
        raise PostValidationError(str(error)) from error


# --- 4. Lectores internos ---------------------------------------------------

_POST_REQUIRED = frozenset({"id", "published_at", "format", "is_collaboration", "data_origin"})
_POST_OPTIONAL = frozenset({"caption", "hashtags", "project_id", "material_ids", "tags", "metrics"})


def _parse_post(data: Any, path: str) -> Post:
    """Lee y valida una publicación. Se detiene en el primer error."""
    check_keys(data, path, _POST_REQUIRED, _POST_OPTIONAL)

    post_format = require_text(data, "format", path)
    if post_format not in POST_FORMATS:
        raise ValidationError(
            f"{path}.format: '{post_format}' no es válido; se esperaba uno de: "
            f"{', '.join(sorted(POST_FORMATS))}"
        )

    data_origin = require_text(data, "data_origin", path)
    if data_origin not in DATA_ORIGINS:
        raise ValidationError(
            f"{path}.data_origin: '{data_origin}' no es válido; se esperaba uno de: "
            f"{', '.join(sorted(DATA_ORIGINS))}"
        )

    published_at = require_aware_datetime(data, "published_at", path)

    # Las métricas son opcionales: pueden no venir o venir como null
    # (por ejemplo, una publicación reciente que aún no se ha medido).
    # data.get("metrics") devuelve None en ambos casos.
    metrics = None
    if data.get("metrics") is not None:
        metrics_path = join_path(path, "metrics")
        # Se pasa el formato porque algunas métricas solo valen para
        # ciertos formatos (p. ej. tiempo de reproducción solo en reels).
        metrics = _parse_metrics(data["metrics"], metrics_path, post_format)
        # No se puede medir una publicación antes de que exista.
        if metrics.collected_at < published_at:
            raise ValidationError(
                f"{metrics_path}.collected_at: las métricas no pueden medirse "
                "antes de la publicación"
            )

    return Post(
        id=require_text(data, "id", path),
        published_at=published_at,
        format=post_format,
        is_collaboration=require_bool(data, "is_collaboration", path),
        data_origin=data_origin,
        caption=optional_text(data, "caption", path),
        hashtags=text_list(data, "hashtags", path),
        project_id=optional_text(data, "project_id", path),
        material_ids=text_list(data, "material_ids", path),
        tags=text_list(data, "tags", path),
        metrics=metrics,
    )


def _parse_metrics(data: Any, path: str, post_format: str) -> PostMetrics:
    """Lee las métricas de una publicación y comprueba que encajen con su formato."""
    # Todos los nombres de métrica son campos opcionales; el operador +
    # une las tuplas en una sola.
    all_metric_names = (
        GENERAL_COUNT_METRICS
        + STORY_COUNT_METRICS
        + REEL_ONLY_METRICS
        + REEL_ONLY_SERIES
        + ("audience",)  # Tupla de un solo elemento: la coma final es obligatoria.
    )
    check_keys(data, path, frozenset({"collected_at"}), frozenset(all_metric_names))

    # Diccionario {nombre de métrica: valor validado}. Es una "comprensión
    # de diccionario": la forma corta de crear un dict con un bucle.
    counts = {
        name: optional_count(data, name, path)
        for name in GENERAL_COUNT_METRICS + STORY_COUNT_METRICS
    }
    avg_watch_time = optional_number(data, "avg_watch_time_seconds", path)

    # Series temporales del reel. Cada punto tiene "second" y un valor:
    #   retention_curve: {"second": 5, "percent": 62}  -> RetentionPoint
    #   like_moments:    {"second": 12, "likes": 5}    -> LikeMoment
    retention_curve = _parse_timeline(
        data, "retention_curve", path, "percent", require_number, RetentionPoint
    )
    like_moments = _parse_timeline(data, "like_moments", path, "likes", require_count, LikeMoment)

    # Audiencia: opcional y válida en cualquier formato.
    audience = None
    if data.get("audience") is not None:
        audience = _parse_audience(data["audience"], join_path(path, "audience"))

    # Reglas por formato. Un valor null en un formato que no le
    # corresponde se acepta (significa "no aplica"); un dato real, no.
    #
    # 1) Métricas numéricas: se consultan en la tabla METRIC_FORMATS.
    #    {**counts, "x": y} crea un diccionario nuevo con todo lo de
    #    counts más la clave "x".
    numeric_values = {**counts, "avg_watch_time_seconds": avg_watch_time}
    # .items() recorre el diccionario dando a la vez clave y valor.
    for name, value in numeric_values.items():
        if value is not None and post_format not in METRIC_FORMATS[name]:
            raise ValidationError(
                f"{path}.{name}: {_applies_to(METRIC_FORMATS[name])} (formato: '{post_format}')"
            )

    # 2) Series temporales: solo reels.
    if post_format != "reel":
        for name, value in (("retention_curve", retention_curve), ("like_moments", like_moments)):
            if value is not None:
                raise ValidationError(
                    f"{path}.{name}: solo aplica a reels (formato: '{post_format}')"
                )

    return PostMetrics(
        collected_at=require_aware_datetime(data, "collected_at", path),
        avg_watch_time_seconds=avg_watch_time,
        retention_curve=retention_curve,
        like_moments=like_moments,
        audience=audience,
        # **counts "desempaqueta" el diccionario: es lo mismo que escribir
        # reach=counts["reach"], views=counts["views"], ... para cada métrica.
        **counts,
    )


def _applies_to(formats: frozenset[str]) -> str:
    """Describe en español en qué formatos aplica una métrica.

    _applies_to({"reel"})                      -> "solo aplica a reels"
    _applies_to({"image", "carousel", "reel"}) -> "solo aplica a carruseles, imágenes y reels"
    """
    # Nombres en español, ordenados alfabéticamente para que el mensaje
    # sea siempre el mismo.
    names = sorted(FORMAT_NAMES_ES[post_format] for post_format in formats)
    if len(names) == 1:
        return f"solo aplica a {names[0]}"
    # names[:-1] son todos menos el último; names[-1] es el último.
    return f"solo aplica a {', '.join(names[:-1])} y {names[-1]}"


def _parse_timeline(
    data: dict,
    key: str,
    path: str,
    value_key: str,
    read_value: Callable[[dict, str, str], Any],
    build: Callable[..., Any],
) -> tuple[Any, ...] | None:
    """Lee una serie temporal: una lista de puntos ordenados por segundo.

    Sirve para la curva de retención y para los momentos de like, que
    tienen la misma forma y solo cambian en el nombre de su valor.

    key:        nombre del campo, p. ej. "retention_curve".
    value_key:  nombre del valor de cada punto, p. ej. "percent".
    read_value: función que valida ese valor (require_number o require_count).
    build:      clase que se construye con cada punto (RetentionPoint o LikeMoment).

    Devuelve None si el campo no viene o es null (dato no disponible).
    """
    value = data.get(key)
    if value is None:
        return None

    field = join_path(path, key)
    if not isinstance(value, list):
        raise ValidationError(f"{field}: se esperaba una lista de puntos")
    # Una lista vacía es ambigua: ¿no hubo datos o se olvidó llenarla?
    # Para "no hay datos" se usa null, que es explícito.
    if not value:
        raise ValidationError(f"{field}: la lista está vacía; usa null si no hay datos")

    points = []
    previous_second = None  # Segundo del punto anterior; None en el primero.
    for i, item in enumerate(value):
        item_path = f"{field}[{i}]"
        # Cada punto tiene exactamente dos campos: "second" y su valor.
        check_keys(item, item_path, frozenset({"second", value_key}))
        second = require_number(item, "second", item_path)
        # Los segundos deben ir en orden estrictamente creciente: dos
        # puntos en el mismo segundo, o uno que retrocede, son un error.
        if previous_second is not None and second <= previous_second:
            raise ValidationError(
                f"{item_path}.second: los segundos deben ir en orden creciente "
                f"({second} después de {previous_second})"
            )
        # build(second, valor) construye el punto, p. ej. RetentionPoint(5.0, 62.0).
        points.append(build(second, read_value(item, value_key, item_path)))
        previous_second = second

    return tuple(points)


def _parse_audience(data: Any, path: str) -> Audience:
    """Lee la audiencia alcanzada: proporciones por género y por país."""
    # Ambos campos son opcionales, pero no pueden faltar los dos.
    check_keys(data, path, frozenset(), frozenset({"gender", "country"}))
    if not data:
        raise ValidationError(f"{path}: debe incluir gender o country; usa null si no hay datos")

    return Audience(
        # Las etiquetas de género se guardan tal como las da la plataforma.
        gender=_parse_shares(data, "gender", path, label_pattern=None),
        # Los países deben ser códigos ISO de dos letras mayúsculas.
        country=_parse_shares(data, "country", path, label_pattern=_COUNTRY_CODE),
    )


def _parse_shares(
    data: dict, key: str, path: str, label_pattern: re.Pattern[str] | None
) -> tuple[AudienceShare, ...]:
    """Lee un objeto {etiqueta: proporción}, p. ej. {"MX": 0.71, "AR": 0.08}.

    label_pattern: patrón que deben cumplir las etiquetas (o None si
    cualquier texto no vacío es válido).
    """
    if key not in data:
        return ()

    field = join_path(path, key)
    value = data[key]
    if not isinstance(value, dict):
        raise ValidationError(f"{field}: se esperaba un objeto {{etiqueta: proporción}}")
    if not value:
        raise ValidationError(f"{field}: el objeto está vacío; omítelo si no hay datos")

    shares = []
    # En un objeto JSON las claves siempre son texto, así que `label` es str.
    for label, share in value.items():
        if not label.strip():
            raise ValidationError(f"{field}: hay una etiqueta vacía")
        if label_pattern is not None and not label_pattern.fullmatch(label):
            raise ValidationError(
                f"{field}: '{label}' no es un código de país ISO de dos letras "
                "mayúsculas (p. ej. 'MX')"
            )
        # La proporción debe ser un número entre 0 y 1. La comparación
        # encadenada `0 <= share <= 1` significa "0 <= share y share <= 1".
        if isinstance(share, bool) or not isinstance(share, (int, float)) or not 0 <= share <= 1:
            raise ValidationError(
                # !r muestra el valor "tal cual", p. ej. 'alto' con comillas o True.
                f"{field}.{label}: la proporción debe ser un número entre 0 y 1 ({share!r})"
            )
        shares.append(AudienceShare(label=label, share=float(share)))

    # sum() suma todas las proporciones. Puede ser menor que 1 (solo se
    # muestran las categorías principales), pero no mayor.
    total = sum(item.share for item in shares)
    if total > 1 + _SHARE_TOLERANCE:
        raise ValidationError(
            # :.3f muestra el número con 3 decimales, p. ej. 1.200.
            f"{field}: las proporciones suman {total:.3f}; no pueden superar 1"
        )
    return tuple(shares)
