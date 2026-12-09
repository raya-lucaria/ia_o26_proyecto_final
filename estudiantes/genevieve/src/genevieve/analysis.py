"""Análisis descriptivo: relacionar el contenido publicado con su desempeño.

Principio central: ASOCIACIÓN NO ES CAUSALIDAD.
    Si un grupo de publicaciones tuvo más alcance que otro, este módulo
    lo describe, pero no afirma que esa característica CAUSE más
    alcance. Puede haber otras diferencias (colaboración, día, proyecto)
    o simple azar, sobre todo con pocas publicaciones.

Cada resultado debe ser TRAZABLE: decir qué publicaciones se usaron y
cuáles se excluyeron, con su razón. Así una recomendación futura podrá
señalar exactamente en qué datos se basa.

Contenido:
    1. Comparabilidad: solo se comparan publicaciones medidas con una
       "edad" parecida (días entre publicación y medición).
    2. Tasas por alcance: likes, guardados, etc. por cada persona
       alcanzada, para comparar publicaciones con distinto alcance.
    3. Comparaciones por grupo: una métrica o tasa, separada por una
       característica del contenido (formato, proyecto, tag,
       colaboración, día de la semana o franja horaria), con las
       publicaciones usadas, las excluidas y advertencias.

Cómo está organizado este archivo:
    1. Constantes: ventanas de medición, tasas, zona horaria y grupos.
    2. Modelo: Exclusion, ComparabilityResult, GroupSummary y GroupComparison.
    3. Comparabilidad: measurement_age_days() y filter_comparable().
    4. Tasas: rate_applies() y compute_rate().
    5. Agrupadores: a qué grupo pertenece cada publicación.
    6. Comparación por grupos: compare_groups() y sus advertencias.
    7. Informe en texto: describe_comparison().
"""

# Permite escribir anotaciones como `float | None` sin evaluarlas al cargar.
from __future__ import annotations

# dataclass: genera constructor, comparación y representación en texto.
from dataclasses import dataclass

# datetime: fecha y hora. timedelta: una duración. timezone: una zona
# horaria fija (p. ej. -06:00).
from datetime import datetime, timedelta, timezone

# Callable: algo que se puede llamar, como una función.
from typing import Callable

# Del modelo de publicaciones usamos:
#   FORMAT_NAMES_ES: nombres de formatos en español, para los mensajes.
#   METRIC_FORMATS:  en qué formatos aplica cada métrica.
#   Post:            la clase de publicación.
from genevieve.posts import FORMAT_NAMES_ES, METRIC_FORMATS, Post

# De las estadísticas reutilizamos el resumen (n, media, mediana...).
from genevieve.stats import MetricSummary, summarize_values

# Días de la semana en español, compartidos con artist.py (ver vocabulary.py).
from genevieve.vocabulary import WEEKDAYS_ES

# --- 1. Constantes ----------------------------------------------------------

# Ventana de medición por formato: (mínimo, máximo) de días entre la
# publicación y la medición. Solo se comparan publicaciones medidas
# dentro de su ventana. Los extremos se incluyen (6 y 8 días son válidos).
#
# Valores por defecto aprobados por la artista el 27 de octubre de 2026:
#   - Imagen, carrusel y reel: entre 6 y 8 días (alrededor de una semana).
#   - Historia: entre 0.5 y 2 días, porque las historias duran 24 horas.
MEASUREMENT_WINDOWS_DAYS: dict[str, tuple[float, float]] = {
    "image": (6, 8),
    "carousel": (6, 8),
    "reel": (6, 8),
    "story": (0.5, 2),
}

# Segundos que tiene un día: 24 horas x 60 minutos x 60 segundos.
_SECONDS_PER_DAY = 24 * 60 * 60

# Tasas por alcance: {nombre de la tasa: métrica del numerador}.
# Todas se calculan como numerador / reach.
# No hay una tasa compuesta de "engagement" a propósito: cada plataforma
# la define distinto y mezclar métricas ocultaría qué está pasando.
RATES: dict[str, str] = {
    "like_rate": "likes",
    "comment_rate": "comments",
    "share_rate": "shares",
    "save_rate": "saves",
    "follow_rate": "follows",
}

