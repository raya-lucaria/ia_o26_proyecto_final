"""Análisis dentro de cada publicación: retención, momentos de like y audiencia.

A diferencia de analysis.py, que COMPARA grupos de publicaciones, este
módulo describe lo que pasó DENTRO de una publicación concreta:
    - En qué momento de un reel la retención cae a un umbral (p. ej. 50 %).
    - En qué segundo de un reel se dieron más likes.
    - Qué países o géneros predominan en su audiencia alcanzada.

Decisiones importantes:
    - SIN INTERPOLACIÓN. Si la curva tiene 51 % en el segundo 5 y 33 % en
      el segundo 10, no sabemos en qué segundo exacto pasó por el 50 %.
      Suponer una línea recta entre los dos puntos sería inventar datos.
      Por eso se informa el INTERVALO: "entre los segundos 5 y 10".
    - La audiencia se describe por publicación. No se promedian audiencias
      de varias publicaciones: sin ponderar por alcance, el promedio sería
      engañoso.
    - Todo es descriptivo: no explica por qué la gente dejó de ver ni
      predice nada.

Cómo está organizado este archivo:
    1. Modelo: RetentionCrossing, LikePeak y AudienceSummary.
    2. Retención: retention_crossing().
    3. Momentos de like: like_peak().
    4. Audiencia: audience_summary().
    5. Informe en texto: describe_post_insights().
"""

# Permite escribir anotaciones como `float | None` sin evaluarlas al cargar.
from __future__ import annotations

# dataclass: genera constructor, comparación y representación en texto.
from dataclasses import dataclass

# Del modelo de publicaciones usamos la publicación y la proporción de audiencia.
from genevieve.posts import AudienceShare, Post

# Umbral de retención por defecto: el momento en que se pierde la mitad
# de la audiencia.
DEFAULT_RETENTION_THRESHOLD = 50.0

# Cuántas categorías de audiencia mostrar por defecto (p. ej. 3 países).
DEFAULT_AUDIENCE_TOP = 3

# Dimensiones de audiencia disponibles (campos de la clase Audience).
AUDIENCE_DIMENSIONS = ("country", "gender")


# --- 1. Modelo --------------------------------------------------------------


@dataclass(frozen=True)
class RetentionCrossing:
    """Cuándo la retención de un reel llega por primera vez a un umbral o menos.

    Tres casos posibles:
      1. Cruza entre dos puntos:   second_before y second_at tienen valor.
      2. Ya empieza por debajo:    second_before es None (no hay punto anterior).
      3. Nunca llega al umbral:    crossed es False y second_at es None;
                                   second_before es el último punto medido.
    Los porcentajes acompañan a cada segundo para poder citarlos.
    """

    post_id: str
    threshold: float  # Umbral usado, p. ej. 50.0.
    crossed: bool  # ¿Llegó al umbral o menos en algún punto medido?
    second_before: float | None  # Último segundo medido por ENCIMA del umbral antes de cruzar.
    percent_before: float | None
    second_at: float | None  # Primer segundo medido en el umbral o por DEBAJO.
    percent_at: float | None


@dataclass(frozen=True)
class LikePeak:
    """El momento (o momentos, si empatan) con más likes en un reel."""

    post_id: str
    likes: int  # Likes en el momento pico.
    seconds: tuple[float, ...]  # Segundo(s) del pico; varios si hay empate.
    total_listed: int  # Suma de likes de TODOS los momentos registrados.
    # Nota: total_listed puede ser distinto de metrics.likes, porque la
    # plataforma no tiene por qué registrar todos los likes por momento.


@dataclass(frozen=True)
class AudienceSummary:
    """Principales categorías de la audiencia de una publicación en una dimensión."""

    post_id: str
    dimension: str  # "country" o "gender".
    top: tuple[AudienceShare, ...]  # De mayor a menor proporción.
    unreported_share: float  # 1 - suma de TODAS las proporciones reportadas.
    # unreported_share es lo que la plataforma no desglosó (p. ej. países
    # pequeños). No se reparte ni se inventa: solo se informa.


# --- 2. Retención -----------------------------------------------------------


def retention_crossing(
    post: Post, threshold: float = DEFAULT_RETENTION_THRESHOLD
) -> RetentionCrossing | None:
    """Encuentra el primer momento en que la retención llega al umbral o menos.

    Devuelve None si la publicación no tiene curva de retención (no es un
    reel, no tiene métricas o la curva no está disponible).

    Si la curva sube después de cruzar (repeticiones del reel), se informa
    el PRIMER cruce: es cuando por primera vez se perdió esa parte de la
    audiencia.
    """
    # El umbral es un porcentaje: debe estar entre 0 (excluido) y 100.
    if not 0 < threshold <= 100:
        raise ValueError(f"el umbral debe estar entre 0 y 100: {threshold}")

    if post.metrics is None or post.metrics.retention_curve is None:
        return None

    previous = None  # Último punto visto por encima del umbral.
    for point in post.metrics.retention_curve:
        if point.percent <= threshold:
            # Primer punto en el umbral o por debajo: aquí termina la búsqueda.
            return RetentionCrossing(
                post_id=post.id,
                threshold=threshold,
                crossed=True,
                # Si el primer punto ya está por debajo, no hay punto anterior.
                second_before=previous.second if previous else None,
                percent_before=previous.percent if previous else None,
                second_at=point.second,
                percent_at=point.percent,
            )
        previous = point

    # El bucle terminó sin cruzar: la retención nunca llegó al umbral
    # dentro de lo medido. `previous` es el último punto de la curva.
    return RetentionCrossing(
        post_id=post.id,
        threshold=threshold,
        crossed=False,
        second_before=previous.second,
        percent_before=previous.percent,
        second_at=None,
        percent_at=None,
    )


