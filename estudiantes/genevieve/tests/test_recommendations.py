"""Pruebas de las recomendaciones y sus guardrails (src/genevieve/recommendations.py).

Todos los datos son sintéticos. "Hoy" se fija en el martes 27 de octubre
de 2026 para que las pruebas den siempre el mismo resultado.

Fechas usadas (comprobadas con datetime.date(...).weekday()):
    2026-11-02 = lunes   (PR-01 prefiere no publicar los lunes)
    2026-11-04 = miércoles

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_recommendations.py
"""

# date: fecha sin hora.
from datetime import date

# Path sirve para construir rutas de archivo.
from pathlib import Path

import pytest

from genevieve.artist import load_artist_profile, parse_artist_profile
from genevieve.posts import PostValidationError, load_posts, parse_posts
from genevieve.recommendations import (
    EvidenceRef,
    Recommendation,
    RecommendationValidationError,
    check_recommendation,
    describe_guardrails,
    parse_recommendation,
    review_recommendation,
    verify_evidence,
)

PERFIL_SINTETICO = Path(__file__).parent.parent / "data" / "synthetic" / "artist_profile.json"
POSTS_SINTETICOS = Path(__file__).parent.parent / "data" / "synthetic" / "posts.json"
HOY = date(2026, 10, 27)  # martes


def _perfil():
    return load_artist_profile(PERFIL_SINTETICO)


def _rec(**cambios) -> dict:
    """Recomendación válida que respeta todo el perfil sintético.

    **cambios permite reemplazar campos: _rec(format="reel").
    Miércoles 4 de noviembre, carrusel (la preferencia de la artista),
    materiales del proyecto P-01, objetivo G-01, con una evidencia.
    """
    data = {
        "id": "REC-001",
        "window_start": "2026-11-04",
        "window_end": "2026-11-04",
        "format": "carousel",
        "material_ids": ["M-01", "M-02"],
        "goal_id": "G-01",
        "project_id": "P-01",
        "rationale": "Mostrar el retrato del muelle junto al coro terminado.",
        "uncertainty": "media",
        "uncertainty_reason": "Pocas publicaciones comparables.",
        "source": "baseline",
        "evidence": [
            {
                "attribute": "format",
                "measure": "save_rate",
                "group": "carousel",
                "n": 3,
                # Valor real calculado aparte: 0.0454545... (redondeado).
                "median": 0.0455,
                "post_ids": ["POST-002", "POST-006", "POST-010"],
            }
        ],
        "assumptions": ["La artista tiene tiempo para preparar el carrusel."],
    }
    # update() reemplaza las claves indicadas.
    data.update(cambios)
    return data


def _revisar(**cambios):
    """Construye la recomendación y la revisa contra el perfil sintético."""
    return check_recommendation(parse_recommendation(_rec(**cambios)), _perfil(), HOY)


# --- Estructura (contrato) --------------------------------------------------


def test_recomendacion_valida_se_lee():
    rec = parse_recommendation(_rec())
    assert isinstance(rec, Recommendation)
    assert rec.window_start == date(2026, 11, 4)
    assert rec.material_ids == ("M-01", "M-02")
    assert rec.evidence[0] == EvidenceRef(
        "format", "save_rate", "carousel", 3, 0.0455, ("POST-002", "POST-006", "POST-010")
    )


@pytest.mark.parametrize(
    # parametrize ejecuta la misma prueba con varios datos distintos.
    # Cada tupla es (campo a cambiar, valor, fragmento esperado del error).
    ("campo", "valor", "fragmento"),
    [
        ("window_end", "2026-11-01", "la ventana termina antes de empezar"),
        ("window_start", "4/11/2026", "'4/11/2026' no es una fecha ISO 8601"),
        ("format", "historia", "format: 'historia' no es válido"),
        ("uncertainty", "ninguna", "uncertainty: 'ninguna' no es válido"),
        ("source", "humano", "source: 'humano' no es válido"),
        ("material_ids", [], "material_ids: se necesita al menos 1 elemento"),
    ],
)
def test_rechaza_estructura_invalida(campo, valor, fragmento):
    with pytest.raises(RecommendationValidationError, match=fragmento):
        parse_recommendation(_rec(**{campo: valor}))


def test_rechaza_campo_desconocido():
    # Un campo como "auto_publish" no existe en el contrato: se rechaza.
    data = _rec()
    data["auto_publish"] = True
    with pytest.raises(RecommendationValidationError, match="campos desconocidos: auto_publish"):
        parse_recommendation(data)


def test_rechaza_evidencia_incompleta():
    data = _rec()
    del data["evidence"][0]["post_ids"]
    with pytest.raises(RecommendationValidationError, match=r"evidence\[0\]: faltan campos obligatorios: post_ids"):
        parse_recommendation(data)


