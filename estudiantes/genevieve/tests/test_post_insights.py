"""Pruebas del análisis dentro de cada publicación (src/genevieve/post_insights.py).

Todos los datos son sintéticos.

Igual que en test_analysis.py:
    1. Publicaciones mínimas construidas aquí, con curvas fáciles de leer.
    2. El dataset sintético del repo, comparado contra valores calculados
       con un script aparte (sin usar Genevieve).

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_post_insights.py
"""

# Path sirve para construir rutas de archivo.
from pathlib import Path

import pytest

from genevieve.post_insights import (
    LikePeak,
    RetentionCrossing,
    audience_summary,
    describe_post_insights,
    like_peak,
    retention_crossing,
)
from genevieve.posts import AudienceShare, load_posts, parse_post

POSTS_SINTETICOS = Path(__file__).parent.parent / "data" / "synthetic" / "posts.json"


def _reel(curva=None, momentos=None, audiencia=None, post_format="reel"):
    """Construye una publicación con curva, momentos de like y/o audiencia.

    curva:     lista de (segundo, porcentaje), p. ej. [(0, 100), (5, 40)].
    momentos:  lista de (segundo, likes).
    audiencia: diccionario como en el JSON, p. ej. {"country": {"MX": 0.7}}.
    """
    metrics = {"collected_at": "2026-10-27T19:00:00-06:00"}
    if curva is not None:
        # Comprensión de lista: convierte cada (s, p) en {"second": s, "percent": p}.
        metrics["retention_curve"] = [{"second": s, "percent": p} for s, p in curva]
    if momentos is not None:
        metrics["like_moments"] = [{"second": s, "likes": n} for s, n in momentos]
    if audiencia is not None:
        metrics["audience"] = audiencia
    return parse_post(
        {
            "id": "POST-1",
            "published_at": "2026-10-20T19:00:00-06:00",
            "format": post_format,
            "is_collaboration": False,
            "data_origin": "synthetic",
            "metrics": metrics,
        }
    )


# --- Retención --------------------------------------------------------------


def test_cruce_entre_dos_puntos():
    cruce = retention_crossing(_reel(curva=[(0, 100), (3, 70), (8, 45), (12, 30)]))
    # Se informa el intervalo (3 a 8), no un segundo exacto inventado.
    assert cruce == RetentionCrossing("POST-1", 50.0, True, 3.0, 70.0, 8.0, 45.0)


def test_un_punto_exactamente_en_el_umbral_cuenta_como_cruce():
    cruce = retention_crossing(_reel(curva=[(0, 100), (4, 50)]))
    assert (cruce.crossed, cruce.second_at) == (True, 4.0)


def test_curva_que_nunca_llega_al_umbral():
    cruce = retention_crossing(_reel(curva=[(0, 100), (5, 80), (10, 60)]))
    assert cruce.crossed is False
    assert cruce.second_at is None
    # Se informa el último punto medido, para decir "hasta aquí sabemos".
    assert (cruce.second_before, cruce.percent_before) == (10.0, 60.0)


def test_curva_que_ya_empieza_por_debajo():
    cruce = retention_crossing(_reel(curva=[(0, 45), (5, 30)]))
    assert cruce.second_before is None
    assert cruce.second_at == 0.0


def test_se_informa_el_primer_cruce_aunque_la_curva_suba_despues():
    # Baja a 40 en el segundo 5 y vuelve a 60 (repeticiones): cuenta el primer cruce.
    cruce = retention_crossing(_reel(curva=[(0, 100), (5, 40), (8, 60)]))
    assert cruce.second_at == 5.0


def test_se_puede_usar_otro_umbral():
    cruce = retention_crossing(_reel(curva=[(0, 100), (2, 74), (5, 51)]), threshold=75)
    assert (cruce.second_before, cruce.second_at) == (0.0, 2.0)


def test_umbral_invalido_es_un_error():
    with pytest.raises(ValueError, match="el umbral debe estar entre 0 y 100"):
        retention_crossing(_reel(curva=[(0, 100)]), threshold=120)


def test_sin_curva_devuelve_none():
    assert retention_crossing(_reel()) is None


# --- Momentos de like -------------------------------------------------------


