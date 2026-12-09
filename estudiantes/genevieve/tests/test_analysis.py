"""Pruebas del análisis descriptivo (src/genevieve/analysis.py).

Todos los datos son sintéticos.

Igual que en test_stats.py:
    1. Publicaciones mínimas construidas aquí, con fechas y números
       fáciles de comprobar de cabeza.
    2. El dataset sintético del repo, comparado contra valores calculados
       con un script aparte (sin usar Genevieve) y anotados en cada prueba.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_analysis.py
"""

# Path sirve para construir rutas de archivo.
from pathlib import Path

import pytest

from genevieve.analysis import (
    CAUSALITY_NOTE,
    MEASUREMENT_WINDOWS_DAYS,
    ComparabilityResult,
    Exclusion,
    compare_groups,
    compute_rate,
    describe_comparison,
    filter_comparable,
    local_published_at,
    measurement_age_days,
    rate_applies,
)
from genevieve.posts import load_posts, parse_post

POSTS_SINTETICOS = Path(__file__).parent.parent / "data" / "synthetic" / "posts.json"


def _post(
    post_format: str = "image",
    published_at: str = "2026-10-20T19:00:00-06:00",
    collected_at: str | None = "2026-10-27T19:00:00-06:00",
    post_id: str = "POST-1",
    is_collaboration: bool = False,
    tags: tuple = (),
    **metrics,
):
    """Construye una publicación mínima válida.

    collected_at=None crea una publicación sin métricas.
    **metrics recibe métricas con nombre, p. ej. likes=10, reach=100, y
    las junta en un diccionario.
    """
    data = {
        "id": post_id,
        "published_at": published_at,
        "format": post_format,
        "is_collaboration": is_collaboration,
        "tags": list(tags),
        "data_origin": "synthetic",
        "metrics": None if collected_at is None else {"collected_at": collected_at, **metrics},
    }
    # Usamos la validación real de posts.py: si construyéramos una
    # publicación inválida por error, la prueba fallaría aquí.
    return parse_post(data)


# --- Edad de medición -------------------------------------------------------


def test_edad_de_medicion_en_dias():
    # Del 20 a las 19:00 al 27 a las 19:00: exactamente 7 días.
    assert measurement_age_days(_post()) == 7.0


def test_edad_de_medicion_con_horas():
    # Del 20 a las 19:00 al 27 a las 07:00: 6 días y 12 horas = 6.5 días.
    assert measurement_age_days(_post(collected_at="2026-10-27T07:00:00-06:00")) == 6.5


def test_edad_de_medicion_respeta_zonas_horarias():
    # Las 18:00 en Ciudad de México (-06:00) son las 00:00 del día
    # siguiente en UTC (+00:00): es el mismo instante, así que la edad es 0.
    post = _post(
        published_at="2026-10-20T18:00:00-06:00",
        collected_at="2026-10-21T00:00:00+00:00",
    )
    assert measurement_age_days(post) == 0.0


def test_edad_de_medicion_sin_metricas_es_none():
    assert measurement_age_days(_post(collected_at=None)) is None


# --- Filtro de comparabilidad -----------------------------------------------


def test_incluye_publicacion_dentro_de_su_ventana():
    resultado = filter_comparable((_post(),))
    assert [p.id for p in resultado.included] == ["POST-1"]
    assert resultado.excluded == ()


def test_los_extremos_de_la_ventana_se_incluyen():
    # Exactamente 6 y exactamente 8 días: ambos dentro.
    seis = _post(post_id="SEIS", collected_at="2026-10-26T19:00:00-06:00")
    ocho = _post(post_id="OCHO", collected_at="2026-10-28T19:00:00-06:00")
    assert len(filter_comparable((seis, ocho)).included) == 2


def test_excluye_medicion_demasiado_temprana_con_razon():
    post = _post(post_format="reel", collected_at="2026-10-21T19:00:00-06:00")
    resultado = filter_comparable((post,))
    assert resultado.included == ()
    assert resultado.excluded == (
        Exclusion("POST-1", "medida a 1.0 días; para reels se esperaban entre 6 y 8 días"),
    )


def test_excluye_medicion_demasiado_tardia():
    post = _post(collected_at="2026-11-05T19:00:00-06:00")  # 16 días
    resultado = filter_comparable((post,))
    assert resultado.excluded[0].reason.startswith("medida a 16.0 días")


