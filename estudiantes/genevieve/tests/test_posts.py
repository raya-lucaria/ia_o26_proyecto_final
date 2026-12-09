"""Pruebas del modelo de publicaciones (src/genevieve/posts.py).

Todos los datos son sintéticos: no corresponden a publicaciones reales.

Mismo patrón que test_artist.py: tomar una publicación válida, romper
UNA sola cosa y comprobar que se rechaza con el mensaje correcto.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_posts.py
"""

# json sirve para escribir archivos JSON de prueba.
import json

# re.escape() se usa en _falla_con() (ver más abajo).
import re

# Counter cuenta cuántas veces aparece cada valor, p. ej. cada formato.
from collections import Counter

# fields() lista los campos de un dataclass.
from dataclasses import fields

# timedelta representa una duración, p. ej. "-6 horas".
from datetime import timedelta

# Path sirve para construir rutas de archivo.
from pathlib import Path

import pytest

from genevieve.artist import load_artist_profile
from genevieve.posts import (
    Audience,
    AudienceShare,
    METRIC_FORMATS,
    LikeMoment,
    Post,
    PostMetrics,
    PostValidationError,
    RetentionPoint,
    check_posts_against_profile,
    load_posts,
    parse_post,
    parse_posts,
)
from genevieve.validation import ValidationError

# Rutas de los datos sintéticos, calculadas a partir de este archivo
# (ver explicación en test_artist.py).
DATOS_SINTETICOS = Path(__file__).parent.parent / "data" / "synthetic"
POSTS_SINTETICOS = DATOS_SINTETICOS / "posts.json"
PERFIL_SINTETICO = DATOS_SINTETICOS / "artist_profile.json"


def _reel_valido() -> dict:
    """Reel sintético válido con métricas. Cada prueba recibe una copia nueva."""
    return {
        "id": "POST-001",
        # ISO 8601: fecha "T" hora y zona horaria (-06:00 = Ciudad de México).
        "published_at": "2026-10-20T19:30:00-06:00",
        "format": "reel",
        "is_collaboration": False,
        "caption": "el muelle de noche",
        "hashtags": ["#folk", "#cantautora"],
        "project_id": "P-01",
        "material_ids": ["M-01"],
        "tags": ["adelanto"],
        "metrics": {
            "collected_at": "2026-10-27T12:00:00-06:00",
            "reach": 850,
            "views": 1200,
            "likes": 96,
            "comments": 7,
            "shares": 4,
            "saves": None,  # Faltante a propósito.
            "avg_watch_time_seconds": 7.5,
        },
        "data_origin": "synthetic",
    }


def _historia_valida() -> dict:
    """Historia sintética válida: sin caption y con métricas de historia."""
    return {
        "id": "POST-002",
        "published_at": "2026-10-21T10:00:00-06:00",
        "format": "story",
        "is_collaboration": False,
        "metrics": {
            "collected_at": "2026-10-22T10:00:00-06:00",
            "reach": 300,
            "story_replies": 3,
            "story_exits": 25,
            "story_taps_forward": 80,
            "story_taps_back": 6,
        },
        "data_origin": "synthetic",
    }


def _falla_con(data: dict, fragmento: str) -> None:
    """Comprueba que la publicación se rechaza y que el mensaje contiene `fragmento`.

    re.escape() hace que "[", "]" y "." se busquen como texto literal
    (ver explicación en test_artist.py).
    """
    with pytest.raises(PostValidationError, match=re.escape(fragmento)):
        parse_post(data)


# --- Casos válidos ----------------------------------------------------------


def test_reel_valido_se_carga():
    post = parse_post(_reel_valido())

    assert isinstance(post, Post)
    assert post.format == "reel"
    assert post.is_collaboration is False
    assert post.hashtags == ("#folk", "#cantautora")
    # La fecha conserva su zona horaria: -6 horas respecto a UTC.
    assert post.published_at.utcoffset() == timedelta(hours=-6)
    assert isinstance(post.metrics, PostMetrics)
    assert post.metrics.reach == 850
    assert post.metrics.avg_watch_time_seconds == 7.5


def test_metrica_faltante_queda_como_none_y_no_como_cero():
    # La regla central de esta fase: faltante no es cero.
    post = parse_post(_reel_valido())
    # "saves" vino como null y "follows" no vino.
    assert post.metrics.saves is None
    assert post.metrics.follows is None


