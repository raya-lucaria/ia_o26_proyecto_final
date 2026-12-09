"""Generador base (sin LLM) de un calendario de contenido.

Qué es y para qué sirve:
    Un generador con reglas simples, explícitas y deterministas. Tiene dos
    funciones en la tesis:
      1. Producir un calendario útil sin depender de un LLM.
      2. Servir de LÍNEA BASE (baseline): en la Fase 7 se podrá comparar
         con las propuestas del LLM (cuántas se aprueban, editan o
         rechazan, y qué tan trazables son).

Reglas del generador:
    1. Fechas: empieza mañana; reparte `posts_per_week` publicaciones por
       semana durante `weeks` semanas, de forma espaciada, evitando los
       días que la artista prefiere no publicar.
    2. Formato:
       - Si hay evidencia suficiente para COMPARAR formatos (al menos dos
         grupos con n >= mínimo y sin advertencias de confusión), elige
         el formato con mayor mediana en la tasa indicada y cita la
         evidencia. Incertidumbre: "media" (nunca "baja": son pocos datos).
       - Si no, usa la preferencia de formato de la artista y lo dice.
         Incertidumbre: "alta". Si hay un dato descriptivo de ese formato,
         lo adjunta como contexto, aclarando que no es una comparación.
    3. Contenido: alterna los objetivos que tienen proyectos enlazados y
       usa materiales de esos proyectos que NO estén bloqueados por
       ningún límite y que sirvan para el formato.
    4. Toda recomendación generada pasa por review_recommendation(): el
       generador no se revisa a sí mismo; lo revisa el mismo validador
       que revisará al LLM.

Cómo está organizado este archivo:
    1. Constantes.
    2. Modelo: CalendarPlan.
    3. Generador: plan_calendar() y sus funciones auxiliares.
    4. Informe en texto: describe_calendar().
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# dataclass: genera constructor, comparación y representación en texto.
from dataclasses import dataclass

# date: fecha sin hora. timedelta: una duración (p. ej. 1 día).
from datetime import date, timedelta

# Comparar grupos de publicaciones y el tamaño mínimo de grupo (Fase 4).
from genevieve.analysis import DEFAULT_MIN_GROUP_SIZE, compare_groups

# El modelo de la artista: perfil, objetivos y materiales (Fase 2).
from genevieve.artist import ArtistProfile, Goal, Material

# Las decisiones de la artista, para mostrar el estado de cada propuesta.
from genevieve.decisions import Decision, current_status

# Una publicación con sus métricas (Fase 3).
from genevieve.posts import Post

# El contrato de recomendación y su revisión por los guardrails (Fase 5).
from genevieve.recommendations import (
    FORMAT_REQUIRED_MATERIAL_KINDS,
    EvidenceRef,
    GuardrailReport,
    Recommendation,
    review_recommendation,
)
# Días de la semana en español y la forma única de los tags.
from genevieve.vocabulary import WEEKDAYS_ES, normalize_tag

# --- 1. Constantes ----------------------------------------------------------

# Valores por defecto aprobados por la artista el 27 de octubre de 2026.
DEFAULT_WEEKS = 2
DEFAULT_POSTS_PER_WEEK = 3
DEFAULT_RATE = "save_rate"

# Formato si no hay evidencia suficiente ni preferencia de la artista.
FALLBACK_FORMAT = "image"

# Nombre en español de cada estado, solo para mostrarlo en el informe.
# El valor interno (p. ej. "proposed") no cambia.
STATUS_NAMES_ES = {
    "proposed": "propuesta",
    "approved": "aprobada",
    "edited": "editada",
    "rejected": "rechazada",
}


# --- 2. Modelo --------------------------------------------------------------


@dataclass(frozen=True)
class CalendarPlan:
    """Un calendario propuesto: recomendaciones, su revisión y notas.

    Todas las recomendaciones están en estado "propuesta": nada se publica
    y nada queda aprobado hasta que la artista decida.
    """

    recommendations: tuple[Recommendation, ...]
    # Revisión de cada recomendación, en el mismo orden.
    reports: tuple[GuardrailReport, ...]
    # Avisos sobre el calendario en conjunto (p. ej. "no hay días suficientes").
    notes: tuple[str, ...]

    @property
    def shown(self) -> tuple[Recommendation, ...]:
        """Recomendaciones que se pueden mostrar: las que no tienen bloqueos.

        zip() recorre dos tuplas a la vez, emparejando sus elementos.
        """
        return tuple(r for r, rep in zip(self.recommendations, self.reports) if rep.allowed)


# --- 3. Generador -----------------------------------------------------------


def plan_calendar(
    profile: ArtistProfile,
    posts: tuple[Post, ...],
    today: date,
    weeks: int = DEFAULT_WEEKS,
    posts_per_week: int = DEFAULT_POSTS_PER_WEEK,
    rate: str = DEFAULT_RATE,
) -> CalendarPlan:
    """Genera un calendario base y revisa cada recomendación.

    today se pasa como parámetro (en vez de leer el reloj) para que el
    mismo input produzca siempre el mismo calendario.
    """
    if weeks < 1 or posts_per_week < 1:
        raise ValueError("weeks y posts_per_week deben ser al menos 1")

    notes: list[str] = []

    # Regla 3 (preparación): objetivos con proyectos enlazados.
    goals = [g for g in profile.goals if g.project_ids]
    if not goals:
        notes.append("ningún objetivo tiene proyectos enlazados (project_ids): no se generan propuestas")
        return CalendarPlan((), (), tuple(notes))

    # Regla 2: formato, con su justificación.
    post_format, basis, uncertainty, evidence = _choose_format(profile, posts, rate)

    # Regla 1: fechas.
    days = _schedule_days(profile, today, weeks, posts_per_week, notes)

    # Regla 3: contenido. Se alternan los objetivos: slot 0 -> objetivo 0,
    # slot 1 -> objetivo 1, slot 2 -> objetivo 0, ... (operador % = resto).
    recommendations = []
    usage: dict[str, int] = {}  # Cuántas veces se ha usado cada objetivo.
    for slot, day in enumerate(days):
        goal = goals[slot % len(goals)]
        turn = usage.get(goal.id, 0)
        usage[goal.id] = turn + 1
        material_ids = _pick_materials(profile, goal, post_format, turn)
        if not material_ids:
            notes.append(
                f"{day.isoformat()}: el objetivo {goal.id} no tiene materiales disponibles "
                f"(no bloqueados) para '{post_format}'; se omite"
            )
            continue
        # El proyecto de la propuesta es el del material principal (el
        # primero elegido). Un objetivo puede tener varios proyectos; si se
        # usara siempre el primero del objetivo, un material del segundo
        # proyecto produciría una advertencia falsa de "proyecto distinto".
        project_id = next(m.project_id for m in profile.materials if m.id == material_ids[0])
        recommendations.append(
            _build_recommendation(
                f"REC-{len(recommendations) + 1:03d}",  # :03d -> 001, 002, ...
                day, goal, project_id, post_format, material_ids, basis, uncertainty,
                evidence, rate, posts_per_week,
            )
        )

    # Aviso honesto: si un objetivo repite exactamente los mismos materiales,
    # se dice (p. ej. porque solo hay un material visual disponible).
    seen: dict[tuple[str, tuple[str, ...]], int] = {}
    for rec in recommendations:
        key = (rec.goal_id, rec.material_ids)
        seen[key] = seen.get(key, 0) + 1
    for (goal_id, material_ids), count in seen.items():
        if count > 1:
            notes.append(
                f"el objetivo {goal_id} repite los materiales {', '.join(material_ids)} "
                f"en {count} propuestas: no hay más materiales disponibles (no bloqueados) "
                "para ese formato"
            )

    # Regla 4: cada recomendación pasa por el mismo validador que el LLM.
    reports = tuple(review_recommendation(r, profile, posts, today) for r in recommendations)
    return CalendarPlan(tuple(recommendations), reports, tuple(notes))


def _choose_format(
    profile: ArtistProfile, posts: tuple[Post, ...], rate: str
) -> tuple[str, str, str, tuple[EvidenceRef, ...]]:
    """Elige el formato. Devuelve (formato, base, incertidumbre, evidencia).

    base es "datos" o "preferencia": dice en qué se apoyó la elección.
    """
    comparison = compare_groups(posts, "format", rate)
    # Grupos con datos suficientes.
    eligible = [g for g in comparison.groups if g.post_ids and not g.below_minimum]
    confounded = any(w.startswith("los grupos también difieren") for w in comparison.warnings)

    # Caso 1: hay con qué comparar (al menos dos grupos suficientes, sin confusión).
    if len(eligible) >= 2 and not confounded:
        # max(..., key=...) devuelve el grupo con mayor mediana.
        best = max(eligible, key=lambda g: g.summary.median)
        return best.group, "datos", "media", (_evidence_ref(rate, best),)

    # Caso 2: no hay con qué comparar. Se usa la preferencia de la artista.
    preferred = next(
        (p.rule.value for p in profile.preferences if p.rule and p.rule.kind == "prefer_format"),
        FALLBACK_FORMAT,  # Valor si ninguna preferencia define formato.
    )
    # Si ese formato tiene datos suficientes, se adjunta como contexto descriptivo.
    context = tuple(_evidence_ref(rate, g) for g in eligible if g.group == preferred)
    return preferred, "preferencia", "alta", context


def _evidence_ref(rate: str, group) -> EvidenceRef:
    """Convierte un GroupSummary de compare_groups en una EvidenceRef citable."""
    return EvidenceRef(
        attribute="format",
        measure=rate,
        group=group.group,
        n=group.summary.available,
        median=group.summary.median,
        post_ids=group.post_ids,
    )


def _schedule_days(
    profile: ArtistProfile, today: date, weeks: int, posts_per_week: int, notes: list[str]
) -> list[date]:
    """Elige los días de publicación, espaciados, evitando los días no deseados."""
    avoided = {p.rule.value for p in profile.preferences if p.rule and p.rule.kind == "avoid_weekday"}
    start = today + timedelta(days=1)  # El calendario empieza mañana.
    chosen = []
    for week in range(weeks):
        week_days = [start + timedelta(days=7 * week + i) for i in range(7)]
        candidates = [d for d in week_days if WEEKDAYS_ES[d.weekday()] not in avoided]
        if len(candidates) < posts_per_week:
            notes.append(
                f"semana {week + 1}: solo hay {len(candidates)} días disponibles para "
                f"{posts_per_week} publicaciones"
            )
            chosen.extend(candidates)
            continue
        if posts_per_week == 1:
            chosen.append(candidates[0])
            continue
        # Posiciones espaciadas: con 6 candidatos y 3 publicaciones,
        # i * 5 / 2 da 0, 2.5 y 5. Ojo: round(2.5) en Python da 2 (redondea
        # al número PAR más cercano, "redondeo del banquero"), así que se
        # eligen las posiciones 0, 2 y 5.
        step = (len(candidates) - 1) / (posts_per_week - 1)
        chosen.extend(candidates[round(i * step)] for i in range(posts_per_week))
    return chosen


def _is_blocked(material: Material, profile: ArtistProfile) -> bool:
    """¿Bloquea algún límite este material (por id o por tags)?"""
    # Tags en su forma única (normalize_tag): "Familia" cuenta como "familia".
    tags = {normalize_tag(t) for t in material.tags}
    return any(
        material.id in b.blocked_material_ids
        or tags & {normalize_tag(t) for t in b.blocked_tags}
        for b in profile.boundaries
    )


def _pick_materials(profile: ArtistProfile, goal: Goal, post_format: str, turn: int) -> tuple[str, ...]:
    """Elige materiales para un objetivo y formato. Devuelve () si no hay ninguno válido.

    - Solo materiales de los proyectos del objetivo y NO bloqueados.
    - Uno "principal" de un tipo que sirva para el formato; si hay varios,
      se rotan con `turn` para no repetir siempre el mismo.
    - En un carrusel, se añade además un texto del mismo proyecto (p. ej.
      una letra), si existe.
    """
    available = [
        m for m in profile.materials
        if m.project_id in goal.project_ids and not _is_blocked(m, profile)
    ]
    required = FORMAT_REQUIRED_MATERIAL_KINDS[post_format]
    primary_options = [m for m in available if m.kind in required]
    if not primary_options:
        return ()
    primary = primary_options[turn % len(primary_options)]
    chosen = [primary.id]
    if post_format == "carousel":
        texts = [m for m in available if m.kind == "text" and m.project_id == primary.project_id]
        if texts:
            chosen.append(texts[0].id)
    return tuple(chosen)


def _build_recommendation(
    rec_id: str,
    day: date,
    goal: Goal,
    project_id: str,
    post_format: str,
    material_ids: tuple[str, ...],
    basis: str,
    uncertainty: str,
    evidence: tuple[EvidenceRef, ...],
    rate: str,
    posts_per_week: int,
) -> Recommendation:
    """Construye una recomendación con una justificación legible."""
    if basis == "datos":
        ref = evidence[0]
        reason = (
            f"Formato '{post_format}' elegido por datos: tuvo la mayor mediana de {rate} "
            f"({ref.median * 100:.1f} %, n={ref.n}) entre los formatos con datos suficientes. "
            "Es una asociación con pocos datos, no una garantía."
        )
        uncertainty_reason = "Hay datos para comparar formatos, pero son pocas publicaciones."
    else:
        reason = (
            f"Formato '{post_format}' elegido por tu preferencia: no hay datos suficientes "
            "para comparar formatos."
        )
        if evidence:
            ref = evidence[0]
            reason += (
                f" Dato descriptivo (no comparativo): {rate} de '{ref.group}' "
                f"con mediana {ref.median * 100:.1f} % (n={ref.n})."
            )
        uncertainty_reason = "Basada en preferencias y objetivos, no en una comparación de datos."

    return Recommendation(
        id=rec_id,
        window_start=day,
        window_end=day,
        format=post_format,
        material_ids=material_ids,
        goal_id=goal.id,
        project_id=project_id,
        rationale=f"Para el objetivo {goal.id} (\"{goal.description}\"). {reason}",
        uncertainty=uncertainty,
        uncertainty_reason=uncertainty_reason,
        source="baseline",
        evidence=evidence,
        assumptions=(
            f"Puedes preparar {posts_per_week} publicaciones por semana.",
            "Los materiales elegidos están listos para publicarse.",
        ),
    )


# --- 4. Informe en texto ----------------------------------------------------


def describe_calendar(plan: CalendarPlan, decisions: tuple[Decision, ...] = ()) -> str:
    """Calendario en texto, con el estado de cada propuesta según las decisiones."""
    lines = ["Calendario propuesto (nada se publica sin tu decisión)"]
    for rec, report in zip(plan.recommendations, plan.reports):
        status = STATUS_NAMES_ES[current_status(decisions, rec.id)] if report.allowed else "bloqueada"
        weekday = WEEKDAYS_ES[rec.window_start.weekday()]
        lines.append(
            f"\n{rec.id} · {weekday} {rec.window_start.isoformat()} · {rec.format} · "
            f"{', '.join(rec.material_ids)} · estado: {status}"
        )
        lines.append(f"  {rec.rationale}")
        lines.append(f"  Incertidumbre: {rec.uncertainty} ({rec.uncertainty_reason})")
        for ref in rec.evidence:
            lines.append(
                f"  Evidencia: {ref.measure} de '{ref.group}', n={ref.n}, "
                f"mediana {ref.median * 100:.1f} % [{', '.join(ref.post_ids)}]"
            )
        lines.extend(f"  Supuesto: {a}" for a in rec.assumptions)
        lines.extend(f"  ✗ {b}" for b in report.blocking)
        lines.extend(f"  ⚠ {w}" for w in report.warnings)
        if report.needs_human_review:
            ids = ", ".join(r.split(":")[0] for r in report.needs_human_review)
            lines.append(f"  ? Revisa tú los límites no comprobables: {ids}")
    if plan.notes:
        lines.append("\nNotas:")
        lines.extend(f"  - {n}" for n in plan.notes)
    return "\n".join(lines)