# Zona horaria en la que se interpretan el día y la hora de publicación:
# Ciudad de México, -06:00 todo el año (sin horario de verano desde 2022).
# Una publicación hecha desde otro lugar se convierte a esta hora, para
# que "lunes por la noche" signifique lo mismo en todas.
ANALYSIS_TIMEZONE = timezone(timedelta(hours=-6))

# Días de la semana en español (WEEKDAYS_ES) se importan de
# vocabulary.py al inicio del archivo.

# Franjas horarias: (nombre, hora de inicio incluida, hora de fin excluida).
# Valores por defecto aprobados por la artista el 27 de octubre de 2026.
TIME_BANDS = (
    ("madrugada", 0, 6),
    ("mañana", 6, 12),
    ("tarde", 12, 18),
    ("noche", 18, 24),
)

# Mínimo de publicaciones con dato por grupo para interpretar un grupo.
# No es un número "correcto": es una convención. Con menos de 3, la
# mediana es prácticamente un dato suelto. Los grupos por debajo se
# muestran igualmente, pero marcados como "no interpretar".
DEFAULT_MIN_GROUP_SIZE = 3

# Características que se revisan como posibles variables de confusión:
# si los grupos comparados también se separan por una de ellas, la
# diferencia observada podría deberse a esa otra característica.
CONFOUNDER_ATTRIBUTES = ("format", "collaboration", "project")

# Nombres en español de las características, para los mensajes.
ATTRIBUTE_NAMES_ES = {
    "format": "formato",
    "project": "proyecto",
    "tag": "tag",
    "collaboration": "colaboración",
    "weekday": "día de la semana",
    "time_band": "franja horaria",
}

# Aviso que acompaña a toda comparación.
CAUSALITY_NOTE = (
    "Descriptivo: muestra asociación, no causalidad. Las diferencias "
    "pueden deberse a otras características o al azar."
)


# --- 2. Modelo --------------------------------------------------------------


@dataclass(frozen=True)
class Exclusion:
    """Una publicación que se dejó fuera de un análisis, y por qué."""

    post_id: str  # p. ej. "POST-009".
    reason: str  # p. ej. "medida a 1.0 días; para reels se esperaban entre 6 y 8 días".


@dataclass(frozen=True)
class ComparabilityResult:
    """Resultado de separar publicaciones comparables de las que no lo son.

    Toda publicación de la entrada termina en exactamente una de las dos
    listas: nada se pierde en silencio.
    """

    included: tuple[Post, ...]  # Publicaciones que se pueden comparar.
    excluded: tuple[Exclusion, ...]  # Las demás, cada una con su razón.


@dataclass(frozen=True)
class GroupSummary:
    """Resumen de una métrica o tasa dentro de un grupo, con trazabilidad."""

    group: str  # Nombre del grupo, p. ej. "reel" o "noche".
    summary: MetricSummary  # n, faltantes, media, mediana, mín, máx.
    post_ids: tuple[str, ...]  # Publicaciones cuyo valor se usó.
    missing_post_ids: tuple[str, ...]  # Publicaciones del grupo sin el dato.
    below_minimum: bool  # True si n es menor que el mínimo: no interpretar.


@dataclass(frozen=True)
class GroupComparison:
    """Comparación descriptiva de una métrica o tasa entre grupos.

    Contiene todo lo necesario para justificar (o cuestionar) cualquier
    afirmación basada en ella: qué se usó, qué se excluyó y por qué, y
    qué advertencias hay.
    """

    attribute: str  # Característica usada para agrupar, p. ej. "format".
    measure: str  # Métrica o tasa comparada, p. ej. "like_rate".
    groups: tuple[GroupSummary, ...]  # Un resumen por grupo.
    excluded: tuple[Exclusion, ...]  # Publicaciones fuera del análisis, con su razón.
    warnings: tuple[str, ...]  # Advertencias de muestra y de confusión.
    min_group_size: int  # Mínimo usado para marcar grupos como "no interpretar".
    note: str = CAUSALITY_NOTE  # Recordatorio: asociación, no causalidad.


