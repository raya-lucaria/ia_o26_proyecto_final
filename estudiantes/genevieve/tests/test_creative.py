"""Pruebas de la inspiración y los guardrails del texto (src/genevieve/creative.py).

Usan el perfil, las tendencias y los escritos SINTÉTICOS del repositorio.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_creative.py
"""

# json: escribir archivos de prueba con errores a propósito.
import json

# date: "hoy" fijo, para que la caducidad sea reproducible.
from datetime import date

import pytest

from genevieve.artist import load_artist_profile
from genevieve.creative import (
    COPY_RUN_WORDS,
    describe_text_review,
    describe_trends,
    describe_writings,
    load_trends,
    load_writings,
    longest_shared_run,
    review_text,
    words,
)
from genevieve.paths import REPO_ROOT
from genevieve.validation import ValidationError

HOY = date(2026, 10, 28)


@pytest.fixture(scope="module")
def datos():
    """Perfil, tendencias y escritos sintéticos (se leen una vez por archivo)."""
    perfil = load_artist_profile(REPO_ROOT / "data" / "synthetic" / "artist_profile.json")
    temas, audios = load_trends()
    return perfil, temas, audios, load_writings()


def _revisar(datos, texto, **opciones):
    perfil, temas, _, escritos = datos
    return review_text(texto, perfil, temas, escritos, **opciones)


# --- Lectura ----------------------------------------------------------------


def test_lee_tendencias_y_escritos(datos):
    _, temas, audios, escritos = datos
    assert [t.id for t in temas] == ["T-01", "T-02", "T-03"]
    assert [a.id for a in audios] == ["A-01", "A-02"]
    assert [w.id for w in escritos] == ["W-01", "W-02"]
    assert temas[0].captured_at == date(2026, 10, 27)


def test_sin_archivo_de_escritos_no_hay_escritos(tmp_path):
    assert load_writings(tmp_path / "no_existe.json") == ()
    assert describe_writings(()) == "La artista todavía no ha compartido escritos."


def test_fecha_invalida_en_tendencias(tmp_path):
    archivo = tmp_path / "trends.json"
    archivo.write_text(json.dumps({"data_origin": "synthetic", "audios": [], "topics": [
        {"id": "T-1", "topic": "x", "description": "y", "captured_at": "27/10/2026", "source": "z"}]}))
    with pytest.raises(ValidationError, match=r"topics\[0\].captured_at: se esperaba una fecha"):
        load_trends(archivo)


def test_tendencia_antigua_se_marca(datos):
    _, temas, audios, _ = datos
    texto = describe_trends(temas, audios, HOY)
    # T-03 se capturó el 1 de octubre: 27 días antes de HOY (más de 14).
    t03 = next(linea for linea in texto.splitlines() if linea.strip().startswith("T-03"))
    assert "hace 27 días" in t03 and "POSIBLEMENTE CADUCADA" in t03
    t01 = next(linea for linea in texto.splitlines() if linea.strip().startswith("T-01"))
    assert "hace 1 día," in t01 and "CADUCADA" not in t01


# --- Palabras y copias ------------------------------------------------------


def test_palabras_normalizadas():
    assert words("¡Canción del NIÑO, mar!") == ["canción", "del", "niño", "mar"]


def test_racha_comun_mas_larga():
    a = words("hoy el mar me devolvió tu nombre otra vez")
    b = words("y el mar me devolvió tu nombre")
    assert longest_shared_run(a, b) == ["el", "mar", "me", "devolvió", "tu", "nombre"]


# --- Revisión del texto -----------------------------------------------------


def test_texto_propio_permitido(datos):
    reporte = _revisar(datos, "el puerto guarda lo que no dijimos")
    assert reporte.allowed
    assert reporte.warnings == ()
    # Los límites solo en texto (B-01 y B-03) siempre van a revisión humana.
    assert [r[:4] for r in reporte.needs_human_review] == ["B-01", "B-03"]


def test_copiar_una_frase_en_tendencia_bloquea(datos):
    reporte = _revisar(datos, "Esta canción nació una noche que no podía dormir y la escribí")
    assert not reporte.allowed
    assert f"copia 12 palabras seguidas de una frase en tendencia (T-01)" in reporte.blocking[0]


def test_siete_palabras_de_una_tendencia_no_bloquean(datos):
    # Justo por debajo del umbral: inspirarse en el tema está permitido.
    siete = "esta canción nació una noche que no"
    assert len(words(siete)) == COPY_RUN_WORDS - 1
    assert _revisar(datos, siete + " y amaneció en el puerto").allowed


def test_citar_su_propio_escrito_solo_advierte(datos):
    reporte = _revisar(datos, "me quedé en el muelle contando los barcos que no vuelven")
    assert reporte.allowed
    # me·quedé·en·el·muelle·contando·los·barcos·que·no·vuelven = 11 palabras.
    assert "cita literalmente 11 palabras de tu escrito W-01" in reporte.warnings[0]


def test_mencionar_material_bloqueado(datos):
    # M-03 ("Demo de guitarra de 'Muelle'") está bloqueado por B-02.
    reporte = _revisar(datos, "Escucha la DEMO de guitarra de Muelle")
    assert not reporte.allowed
    assert "menciona el material bloqueado M-03" in reporte.blocking[0]


def test_mencionar_tag_bloqueado(datos, tmp_path):
    perfil, temas, _, escritos = datos
    # Un límite con un tag bloqueado (el perfil sintético no trae ninguno).
    from dataclasses import replace
    limite = replace(perfil.boundaries[0], blocked_tags=("familia",))
    perfil_con_tag = replace(perfil, boundaries=(limite, *perfil.boundaries[1:]))
    reporte = review_text("Un domingo con la Familia", perfil_con_tag, temas, escritos)
    assert "menciona 'familia', bloqueado por el límite B-01" in reporte.blocking[0]


def test_demasiadas_lineas(datos):
    texto = "uno\ndos\ntres\ncuatro\ncinco"
    assert "tiene 5 líneas; caben 4 como máximo" in _revisar(datos, texto).blocking[0]
    # En el pie de la publicación no hay límite de líneas.
    assert _revisar(datos, texto, max_lines=None).allowed


def test_texto_vacio(datos):
    assert "el texto está vacío" in _revisar(datos, "  ¡!  ").blocking


def test_nombres_propios_y_menciones_a_revision(datos):
    reporte = _revisar(datos, "cantando con Rosalía en el muelle. Gracias @alguien")
    nombres = [r for r in reporte.needs_human_review if "parece un nombre propio" in r]
    assert len(nombres) == 2
    assert "'@alguien'" in nombres[0] and "'Rosalía'" in nombres[1]
    assert reporte.allowed  # Solo pide revisión: nunca bloquea.


def test_vocabulario_de_la_artista_no_se_marca(datos):
    # "Muelle" y "Ciudad azul" son sus proyectos; la mayúscula al inicio de frase no cuenta.
    reporte = _revisar(datos, "Pronto: nuevo sencillo Muelle y la serie Ciudad azul")
    assert not [r for r in reporte.needs_human_review if "nombre propio" in r]


def test_informe_del_texto(datos):
    texto = describe_text_review(_revisar(datos, "Escucha la demo de guitarra de muelle"))
    assert texto.startswith('Texto "Escucha la demo de guitarra de muelle": BLOQUEADO')
    assert "  Bloqueos:" in texto and "  Requiere revisión humana:" in texto