def test_publicacion_sin_metricas():
    # Sin el campo "metrics".
    data = _reel_valido()
    del data["metrics"]
    assert parse_post(data).metrics is None

    # Con "metrics": null.
    data = _reel_valido()
    data["metrics"] = None
    assert parse_post(data).metrics is None


def test_historia_valida_sin_caption():
    post = parse_post(_historia_valida())
    assert post.format == "story"
    assert post.caption is None
    assert post.metrics.story_exits == 25


def test_colaboracion_se_registra():
    data = _reel_valido()
    data["is_collaboration"] = True
    assert parse_post(data).is_collaboration is True


# --- Formato y fechas -------------------------------------------------------


def test_rechaza_formato_invalido():
    data = _reel_valido()
    data["format"] = "historia"
    _falla_con(data, "post.format: 'historia' no es válido")


def test_rechaza_fecha_sin_zona_horaria():
    data = _reel_valido()
    data["published_at"] = "2026-10-20T19:30:00"
    _falla_con(data, "post.published_at: la fecha debe incluir zona horaria")


def test_rechaza_fecha_mal_formada():
    data = _reel_valido()
    data["published_at"] = "20/10/2026"
    _falla_con(data, "post.published_at: '20/10/2026' no es una fecha ISO 8601")


def test_rechaza_metricas_medidas_antes_de_publicar():
    data = _reel_valido()
    data["metrics"]["collected_at"] = "2026-10-19T12:00:00-06:00"
    _falla_con(data, "post.metrics.collected_at: las métricas no pueden medirse antes")


def test_rechaza_metricas_sin_collected_at():
    data = _reel_valido()
    del data["metrics"]["collected_at"]
    _falla_con(data, "post.metrics: faltan campos obligatorios: collected_at")


# --- Valores de las métricas ------------------------------------------------


def test_rechaza_metrica_negativa():
    data = _reel_valido()
    data["metrics"]["likes"] = -3
    _falla_con(data, "post.metrics.likes: no puede ser negativo (-3)")


def test_rechaza_metrica_booleana():
    # En Python, True es técnicamente el número 1: hay que rechazarlo a propósito.
    data = _reel_valido()
    data["metrics"]["likes"] = True
    _falla_con(data, "post.metrics.likes: se esperaba un número entero o null")


def test_rechaza_metrica_como_texto():
    data = _reel_valido()
    data["metrics"]["likes"] = "96"
    _falla_con(data, "post.metrics.likes: se esperaba un número entero o null")


def test_rechaza_metrica_desconocida():
    # Una métrica que no está en el modelo (p. ej. un nombre antiguo o una errata).
    data = _reel_valido()
    data["metrics"]["impressions"] = 1500
    _falla_con(data, "post.metrics: campos desconocidos: impressions")


# --- Métricas según el formato ----------------------------------------------


def test_rechaza_tiempo_de_reproduccion_en_imagen():
    data = _reel_valido()
    data["format"] = "image"
    _falla_con(data, "post.metrics.avg_watch_time_seconds: solo aplica a reels")


def test_rechaza_metrica_de_historia_en_reel():
    data = _reel_valido()
    data["metrics"]["story_exits"] = 10
    _falla_con(data, "post.metrics.story_exits: solo aplica a historias")


def test_historia_acepta_reach_views_likes_shares_y_rewatches():
    data = _historia_valida()
    data["metrics"].update({"views": 400, "likes": 15, "shares": 2, "story_rewatches": 9})
    metrics = parse_post(data).metrics
    assert (metrics.views, metrics.likes, metrics.shares) == (400, 15, 2)
    assert metrics.story_rewatches == 9


def test_rechaza_comments_en_historia():
    # comments, follows y saves no aplican a historias.
    data = _historia_valida()
    data["metrics"]["comments"] = 4
    _falla_con(
        data,
        "post.metrics.comments: solo aplica a carruseles, imágenes y reels (formato: 'story')",
    )


def test_rechaza_saves_en_historia():
    data = _historia_valida()
    data["metrics"]["saves"] = 3
    _falla_con(data, "post.metrics.saves: solo aplica a carruseles, imágenes y reels")


def test_rechaza_rewatches_en_reel():
    data = _reel_valido()
    data["metrics"]["story_rewatches"] = 5
    _falla_con(data, "post.metrics.story_rewatches: solo aplica a historias (formato: 'reel')")