def test_pico_de_likes():
    pico = like_peak(_reel(momentos=[(2, 10), (7, 40), (12, 5)]))
    assert pico == LikePeak("POST-1", 40, (7.0,), 55)


def test_pico_con_empate_informa_todos_los_segundos():
    pico = like_peak(_reel(momentos=[(2, 30), (7, 30), (12, 5)]))
    assert pico.seconds == (2.0, 7.0)


def test_sin_momentos_de_like_devuelve_none():
    assert like_peak(_reel()) is None


# --- Audiencia --------------------------------------------------------------


def test_audiencia_ordenada_y_limitada():
    publicacion = _reel(audiencia={"country": {"AR": 0.1, "MX": 0.6, "CO": 0.05, "ES": 0.15}})
    resumen = audience_summary(publicacion, "country", top=2)
    # De mayor a menor, solo las 2 primeras.
    assert resumen.top == (AudienceShare("MX", 0.6), AudienceShare("ES", 0.15))
    # Lo no desglosado se calcula con TODAS las reportadas: 1 - 0.9 = 0.1.
    assert resumen.unreported_share == pytest.approx(0.1)


def test_audiencia_sin_esa_dimension_devuelve_none():
    publicacion = _reel(audiencia={"country": {"MX": 0.9}})
    assert audience_summary(publicacion, "gender") is None


def test_audiencia_funciona_en_cualquier_formato():
    historia = _reel(audiencia={"country": {"MX": 0.9}}, post_format="story")
    assert audience_summary(historia, "country").top == (AudienceShare("MX", 0.9),)


def test_dimension_desconocida_es_un_error():
    with pytest.raises(ValueError, match="dimensión de audiencia desconocida: 'edad'"):
        audience_summary(_reel(), "edad")


def test_lo_no_desglosado_nunca_es_negativo():
    # 0.33 + 0.56 + 0.11 da 1.0000000000000002: lo no desglosado sería
    # -0.0000000000000002, y se muestra como 0.
    publicacion = _reel(audiencia={"country": {"MX": 0.33, "AR": 0.56, "CL": 0.11}})
    assert audience_summary(publicacion, "country").unreported_share == 0.0


# --- Dataset sintético contra cálculo independiente -------------------------
# Valores calculados con un script aparte (sin Genevieve) el 27 de
# octubre de 2026.


def test_dataset_retencion_de_los_reels():
    posts = {p.id: p for p in load_posts(POSTS_SINTETICOS)}
    # POST-003: 51 % en el segundo 5, 33 % en el 10.
    assert retention_crossing(posts["POST-003"]) == RetentionCrossing(
        "POST-003", 50.0, True, 5.0, 51.0, 10.0, 33.0
    )
    # POST-007: 66 % en el segundo 2, 40 % en el 5.
    cruce = retention_crossing(posts["POST-007"])
    assert (cruce.second_before, cruce.second_at) == (2.0, 5.0)
    # POST-009 es un reel sin curva.
    assert retention_crossing(posts["POST-009"]) is None


def test_dataset_pico_de_likes():
    posts = {p.id: p for p in load_posts(POSTS_SINTETICOS)}
    assert like_peak(posts["POST-003"]) == LikePeak("POST-003", 95, (9.0,), 166)


def test_dataset_audiencia_por_pais():
    posts = {p.id: p for p in load_posts(POSTS_SINTETICOS)}
    resumen = audience_summary(posts["POST-003"], "country")
    assert [s.label for s in resumen.top] == ["MX", "AR", "CO"]
    # MX 0.68 + AR 0.07 + CO 0.06 + ES 0.05 = 0.86 -> sin desglosar 0.14.
    assert resumen.unreported_share == pytest.approx(0.14)


def test_dataset_informe_es_trazable_y_no_inventa_el_segundo():
    texto = describe_post_insights(load_posts(POSTS_SINTETICOS))
    assert "no explica causas" in texto
    assert "POST-003 (reel):" in texto
    assert "retención: llega a 50 % o menos entre los segundos 5 y 10 (51 % → 33 %)" in texto
    assert "pico de likes: segundo 9 (95 de 166 likes registrados por momento)" in texto
    assert "audiencia (países): MX 68 %, AR 7 %, CO 6 %; sin desglosar 14 %" in texto
    # Las publicaciones sin estos datos no aparecen.
    assert "POST-001" not in texto