def test_excluye_publicacion_sin_metricas_con_razon():
    resultado = filter_comparable((_post(collected_at=None),))
    assert resultado.excluded == (Exclusion("POST-1", "sin métricas"),)


def test_historia_usa_su_propia_ventana():
    # Una historia medida a 1 día está dentro de su ventana (0.5 a 2)...
    historia = _post(post_format="story", collected_at="2026-10-21T19:00:00-06:00")
    assert len(filter_comparable((historia,)).included) == 1
    # ...pero una medida a 7 días, no.
    tardia = _post(post_format="story")
    assert "para historias se esperaban entre 0.5 y 2 días" in filter_comparable((tardia,)).excluded[0].reason


def test_se_puede_usar_otra_ventana():
    # Con una ventana más estricta (7 a 7.5 días), 6.5 días queda fuera.
    post = _post(collected_at="2026-10-27T07:00:00-06:00")
    ventanas = {**MEASUREMENT_WINDOWS_DAYS, "image": (7, 7.5)}
    assert len(filter_comparable((post,), windows=ventanas).excluded) == 1


def test_formato_sin_ventana_es_un_error():
    ventanas = {"reel": (6, 8)}  # Falta "image".
    with pytest.raises(ValueError, match="no hay ventana de medición para el formato 'image'"):
        filter_comparable((_post(),), windows=ventanas)


def test_ninguna_publicacion_se_pierde():
    # Cada publicación termina en exactamente una de las dos listas.
    posts = (
        _post(post_id="A"),
        _post(post_id="B", collected_at=None),
        _post(post_id="C", collected_at="2026-10-21T19:00:00-06:00"),
    )
    resultado = filter_comparable(posts)
    ids = [p.id for p in resultado.included] + [e.post_id for e in resultado.excluded]
    assert sorted(ids) == ["A", "B", "C"]


# --- Tasas por alcance ------------------------------------------------------


def test_tasa_es_numerador_entre_alcance():
    assert compute_rate(_post(likes=25, reach=100), "like_rate") == 0.25


def test_numerador_cero_da_tasa_cero_real():
    assert compute_rate(_post(shares=0, reach=100), "share_rate") == 0.0


def test_tasa_es_none_si_falta_el_numerador():
    assert compute_rate(_post(likes=None, reach=100), "like_rate") is None


def test_tasa_es_none_si_falta_el_alcance():
    assert compute_rate(_post(likes=25), "like_rate") is None


def test_tasa_es_none_si_el_alcance_es_cero():
    # Dividir entre 0 no tiene sentido: no es 0 ni infinito, es "no disponible".
    assert compute_rate(_post(likes=0, reach=0), "like_rate") is None


def test_tasa_es_none_sin_metricas():
    assert compute_rate(_post(collected_at=None), "like_rate") is None


def test_save_rate_no_aplica_a_historias():
    historia = _post(post_format="story", collected_at="2026-10-21T19:00:00-06:00", reach=100)
    assert rate_applies("save_rate", "story") is False
    assert rate_applies("like_rate", "story") is True
    assert compute_rate(historia, "save_rate") is None


def test_tasa_desconocida_es_un_error():
    with pytest.raises(ValueError, match="tasa desconocida: 'engagement_rate'"):
        compute_rate(_post(), "engagement_rate")


# --- Dataset sintético contra cálculo independiente -------------------------
# Edades calculadas con un script aparte (sin Genevieve) el 27 de octubre
# de 2026: POST-009 se midió a 1.0 días (reel) y POST-012 no tiene métricas.
# El resto está entre 6.6 y 7.0 días (historias: 1.0).


def test_dataset_sintetico_comparabilidad():
    resultado = filter_comparable(load_posts(POSTS_SINTETICOS))

    assert isinstance(resultado, ComparabilityResult)
    assert [p.id for p in resultado.included] == [
        "POST-001", "POST-002", "POST-003", "POST-004", "POST-005",
        "POST-006", "POST-007", "POST-008", "POST-010", "POST-011",
    ]
    assert resultado.excluded == (
        Exclusion("POST-009", "medida a 1.0 días; para reels se esperaban entre 6 y 8 días"),
        Exclusion("POST-012", "sin métricas"),
    )