# --- 3. Comparabilidad ------------------------------------------------------


def measurement_age_days(post: Post) -> float | None:
    """Días transcurridos entre la publicación y la medición de sus métricas.

    Devuelve None si la publicación no tiene métricas.
    Ejemplo: publicada el 20 a las 19:00 y medida el 27 a las 19:00 -> 7.0.
    """
    if post.metrics is None:
        return None
    # Restar dos fechas da un timedelta (una duración). Como ambas fechas
    # tienen zona horaria, Python tiene en cuenta la diferencia de zonas:
    # las 18:00 en -06:00 y las 00:00 del día siguiente en UTC son el
    # mismo instante, y su diferencia es 0.
    elapsed = post.metrics.collected_at - post.published_at
    # total_seconds() convierte la duración en segundos; dividimos entre
    # los segundos de un día para obtener días con decimales (6.5 = 6 días y medio).
    return elapsed.total_seconds() / _SECONDS_PER_DAY


def filter_comparable(
    posts: tuple[Post, ...],
    windows: dict[str, tuple[float, float]] = MEASUREMENT_WINDOWS_DAYS,
) -> ComparabilityResult:
    """Separa las publicaciones comparables de las que no lo son.

    Una publicación es comparable si tiene métricas y se midió dentro de
    la ventana de su formato. Las demás se excluyen con una razón escrita.

    windows: ventanas de medición por formato. Por defecto,
    MEASUREMENT_WINDOWS_DAYS; se puede pasar otra para probar otros criterios.
    El orden de las publicaciones se conserva en ambas listas.
    """
    included = []
    excluded = []

    for post in posts:
        # Una ventana que falta es un error de configuración: avisamos en
        # vez de excluir todas las publicaciones de ese formato sin explicar.
        if post.format not in windows:
            raise ValueError(f"no hay ventana de medición para el formato '{post.format}'")

        age = measurement_age_days(post)
        if age is None:
            excluded.append(Exclusion(post.id, "sin métricas"))
            continue

        # Desempaquetado de tupla: (6, 8) -> low = 6, high = 8.
        low, high = windows[post.format]
        # Comparación encadenada: equivale a `low <= age and age <= high`.
        if low <= age <= high:
            included.append(post)
        else:
            excluded.append(
                Exclusion(
                    post.id,
                    # :.1f muestra 1 decimal; :g quita decimales sobrantes (6.0 -> 6).
                    f"medida a {age:.1f} días; para {FORMAT_NAMES_ES[post.format]} "
                    f"se esperaban entre {low:g} y {high:g} días",
                )
            )

    return ComparabilityResult(included=tuple(included), excluded=tuple(excluded))


# --- 4. Tasas por alcance ---------------------------------------------------


def rate_applies(rate_name: str, post_format: str) -> bool:
    """¿Tiene sentido esta tasa en este formato?

    Una tasa aplica si aplican tanto su numerador como el alcance.
    Ejemplo: save_rate no aplica a historias, porque saves no aplica.
    """
    if rate_name not in RATES:
        raise ValueError(f"tasa desconocida: '{rate_name}'")
    numerator = RATES[rate_name]
    return post_format in METRIC_FORMATS[numerator] and post_format in METRIC_FORMATS["reach"]


def compute_rate(post: Post, rate_name: str) -> float | None:
    """Calcula numerador / alcance para una publicación.

    Devuelve None ("no disponible", nunca 0) si:
      - la tasa no aplica al formato de la publicación,
      - la publicación no tiene métricas,
      - falta el numerador o el alcance,
      - el alcance es 0 (dividir entre 0 no tiene sentido).

    Un numerador 0 con alcance mayor que 0 SÍ da 0.0: es un cero real.
    Para distinguir "no aplica" de "falta el dato", usa rate_applies().
    """
    if not rate_applies(rate_name, post.format) or post.metrics is None:
        return None

    # getattr(objeto, "likes") equivale a objeto.likes.
    numerator = getattr(post.metrics, RATES[rate_name])
    reach = post.metrics.reach

    if numerator is None or reach is None or reach == 0:
        return None
    return numerator / reach


