"""Pruebas de las estadísticas descriptivas (src/genevieve/stats.py).

Todos los datos son sintéticos.

Dos tipos de pruebas:
    1. Con publicaciones mínimas construidas aquí, con números fáciles de
       calcular de cabeza (10, 20, 60...), para probar cada regla.
    2. Con el dataset sintético del repo, comparando contra valores
       calculados de forma independiente (leyendo el JSON directamente,
       sin usar stats.py) y anotados en cada prueba.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_stats.py
"""

# Path sirve para construir rutas de archivo.
from pathlib import Path

import pytest

from genevieve.posts import load_posts, parse_posts
from genevieve.stats import (
    MetricSummary,
    count_by_format,
    describe,
    summarize_all,
    summarize_by_format,
    summarize_metric,
)

POSTS_SINTETICOS = Path(__file__).parent.parent / "data" / "synthetic" / "posts.json"


def _posts(*especificaciones: tuple) -> tuple:
    """Construye publicaciones mínimas a partir de (formato, métricas).

    *especificaciones recibe cualquier cantidad de argumentos y los junta
    en una tupla. Cada uno es (formato, métricas), donde métricas es un
    diccionario o None (publicación sin métricas). Ejemplo:

        _posts(("image", {"likes": 10}), ("reel", None))
    """
    data = []
    # enumerate(..., start=1) numera desde 1: POST-1, POST-2, ...
    for i, (post_format, metrics) in enumerate(especificaciones, start=1):
        if metrics is not None:
            # Añadimos la fecha de medición obligatoria. {**a, **b} une
            # dos diccionarios en uno nuevo.
            metrics = {"collected_at": "2026-10-27T12:00:00-06:00", **metrics}
        data.append(
            {
                "id": f"POST-{i}",
                "published_at": "2026-10-20T19:00:00-06:00",
                "format": post_format,
                "is_collaboration": False,
                "metrics": metrics,
                "data_origin": "synthetic",
            }
        )
    # Reutilizamos la validación real de posts.py: si construyéramos
    # publicaciones inválidas por error, la prueba fallaría aquí.
    return parse_posts(data)


# --- Reglas de faltantes ----------------------------------------------------


def test_faltante_se_excluye_y_no_cuenta_como_cero():
    posts = _posts(
        ("image", {"likes": 10}),
        ("image", {"likes": 20}),
        ("image", {"likes": None}),  # faltante
        ("image", {"likes": 60}),
    )
    resumen = summarize_metric(posts, "likes")

    # Si el faltante contara como 0, la media sería 90 / 4 = 22.5.
    # Excluyéndolo, la media correcta es 90 / 3 = 30.
    assert resumen == MetricSummary(
        metric="likes", available=3, missing=1, mean=30, median=20, minimum=10, maximum=60
    )


def test_cero_real_si_se_cuenta():
    posts = _posts(("image", {"shares": 0}), ("image", {"shares": 10}))
    resumen = summarize_metric(posts, "shares")
    assert resumen.available == 2
    assert resumen.mean == 5
    assert resumen.minimum == 0


def test_publicacion_sin_metricas_cuenta_como_faltante():
    posts = _posts(("reel", {"reach": 100}), ("reel", None))
    resumen = summarize_metric(posts, "reach")
    assert resumen.available == 1
    assert resumen.missing == 1


def test_metrica_que_no_aplica_no_cuenta_como_faltante():
    # Una imagen no tiene tiempo de reproducción: no es un faltante.
    posts = _posts(("image", {"likes": 5}), ("reel", {"avg_watch_time_seconds": 6.0}))
    resumen = summarize_metric(posts, "avg_watch_time_seconds")
    assert resumen.available == 1
    assert resumen.missing == 0


def test_metrica_que_no_aplica_a_historias_no_cuenta_como_faltante():
    # Una historia no tiene guardados: no es un faltante.
    posts = _posts(("story", {"reach": 50}), ("image", {"saves": 10}))
    resumen = summarize_metric(posts, "saves")
    assert resumen.available == 1
    assert resumen.missing == 0


def test_sin_datos_devuelve_none_y_no_cero():
    posts = _posts(("image", {"saves": None}), ("image", None))
    resumen = summarize_metric(posts, "saves")
    assert resumen == MetricSummary("saves", 0, 2, None, None, None, None)
    assert describe(resumen) == "saves: n=0, faltantes=2, sin datos"


# --- Cálculos ---------------------------------------------------------------


def test_mediana_con_cantidad_par_promedia_los_dos_centrales():
    # Ordenados: 10, 20, 40, 100. Centrales: 20 y 40 -> mediana 30.
    posts = _posts(*[("image", {"likes": n}) for n in (100, 10, 40, 20)])
    assert summarize_metric(posts, "likes").median == 30


def test_mediana_resiste_un_valor_extremo():
    # Un solo valor muy alto mueve mucho la media, pero no la mediana.
    posts = _posts(*[("reel", {"reach": n}) for n in (100, 110, 120, 5000)])
    resumen = summarize_metric(posts, "reach")
    assert resumen.mean == 1332.5
    assert resumen.median == 115