def test_metric_formats_cubre_todas_las_metricas_numericas():
    # La tabla METRIC_FORMATS debe tener exactamente una entrada por cada
    # campo numérico de PostMetrics. Si alguien añade una métrica a la
    # clase y olvida la tabla (o al revés), esta prueba falla.
    # fields() devuelve la lista de campos de un dataclass.
    no_numericos = {"collected_at", "retention_curve", "like_moments", "audience"}
    campos_numericos = {f.name for f in fields(PostMetrics)} - no_numericos
    assert set(METRIC_FORMATS) == campos_numericos


def test_acepta_null_en_metrica_que_no_aplica():
    # null significa "no aplica / no disponible": no es un error.
    data = _reel_valido()
    data["metrics"]["story_exits"] = None
    assert parse_post(data).metrics.story_exits is None


def test_rechaza_colaboracion_que_no_es_booleana():
    data = _reel_valido()
    data["is_collaboration"] = "sí"
    _falla_con(data, "post.is_collaboration: se esperaba true o false")


# --- Listas de publicaciones ------------------------------------------------


def test_parse_posts_lee_varias_publicaciones():
    posts = parse_posts([_reel_valido(), _historia_valida()])
    assert [post.id for post in posts] == ["POST-001", "POST-002"]


def test_parse_posts_rechaza_ids_duplicados():
    with pytest.raises(PostValidationError, match=re.escape("posts[1].id: id duplicado 'POST-001'")):
        parse_posts([_reel_valido(), _reel_valido()])


def test_parse_posts_usa_la_ruta_de_cada_publicacion():
    # El error de la segunda publicación debe decir "posts[1]", no "post".
    historia = _historia_valida()
    historia["format"] = "video"
    with pytest.raises(PostValidationError, match=re.escape("posts[1].format: 'video'")):
        parse_posts([_reel_valido(), historia])


def test_parse_posts_rechaza_si_no_es_lista():
    with pytest.raises(PostValidationError, match="se esperaba una lista de publicaciones"):
        parse_posts({"id": "POST-001"})


def test_post_validation_error_es_un_validation_error():
    # Gracias a la herencia, `except ValidationError` también atrapa los
    # errores de publicaciones.
    assert issubclass(PostValidationError, ValidationError)


# --- Series temporales del reel (sub-paso 3b) -------------------------------


def _reel_con_series() -> dict:
    """Reel válido con curva de retención, momentos de like y audiencia."""
    data = _reel_valido()
    data["metrics"]["retention_curve"] = [
        {"second": 0, "percent": 100},
        {"second": 3, "percent": 71},
        {"second": 10, "percent": 38.5},
    ]
    data["metrics"]["like_moments"] = [
        {"second": 4, "likes": 12},
        {"second": 15, "likes": 30},
    ]
    data["metrics"]["audience"] = {
        "gender": {"female": 0.58, "male": 0.38},
        "country": {"MX": 0.71, "AR": 0.08},
    }
    return data


def test_reel_con_series_y_audiencia_se_carga():
    metrics = parse_post(_reel_con_series()).metrics

    # Los puntos se convierten en objetos del modelo, con números decimales.
    assert metrics.retention_curve[1] == RetentionPoint(second=3.0, percent=71.0)
    assert metrics.like_moments == (
        LikeMoment(second=4.0, likes=12),
        LikeMoment(second=15.0, likes=30),
    )
    assert metrics.audience == Audience(
        gender=(AudienceShare("female", 0.58), AudienceShare("male", 0.38)),
        country=(AudienceShare("MX", 0.71), AudienceShare("AR", 0.08)),
    )


def test_series_ausentes_quedan_como_none():
    # El reel base no trae series: deben ser None, no listas vacías.
    metrics = parse_post(_reel_valido()).metrics
    assert metrics.retention_curve is None
    assert metrics.like_moments is None
    assert metrics.audience is None


def test_curva_de_retencion_puede_subir():
    # Las repeticiones del reel pueden hacer que el porcentaje suba.
    data = _reel_valido()
    data["metrics"]["retention_curve"] = [
        {"second": 0, "percent": 100},
        {"second": 5, "percent": 60},
        {"second": 8, "percent": 64},
    ]
    assert parse_post(data).metrics.retention_curve[2].percent == 64.0


