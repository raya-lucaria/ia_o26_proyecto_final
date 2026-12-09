"""Recomendaciones de contenido y sus guardrails.

Este módulo define el CONTRATO de una recomendación (qué campos debe
traer) y el VALIDADOR que decide si una recomendación se puede mostrar
a la artista.

Quién crea recomendaciones:
    - Fase 5: un generador base con reglas simples (planner.py).
    - Fase 6: un LLM a través de Hermes.
    Ambos producen el mismo formato y pasan por el MISMO validador. Así
    la autoridad de la artista no depende de que el LLM "decida"
    respetarla: está escrita aquí, en código determinista y probado.

Tres tipos de resultado del validador:
    - blocking:   la recomendación NO se puede mostrar (p. ej. usa un
                  material bloqueado por un límite). Siempre se rechaza.
    - warnings:   se puede mostrar, pero señalando el problema (p. ej.
                  contradice una preferencia). La artista decide.
    - needs_human_review: límites que la máquina no puede comprobar
                  (solo texto). Nunca se dan por cumplidos en silencio.

A diferencia de la validación de archivos (que se detiene en el primer
error), los guardrails reúnen TODOS los problemas: quien corrija la
recomendación, sea la artista o un LLM, debe verlos todos a la vez.

Autonomía: Genevieve llega como máximo al nivel 2 (planificadora). No
existe ninguna función para publicar ni para preparar publicaciones.

Cómo está organizado este archivo:
    1. Constantes.
    2. Modelo: EvidenceRef, Recommendation y GuardrailReport.
    3. Lectura y validación de la estructura: parse_recommendation() y
       su inversa, recommendation_to_dict().
    4. Guardrails contra el perfil: check_recommendation().
    5. Verificación de la evidencia: verify_evidence().
    6. Revisión completa: review_recommendation() (4 + 5 juntas).
    7. Informe en texto: describe_guardrails().
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# math.isclose() compara decimales con un margen de tolerancia.
import math

# dataclass: genera constructor, comparación y representación en texto.
from dataclasses import dataclass

# date: una fecha sin hora (p. ej. 2026-11-04). timedelta: una duración.
from datetime import date, timedelta

# Any: cualquier tipo (lo que llega antes de validarlo).
from typing import Any

# Del análisis usamos la comparación por grupos (para recalcular la
# evidencia) y sus valores por defecto.
from genevieve.analysis import DEFAULT_MIN_GROUP_SIZE, GROUPERS, RATES, compare_groups

# Del perfil usamos la clase del perfil y la de material.
from genevieve.artist import ArtistProfile, Material

# De las publicaciones: la clase y la comprobación contra el perfil.
from genevieve.posts import METRIC_FORMATS, Post, check_posts_against_profile

# Comprobaciones compartidas (ver validation.py).
from genevieve.validation import (
    ValidationError,
    check_keys,
    join_path,
    optional_text,
    require_count,
    require_number,
    require_text,
    text_list,
)

# Formatos y días válidos, y la forma única de los tags (ver vocabulary.py).
from genevieve.vocabulary import POST_FORMATS, WEEKDAYS_ES, normalize_tag

# --- 1. Constantes ----------------------------------------------------------

# Niveles de incertidumbre que puede declarar una recomendación.
UNCERTAINTY_LEVELS = ("baja", "media", "alta")

# Quién generó la recomendación. Sirve para evaluar en la Fase 7 (por
# ejemplo, cuántas recomendaciones del LLM se rechazan frente a las del
# generador base).
SOURCES = ("baseline", "llm", "artist")

# Qué tipos de material necesita cada formato: al menos UNO de la lista.
# Ejemplo: una imagen necesita un material de tipo imagen; un reel, un
# video o una imagen (se puede hacer con fotos). Un audio o un texto
# solos no bastan para ningún formato visual.
FORMAT_REQUIRED_MATERIAL_KINDS: dict[str, frozenset[str]] = {
    "image": frozenset({"image"}),
    "carousel": frozenset({"image", "video"}),
    "reel": frozenset({"video", "image"}),
    "story": frozenset({"image", "video", "text"}),
}

# Tolerancias al comparar la mediana citada con la recalculada.
#   - TASAS (like_rate, save_rate...): 1 % relativo. Permite redondear
#     (citar 0.0455 en vez de 0.0454545...) pero no inventar (citar 0.25
#     cuando el dato real es 0.045).
#   - CONTEOS (reach, likes...): ±0.5 absoluto. Un conteo es entero, y su
#     mediana solo puede ser un entero o terminar en .5, así que no hay
#     nada que redondear. Con el 1 % relativo, citar 646 cuando el dato
#     real es 640 pasaba como "redondeo": era un número inventado.
EVIDENCE_MEDIAN_REL_TOLERANCE = 0.01
EVIDENCE_COUNT_ABS_TOLERANCE = 0.5


class RecommendationValidationError(ValidationError):
    """Una recomendación no cumple el contrato (su estructura es inválida)."""


# --- 2. Modelo --------------------------------------------------------------


@dataclass(frozen=True)
class EvidenceRef:
    """Referencia verificable a un resultado de compare_groups (analysis.py).

    Ejemplo: "en el grupo 'carousel' de save_rate por formato, n=3,
    mediana=0.045, publicaciones POST-002, POST-006, POST-010".
    En el sub-paso 5c el validador la RECALCULA para comprobar que es real.
    """

    attribute: str  # Característica de agrupación, p. ej. "format".
    measure: str  # Métrica o tasa, p. ej. "save_rate".
    group: str  # Grupo citado, p. ej. "carousel".
    n: int  # Número de publicaciones con dato en ese grupo.
    median: float  # Mediana citada.
    post_ids: tuple[str, ...]  # Publicaciones en las que se basa.


@dataclass(frozen=True)
class Recommendation:
    """Una propuesta de publicación. Es solo una PROPUESTA: no se publica nada.

    El estado (aprobada, editada, rechazada) no se guarda aquí: lo decide
    la artista y queda en el registro de decisiones (decisions.py). Así la
    propuesta original nunca se modifica.
    """

    id: str  # p. ej. "REC-001".
    window_start: date  # Primer día de la ventana propuesta.
    window_end: date  # Último día (igual a window_start si es una fecha concreta).
    format: str  # Uno de POST_FORMATS.
    material_ids: tuple[str, ...]  # Material fuente concreto (al menos uno).
    goal_id: str  # Objetivo de la artista al que sirve.
    rationale: str  # Justificación comprensible.
    uncertainty: str  # "baja", "media" o "alta".
    uncertainty_reason: str  # Por qué ese nivel de incertidumbre.
    source: str  # "baseline", "llm" o "artist".
    project_id: str | None = None  # Proyecto relacionado, si alguno.
    evidence: tuple[EvidenceRef, ...] = ()  # Datos que la respaldan.
    assumptions: tuple[str, ...] = ()  # Supuestos explícitos.


@dataclass(frozen=True)
class GuardrailReport:
    """Resultado de revisar una recomendación contra el perfil de la artista."""

    recommendation_id: str
    blocking: tuple[str, ...]  # Problemas que impiden mostrarla.
    warnings: tuple[str, ...]  # Problemas que se muestran a la artista.
    needs_human_review: tuple[str, ...]  # Límites no comprobables por la máquina.

    @property
    def allowed(self) -> bool:
        """¿Se puede mostrar a la artista? Solo si no hay ningún bloqueo."""
        return not self.blocking


# --- 3. Lectura y validación de la estructura -------------------------------

_REQUIRED = frozenset(
    {
        "id", "window_start", "window_end", "format", "material_ids", "goal_id",
        "rationale", "uncertainty", "uncertainty_reason", "source",
    }
)
_OPTIONAL = frozenset({"project_id", "evidence", "assumptions"})


def parse_recommendation(data: Any, path: str = "recommendation") -> Recommendation:
    """Valida un diccionario (p. ej. el JSON que produzca un LLM) y lo convierte en Recommendation.

    Solo comprueba la ESTRUCTURA (campos, tipos, fechas). Si la
    recomendación respeta el perfil de la artista lo comprueba después
    check_recommendation().
    """
    try:
        return _parse_recommendation(data, path)
    except ValidationError as error:
        raise RecommendationValidationError(str(error)) from error


def _parse_recommendation(data: Any, path: str) -> Recommendation:
    check_keys(data, path, _REQUIRED, _OPTIONAL)

    post_format = require_text(data, "format", path)
    if post_format not in POST_FORMATS:
        raise ValidationError(
            f"{path}.format: '{post_format}' no es válido; se esperaba uno de: "
            f"{', '.join(sorted(POST_FORMATS))}"
        )

    window_start = _require_date(data, "window_start", path)
    window_end = _require_date(data, "window_end", path)
    if window_end < window_start:
        raise ValidationError(f"{path}.window_end: la ventana termina antes de empezar")

    uncertainty = require_text(data, "uncertainty", path)
    if uncertainty not in UNCERTAINTY_LEVELS:
        raise ValidationError(
            f"{path}.uncertainty: '{uncertainty}' no es válido; se esperaba uno de: "
            f"{', '.join(UNCERTAINTY_LEVELS)}"
        )

    source = require_text(data, "source", path)
    if source not in SOURCES:
        raise ValidationError(
            f"{path}.source: '{source}' no es válido; se esperaba uno de: {', '.join(SOURCES)}"
        )

    return Recommendation(
        id=require_text(data, "id", path),
        window_start=window_start,
        window_end=window_end,
        format=post_format,
        # El proyecto exige "material fuente concreto": al menos uno.
        material_ids=text_list(data, "material_ids", path, min_items=1),
        goal_id=require_text(data, "goal_id", path),
        rationale=require_text(data, "rationale", path),
        uncertainty=uncertainty,
        uncertainty_reason=require_text(data, "uncertainty_reason", path),
        source=source,
        project_id=optional_text(data, "project_id", path),
        evidence=_evidence_list(data, path),
        assumptions=text_list(data, "assumptions", path),
    )


def recommendation_to_dict(recommendation: Recommendation) -> dict:
    """Convierte una recomendación en un diccionario listo para JSON.

    Es la operación inversa de parse_recommendation(): para cualquier
    recomendación válida, parse_recommendation(recommendation_to_dict(r)) == r.
    Las fechas se escriben en texto ISO ("2026-11-04") y las tuplas como listas.
    """
    rec = recommendation
    data = {
        "id": rec.id,
        "window_start": rec.window_start.isoformat(),
        "window_end": rec.window_end.isoformat(),
        "format": rec.format,
        "material_ids": list(rec.material_ids),
        "goal_id": rec.goal_id,
        "rationale": rec.rationale,
        "uncertainty": rec.uncertainty,
        "uncertainty_reason": rec.uncertainty_reason,
        "source": rec.source,
        "evidence": [
            {
                "attribute": ref.attribute,
                "measure": ref.measure,
                "group": ref.group,
                "n": ref.n,
                "median": ref.median,
                "post_ids": list(ref.post_ids),
            }
            for ref in rec.evidence
        ],
        "assumptions": list(rec.assumptions),
    }
    # project_id es opcional: solo se escribe si tiene valor.
    if rec.project_id is not None:
        data["project_id"] = rec.project_id
    return data


def _require_date(data: dict, key: str, path: str) -> date:
    """Lee una fecha sin hora en formato ISO 8601: "2026-11-04"."""
    value = data[key]
    field = join_path(path, key)
    if not isinstance(value, str):
        raise ValidationError(f"{field}: se esperaba una fecha en texto, p. ej. '2026-11-04'")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValidationError(
            f"{field}: '{value}' no es una fecha ISO 8601 (p. ej. '2026-11-04')"
        ) from None


def _evidence_list(data: dict, path: str) -> tuple[EvidenceRef, ...]:
    """Lee la lista de evidencias. Las evidencias no tienen id, así que no
    se usa object_list() (que exige id únicos)."""
    field = join_path(path, "evidence")
    value = data.get("evidence", [])
    if not isinstance(value, list):
        raise ValidationError(f"{field}: se esperaba una lista")
    return tuple(_parse_evidence(item, f"{field}[{i}]") for i, item in enumerate(value))


def _parse_evidence(data: Any, path: str) -> EvidenceRef:
    check_keys(data, path, frozenset({"attribute", "measure", "group", "n", "median", "post_ids"}))
    return EvidenceRef(
        attribute=require_text(data, "attribute", path),
        measure=require_text(data, "measure", path),
        group=require_text(data, "group", path),
        n=require_count(data, "n", path),
        median=require_number(data, "median", path),
        post_ids=text_list(data, "post_ids", path, min_items=1),
    )


# --- 4. Guardrails ----------------------------------------------------------


def check_recommendation(
    recommendation: Recommendation, profile: ArtistProfile, today: date
) -> GuardrailReport:
    """Revisa una recomendación contra el perfil de la artista.

    today: la fecha de "hoy". Se pasa como parámetro, en vez de leer el
    reloj del sistema, para que el resultado sea reproducible: la misma
    entrada da siempre la misma salida, también en las pruebas.

    Reúne TODOS los problemas; no se detiene en el primero.
    """
    blocking: list[str] = []
    warnings: list[str] = []
    rec = recommendation

    # Diccionarios {id: objeto} para buscar rápido.
    materials = {m.id: m for m in profile.materials}
    goals = {g.id: g for g in profile.goals}
    project_ids = {p.id for p in profile.projects}

    # 1. Referencias: todo lo citado debe existir en el perfil.
    if rec.goal_id not in goals:
        blocking.append(f"el objetivo '{rec.goal_id}' no existe en el perfil")
    if rec.project_id is not None and rec.project_id not in project_ids:
        blocking.append(f"el proyecto '{rec.project_id}' no existe en el perfil")
    # Solo los materiales que existen se revisan después.
    used: list[Material] = []
    for material_id in rec.material_ids:
        if material_id in materials:
            used.append(materials[material_id])
        else:
            if material_id.startswith("MED-"):
                # Un archivo de la biblioteca sin ficha: el modelo necesita saber cómo arreglarlo.
                blocking.append(f"el archivo '{material_id}' no está vinculado a ninguna ficha del perfil; "
                                "usa las fichas (M-…) que muestra la biblioteca")
            else:
                blocking.append(f"el material '{material_id}' no existe en el perfil")

    # 2. Límites inviolables (solo los comprobables por la máquina).
    for boundary in profile.boundaries:
        for material in used:
            if material.id in boundary.blocked_material_ids:
                blocking.append(
                    f"el material '{material.id}' está bloqueado por el límite "
                    f"{boundary.id} (\"{boundary.description}\")"
                )
            # Intersección de conjuntos: tags del material que el límite bloquea.
            # Se comparan en su forma única (normalize_tag) para que
            # "Familia" no se salte un límite sobre "familia". Al cargar el
            # perfil ya vienen normalizados; se repite aquí por seguridad,
            # por si alguien construye un Material directamente en código.
            shared_tags = {normalize_tag(t) for t in material.tags} & {
                normalize_tag(t) for t in boundary.blocked_tags
            }
            if shared_tags:
                blocking.append(
                    f"el material '{material.id}' tiene tags bloqueados por el límite "
                    f"{boundary.id}: {', '.join(sorted(shared_tags))}"
                )

    # 3. El formato necesita un material adecuado.
    required_kinds = FORMAT_REQUIRED_MATERIAL_KINDS[rec.format]
    if used and not any(m.kind in required_kinds for m in used):
        blocking.append(
            f"el formato '{rec.format}' necesita al menos un material de tipo "
            f"{' o '.join(sorted(required_kinds))}"
        )

    # 4. Fechas: no se propone nada en el pasado.
    if rec.window_start < today:
        blocking.append(
            f"la ventana empieza el {rec.window_start.isoformat()}, antes de hoy "
            f"({today.isoformat()})"
        )

    # 5. Honestidad sobre la incertidumbre: sin datos no se puede declarar
    #    incertidumbre baja. (La calidad de la evidencia se revisa en 5c.)
    if not rec.evidence:
        if rec.uncertainty == "baja":
            blocking.append("declara incertidumbre 'baja' sin ninguna evidencia de datos")
        else:
            warnings.append("sin evidencia de datos: se basa en objetivos o preferencias")

    # 6. Coherencia (advertencias): materiales y objetivo del mismo proyecto.
    if rec.project_id is not None:
        for material in used:
            if material.project_id is not None and material.project_id != rec.project_id:
                warnings.append(
                    f"el material '{material.id}' pertenece al proyecto "
                    f"'{material.project_id}', no a '{rec.project_id}'"
                )
        goal = goals.get(rec.goal_id)
        if goal is not None and goal.project_ids and rec.project_id not in goal.project_ids:
            warnings.append(
                f"el objetivo '{goal.id}' se relaciona con {', '.join(goal.project_ids)}, "
                f"no con '{rec.project_id}'"
            )

    # 7. Preferencias (advertencias): la artista decide si las acepta.
    warnings.extend(_preference_warnings(rec, profile))

    # 8. Límites que la máquina NO puede comprobar: siempre a revisión humana.
    needs_review = tuple(
        f"{b.id}: \"{b.description}\" (no comprobable automáticamente)"
        for b in profile.boundaries
        if not b.is_machine_checkable
    )

    return GuardrailReport(
        recommendation_id=rec.id,
        blocking=tuple(blocking),
        warnings=tuple(warnings),
        needs_human_review=needs_review,
    )


def _window_days(rec: Recommendation) -> list[date]:
    """Todos los días de la ventana, ambos extremos incluidos."""
    # (window_end - window_start).days es el número de días entre ambas fechas.
    length = (rec.window_end - rec.window_start).days
    return [rec.window_start + timedelta(days=i) for i in range(length + 1)]


def _preference_warnings(rec: Recommendation, profile: ArtistProfile) -> list[str]:
    """Advertencias por contradecir preferencias con regla comprobable."""
    warnings = []
    days = _window_days(rec)
    for preference in profile.preferences:
        rule = preference.rule
        if rule is None:
            continue  # Preferencia solo en texto: no se puede comprobar.
        if rule.kind == "avoid_weekday":
            # weekday() da 0 para lunes; WEEKDAYS_ES[0] es "lunes".
            avoided = [d for d in days if WEEKDAYS_ES[d.weekday()] == rule.value]
            if len(avoided) == len(days):
                warnings.append(
                    f"la ventana cae solo en {rule.value}; {preference.id} "
                    f"(\"{preference.description}\")"
                )
            elif avoided:
                warnings.append(
                    f"la ventana incluye un {rule.value}; elegir otro día respeta "
                    f"{preference.id} (\"{preference.description}\")"
                )
        elif rule.kind == "prefer_format" and rec.format != rule.value:
            warnings.append(
                f"formato '{rec.format}', pero {preference.id} prefiere '{rule.value}' "
                f"(\"{preference.description}\")"
            )
    return warnings


# --- 5. Verificación de la evidencia ----------------------------------------


@dataclass(frozen=True)
class EvidenceReport:
    """Resultado de verificar la evidencia de una recomendación."""

    blocking: tuple[str, ...]
    warnings: tuple[str, ...]


def verify_evidence(
    recommendation: Recommendation,
    posts: tuple[Post, ...],
    profile: ArtistProfile,
    min_group_size: int = DEFAULT_MIN_GROUP_SIZE,
) -> EvidenceReport:
    """Recalcula cada evidencia citada y comprueba que sea real (antialucinación).

    Para cada EvidenceRef, vuelve a ejecutar compare_groups() con los
    datos reales y comprueba que el grupo exista y que n, la mediana y
    las publicaciones coincidan. Una recomendación (sobre todo de un LLM)
    no puede citar números que los datos no respaldan.

    Además aplica reglas de incertidumbre según la calidad de la evidencia:
      - Grupo por debajo del mínimo (n < 3): la incertidumbre debe ser "alta".
      - Comparación con advertencias de confusión: no se permite "baja".

    Antes de nada, comprueba que las publicaciones sean coherentes con el
    perfil (mismo origen de datos, proyectos y materiales existentes). Si
    no lo son, lanza PostValidationError: el problema está en los datos,
    no en la recomendación.
    """
    # Se llama SIEMPRE antes de usar las publicaciones para recomendar
    # (era un pendiente de la Fase 3, resuelto en la Fase 5).
    check_posts_against_profile(posts, profile)

    blocking: list[str] = []
    warnings: list[str] = []
    rec = recommendation

    for i, ref in enumerate(rec.evidence):
        where = f"evidencia {i + 1} ({ref.measure} por {ref.attribute}, grupo '{ref.group}')"

        # La característica y la medida deben existir; si no, no hay nada
        # que recalcular.
        if ref.attribute not in GROUPERS:
            blocking.append(f"{where}: la característica '{ref.attribute}' no existe")
            continue
        if ref.measure not in RATES and ref.measure not in METRIC_FORMATS:
            blocking.append(f"{where}: la métrica o tasa '{ref.measure}' no existe")
            continue

        # Recalcular con los datos reales.
        comparison = compare_groups(posts, ref.attribute, ref.measure, min_group_size=min_group_size)
        # {nombre de grupo: resumen} para buscar el grupo citado.
        groups = {g.group: g for g in comparison.groups}
        real = groups.get(ref.group)
        if real is None:
            blocking.append(f"{where}: ese grupo no existe en los datos")
            continue

        # Comparar lo citado con lo real. Se reúnen todas las diferencias.
        mismatches = []
        if ref.n != real.summary.available:
            mismatches.append(f"n citado {ref.n}, real {real.summary.available}")
        # Tasa: tolerancia relativa. Conteo: tolerancia absoluta (ver arriba).
        if ref.measure in RATES:
            tolerance = {"rel_tol": EVIDENCE_MEDIAN_REL_TOLERANCE}
        else:
            tolerance = {"abs_tol": EVIDENCE_COUNT_ABS_TOLERANCE, "rel_tol": 0.0}
        # **tolerance pasa el diccionario como argumentos con nombre:
        # isclose(a, b, rel_tol=0.01) o isclose(a, b, abs_tol=0.5, rel_tol=0.0).
        if real.summary.median is None or not math.isclose(
            ref.median, real.summary.median, **tolerance
        ):
            mismatches.append(f"mediana citada {ref.median:g}, real {real.summary.median}")
        # Se comparan como conjuntos: el orden de los ids no importa.
        if set(ref.post_ids) != set(real.post_ids):
            mismatches.append(
                f"publicaciones citadas {', '.join(ref.post_ids)}, reales {', '.join(real.post_ids)}"
            )
        if mismatches:
            blocking.append(f"{where}: no coincide con los datos ({'; '.join(mismatches)})")
            continue

        # La evidencia es real. Ahora, ¿es suficiente para la incertidumbre declarada?
        if real.below_minimum and rec.uncertainty != "alta":
            blocking.append(
                f"{where}: n={real.summary.available} es menor que el mínimo de "
                f"{min_group_size}; la incertidumbre debe ser 'alta', no '{rec.uncertainty}'"
            )
        # Advertencias de confusión de la comparación (no las de muestra,
        # que ya se tratan arriba).
        confounders = [w for w in comparison.warnings if w.startswith("los grupos también difieren")]
        if confounders and rec.uncertainty == "baja":
            blocking.append(
                f"{where}: la comparación tiene posibles variables de confusión; "
                "no permite incertidumbre 'baja'"
            )
        warnings.extend(f"{where}: {w}" for w in confounders)

        # Coherencia: evidencia sobre un formato distinto al recomendado.
        if ref.attribute == "format" and ref.group != rec.format:
            warnings.append(
                f"{where}: la evidencia es sobre '{ref.group}', pero se recomienda '{rec.format}'"
            )

    return EvidenceReport(blocking=tuple(blocking), warnings=tuple(warnings))


# --- 6. Revisión completa ---------------------------------------------------


def review_recommendation(
    recommendation: Recommendation,
    profile: ArtistProfile,
    posts: tuple[Post, ...],
    today: date,
) -> GuardrailReport:
    """Revisión completa: guardrails contra el perfil + verificación de evidencia.

    Es la función que debe usarse antes de mostrar cualquier recomendación
    a la artista, venga del generador base o de un LLM.
    """
    guardrails = check_recommendation(recommendation, profile, today)
    evidence = verify_evidence(recommendation, posts, profile)
    # Se unen los resultados de ambas revisiones. tuple + tuple une tuplas.
    return GuardrailReport(
        recommendation_id=recommendation.id,
        blocking=guardrails.blocking + evidence.blocking,
        warnings=guardrails.warnings + evidence.warnings,
        needs_human_review=guardrails.needs_human_review,
    )


# --- 7. Informe en texto ----------------------------------------------------


def describe_guardrails(report: GuardrailReport) -> str:
    """Convierte un informe de guardrails en texto legible."""
    status = "PERMITIDA" if report.allowed else "BLOQUEADA"
    lines = [f"{report.recommendation_id}: {status}"]
    if report.blocking:
        lines.append("  Bloqueos (no se puede mostrar):")
        lines.extend(f"    ✗ {b}" for b in report.blocking)
    if report.warnings:
        lines.append("  Advertencias (la artista decide):")
        lines.extend(f"    ⚠ {w}" for w in report.warnings)
    if report.needs_human_review:
        lines.append("  Requiere revisión humana:")
        lines.extend(f"    ? {r}" for r in report.needs_human_review)
    return "\n".join(lines)