# --- Guardrails: recomendación correcta -------------------------------------


def test_recomendacion_que_respeta_el_perfil_esta_permitida():
    informe = _revisar()
    assert informe.allowed is True
    assert informe.blocking == ()
    assert informe.warnings == ()


def test_limites_solo_texto_siempre_piden_revision_humana():
    # B-01 y B-03 no tienen parte estructurada: nunca se dan por cumplidos.
    revision = _revisar().needs_human_review
    assert len(revision) == 2
    assert revision[0].startswith("B-01:")
    assert revision[1].startswith("B-03:")


# --- Guardrails: bloqueos ---------------------------------------------------


def test_bloquea_material_bloqueado_por_un_limite():
    # M-03 (demo sin terminar) está bloqueado por B-02.
    informe = _revisar(format="reel", material_ids=["M-01", "M-03"])
    assert informe.allowed is False
    assert (
        'el material \'M-03\' está bloqueado por el límite B-02 '
        '("No publicar fragmentos de canciones sin terminar.")'
    ) in informe.blocking


def test_bloquea_material_con_tag_bloqueado():
    # Perfil propio: un límite que bloquea el tag "retrato".
    data = _perfil_con_limite_de_tag("retrato")
    rec = parse_recommendation(_rec(material_ids=["M-01"]))
    informe = check_recommendation(rec, data, HOY)
    assert "el material 'M-01' tiene tags bloqueados por el límite B-01: retrato" in informe.blocking


def _perfil_con_limite_de_tag(tag):
    """Perfil mínimo con un límite que bloquea un tag."""
    return parse_artist_profile(
        {
            "id": "a", "name": "A", "description": "d", "disciplines": ["x"],
            "themes": ["t"], "languages": ["es"], "data_origin": "synthetic",
            "goals": [{"id": "G-01", "description": "g", "project_ids": ["P-01"]}],
            "boundaries": [{"id": "B-01", "description": "b", "blocked_tags": [tag]}],
            "projects": [{"id": "P-01", "title": "p", "kind": "song", "status": "s", "description": "d"}],
            "materials": [
                {"id": "M-01", "kind": "image", "title": "t", "provenance": "p",
                 "description": "d", "project_id": "P-01", "tags": ["retrato"]},
                {"id": "M-02", "kind": "text", "title": "t", "provenance": "p",
                 "description": "d", "project_id": "P-01"},
            ],
        }
    )


@pytest.mark.parametrize(
    ("cambios", "bloqueo"),
    [
        ({"goal_id": "G-99"}, "el objetivo 'G-99' no existe en el perfil"),
        ({"project_id": "P-99"}, "el proyecto 'P-99' no existe en el perfil"),
        ({"material_ids": ["M-01", "M-99"]}, "el material 'M-99' no existe en el perfil"),
        ({"window_start": "2026-10-20", "window_end": "2026-10-20"},
         "la ventana empieza el 2026-10-20, antes de hoy (2026-10-27)"),
        # Una imagen con solo un texto (M-02) no tiene nada que mostrar.
        ({"format": "image", "material_ids": ["M-02"]},
         "el formato 'image' necesita al menos un material de tipo image"),
        # Un reel con solo audio (M-03 es audio, y además está bloqueado).
        ({"format": "reel", "material_ids": ["M-03"]},
         "el formato 'reel' necesita al menos un material de tipo image o video"),
        ({"evidence": [], "uncertainty": "baja"},
         "declara incertidumbre 'baja' sin ninguna evidencia de datos"),
    ],
)
def test_bloqueos(cambios, bloqueo):
    informe = _revisar(**cambios)
    assert informe.allowed is False
    assert bloqueo in informe.blocking


def test_reune_todos_los_bloqueos_a_la_vez():
    # No se detiene en el primero: quien corrija debe ver todo.
    informe = _revisar(
        format="reel", material_ids=["M-03"], goal_id="G-99",
        evidence=[], uncertainty="baja",
    )
    assert len(informe.blocking) == 4


# --- Guardrails: advertencias -----------------------------------------------


def test_advierte_ventana_en_lunes():
    informe = _revisar(window_start="2026-11-02", window_end="2026-11-02")
    assert informe.allowed is True  # Una preferencia no bloquea.
    assert informe.warnings == (
        'la ventana cae solo en lunes; PR-01 ("Prefiero no publicar los lunes.")',
    )


def test_advierte_ventana_que_incluye_un_lunes():
    # Del domingo 1 al martes 3 de noviembre: incluye el lunes 2.
    informe = _revisar(window_start="2026-11-01", window_end="2026-11-03")
    assert informe.warnings[0].startswith("la ventana incluye un lunes")