def test_rechaza_segundos_desordenados():
    data = _reel_con_series()
    data["metrics"]["retention_curve"][2]["second"] = 2
    _falla_con(data, "post.metrics.retention_curve[2].second: los segundos deben ir en orden creciente")


def test_rechaza_segundo_repetido():
    data = _reel_con_series()
    data["metrics"]["like_moments"][1]["second"] = 4
    _falla_con(data, "post.metrics.like_moments[1].second: los segundos deben ir en orden creciente")


def test_rechaza_porcentaje_negativo():
    data = _reel_con_series()
    data["metrics"]["retention_curve"][1]["percent"] = -5
    _falla_con(data, "post.metrics.retention_curve[1].percent: no puede ser negativo (-5)")


def test_rechaza_likes_decimales_en_like_moments():
    data = _reel_con_series()
    data["metrics"]["like_moments"][0]["likes"] = 2.5
    _falla_con(data, "post.metrics.like_moments[0].likes: se esperaba un número entero")


def test_rechaza_lista_de_puntos_vacia():
    data = _reel_valido()
    data["metrics"]["retention_curve"] = []
    _falla_con(data, "post.metrics.retention_curve: la lista está vacía; usa null")


def test_rechaza_punto_con_campo_desconocido():
    data = _reel_con_series()
    data["metrics"]["retention_curve"][0] = {"second": 0, "porcentaje": 100}
    _falla_con(data, "post.metrics.retention_curve[0]: faltan campos obligatorios: percent")


def test_rechaza_curva_de_retencion_en_imagen():
    data = _reel_con_series()
    data["format"] = "image"
    del data["metrics"]["avg_watch_time_seconds"]
    _falla_con(data, "post.metrics.retention_curve: solo aplica a reels (formato: 'image')")


def test_rechaza_like_moments_en_historia():
    data = _historia_valida()
    data["metrics"]["like_moments"] = [{"second": 1, "likes": 2}]
    _falla_con(data, "post.metrics.like_moments: solo aplica a reels (formato: 'story')")


# --- Audiencia (sub-paso 3b) ------------------------------------------------


def test_audiencia_valida_en_historia():
    # La audiencia aplica a cualquier formato, no solo a reels.
    data = _historia_valida()
    data["metrics"]["audience"] = {"country": {"MX": 0.9}}
    audience = parse_post(data).metrics.audience
    assert audience.country == (AudienceShare("MX", 0.9),)
    assert audience.gender == ()


def test_acepta_proporciones_que_suman_menos_de_uno():
    # La plataforma suele mostrar solo los países principales.
    data = _reel_valido()
    data["metrics"]["audience"] = {"country": {"MX": 0.5, "AR": 0.1}}
    assert len(parse_post(data).metrics.audience.country) == 2


def test_tolera_error_de_redondeo_al_sumar():
    # En Python, 0.33 + 0.56 + 0.11 da 1.0000000000000002. Sin el margen
    # de tolerancia, este dato correcto se rechazaría.
    data = _reel_valido()
    data["metrics"]["audience"] = {"country": {"MX": 0.33, "AR": 0.56, "CL": 0.11}}
    assert len(parse_post(data).metrics.audience.country) == 3


def test_rechaza_proporciones_que_suman_mas_de_uno():
    data = _reel_valido()
    data["metrics"]["audience"] = {"country": {"MX": 0.8, "AR": 0.4}}
    _falla_con(data, "post.metrics.audience.country: las proporciones suman 1.200; no pueden superar 1")


def test_rechaza_proporcion_mayor_que_uno():
    # 71 en vez de 0.71: un error típico al copiar porcentajes.
    data = _reel_valido()
    data["metrics"]["audience"] = {"country": {"MX": 71}}
    _falla_con(data, "post.metrics.audience.country.MX: la proporción debe ser un número entre 0 y 1 (71)")


def test_rechaza_pais_que_no_es_codigo_iso():
    data = _reel_valido()
    data["metrics"]["audience"] = {"country": {"México": 0.7}}
    _falla_con(data, "post.metrics.audience.country: 'México' no es un código de país ISO")


def test_rechaza_audiencia_vacia():
    data = _reel_valido()
    data["metrics"]["audience"] = {}
    _falla_con(data, "post.metrics.audience: debe incluir gender o country; usa null")


def test_rechaza_proporcion_booleana():
    data = _reel_valido()
    data["metrics"]["audience"] = {"gender": {"female": True}}
    _falla_con(data, "post.metrics.audience.gender.female: la proporción debe ser un número entre 0 y 1 (True)")


