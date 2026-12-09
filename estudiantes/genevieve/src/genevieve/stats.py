"""Estadísticas descriptivas de las métricas de publicaciones.

Qué hace este módulo:
    Resume cada métrica numérica (alcance, likes, guardados...) con:
    cuántos datos hay (n), cuántos faltan, media, mediana, mínimo y
    máximo. De forma global y separando por formato.

Qué NO hace, a propósito:
    - No explica POR QUÉ una publicación tuvo más alcance que otra.
    - No predice qué funcionará mejor.
    - No compara grupos ni decide si una diferencia es importante.
    Eso es la Fase 4, y siempre teniendo en cuenta el tamaño de la
    muestra: con pocas publicaciones, cualquier diferencia puede
    deberse al azar.

Reglas de los datos faltantes:
    1. Un faltante (None) NUNCA se cuenta como 0. Se excluye del cálculo
       y se informa en `missing`.
    2. Un 0 real (medido) SÍ se cuenta.
    3. Una métrica solo se cuenta en los formatos donde tiene sentido,
       según la tabla METRIC_FORMATS de posts.py. Por ejemplo: el tiempo
       de reproducción solo en reels, las métricas story_* solo en
       historias, y follows, comments y saves en todo menos historias.
       Que una historia no tenga guardados no es un "faltante":
       simplemente no aplica.
    4. Una publicación sin métricas (metrics = None) cuenta como faltante
       en todas las métricas que le aplican.

Cómo está organizado este archivo:
    1. Constantes: en qué formatos aplica cada métrica.
    2. Modelo: MetricSummary.
    3. API pública: summarize_metric(), summarize_values(), summarize_all(),
       summarize_by_format(), count_by_format() y describe().
"""
# Nota: la sección "1. Constantes" ya no define en qué formato aplica
# cada métrica; esa tabla vive en posts.py (METRIC_FORMATS) para que la
# validación y las estadísticas usen exactamente las mismas reglas.

# Permite escribir anotaciones como `float | None` sin evaluarlas al cargar.
from __future__ import annotations

# statistics: módulo de la biblioteca estándar de Python con funciones
# de estadística básica (media, mediana...). No hace falta instalar nada.
import statistics

# dataclass: genera constructor, comparación y representación en texto.
from dataclasses import dataclass

# Del modelo de publicaciones usamos la clase Post, las listas de
# métricas y la tabla METRIC_FORMATS (en qué formatos aplica cada una).
from genevieve.posts import (
    GENERAL_COUNT_METRICS,
    METRIC_FORMATS,
    POST_FORMATS,
    REEL_ONLY_METRICS,
    STORY_COUNT_METRICS,
    Post,
)

# --- 1. Constantes ----------------------------------------------------------

# Orden fijo de los formatos en los informes. sorted() ordena
# alfabéticamente: ("carousel", "image", "reel", "story").
FORMAT_ORDER = tuple(sorted(POST_FORMATS))

# Las métricas en el orden en que aparecerán en los informes.
METRIC_NAMES = GENERAL_COUNT_METRICS + REEL_ONLY_METRICS + STORY_COUNT_METRICS


# --- 2. Modelo --------------------------------------------------------------


@dataclass(frozen=True)
class MetricSummary:
    """Resumen descriptivo de una métrica en un grupo de publicaciones.

    Si no hay ningún dato disponible (available == 0), las estadísticas
    son None: "sin datos", nunca 0.
    """

    metric: str  # Nombre de la métrica, p. ej. "reach".
    available: int  # n: publicaciones con dato (incluye ceros reales).
    missing: int  # Publicaciones donde aplica la métrica pero no hay dato.
    mean: float | None  # Media: suma / n. Sensible a valores extremos.
    median: float | None  # Mediana: el valor central. Resiste valores extremos.
    minimum: float | None
    maximum: float | None


# --- 3. API pública ---------------------------------------------------------