# --- 5. Agrupadores ---------------------------------------------------------
# Cada agrupador recibe una publicación y devuelve la tupla de grupos a
# los que pertenece. Casi siempre es un solo grupo; con los tags puede
# ser varios, porque una publicación puede tener varios tags.


def local_published_at(post: Post) -> datetime:
    """Fecha y hora de publicación convertidas a ANALYSIS_TIMEZONE.

    astimezone() cambia la zona horaria sin cambiar el instante:
    las 02:00 UTC se convierten en las 20:00 del día anterior en -06:00.
    """
    return post.published_at.astimezone(ANALYSIS_TIMEZONE)


def _group_by_format(post: Post) -> tuple[str, ...]:
    return (post.format,)


def _group_by_project(post: Post) -> tuple[str, ...]:
    # `a or b` devuelve a si tiene valor y b si a es None.
    return (post.project_id or "sin proyecto",)


def _group_by_tag(post: Post) -> tuple[str, ...]:
    # Una tupla vacía es "falsa", así que sin tags se usa ("sin tags",).
    return post.tags or ("sin tags",)


def _group_by_collaboration(post: Post) -> tuple[str, ...]:
    return ("colaboración" if post.is_collaboration else "sin colaboración",)


def _group_by_weekday(post: Post) -> tuple[str, ...]:
    return (WEEKDAYS_ES[local_published_at(post).weekday()],)


def _group_by_time_band(post: Post) -> tuple[str, ...]:
    hour = local_published_at(post).hour  # 0 a 23
    for name, start, end in TIME_BANDS:
        if start <= hour < end:
            return (name,)
    # No debería ocurrir: las franjas cubren de 0 a 24.
    raise ValueError(f"hora fuera de las franjas: {hour}")


# {característica: función que devuelve los grupos de una publicación}.
GROUPERS: dict[str, Callable[[Post], tuple[str, ...]]] = {
    "format": _group_by_format,
    "project": _group_by_project,
    "tag": _group_by_tag,
    "collaboration": _group_by_collaboration,
    "weekday": _group_by_weekday,
    "time_band": _group_by_time_band,
}

# Orden natural de los grupos cuando el alfabético no tiene sentido.
# El resto de las características se ordenan alfabéticamente.
# Nota: los grupos NUNCA se ordenan por su valor, para no sugerir un
# "ganador" que con pocos datos podría ser casualidad.
_GROUP_ORDER: dict[str, tuple[str, ...]] = {
    "weekday": WEEKDAYS_ES,
    "time_band": tuple(name for name, _, _ in TIME_BANDS),
}


# --- 6. Comparación por grupos ----------------------------------------------


def _measure_value(post: Post, measure: str) -> tuple[bool, float | None]:
    """Devuelve (¿aplica?, valor) de una métrica o tasa para una publicación.

    ¿aplica? es False si la medida no tiene sentido en ese formato (p. ej.
    save_rate en una historia). Si aplica, el valor puede ser None (faltante).
    """
    if measure in RATES:
        if not rate_applies(measure, post.format):
            return False, None
        return True, compute_rate(post, measure)

    # Si no es una tasa, es una métrica numérica.
    if post.format not in METRIC_FORMATS[measure]:
        return False, None
    if post.metrics is None:
        return True, None
    return True, getattr(post.metrics, measure)