def test_advierte_formato_distinto_al_preferido():
    informe = _revisar(format="reel")
    assert informe.allowed is True
    assert informe.warnings == (
        "formato 'reel', pero PR-02 prefiere 'carousel' "
        '("Prefiero carruseles a publicaciones de una sola imagen.")',
    )


def test_advierte_falta_de_evidencia():
    informe = _revisar(evidence=[], uncertainty="alta")
    assert informe.allowed is True
    assert "sin evidencia de datos: se basa en objetivos o preferencias" in informe.warnings


def test_advierte_material_de_otro_proyecto():
    # M-04 pertenece a P-02, pero la recomendación es del proyecto P-01.
    informe = _revisar(material_ids=["M-01", "M-04"])
    assert "el material 'M-04' pertenece al proyecto 'P-02', no a 'P-01'" in informe.warnings


def test_advierte_objetivo_de_otro_proyecto():
    # G-02 se relaciona con P-02, pero la recomendación es del proyecto P-01.
    informe = _revisar(goal_id="G-02")
    assert "el objetivo 'G-02' se relaciona con P-02, no con 'P-01'" in informe.warnings


# --- Informe en texto -------------------------------------------------------


def test_describe_guardrails():
    texto = describe_guardrails(_revisar(material_ids=["M-03", "M-01"], format="reel"))
    assert texto.startswith("REC-001: BLOQUEADA")
    assert "✗ el material 'M-03' está bloqueado por el límite B-02" in texto
    assert "⚠ formato 'reel', pero PR-02 prefiere 'carousel'" in texto
    assert "? B-01:" in texto


# --- Verificación de evidencia (sub-paso 5c) --------------------------------
# Valores reales calculados con un script aparte (sin Genevieve) el 27 de
# octubre de 2026, con las publicaciones comparables del dataset sintético:
#   save_rate por formato:
#     carousel: POST-002, POST-006, POST-010  n=3  mediana=0.0454545...
#     image:    POST-001, POST-008            n=2  mediana=0.0157142...
#     reel:     POST-003, POST-007            n=2  mediana=0.0182472...


def _revision_completa(**cambios):
    """Revisión completa (perfil + evidencia) con los datos sintéticos."""
    rec = parse_recommendation(_rec(**cambios))
    return review_recommendation(rec, _perfil(), load_posts(POSTS_SINTETICOS), HOY)


def _evidencia(**cambios) -> list:
    """Evidencia real de carruseles en save_rate, con cambios opcionales."""
    ref = {
        "attribute": "format",
        "measure": "save_rate",
        "group": "carousel",
        "n": 3,
        "median": 0.0455,
        "post_ids": ["POST-002", "POST-006", "POST-010"],
    }
    ref.update(cambios)
    return [ref]


def test_evidencia_real_se_acepta():
    informe = _revision_completa()
    assert informe.allowed is True
    assert informe.warnings == ()


def test_bloquea_evidencia_inventada():
    # n, mediana y publicaciones que no coinciden con los datos.
    informe = _revision_completa(evidence=_evidencia(n=5, median=0.25, post_ids=["POST-002", "POST-006"]))
    assert informe.allowed is False
    bloqueo = informe.blocking[0]
    assert "no coincide con los datos" in bloqueo
    assert "n citado 5, real 3" in bloqueo
    assert "mediana citada 0.25, real 0.0454545" in bloqueo
    assert "publicaciones citadas POST-002, POST-006, reales POST-002, POST-006, POST-010" in bloqueo


def test_acepta_mediana_redondeada_pero_no_alterada():
    # 0.0455 está a menos del 1 % del valor real (0.04545...): se acepta.
    assert _revision_completa(evidence=_evidencia(median=0.0455)).allowed is True
    # 0.05 está a un 10 %: ya no es redondeo, es otro número.
    assert _revision_completa(evidence=_evidencia(median=0.05)).allowed is False


def test_el_orden_de_las_publicaciones_no_importa():
    evidencia = _evidencia(post_ids=["POST-010", "POST-002", "POST-006"])
    assert _revision_completa(evidence=evidencia).allowed is True


@pytest.mark.parametrize(
    ("cambios", "bloqueo"),
    [
        ({"group": "video"}, "ese grupo no existe en los datos"),
        ({"attribute": "color"}, "la característica 'color' no existe"),
        ({"measure": "engagement_rate"}, "la métrica o tasa 'engagement_rate' no existe"),
    ],
)
def test_bloquea_evidencia_que_no_se_puede_recalcular(cambios, bloqueo):
    informe = _revision_completa(evidence=_evidencia(**cambios))
    assert any(bloqueo in b for b in informe.blocking)