def summarize_metric(posts: tuple[Post, ...], metric: str) -> MetricSummary:
    """Calcula el resumen de UNA métrica en un grupo de publicaciones.

    posts:  publicaciones ya validadas (p. ej. el resultado de load_posts).
    metric: nombre de una métrica numérica, p. ej. "likes".
    """
    # Si piden una métrica que no existe, es un error de programación:
    # lo avisamos en vez de devolver un resumen vacío engañoso.
    if metric not in METRIC_FORMATS:
        raise ValueError(f"métrica desconocida: '{metric}'")

    values = []  # Valores disponibles (incluidos los ceros reales).
    missing = 0  # Cuántas publicaciones no tienen el dato.

    for post in posts:
        # Regla 3: si la métrica no aplica a este formato, la publicación
        # no cuenta ni como dato ni como faltante.
        if post.format not in METRIC_FORMATS[metric]:
            continue

        # Regla 4: sin métricas, falta el dato.
        if post.metrics is None:
            missing += 1
            continue

        # getattr(objeto, "nombre") lee un atributo cuyo nombre está en
        # una variable: getattr(m, "likes") es lo mismo que m.likes.
        value = getattr(post.metrics, metric)

        # Regla 1: None es faltante, no cero.
        if value is None:
            missing += 1
        else:
            # Regla 2: los ceros reales llegan aquí y sí se cuentan.
            values.append(value)

    return summarize_values(metric, values, missing)


def summarize_values(name: str, values: list[float], missing: int) -> MetricSummary:
    """Calcula el resumen de una lista de valores ya filtrados.

    name:    nombre de lo que se resume (una métrica o una tasa).
    values:  solo valores disponibles: los faltantes ya se quitaron.
    missing: cuántos faltantes se quitaron, para informarlo.

    La usan summarize_metric() y analysis.py (para las tasas por alcance).
    """
    # Sin datos: todas las estadísticas son None.
    if not values:
        return MetricSummary(name, 0, missing, None, None, None, None)

    return MetricSummary(
        metric=name,
        available=len(values),
        missing=missing,
        # statistics.mean() suma y divide entre n.
        mean=statistics.mean(values),
        # statistics.median() ordena los valores y toma el central. Si n es
        # par, devuelve el promedio de los dos centrales.
        median=statistics.median(values),
        minimum=min(values),
        maximum=max(values),
    )


def summarize_all(posts: tuple[Post, ...]) -> tuple[MetricSummary, ...]:
    """Resume todas las métricas que aplican a alguna de las publicaciones.

    Una métrica que no aplica a ningún formato presente (p. ej. story_exits
    cuando no hay historias) se omite, porque su resumen no diría nada.
    """
    # Conjunto de formatos presentes en el grupo, p. ej. {"reel", "image"}.
    formats_present = {post.format for post in posts}
    return tuple(
        summarize_metric(posts, metric)
        for metric in METRIC_NAMES
        # `a & b` es la intersección de conjuntos: los formatos que están
        # en ambos. Si está vacía, la métrica no aplica a ninguno.
        if METRIC_FORMATS[metric] & formats_present
    )


def summarize_by_format(posts: tuple[Post, ...]) -> dict[str, tuple[MetricSummary, ...]]:
    """Resume las métricas por separado para cada formato presente.

    Devuelve {formato: resúmenes}, en el orden de FORMAT_ORDER. Los
    formatos sin publicaciones no aparecen.
    """
    result = {}
    for post_format in FORMAT_ORDER:
        # Filtramos las publicaciones de este formato.
        group = tuple(post for post in posts if post.format == post_format)
        if group:
            result[post_format] = summarize_all(group)
    return result


def count_by_format(posts: tuple[Post, ...]) -> dict[str, int]:
    """Cuenta cuántas publicaciones hay de cada formato (incluye los que tienen 0)."""
    # Se incluyen todos los formatos, aunque tengan 0 publicaciones: un 0
    # aquí es un dato real ("no publicó historias"), no un faltante.
    return {
        post_format: sum(1 for post in posts if post.format == post_format)
        for post_format in FORMAT_ORDER
    }


def describe(summary: MetricSummary) -> str:
    """Convierte un resumen en una línea de texto legible.

    Ejemplo: "reach: n=11, faltantes=1, media=775.45, mediana=640, mín=180, máx=2300"
    Los cálculos no se redondean; solo se redondea aquí, al mostrarlos.
    """
    head = f"{summary.metric}: n={summary.available}, faltantes={summary.missing}"
    if summary.available == 0:
        return f"{head}, sin datos"
    # :.2f muestra 2 decimales; :g quita los decimales sobrantes (640.0 -> 640).
    return (
        f"{head}, media={summary.mean:.2f}, mediana={summary.median:g}, "
        f"mín={summary.minimum:g}, máx={summary.maximum:g}"
    )