def test_dataset_sintetico_tasas():
    posts = {p.id: p for p in load_posts(POSTS_SINTETICOS)}
    # POST-003: 210 likes / 2300 de alcance.
    assert compute_rate(posts["POST-003"], "like_rate") == pytest.approx(210 / 2300)
    # POST-008: 0 compartidos / 300 de alcance -> cero real.
    assert compute_rate(posts["POST-008"], "share_rate") == 0.0
    # POST-005: saves es null -> tasa no disponible.
    assert compute_rate(posts["POST-005"], "save_rate") is None


# --- Comparaciones por grupo (sub-paso 4b) ----------------------------------


def _grupo(comparacion, nombre):
    """Devuelve el GroupSummary de un grupo por su nombre."""
    # next(...) devuelve el primer elemento que cumple la condición.
    return next(g for g in comparacion.groups if g.group == nombre)


def test_publicacion_se_agrupa_en_hora_de_ciudad_de_mexico():
    # Las 02:00 del miércoles 21 en UTC son las 20:00 del martes 20 en -06:00.
    # (Comprobado con datetime.date(2026, 10, 20).weekday() -> 1 = martes.)
    post = _post(published_at="2026-10-21T02:00:00+00:00", collected_at="2026-10-28T02:00:00+00:00", likes=1, reach=10)
    local = local_published_at(post)
    assert (local.day, local.hour) == (20, 20)

    # En UTC sería miércoles por la madrugada; en Ciudad de México es martes por la noche.
    assert [g.group for g in compare_groups((post,), "weekday", "like_rate").groups] == ["martes"]
    assert [g.group for g in compare_groups((post,), "time_band", "like_rate").groups] == ["noche"]


def test_grupo_por_debajo_del_minimo_se_marca_y_advierte():
    posts = (
        _post(post_id="A", likes=10, reach=100),
        _post(post_id="B", likes=20, reach=100),
    )
    comparacion = compare_groups(posts, "format", "likes")
    grupo = _grupo(comparacion, "image")
    # El grupo se muestra, pero marcado como "no interpretar".
    assert grupo.below_minimum is True
    assert comparacion.warnings == ("grupo 'image': n=2, menor que el mínimo de 3; no interpretar",)


def test_se_puede_cambiar_el_minimo_por_grupo():
    posts = (_post(post_id="A", likes=10), _post(post_id="B", likes=20))
    comparacion = compare_groups(posts, "format", "likes", min_group_size=2)
    assert comparacion.warnings == ()


def test_grupo_solo_con_faltantes_aparece_sin_datos():
    posts = (_post(post_id="A", likes=None),)
    grupo = _grupo(compare_groups(posts, "format", "likes"), "image")
    assert grupo.summary.available == 0
    assert grupo.missing_post_ids == ("A",)
    assert grupo.summary.median is None


def test_advierte_variable_de_confusion():
    # Todas las colaboraciones son reels y todas las demás son imágenes:
    # comparar "colaboración" es lo mismo que comparar "formato".
    posts = (
        _post(post_id="C1", post_format="reel", is_collaboration=True, likes=50),
        _post(post_id="C2", post_format="reel", is_collaboration=True, likes=60),
        _post(post_id="N1", is_collaboration=False, likes=10),
        _post(post_id="N2", is_collaboration=False, likes=20),
    )
    comparacion = compare_groups(posts, "collaboration", "likes", min_group_size=2)
    assert comparacion.warnings == (
        "los grupos también difieren en formato (colaboración → reel; sin colaboración → image); "
        "la diferencia observada podría deberse a eso",
    )


def test_no_advierte_confusion_si_los_grupos_estan_mezclados():
    # Hay colaboraciones en reel e imagen: el formato no separa los grupos.
    posts = (
        _post(post_id="C1", post_format="reel", is_collaboration=True, likes=50),
        _post(post_id="C2", is_collaboration=True, likes=60),
        _post(post_id="N1", is_collaboration=False, likes=10),
        _post(post_id="N2", is_collaboration=False, likes=20),
    )
    assert compare_groups(posts, "collaboration", "likes", min_group_size=2).warnings == ()


def test_caracteristica_desconocida_es_un_error():
    with pytest.raises(ValueError, match="característica desconocida: 'color'"):
        compare_groups((_post(),), "color", "likes")


def test_medida_desconocida_es_un_error():
    with pytest.raises(ValueError, match="métrica o tasa desconocida: 'impressions'"):
        compare_groups((_post(),), "format", "impressions")


# Valores esperados del dataset sintético, calculados con un script aparte
# (sin Genevieve) el 27 de octubre de 2026. Publicaciones comparables:
# todas menos POST-009 (medida a 1 día) y POST-012 (sin métricas).