def test_grupo_pequeno_exige_incertidumbre_alta():
    # Imágenes en save_rate: n=2, por debajo del mínimo de 3.
    evidencia = _evidencia(group="image", n=2, median=0.0157, post_ids=["POST-001", "POST-008"])
    con_media = _revision_completa(format="image", material_ids=["M-01"], evidence=evidencia)
    assert any("la incertidumbre debe ser 'alta', no 'media'" in b for b in con_media.blocking)

    con_alta = _revision_completa(
        format="image", material_ids=["M-01"], evidence=evidencia, uncertainty="alta"
    )
    assert con_alta.allowed is True


def test_advierte_evidencia_de_otro_formato():
    # Se cita evidencia de carruseles para recomendar una imagen.
    informe = _revision_completa(format="image", material_ids=["M-01"])
    assert any("la evidencia es sobre 'carousel', pero se recomienda 'image'" in w for w in informe.warnings)


def _posts_confundidos():
    """Colaboraciones = reels; sin colaboración = imágenes (confusión total).

    like_rate: colaboraciones 0.3, 0.4, 0.5 (mediana 0.4);
               sin colaboración 0.1, 0.2, 0.3 (mediana 0.2).
    """
    def post(post_id, post_format, colaboracion, likes):
        return {
            "id": post_id, "published_at": "2026-10-01T19:00:00-06:00",
            "format": post_format, "is_collaboration": colaboracion,
            "data_origin": "synthetic",
            "metrics": {"collected_at": "2026-10-08T19:00:00-06:00", "reach": 100, "likes": likes},
        }
    return parse_posts([
        post("C1", "reel", True, 30), post("C2", "reel", True, 40), post("C3", "reel", True, 50),
        post("N1", "image", False, 10), post("N2", "image", False, 20), post("N3", "image", False, 30),
    ])


def test_confusion_no_permite_incertidumbre_baja():
    evidencia = _evidencia(
        attribute="collaboration", measure="like_rate", group="colaboración",
        n=3, median=0.4, post_ids=["C1", "C2", "C3"],
    )
    rec = parse_recommendation(_rec(evidence=evidencia, uncertainty="baja"))
    informe = verify_evidence(rec, _posts_confundidos(), _perfil())
    assert any("posibles variables de confusión; no permite incertidumbre 'baja'" in b for b in informe.blocking)
    # La advertencia de confusión se muestra también a la artista.
    assert any("los grupos también difieren en formato" in w for w in informe.warnings)


def test_datos_incoherentes_con_el_perfil_lanzan_error():
    # Publicaciones "real" con un perfil sintético: el problema está en los
    # datos, no en la recomendación, así que se lanza un error.
    data = [{
        "id": "R1", "published_at": "2026-10-01T19:00:00-06:00", "format": "image",
        "is_collaboration": False, "data_origin": "real",
    }]
    rec = parse_recommendation(_rec())
    with pytest.raises(PostValidationError, match="no se mezclan datos sintéticos y reales"):
        verify_evidence(rec, parse_posts(data), _perfil())


# --- Correcciones del sub-paso 5f -------------------------------------------


def test_limite_no_se_salta_con_mayusculas_ni_otra_forma_unicode():
    # Se construye el Material directamente (sin pasar por la carga del
    # perfil, que ya normaliza): la comparación también debe normalizar.
    from dataclasses import replace

    perfil = _perfil()
    limite = replace(perfil.boundaries[0], blocked_tags=("familia", "canción"))
    for tag in ("Familia", "FAMILIA", "Canción"):
        m01 = replace(perfil.materials[0], tags=(tag,))
        materiales = (m01,) + perfil.materials[1:]
        perfil_mod = replace(perfil, boundaries=(limite,) + perfil.boundaries[1:], materials=materiales)
        reporte = check_recommendation(parse_recommendation(_rec()), perfil_mod, HOY)
        assert any("tiene tags bloqueados por el límite" in b for b in reporte.blocking), tag


def test_mediana_de_conteo_inventada_se_bloquea():
    # reach de los carruseles: mediana real 750 (POST-002, POST-006, POST-010).
    # Con el 1 % relativo, 757 pasaba como "redondeo"; con ±0.5 se bloquea.
    posts = load_posts(POSTS_SINTETICOS)
    inventada = parse_recommendation(_rec(evidence=_evidencia(measure="reach", median=757)))
    informe = verify_evidence(inventada, posts, _perfil())
    assert any("mediana citada 757, real 750" in b for b in informe.blocking)

    exacta = parse_recommendation(_rec(evidence=_evidencia(measure="reach", median=750)))
    assert verify_evidence(exacta, posts, _perfil()).blocking == ()