# --- Carga desde archivo JSON (sub-paso 3c) ---------------------------------


def test_publicaciones_sinteticas_se_cargan_desde_json():
    posts = load_posts(POSTS_SINTETICOS)

    assert len(posts) == 12
    # Todas declaradas como sintéticas.
    assert {post.data_origin for post in posts} == {"synthetic"}
    # Counter({"reel": 4, ...}) se compara como un diccionario.
    assert Counter(post.format for post in posts) == {
        "image": 3,
        "carousel": 3,
        "reel": 4,
        "story": 2,
    }


def test_dataset_sintetico_distingue_faltantes_de_ceros():
    # Convertimos la tupla en diccionario {id: post} para buscar por id.
    posts = {post.id: post for post in load_posts(POSTS_SINTETICOS)}

    # POST-005: "saves" no está disponible -> None.
    assert posts["POST-005"].metrics.saves is None
    # POST-008: "shares" se midió y fue cero -> 0.
    assert posts["POST-008"].metrics.shares == 0
    # POST-012: publicación reciente, aún sin medir.
    assert posts["POST-012"].metrics is None


def test_load_posts_rechaza_json_mal_formado(tmp_path):
    archivo = tmp_path / "roto.json"
    archivo.write_text('[{"id": "POST-001"', encoding="utf-8")
    with pytest.raises(PostValidationError, match="JSON inválido en la línea 1"):
        load_posts(archivo)


def test_load_posts_valida_el_contenido_del_archivo(tmp_path):
    archivo = tmp_path / "formato_invalido.json"
    data = _reel_valido()
    data["format"] = "historia"
    # json.dumps() convierte la lista en texto JSON.
    archivo.write_text(json.dumps([data]), encoding="utf-8")
    with pytest.raises(PostValidationError, match=re.escape("posts[0].format: 'historia'")):
        load_posts(archivo)


def test_load_posts_archivo_inexistente(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_posts(tmp_path / "no_existe.json")


# --- Comprobación contra el perfil (sub-paso 3c) ----------------------------


def test_publicaciones_sinteticas_son_coherentes_con_el_perfil():
    posts = load_posts(POSTS_SINTETICOS)
    perfil = load_artist_profile(PERFIL_SINTETICO)
    # No devuelve nada: si no lanza error, la prueba pasa.
    check_posts_against_profile(posts, perfil)


def test_rechaza_material_que_no_existe_en_el_perfil():
    data = _reel_valido()
    data["material_ids"] = ["M-01", "M-99"]
    posts = parse_posts([data])
    with pytest.raises(PostValidationError, match=re.escape("posts[0].material_ids[1]: el material 'M-99' no existe")):
        check_posts_against_profile(posts, load_artist_profile(PERFIL_SINTETICO))


def test_rechaza_proyecto_que_no_existe_en_el_perfil():
    data = _reel_valido()
    data["project_id"] = "P-99"
    posts = parse_posts([data])
    with pytest.raises(PostValidationError, match=re.escape("posts[0].project_id: el proyecto 'P-99' no existe")):
        check_posts_against_profile(posts, load_artist_profile(PERFIL_SINTETICO))


def test_rechaza_mezclar_datos_reales_y_sinteticos():
    # Una publicación "real" no puede analizarse junto a un perfil sintético.
    data = _reel_valido()
    data["data_origin"] = "real"
    posts = parse_posts([data])
    with pytest.raises(PostValidationError, match="no se mezclan datos sintéticos y reales"):
        check_posts_against_profile(posts, load_artist_profile(PERFIL_SINTETICO))


# --- Números no finitos (sub-paso 5f) ---------------------------------------
# El lector de JSON de Python acepta NaN e Infinity; Genevieve no.


def test_rechaza_nan_desde_json():
    texto = json.dumps(_reel_valido()).replace('"avg_watch_time_seconds": 7.5', '"avg_watch_time_seconds": NaN')
    _falla_con(json.loads(texto), "post.metrics.avg_watch_time_seconds: se esperaba un número finito, no nan")


def test_rechaza_infinito_en_la_curva_de_retencion():
    data = _reel_con_series()
    data["metrics"]["retention_curve"][1]["percent"] = float("inf")
    _falla_con(data, "post.metrics.retention_curve[1].percent: se esperaba un número finito, no inf")