def test_rechaza_metrica_desconocida():
    with pytest.raises(ValueError, match="métrica desconocida: 'impressions'"):
        summarize_metric(_posts(("image", {"likes": 1})), "impressions")


# --- Resúmenes agrupados ----------------------------------------------------


def test_summarize_all_omite_metricas_que_no_aplican():
    posts = _posts(("image", {"likes": 1}), ("carousel", {"likes": 2}))
    nombres = [resumen.metric for resumen in summarize_all(posts)]
    # Sin reels ni historias, no aparecen sus métricas exclusivas.
    assert "avg_watch_time_seconds" not in nombres
    assert "story_exits" not in nombres
    # Las métricas generales sí aparecen, en el orden de los informes.
    assert nombres[:3] == ["reach", "views", "follows"]


def test_summarize_by_format_separa_por_formato():
    posts = _posts(
        ("image", {"likes": 10}),
        ("reel", {"likes": 100}),
        ("image", {"likes": 30}),
    )
    por_formato = summarize_by_format(posts)

    # Solo aparecen los formatos presentes, en orden alfabético.
    assert list(por_formato) == ["image", "reel"]
    # next(...) busca el primer resumen cuyo nombre sea "likes".
    likes_imagen = next(r for r in por_formato["image"] if r.metric == "likes")
    assert likes_imagen.mean == 20


def test_count_by_format_incluye_formatos_sin_publicaciones():
    posts = _posts(("reel", None), ("reel", None), ("image", None))
    assert count_by_format(posts) == {"carousel": 0, "image": 1, "reel": 2, "story": 0}


def test_describe_formatea_una_linea_legible():
    resumen = MetricSummary("reach", 3, 1, 1000 / 3, 300.0, 100, 600)
    assert describe(resumen) == (
        "reach: n=3, faltantes=1, media=333.33, mediana=300, mín=100, máx=600"
    )


# --- Dataset sintético contra cálculo independiente -------------------------
# Valores esperados calculados leyendo data/synthetic/posts.json con un
# script aparte (sin stats.py) el 27 de octubre de 2026.
#
# pytest.approx(x) compara números decimales con un pequeño margen, por
# el mismo motivo que _SHARE_TOLERANCE en posts.py: los decimales de la
# computadora son aproximados.


def test_dataset_sintetico_reach():
    # Valores: 180, 260, 300, 420, 510, 640, 690, 750, 880, 1600, 2300
    # (POST-012 no tiene métricas). Suma 8530 / 11.
    resumen = summarize_metric(load_posts(POSTS_SINTETICOS), "reach")
    assert resumen.available == 11
    assert resumen.missing == 1
    assert resumen.mean == pytest.approx(8530 / 11)
    assert resumen.median == 640
    assert (resumen.minimum, resumen.maximum) == (180, 2300)


def test_dataset_sintetico_saves():
    # Valores: 3, 9, 25, 31, 35, 40, 48. Faltan 3: POST-005 y POST-009
    # (null) y POST-012 (sin métricas). Las historias (POST-004, POST-011)
    # NO cuentan como faltantes: saves no aplica a historias.
    resumen = summarize_metric(load_posts(POSTS_SINTETICOS), "saves")
    assert resumen.available == 7
    assert resumen.missing == 3
    assert resumen.mean == pytest.approx(191 / 7)
    assert resumen.median == 31


def test_dataset_sintetico_comments_no_cuenta_historias():
    # comments aplica a 10 publicaciones (todas menos las 2 historias).
    # Solo falta POST-012 (sin métricas).
    resumen = summarize_metric(load_posts(POSTS_SINTETICOS), "comments")
    assert resumen.available == 9
    assert resumen.missing == 1
    assert resumen.mean == pytest.approx(77 / 9)


def test_dataset_sintetico_shares_incluye_historias():
    # shares SÍ aplica a historias. Valores: 0, 1, 1, 2, 3, 5, 6, 9, 11, 22.
    # Faltan 2: POST-011 (historia con null) y POST-012 (sin métricas).
    # Mediana con n=10 (par): promedio de 3 y 5 = 4.
    resumen = summarize_metric(load_posts(POSTS_SINTETICOS), "shares")
    assert resumen.available == 10
    assert resumen.missing == 2
    assert resumen.mean == pytest.approx(60 / 10)
    assert resumen.median == 4


def test_dataset_sintetico_tiempo_de_reproduccion_solo_en_reels():
    # 4 reels: 6.2, 4.8, 5.1 y POST-012 sin métricas.
    resumen = summarize_metric(load_posts(POSTS_SINTETICOS), "avg_watch_time_seconds")
    assert resumen.available == 3
    assert resumen.missing == 1
    assert resumen.mean == pytest.approx(16.1 / 3)
    assert resumen.median == 5.1


def test_dataset_sintetico_conteo_por_formato():
    assert count_by_format(load_posts(POSTS_SINTETICOS)) == {
        "carousel": 3,
        "image": 3,
        "reel": 4,
        "story": 2,
    }