def test_dataset_like_rate_por_formato():
    comparacion = compare_groups(load_posts(POSTS_SINTETICOS), "format", "like_rate")

    # Orden alfabético: los grupos nunca se ordenan por su valor.
    assert [g.group for g in comparacion.groups] == ["carousel", "image", "reel", "story"]

    carrusel = _grupo(comparacion, "carousel")
    assert carrusel.post_ids == ("POST-002", "POST-006", "POST-010")
    assert carrusel.summary.median == pytest.approx(118 / 750)  # 0.1573
    assert carrusel.below_minimum is False

    reel = _grupo(comparacion, "reel")
    assert reel.post_ids == ("POST-003", "POST-007")
    assert reel.summary.median == pytest.approx((210 / 2300 + 160 / 1600) / 2)
    assert reel.below_minimum is True

    assert [e.post_id for e in comparacion.excluded] == ["POST-009", "POST-012"]
    assert comparacion.warnings == (
        "grupo 'reel': n=2, menor que el mínimo de 3; no interpretar",
        "grupo 'story': n=2, menor que el mínimo de 3; no interpretar",
    )
    assert comparacion.note == CAUSALITY_NOTE


def test_dataset_save_rate_excluye_historias_con_razon():
    comparacion = compare_groups(load_posts(POSTS_SINTETICOS), "collaboration", "save_rate")
    assert comparacion.excluded[-2:] == (
        Exclusion("POST-004", "save_rate no aplica a historias"),
        Exclusion("POST-011", "save_rate no aplica a historias"),
    )
    sin_colaboracion = _grupo(comparacion, "sin colaboración")
    # POST-005 tiene saves en null: está en el grupo, pero como faltante.
    assert sin_colaboracion.missing_post_ids == ("POST-005",)
    assert sin_colaboracion.summary.available == 6


def test_dataset_franjas_horarias():
    comparacion = compare_groups(load_posts(POSTS_SINTETICOS), "time_band", "reach")
    # Orden natural de las franjas; "madrugada" no aparece (no hay publicaciones).
    assert [(g.group, g.post_ids) for g in comparacion.groups] == [
        ("mañana", ("POST-004", "POST-011")),
        ("tarde", ("POST-003", "POST-008")),
        ("noche", ("POST-001", "POST-002", "POST-005", "POST-006", "POST-007", "POST-010")),
    ]


def test_dataset_dias_de_la_semana_en_orden_natural():
    comparacion = compare_groups(load_posts(POSTS_SINTETICOS), "weekday", "reach")
    assert [g.group for g in comparacion.groups] == [
        "lunes", "martes", "miércoles", "viernes", "sábado", "domingo",
    ]
    assert _grupo(comparacion, "sábado").post_ids == ("POST-001", "POST-008", "POST-011")


def test_dataset_proyecto_incluye_sin_proyecto():
    comparacion = compare_groups(load_posts(POSTS_SINTETICOS), "project", "reach")
    assert _grupo(comparacion, "sin proyecto").post_ids == ("POST-004", "POST-008")


def test_dataset_tags_advierte_publicaciones_en_varios_grupos():
    comparacion = compare_groups(load_posts(POSTS_SINTETICOS), "tag", "like_rate")
    # POST-003 tiene los tags "proceso" y "ciudad azul": cuenta en ambos.
    assert "POST-003" in _grupo(comparacion, "proceso").post_ids
    assert "POST-003" in _grupo(comparacion, "ciudad azul").post_ids
    assert (
        "una publicación puede tener varios tags y contar en varios grupos "
        "(POST-003, POST-006); los grupos no son independientes"
    ) in comparacion.warnings


def test_describe_comparison_es_trazable():
    comparacion = compare_groups(load_posts(POSTS_SINTETICOS), "collaboration", "save_rate")
    texto = describe_comparison(comparacion)
    # El aviso de causalidad siempre está.
    assert CAUSALITY_NOTE in texto
    # Las tasas se muestran como porcentaje y cada grupo nombra sus publicaciones.
    assert "colaboración: n=1, faltantes=0, mediana=1.6 %" in texto
    assert "sin dato: [POST-005]" in texto
    assert "⚠ no interpretar" in texto
    # Las exclusiones aparecen con su razón.
    assert "POST-004: save_rate no aplica a historias" in texto
