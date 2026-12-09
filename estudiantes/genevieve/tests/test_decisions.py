"""Pruebas de las decisiones de la artista y su registro (src/genevieve/decisions.py).

Todos los datos son sintéticos. Todas las pruebas que escriben archivos
usan tmp_path (carpeta temporal de pytest): nunca se toca data/private/.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_decisions.py
"""

# date: fecha sin hora.
from datetime import date

# Path sirve para construir rutas de archivo.
from pathlib import Path

import pytest

from genevieve.artist import load_artist_profile
from genevieve.decisions import (
    DEFAULT_DECISIONS_PATH,
    PROPOSED,
    Decision,
    DecisionValidationError,
    Edit,
    apply_edits,
    current_status,
    decision_history,
    decision_summary,
    decision_to_dict,
    load_decisions,
    parse_decision,
    record_decision,
)
from genevieve.posts import load_posts
from genevieve.recommendations import (
    RecommendationValidationError,
    parse_recommendation,
    recommendation_to_dict,
    review_recommendation,
)

DATOS = Path(__file__).parent.parent / "data" / "synthetic"
HOY = date(2026, 10, 27)


def _decision(**cambios) -> dict:
    """Decisión válida de aprobación; **cambios reemplaza campos."""
    data = {
        "recommendation_id": "REC-001",
        "decision": "approved",
        "decided_at": "2026-10-27T18:00:00-06:00",
        "decided_by": "artist",
        "feedback": "Me gusta, el coro funciona con el retrato.",
    }
    data.update(cambios)
    return data


def _rec():
    """Recomendación válida (la misma base que en test_recommendations.py)."""
    return parse_recommendation(
        {
            "id": "REC-001", "window_start": "2026-11-04", "window_end": "2026-11-04",
            "format": "carousel", "material_ids": ["M-01", "M-02"], "goal_id": "G-01",
            "project_id": "P-01", "rationale": "Retrato del muelle con el coro.",
            "uncertainty": "media", "uncertainty_reason": "Pocos datos.", "source": "baseline",
        }
    )


# --- Validación de decisiones -----------------------------------------------


def test_decision_valida_se_lee():
    decision = parse_decision(_decision())
    assert isinstance(decision, Decision)
    assert decision.decision == "approved"
    assert decision.edits == ()


def test_solo_la_artista_puede_decidir():
    # Genevieve no puede aprobar sus propias propuestas.
    with pytest.raises(DecisionValidationError, match="'genevieve' no puede decidir; solo la artista"):
        parse_decision(_decision(decided_by="genevieve"))


@pytest.mark.parametrize(
    ("cambios", "fragmento"),
    [
        ({"decision": "published"}, "decision: 'published' no es válido"),
        ({"decision": "edited"}, "una decisión 'edited' debe incluir al menos un cambio"),
        ({"edits": {"rationale": "otro"}}, "solo una decisión 'edited' puede incluir cambios"),
        ({"decision": "edited", "edits": {"uncertainty": "baja"}}, "uncertainty: no es un campo editable"),
        ({"decision": "edited", "edits": {"material_ids": "M-01"}}, "material_ids: se esperaba una lista"),
        ({"decided_at": "2026-10-27T18:00:00"}, "la fecha debe incluir zona horaria"),
    ],
)
def test_rechaza_decisiones_invalidas(cambios, fragmento):
    with pytest.raises(DecisionValidationError, match=fragmento):
        parse_decision(_decision(**cambios))


def test_decision_editada_con_cambios():
    decision = parse_decision(
        _decision(decision="edited", edits={"window_start": "2026-11-05", "material_ids": ["M-01"]})
    )
    assert decision.edits == (Edit("window_start", "2026-11-05"), Edit("material_ids", ("M-01",)))


def test_decision_ida_y_vuelta_a_diccionario():
    # Convertir a diccionario y volver a leer da exactamente la misma decisión.
    original = parse_decision(_decision(decision="edited", edits={"material_ids": ["M-01"]}))
    assert parse_decision(decision_to_dict(original)) == original


# --- Registro append-only ---------------------------------------------------


def test_registrar_y_leer(tmp_path):
    registro = tmp_path / "decisions.jsonl"
    record_decision(parse_decision(_decision()), registro)
    assert load_decisions(registro) == (parse_decision(_decision()),)


def test_el_registro_solo_crece(tmp_path):
    registro = tmp_path / "decisions.jsonl"
    record_decision(parse_decision(_decision()), registro)
    primera_version = registro.read_text(encoding="utf-8")

    record_decision(parse_decision(_decision(decision="rejected", decided_at="2026-10-28T10:00:00-06:00")), registro)
    segunda_version = registro.read_text(encoding="utf-8")

    # Lo escrito antes sigue intacto al inicio del archivo: solo se añadió.
    assert segunda_version.startswith(primera_version)
    assert len(segunda_version.splitlines()) == 2


def test_crea_la_carpeta_si_no_existe(tmp_path):
    registro = tmp_path / "private" / "decisions.jsonl"
    record_decision(parse_decision(_decision()), registro)
    assert registro.exists()


def test_registro_inexistente_no_tiene_decisiones(tmp_path):
    assert load_decisions(tmp_path / "no_existe.jsonl") == ()