def compare_groups(
    posts: tuple[Post, ...],
    attribute: str,
    measure: str,
    windows: dict[str, tuple[float, float]] = MEASUREMENT_WINDOWS_DAYS,
    min_group_size: int = DEFAULT_MIN_GROUP_SIZE,
) -> GroupComparison:
    """Compara una métrica o tasa entre los grupos de una característica.

    posts:          publicaciones ya validadas.
    attribute:      característica para agrupar (una clave de GROUPERS).
    measure:        métrica (clave de METRIC_FORMATS) o tasa (clave de RATES).
    windows:        ventanas de medición para decidir qué es comparable.
    min_group_size: mínimo de datos por grupo para interpretarlo.

    Pasos:
      1. Quitar las publicaciones no comparables (filter_comparable).
      2. Quitar aquellas donde la medida no aplica (p. ej. save_rate en historias).
      3. Repartir el resto en grupos y resumir cada grupo.
      4. Añadir advertencias de muestra pequeña y de posible confusión.
    """
    # Validamos los parámetros antes de empezar, con mensajes claros.
    if attribute not in GROUPERS:
        raise ValueError(f"característica desconocida: '{attribute}'")
    if measure not in RATES and measure not in METRIC_FORMATS:
        raise ValueError(f"métrica o tasa desconocida: '{measure}'")

    # Paso 1: comparabilidad.
    comparability = filter_comparable(posts, windows)
    excluded = list(comparability.excluded)

    # Paso 2 y 3: repartir en grupos. Para cada grupo guardamos
    # las publicaciones con dato (y su valor) y las que no tienen dato.
    #   values_by_group:  {"reel": [0.09, 0.10], ...}
    #   ids_by_group:     {"reel": ["POST-003", "POST-007"], ...}
    #   missing_by_group: {"reel": ["POST-0xx"], ...}
    values_by_group: dict[str, list[float]] = {}
    ids_by_group: dict[str, list[str]] = {}
    missing_by_group: dict[str, list[str]] = {}
    # Publicaciones con dato, para revisar después las variables de confusión.
    used_posts: list[Post] = []

    grouper = GROUPERS[attribute]
    for post in comparability.included:
        applies, value = _measure_value(post, measure)
        if not applies:
            excluded.append(Exclusion(post.id, f"{measure} no aplica a {FORMAT_NAMES_ES[post.format]}"))
            continue
        if value is not None:
            used_posts.append(post)
        for group in grouper(post):
            # setdefault(clave, []) devuelve la lista del grupo, creándola
            # vacía la primera vez que aparece ese grupo.
            if value is None:
                missing_by_group.setdefault(group, []).append(post.id)
            else:
                values_by_group.setdefault(group, []).append(value)
                ids_by_group.setdefault(group, []).append(post.id)

    # Todos los grupos que aparecieron (con o sin datos), en orden.
    # El operador | une dos conjuntos.
    group_names = _ordered_groups(attribute, set(values_by_group) | set(missing_by_group))

    groups = []
    for group in group_names:
        values = values_by_group.get(group, [])
        missing_ids = missing_by_group.get(group, [])
        groups.append(
            GroupSummary(
                group=group,
                summary=summarize_values(measure, values, len(missing_ids)),
                post_ids=tuple(ids_by_group.get(group, [])),
                missing_post_ids=tuple(missing_ids),
                below_minimum=len(values) < min_group_size,
            )
        )

    # Paso 4: advertencias.
    warnings = _sample_warnings(groups, min_group_size)
    warnings += _confounder_warnings(attribute, groups, used_posts)
    if attribute == "tag":
        warnings += _overlap_warnings(used_posts)

    return GroupComparison(
        attribute=attribute,
        measure=measure,
        groups=tuple(groups),
        excluded=tuple(excluded),
        warnings=tuple(warnings),
        min_group_size=min_group_size,
    )


def _ordered_groups(attribute: str, names: set[str]) -> list[str]:
    """Ordena los nombres de grupo: orden natural si existe, si no alfabético."""
    if attribute in _GROUP_ORDER:
        # Recorremos el orden natural y nos quedamos con los que aparecieron.
        return [name for name in _GROUP_ORDER[attribute] if name in names]
    return sorted(names)


def _sample_warnings(groups: list[GroupSummary], min_group_size: int) -> list[str]:
    """Una advertencia por cada grupo con menos datos que el mínimo."""
    return [
        f"grupo '{g.group}': n={g.summary.available}, menor que el mínimo de "
        f"{min_group_size}; no interpretar"
        for g in groups
        if g.below_minimum
    ]


