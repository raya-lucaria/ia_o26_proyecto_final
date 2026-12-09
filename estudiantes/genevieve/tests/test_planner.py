"""Pruebas del generador base del calendario (src/genevieve/planner.py).

Todos los datos son sintéticos. "Hoy" es el martes 27 de octubre de 2026.

Fechas esperadas, calculadas aparte (sin Genevieve) con datetime:
    Empieza mañana, miércoles 28. Evitando los lunes (PR-01), 3 por semana:
    semana 1: 2026-10-28 (mié), 2026-10-30 (vie), 2026-11-03 (mar)
    semana 2: 2026-11-04 (mié), 2026-11-06 (vie), 2026-11-10 (mar)

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_planner.py
"""

# date: fecha sin hora.
from datetime import date

# Path sirve para construir rutas de archivo.
from pathlib import Path

import pytest

from genevieve.artist import load_artist_profile, parse_artist_profile
from genevieve.decisions import parse_decision
from genevieve.posts import load_posts, parse_posts
from genevieve.planner import CalendarPlan, describe_calendar, plan_calendar
from genevieve.vocabulary import WEEKDAYS_ES

DATOS = Path(__file__).parent.parent / "data" / "synthetic"
HOY = date(2026, 10, 27)


def _perfil():
    return load_artist_profile(DATOS / "artist_profile.json")


def _posts():
    return load_posts(DATOS / "posts.json")


def _plan(**opciones) -> CalendarPlan:
    return plan_calendar(_perfil(), _posts(), HOY, **opciones)


# --- Fechas -----------------------------------------------------------------


def test_fechas_del_calendario():
    fechas = [r.window_start for r in _plan().recommendations]
    assert fechas == [
        date(2026, 10, 28), date(2026, 10, 30), date(2026, 11, 3),
        date(2026, 11, 4), date(2026, 11, 6), date(2026, 11, 10),
    ]


def test_ninguna_propuesta_cae_en_lunes():
    # PR-01: "Prefiero no publicar los lunes."
    dias = {WEEKDAYS_ES[r.window_start.weekday()] for r in _plan().recommendations}
    assert "lunes" not in dias


def test_respeta_la_capacidad_semanal():
    assert len(_plan(weeks=1, posts_per_week=2).recommendations) == 2


def test_avisa_si_no_hay_dias_suficientes():
    # Sin lunes quedan 6 días por semana: 7 publicaciones no caben.
    plan = _plan(weeks=1, posts_per_week=7)
    assert len(plan.recommendations) == 6
    assert "semana 1: solo hay 6 días disponibles para 7 publicaciones" in plan.notes


def test_parametros_invalidos():
    with pytest.raises(ValueError, match="deben ser al menos 1"):
        _plan(weeks=0)


# --- Contenido y guardrails -------------------------------------------------


def test_nunca_propone_material_bloqueado():
    # M-03 (demo sin terminar) está bloqueado por B-02.
    for rec in _plan().recommendations:
        assert "M-03" not in rec.material_ids


def test_todas_las_propuestas_pasan_la_revision_completa():
    plan = _plan()
    assert all(report.allowed for report in plan.reports)
    assert plan.shown == plan.recommendations


def test_los_limites_no_comprobables_siempre_piden_revision():
    for report in _plan().reports:
        assert [r.split(":")[0] for r in report.needs_human_review] == ["B-01", "B-03"]


def test_alterna_objetivos_con_materiales_de_su_proyecto():
    perfil = _perfil()
    proyecto_de = {m.id: m.project_id for m in perfil.materials}
    recs = _plan().recommendations
    assert [r.goal_id for r in recs] == ["G-01", "G-02"] * 3
    for rec in recs:
        objetivo = next(g for g in perfil.goals if g.id == rec.goal_id)
        # Todos los materiales pertenecen a un proyecto del objetivo.
        assert all(proyecto_de[m] in objetivo.project_ids for m in rec.material_ids)


def test_rota_materiales_cuando_hay_varios():
    # G-02 (Ciudad azul) tiene dos materiales visuales: M-04 y M-05.
    materiales = [r.material_ids for r in _plan().recommendations if r.goal_id == "G-02"]
    assert materiales == [("M-04",), ("M-05",), ("M-04",)]


def test_avisa_cuando_repite_materiales():
    # G-01 solo tiene un material visual no bloqueado (M-01): se repite y se dice.
    notas = _plan().notes
    assert any("el objetivo G-01 repite los materiales M-01, M-02 en 3 propuestas" in n for n in notas)