def test_linea_danada_indica_su_numero(tmp_path):
    registro = tmp_path / "decisions.jsonl"
    record_decision(parse_decision(_decision()), registro)
    # Simulamos una línea dañada al final del archivo.
    with registro.open("a", encoding="utf-8") as archivo:
        archivo.write('{"recommendation_id": "REC-002"\n')
    with pytest.raises(DecisionValidationError, match="línea 2: JSON inválido"):
        load_decisions(registro)


def test_el_registro_real_esta_en_una_carpeta_ignorada_por_git():
    # data/private/ está en el .gitignore: las decisiones reales no entran en Git.
    # La ruta es absoluta (sub-paso 5f): no depende de desde dónde se ejecute.
    raiz = Path(__file__).resolve().parent.parent
    assert DEFAULT_DECISIONS_PATH.is_absolute()
    assert DEFAULT_DECISIONS_PATH == raiz / "data" / "private" / "decisions.jsonl"


def test_registro_sin_salto_final_sigue_siendo_legible(tmp_path):
    # Alguien editó el registro a mano y la última línea quedó sin "\n".
    registro = tmp_path / "decisions.jsonl"
    record_decision(parse_decision(_decision()), registro)
    registro.write_text(registro.read_text(encoding="utf-8").rstrip("\n"), encoding="utf-8")

    record_decision(parse_decision(_decision(recommendation_id="REC-002")), registro)
    ids = [d.recommendation_id for d in load_decisions(registro)]
    assert ids == ["REC-001", "REC-002"]


# --- Consultas --------------------------------------------------------------


def test_sin_decisiones_la_recomendacion_esta_propuesta():
    assert current_status((), "REC-001") == PROPOSED


def test_la_ultima_decision_es_la_que_vale_y_el_historial_se_conserva(tmp_path):
    registro = tmp_path / "decisions.jsonl"
    record_decision(parse_decision(_decision(decision="rejected", feedback="Mejor otro día.")), registro)
    record_decision(parse_decision(_decision(decided_at="2026-10-28T09:00:00-06:00")), registro)

    decisiones = load_decisions(registro)
    assert current_status(decisiones, "REC-001") == "approved"
    # El rechazo anterior no se borró: sigue en el historial.
    assert [d.decision for d in decision_history(decisiones, "REC-001")] == ["rejected", "approved"]


def test_resumen_cuenta_el_estado_actual_de_cada_recomendacion():
    decisiones = tuple(
        parse_decision(d)
        for d in [
            _decision(recommendation_id="REC-001", decision="rejected"),
            _decision(recommendation_id="REC-001", decision="approved"),  # cambia de opinión
            _decision(recommendation_id="REC-002", decision="approved"),
            _decision(recommendation_id="REC-003", decision="edited", edits={"rationale": "Otro texto."}),
            _decision(recommendation_id="REC-004", decision="rejected"),
        ]
    )
    # REC-001 cuenta una sola vez, como aprobada (su última decisión).
    assert decision_summary(decisiones) == {"approved": 2, "edited": 1, "rejected": 1}


# --- Ediciones --------------------------------------------------------------


def test_aplicar_ediciones_crea_una_version_nueva():
    original = _rec()
    decision = parse_decision(
        _decision(decision="edited", edits={"window_start": "2026-11-05", "window_end": "2026-11-05"})
    )
    editada = apply_edits(original, decision)

    assert editada.window_start == date(2026, 11, 5)
    assert editada.source == "artist"
    # La recomendación original no cambió.
    assert original.window_start == date(2026, 11, 4)


def test_edicion_invalida_no_produce_una_recomendacion():
    # La ventana editada terminaría antes de empezar: no cumple el contrato.
    decision = parse_decision(_decision(decision="edited", edits={"window_end": "2026-11-01"}))
    with pytest.raises(RecommendationValidationError, match="la ventana termina antes de empezar"):
        apply_edits(_rec(), decision)


def test_edicion_que_viola_un_limite_se_senala_pero_no_se_anula():
    # La artista edita para usar M-03, bloqueado por su propio límite B-02.
    # Genevieve no anula su decisión, pero la revisión lo señala.
    decision = parse_decision(
        _decision(decision="edited", edits={"format": "reel", "material_ids": ["M-01", "M-03"]})
    )
    editada = apply_edits(_rec(), decision)
    informe = review_recommendation(
        editada,
        load_artist_profile(DATOS / "artist_profile.json"),
        load_posts(DATOS / "posts.json"),
        HOY,
    )
    assert informe.allowed is False
    assert any("M-03" in b and "B-02" in b for b in informe.blocking)


def test_solo_se_aplican_ediciones_de_su_recomendacion():
    decision = parse_decision(_decision(recommendation_id="REC-999", decision="edited", edits={"rationale": "x"}))
    with pytest.raises(ValueError, match="la decisión es sobre 'REC-999', no sobre 'REC-001'"):
        apply_edits(_rec(), decision)


def test_recomendacion_ida_y_vuelta_a_diccionario():
    # recommendation_to_dict es la inversa de parse_recommendation.
    original = _rec()
    assert parse_recommendation(recommendation_to_dict(original)) == original