# --- 3. Momentos de like ----------------------------------------------------


def like_peak(post: Post) -> LikePeak | None:
    """Encuentra el momento con más likes de un reel.

    Devuelve None si la publicación no tiene momentos de like.
    Si varios momentos empatan con el máximo, se informan todos.
    """
    if post.metrics is None or post.metrics.like_moments is None:
        return None

    moments = post.metrics.like_moments
    # max() con una expresión generadora: el mayor número de likes.
    top_likes = max(moment.likes for moment in moments)
    return LikePeak(
        post_id=post.id,
        likes=top_likes,
        # Todos los segundos que alcanzan el máximo (normalmente uno).
        seconds=tuple(m.second for m in moments if m.likes == top_likes),
        total_listed=sum(m.likes for m in moments),
    )


# --- 4. Audiencia -----------------------------------------------------------


def audience_summary(
    post: Post, dimension: str, top: int = DEFAULT_AUDIENCE_TOP
) -> AudienceSummary | None:
    """Principales categorías de la audiencia de una publicación.

    dimension: "country" o "gender".
    top:       cuántas categorías mostrar (las de mayor proporción).

    Devuelve None si la publicación no tiene audiencia o no tiene esa dimensión.
    """
    if dimension not in AUDIENCE_DIMENSIONS:
        raise ValueError(f"dimensión de audiencia desconocida: '{dimension}'")
    if post.metrics is None or post.metrics.audience is None:
        return None

    # getattr(audience, "country") equivale a audience.country.
    shares = getattr(post.metrics.audience, dimension)
    if not shares:
        return None

    # sorted(..., key=..., reverse=True) ordena de mayor a menor proporción.
    # key=lambda s: s.share indica "ordena usando el campo share".
    # (Aquí sí se ordena por valor: describe la composición de UNA
    # audiencia, no compara publicaciones entre sí.)
    ordered = sorted(shares, key=lambda s: s.share, reverse=True)
    return AudienceSummary(
        post_id=post.id,
        dimension=dimension,
        # ordered[:top] toma los primeros `top` elementos.
        top=tuple(ordered[:top]),
        # max(0.0, ...) evita mostrar -0.0000000001 por redondeo cuando la
        # suma es (casi) exactamente 1.
        unreported_share=max(0.0, 1 - sum(s.share for s in shares)),
    )


# --- 5. Informe en texto ----------------------------------------------------


def _describe_crossing(crossing: RetentionCrossing) -> str:
    """Una línea sobre la retención, sin inventar el segundo exacto del cruce."""
    t = f"{crossing.threshold:g} %"
    if not crossing.crossed:
        return (
            f"retención: no llega a {t} en lo medido "
            f"(último punto: {crossing.percent_before:g} % en el segundo {crossing.second_before:g})"
        )
    if crossing.second_before is None:
        return f"retención: ya está en {t} o menos desde el segundo {crossing.second_at:g} ({crossing.percent_at:g} %)"
    return (
        f"retención: llega a {t} o menos entre los segundos {crossing.second_before:g} y "
        f"{crossing.second_at:g} ({crossing.percent_before:g} % → {crossing.percent_at:g} %)"
    )


def _describe_peak(peak: LikePeak) -> str:
    seconds = ", ".join(f"{s:g}" for s in peak.seconds)
    return (
        f"pico de likes: segundo {seconds} ({peak.likes} de {peak.total_listed} "
        "likes registrados por momento)"
    )


def _describe_audience(summary: AudienceSummary) -> str:
    # Proporciones como porcentaje con 0 decimales: 0.68 -> "68 %".
    parts = ", ".join(f"{s.label} {s.share * 100:.0f} %" for s in summary.top)
    name = "países" if summary.dimension == "country" else "género"
    return f"audiencia ({name}): {parts}; sin desglosar {summary.unreported_share * 100:.0f} %"


def describe_post_insights(
    posts: tuple[Post, ...], threshold: float = DEFAULT_RETENTION_THRESHOLD
) -> str:
    """Informe de texto con la retención, los likes y la audiencia de cada publicación.

    Solo aparecen las publicaciones que tienen al menos uno de estos datos.
    Cada línea nombra su publicación, para que sea trazable.
    """
    lines = ["Detalle por publicación (descriptivo; no explica causas)"]
    for post in posts:
        details = []
        crossing = retention_crossing(post, threshold)
        if crossing is not None:
            details.append(_describe_crossing(crossing))
        peak = like_peak(post)
        if peak is not None:
            details.append(_describe_peak(peak))
        for dimension in AUDIENCE_DIMENSIONS:
            summary = audience_summary(post, dimension)
            if summary is not None:
                details.append(_describe_audience(summary))
        if details:
            lines.append(f"  {post.id} ({post.format}):")
            lines.extend(f"    - {d}" for d in details)
    return "\n".join(lines)