def test_sin_objetivos_enlazados_no_genera_nada():
    perfil = parse_artist_profile(
        {
            "id": "a", "name": "A", "description": "d", "disciplines": ["x"],
            "themes": ["t"], "languages": ["es"], "data_origin": "synthetic",
            "goals": [{"id": "G-01", "description": "sin proyectos enlazados"}],
            "boundaries": [{"id": "B-01", "description": "b"}],
        }
    )
    plan = plan_calendar(perfil, (), HOY)
    assert plan.recommendations == ()
    assert "ningún objetivo tiene proyectos enlazados" in plan.notes[0]


# --- Elección de formato ----------------------------------------------------


def test_sin_datos_para_comparar_usa_la_preferencia():
    # En save_rate solo los carruseles tienen n >= 3 (imagen y reel tienen 2):
    # no hay con qué comparar, así que manda la preferencia PR-02 (carrusel).
    rec = _plan().recommendations[0]
    assert rec.format == "carousel"
    assert rec.uncertainty == "alta"
    assert "elegido por tu preferencia" in rec.rationale
    # Se adjunta el dato del carrusel como contexto descriptivo, no comparativo.
    assert "Dato descriptivo (no comparativo)" in rec.rationale
    assert rec.evidence[0].group == "carousel"


def _posts_comparables():
    """3 carruseles y 3 imágenes, sin proyecto ni colaboración (sin confusión).

    save_rate: carrusel 0.01, 0.02, 0.03 (mediana 0.02);
               imagen   0.05, 0.06, 0.07 (mediana 0.06).
    """
    def post(post_id, post_format, saves):
        return {
            "id": post_id, "published_at": "2026-10-01T19:00:00-06:00",
            "format": post_format, "is_collaboration": False, "data_origin": "synthetic",
            "metrics": {"collected_at": "2026-10-08T19:00:00-06:00", "reach": 100, "saves": saves},
        }
    return parse_posts(
        [post(f"C{i}", "carousel", s) for i, s in enumerate((1, 2, 3), start=1)]
        + [post(f"I{i}", "image", s) for i, s in enumerate((5, 6, 7), start=1)]
    )


def test_con_datos_comparables_elige_por_datos_y_lo_cita():
    plan = plan_calendar(_perfil(), _posts_comparables(), HOY)
    rec = plan.recommendations[0]
    # Las imágenes tuvieron mayor mediana de save_rate (0.06 frente a 0.02).
    assert rec.format == "image"
    assert rec.uncertainty == "media"  # Nunca "baja": son pocos datos.
    assert "elegido por datos" in rec.rationale
    assert rec.evidence[0].group == "image"
    assert rec.evidence[0].median == pytest.approx(0.06)
    # La evidencia es real (la revisión completa la recalcula) y la propuesta se permite...
    assert plan.reports[0].allowed is True
    # ...pero contradice la preferencia de la artista, y se le avisa: ella decide.
    assert any("PR-02 prefiere 'carousel'" in w for w in plan.reports[0].warnings)


# --- Determinismo e informe -------------------------------------------------


def test_mismo_input_mismo_calendario():
    assert _plan() == _plan()


def test_informe_del_calendario():
    texto = describe_calendar(_plan())
    assert texto.startswith("Calendario propuesto (nada se publica sin tu decisión)")
    assert "REC-001 · miércoles 2026-10-28 · carousel · M-01, M-02 · estado: propuesta" in texto
    assert "Evidencia: save_rate de 'carousel', n=3, mediana 4.5 % [POST-002, POST-006, POST-010]" in texto
    assert "? Revisa tú los límites no comprobables: B-01, B-03" in texto


def test_informe_muestra_las_decisiones_de_la_artista():
    decisiones = (
        parse_decision({
            "recommendation_id": "REC-002", "decision": "rejected",
            "decided_at": "2026-10-27T20:00:00-06:00", "decided_by": "artist",
        }),
    )
    texto = describe_calendar(_plan(), decisiones)
    assert "REC-002 · viernes 2026-10-30 · carousel · M-04 · estado: rechazada" in texto
    assert "REC-001 · miércoles 2026-10-28 · carousel · M-01, M-02 · estado: propuesta" in texto


def test_proyecto_de_la_propuesta_es_el_del_material():
    # Sub-paso 5f: G-01 enlaza dos proyectos. El proyecto de cada propuesta
    # debe ser el de su material principal, no siempre el primero del
    # objetivo; si no, aparece una advertencia falsa de "proyecto distinto".
    import json

    data = json.loads((DATOS / "artist_profile.json").read_text(encoding="utf-8"))
    data["goals"][0]["project_ids"] = ["P-02", "P-01"]
    perfil = parse_artist_profile(data)
    plan = plan_calendar(perfil, _posts(), HOY)
    proyecto_de = {m.id: m.project_id for m in perfil.materials}
    for rec in plan.recommendations:
        assert rec.project_id == proyecto_de[rec.material_ids[0]]
    for report in plan.reports:
        assert not any("pertenece al proyecto" in w for w in report.warnings)