def _confounder_warnings(
    attribute: str, groups: list[GroupSummary], used_posts: list[Post]
) -> list[str]:
    """Avisa si los grupos también se separan por otra característica.

    Regla (deliberadamente sencilla): para cada característica de
    CONFOUNDER_ATTRIBUTES distinta de la comparada, si en CADA grupo con
    datos todas las publicaciones comparten un mismo valor, y ese valor
    no es el mismo en todos los grupos, entonces los grupos están
    "confundidos" con esa característica.

    Ejemplo: si todas las colaboraciones fueron reels y todas las demás
    fueron imágenes, comparar "colaboración" es lo mismo que comparar
    "formato": no se puede saber cuál de las dos explica la diferencia.
    """
    posts_by_id = {post.id: post for post in used_posts}
    groups_with_data = [g for g in groups if g.post_ids]
    if len(groups_with_data) < 2:
        return []  # Con un solo grupo no hay nada que comparar.

    warnings = []
    for other in CONFOUNDER_ATTRIBUTES:
        if other == attribute:
            continue
        other_grouper = GROUPERS[other]
        # {grupo: conjunto de valores de la otra característica en ese grupo}
        values_per_group = {
            g.group: {other_grouper(posts_by_id[pid])[0] for pid in g.post_ids}
            for g in groups_with_data
        }
        # all(...) es True si la condición se cumple para todos los grupos.
        every_group_homogeneous = all(len(v) == 1 for v in values_per_group.values())
        # set().union(*...) junta todos los conjuntos en uno.
        distinct_values = set().union(*values_per_group.values())
        if every_group_homogeneous and len(distinct_values) > 1:
            detail = "; ".join(
                f"{group} → {next(iter(values))}" for group, values in values_per_group.items()
            )
            warnings.append(
                f"los grupos también difieren en {ATTRIBUTE_NAMES_ES[other]} ({detail}); "
                "la diferencia observada podría deberse a eso"
            )
    return warnings


def _overlap_warnings(used_posts: list[Post]) -> list[str]:
    """Con tags, una publicación puede estar en varios grupos a la vez."""
    shared = [post.id for post in used_posts if len(post.tags) > 1]
    if not shared:
        return []
    return [
        "una publicación puede tener varios tags y contar en varios grupos "
        f"({', '.join(shared)}); los grupos no son independientes"
    ]


# --- 7. Informe en texto ----------------------------------------------------


def _format_value(value: float, is_rate: bool) -> str:
    """Muestra una tasa como porcentaje (0.1478 -> "14.8 %") y lo demás tal cual."""
    if is_rate:
        return f"{value * 100:.1f} %"
    # :g quita decimales sobrantes (640.0 -> 640); :.2f deja 2 decimales.
    return f"{value:g}" if float(value).is_integer() else f"{value:.2f}"


def describe_comparison(comparison: GroupComparison) -> str:
    """Convierte una comparación en un informe de texto legible.

    Incluye siempre: el aviso de causalidad, cada grupo con sus
    publicaciones, las exclusiones con su razón y las advertencias.
    """
    is_rate = comparison.measure in RATES
    attribute_es = ATTRIBUTE_NAMES_ES[comparison.attribute]
    lines = [f"{comparison.measure} por {attribute_es}", f"({comparison.note})"]

    for g in comparison.groups:
        s = g.summary
        head = f"  {g.group}: n={s.available}, faltantes={s.missing}"
        if s.available == 0:
            body = ", sin datos"
        else:
            body = (
                f", mediana={_format_value(s.median, is_rate)}, "
                f"media={_format_value(s.mean, is_rate)}, "
                f"mín={_format_value(s.minimum, is_rate)}, "
                f"máx={_format_value(s.maximum, is_rate)}"
            )
        ids = f"  [{', '.join(g.post_ids)}]" if g.post_ids else ""
        # También se nombran las publicaciones sin dato, para que el
        # número de faltantes sea rastreable.
        missing = f"  sin dato: [{', '.join(g.missing_post_ids)}]" if g.missing_post_ids else ""
        flag = "  ⚠ no interpretar" if g.below_minimum else ""
        lines.append(head + body + ids + missing + flag)

    if comparison.excluded:
        lines.append("Excluidas:")
        lines.extend(f"  {e.post_id}: {e.reason}" for e in comparison.excluded)

    if comparison.warnings:
        lines.append("Advertencias:")
        lines.extend(f"  - {w}" for w in comparison.warnings)

    # "\n".join(...) une las líneas con saltos de línea.
    return "\n".join(lines)
