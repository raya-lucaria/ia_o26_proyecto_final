"""Pruebas de las ediciones automáticas (src/genevieve/edits.py).

Todos los medios son SINTÉTICOS y se generan dentro de carpetas
temporales de pytest: no se guardan medios en Git y nunca se toca
data/private/.

Los videos de prueba son diminutos (320x240, 2 a 4 segundos) para que
las pruebas no tarden, pero la salida sí tiene el tamaño real de
Instagram (p. ej. 1080x1920), así que codificar sigue costando unos
segundos por prueba.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_edits.py
"""

# json: comprobar que la receta sobrevive a guardarse y leerse en JSON.
import json

# re: buscar el volumen medido en el texto que imprime ffmpeg.
import re

# subprocess: ejecutar ffmpeg para MEDIR el volumen del resultado.
import subprocess

# replace: copia de una clase de datos con algunos campos cambiados.
from dataclasses import replace

# Path sirve para construir rutas de archivo.
from pathlib import Path

import pytest

# Pillow: crear fotos de prueba y revisar las versiones editadas.
from PIL import Image

from genevieve.edits import (
    BRIGHTNESS_RANGE,
    MAX_BRIGHTNESS_CHANGE,
    SAFE_ZONES,
    EditError,
    TextOverlay,
    apply_recipe,
    describe_recipe,
    find_font,
    load_derived,
    plan_edits,
    recipe_from_dict,
    recipe_to_dict,
    render_text_layer,
    without,
)
from genevieve.media import ffmpeg_exe, image_brightness, ingest_media, probe_video, run_ffmpeg

# --- Material sintético ------------------------------------------------------


def _foto(path: Path, size=(1000, 1300), color=(128, 128, 128)) -> Path:
    """Foto JPEG de un solo color (así el brillo se puede calcular exacto)."""
    Image.new("RGB", size, color).save(path, "JPEG", quality=95)
    return path


def _video(path: Path, seconds=2, audio=True, volume=0.05) -> Path:
    """Video MP4 de 320x240 con un tono BAJO (volume=0.05) para que normalizar se note."""
    args = ["-f", "lavfi", "-i", f"testsrc=size=320x240:rate=25:duration={seconds}"]
    if audio:
        args += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
                 "-af", f"volume={volume}", "-c:a", "aac", "-shortest"]
    run_ffmpeg(args + ["-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)])
    return path


def _musica(path: Path, seconds=3) -> Path:
    """Pista de audio sintética (la "música propia")."""
    run_ffmpeg(["-f", "lavfi", "-i", f"sine=frequency=220:duration={seconds}", "-c:a", "aac", str(path)])
    return path


def _volumen_lufs(path: Path) -> float:
    """Mide el volumen integrado (LUFS) con el filtro ebur128 de ffmpeg.

    Se usa subprocess directamente (no run_ffmpeg) porque el resumen de
    ebur128 se imprime como información, y run_ffmpeg solo muestra errores.
    """
    result = subprocess.run(
        [ffmpeg_exe(), "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    # El resumen final trae "I:   -14.2 LUFS"; se toma la última aparición.
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", result.stderr)[-1])


@pytest.fixture(scope="module")
def biblioteca(tmp_path_factory):
    """Biblioteca compartida por las pruebas de este archivo.

    scope="module": se crea UNA vez para todo el archivo, porque ingerir
    videos cuesta tiempo. Las pruebas solo LEEN de aquí o crean versiones
    editadas nuevas (cada una con su propio id), así que no se estorban.
    """
    base = tmp_path_factory.mktemp("edits")
    media = base / "media"
    return {
        "dir": media,
        "foto": ingest_media(_foto(base / "foto.jpg"), media),
        "horizontal": ingest_media(_foto(base / "horizontal.jpg", size=(1600, 1000)), media),
        "oscura": ingest_media(_foto(base / "oscura.jpg", color=(40, 40, 40)), media),
        "clara": ingest_media(_foto(base / "clara.jpg", color=(235, 235, 235)), media),
        "video": ingest_media(_video(base / "video.mp4"), media),
        "mudo": ingest_media(_video(base / "mudo.mp4", audio=False), media),
        "musica": ingest_media(_musica(base / "cancion.m4a"), media),
    }


# --- Encuadre ---------------------------------------------------------------


def test_recorta_si_pierde_poco(biblioteca):
    # 1000x1300 a 4:5: el alto debe ser 1000 / 0.8 = 1250; se quitan 50 de
    # 1300 (3.8 %, menos del 20 %) -> se recorta, centrado: y = 650 - 625 = 25.
    receta = plan_edits(biblioteca["foto"], "image")
    assert receta.framing.mode == "crop"
    assert receta.framing.loss == pytest.approx(50 / 1300, abs=1e-4)
    assert receta.framing.crop_box == (0, 25, 1000, 1250)


def test_encaja_si_recortar_quitaria_mas_del_20(biblioteca):
    # 1600x1000 a 9:16: el ancho debe ser 1000 * 9/16 = 562; se quita el 65 %.
    receta = plan_edits(biblioteca["horizontal"], "reel")
    assert receta.framing.mode == "fit"
    assert receta.framing.crop_box is None
    assert any("recortar quitaría el 65 % de la imagen (más del 20 %)" in n for n in receta.notes)


def test_el_foco_mueve_el_recorte(biblioteca):
    # Foco arriba (y = 0): el recorte empieza en la parte de arriba.
    receta = plan_edits(biblioteca["foto"], "image", focus=(0.5, 0.0))
    assert receta.framing.crop_box == (0, 0, 1000, 1250)


def test_apagar_el_recorte_siempre_encaja(biblioteca):
    receta = plan_edits(biblioteca["foto"], "image", disabled=frozenset({"crop"}))
    assert receta.framing.mode == "fit"
    assert any("apagaste el recorte" in n for n in receta.notes)


# --- Fotos ------------------------------------------------------------------


def test_foto_editada_tamano_formato_y_original_intacto(biblioteca):
    media = biblioteca["dir"]
    info = biblioteca["foto"]
    original_antes = (media / info.original_path).read_bytes()
    trabajo_antes = (media / info.working_path).read_bytes()

    resultado = apply_recipe(plan_edits(info, "image"), media)
    with Image.open(media / resultado.output_path) as editada:
        assert editada.size == (1080, 1350)
        assert len(editada.getexif()) == 0  # Sin metadatos.
    # Ni el original ni la copia de trabajo cambian.
    assert (media / info.original_path).read_bytes() == original_antes
    assert (media / info.working_path).read_bytes() == trabajo_antes


def test_foto_encajada_tiene_el_tamano_del_formato(biblioteca):
    resultado = apply_recipe(plan_edits(biblioteca["horizontal"], "story"), biblioteca["dir"])
    with Image.open(biblioteca["dir"] / resultado.output_path) as editada:
        assert editada.size == (1080, 1920)


# --- Color y exposición -----------------------------------------------------


@pytest.mark.parametrize("nombre, esperado", [
    # Oscura: 40/255 = 0.157. Sube hasta 0.307 (tope de +0.15), sin llegar a 0.35.
    ("oscura", 40 / 255 + MAX_BRIGHTNESS_CHANGE),
    # Clara: 235/255 = 0.922. Baja hasta 0.772 (tope de -0.15), sin llegar a 0.65.
    ("clara", 235 / 255 - MAX_BRIGHTNESS_CHANGE),
])
def test_corrige_el_brillo_con_tope(biblioteca, nombre, esperado):
    info = biblioteca[nombre]
    receta = plan_edits(info, "image")
    assert receta.tone is not None
    resultado = apply_recipe(receta, biblioteca["dir"])
    with Image.open(biblioteca["dir"] / resultado.output_path) as editada:
        despues = image_brightness(editada)
    assert despues == pytest.approx(esperado, abs=0.02)
    assert abs(despues - info.brightness) <= MAX_BRIGHTNESS_CHANGE + 0.02


def test_brillo_dentro_del_rango_no_se_toca(biblioteca):
    info = biblioteca["foto"]  # 128/255 = 0.50
    assert BRIGHTNESS_RANGE[0] <= info.brightness <= BRIGHTNESS_RANGE[1]
    receta = plan_edits(info, "image")
    assert receta.tone is None
    assert any("dentro del rango; no se corrige" in n for n in receta.notes)


def test_apagar_el_color(biblioteca):
    receta = plan_edits(biblioteca["oscura"], "image", disabled=frozenset({"tone"}))
    assert receta.tone is None
    assert any("color: apagado" in n for n in receta.notes)


# --- Texto ------------------------------------------------------------------


def test_fuente_con_acentos_y_enes():
    # La fuente que trae Pillow no tiene acentos: find_font() la descarta.
    ruta = find_font("Canción del niño: ¿qué sigue? ¡Ya!")
    assert Path(ruta).exists()


def test_sin_fuente_adecuada_falla():
    with pytest.raises(EditError, match="no hay una fuente instalada"):
        find_font("hola", candidates=())


@pytest.mark.parametrize("formato", ["reel", "image"])
def test_texto_dentro_de_la_zona_segura(formato):
    ancho, alto = (1080, 1920) if formato == "reel" else (1080, 1350)
    capa = render_text_layer(
        TextOverlay("Nueva canción este viernes: escúchala completa", find_font("canción")),
        ancho, alto, formato,
    )
    # getbbox() da el rectángulo donde hay algo dibujado (no transparente).
    izquierda, arriba, derecha, abajo = capa.getbbox()
    reservado_arriba, reservado_abajo = SAFE_ZONES[formato]
    assert arriba >= alto * reservado_arriba
    assert abajo <= alto * (1 - reservado_abajo)
    assert izquierda >= ancho * 0.08 - 1 and derecha <= ancho * 0.92 + 1


def test_texto_demasiado_largo_falla():
    with pytest.raises(EditError, match="demasiado largo"):
        render_text_layer(TextOverlay("palabra " * 200, find_font("palabra")), 1080, 1920, "reel")


def test_foto_con_texto_cambia_la_zona_inferior(biblioteca):
    media = biblioteca["dir"]
    sin = apply_recipe(plan_edits(biblioteca["foto"], "image"), media)
    con = apply_recipe(plan_edits(biblioteca["foto"], "image", text="Nueva canción"), media)
    assert sin.id != con.id  # Otra receta, otro id.
    with Image.open(media / sin.output_path) as a, Image.open(media / con.output_path) as b:
        # Franja justo encima de la zona reservada inferior: ahí va el texto.
        franja = (0, 1100, 1080, 1260)
        assert a.crop(franja).tobytes() != b.crop(franja).tobytes()
        # Arriba (fuera de la caja de texto) no cambia nada visible.
        assert image_brightness(a.crop((0, 0, 1080, 300))) == pytest.approx(
            image_brightness(b.crop((0, 0, 1080, 300))), abs=0.01)


# --- Video ------------------------------------------------------------------


def test_video_a_reel_tamano_y_volumen(biblioteca):
    media = biblioteca["dir"]
    receta = plan_edits(biblioteca["video"], "reel", text="Ensayo del viernes")
    assert receta.audio.mode == "original"
    assert receta.loudness is True
    resultado = apply_recipe(receta, media)
    salida = media / resultado.output_path
    datos = probe_video(salida)
    assert (datos["width"], datos["height"]) == (1080, 1920)
    assert datos["duration"] == pytest.approx(2.0, abs=0.15)
    assert datos["has_audio"] is True
    # El tono original estaba muy bajo; ahora está cerca de -14 LUFS.
    assert _volumen_lufs(media / biblioteca["video"].working_path) < -25
    assert _volumen_lufs(salida) == pytest.approx(-14, abs=2)


def test_recorte_de_duracion(biblioteca):
    media = biblioteca["dir"]
    receta = plan_edits(biblioteca["video"], "story", trim_start=0.5)
    assert (receta.trim.start, receta.trim.duration) == (0.5, 1.5)
    datos = probe_video(media / apply_recipe(receta, media).output_path)
    assert datos["duration"] == pytest.approx(1.5, abs=0.15)


def test_video_largo_se_recorta_al_maximo(biblioteca):
    # Solo se PLANEA (no se codifica): se simula un video de 40 s.
    largo = replace(biblioteca["video"], duration_seconds=40.0)
    assert plan_edits(largo, "reel").trim.duration == 30.0
    assert plan_edits(largo, "story").trim.duration == 15.0
    sin_recorte = plan_edits(largo, "reel", disabled=frozenset({"trim"}))
    assert sin_recorte.trim is None
    assert any("el máximo propuesto es 30 s" in n for n in sin_recorte.notes)


def test_inicio_del_recorte_fuera_del_video(biblioteca):
    with pytest.raises(EditError, match="debe estar dentro del video"):
        plan_edits(biblioteca["video"], "reel", trim_start=5)


# --- Audio ------------------------------------------------------------------


def test_musica_bajo_el_audio_original(biblioteca):
    media = biblioteca["dir"]
    receta = plan_edits(biblioteca["video"], "reel", audio_mode="music_mix", music=biblioteca["musica"])
    assert receta.audio.mode == "music_mix"
    assert receta.audio.music_media_id == biblioteca["musica"].id
    assert probe_video(media / apply_recipe(receta, media).output_path)["has_audio"] is True


def test_mezclar_sin_audio_original_usa_solo_la_musica(biblioteca):
    receta = plan_edits(biblioteca["mudo"], "reel", audio_mode="music_mix", music=biblioteca["musica"])
    assert receta.audio.mode == "music_replace"
    assert any("no hay audio original; la música va sola" in n for n in receta.notes)


def test_audio_en_tendencia_lleva_instruccion_y_respaldo(biblioteca):
    media = biblioteca["dir"]
    receta = plan_edits(
        biblioteca["video"], "reel", audio_mode="trending",
        trending_instruction="un audio folk acústico en tendencia",
    )
    assert receta.audio.instruction == "un audio folk acústico en tendencia"
    # El archivo lleva el audio original como respaldo.
    assert probe_video(media / apply_recipe(receta, media).output_path)["has_audio"] is True
    assert "audio en tendencia (elígelo al publicar): un audio folk acústico" in describe_recipe(receta)


def test_errores_de_audio(biblioteca):
    with pytest.raises(EditError, match="necesita una pista de música propia"):
        plan_edits(biblioteca["video"], "reel", audio_mode="music_mix")
    with pytest.raises(EditError, match="necesita una instrucción"):
        plan_edits(biblioteca["video"], "reel", audio_mode="trending")
    with pytest.raises(EditError, match="debe ser una pista de audio"):
        plan_edits(biblioteca["video"], "reel", audio_mode="music_mix", music=biblioteca["foto"])


# --- Foto convertida en reel ------------------------------------------------


def test_foto_a_reel_con_musica(biblioteca):
    media = biblioteca["dir"]
    receta = plan_edits(biblioteca["foto"], "reel", music=biblioteca["musica"])
    assert receta.output_kind == "video"
    assert receta.audio.mode == "music_replace"
    datos = probe_video(media / apply_recipe(receta, media).output_path)
    assert (datos["width"], datos["height"]) == (1080, 1920)
    assert datos["duration"] == pytest.approx(8.0, abs=0.2)
    assert datos["has_audio"] is True


def test_foto_en_historia_sigue_siendo_foto(biblioteca):
    assert plan_edits(biblioteca["foto"], "story").output_kind == "image"


# --- Receta: guardar, releer, no duplicar, apagar ---------------------------


def test_receta_ida_y_vuelta_en_json(biblioteca):
    receta = plan_edits(biblioteca["video"], "reel", text="Hola", audio_mode="music_mix",
                        music=biblioteca["musica"], trim_start=0.5)
    copia = recipe_from_dict(json.loads(json.dumps(recipe_to_dict(receta))))
    assert copia == receta
    assert copia.id == receta.id


def test_misma_receta_no_se_duplica(biblioteca):
    media = biblioteca["dir"]
    receta = plan_edits(biblioteca["horizontal"], "image")
    primera = apply_recipe(receta, media)
    archivos = sorted((media / "derived").iterdir())
    segunda = apply_recipe(plan_edits(biblioteca["horizontal"], "image"), media)
    assert segunda == primera
    assert sorted((media / "derived").iterdir()) == archivos
    # Y se puede releer desde disco.
    assert any(d.id == primera.id and d.recipe == receta for d in load_derived(media))


def test_la_artista_puede_quitar_una_edicion(biblioteca):
    receta = plan_edits(biblioteca["oscura"], "image", text="Hola")
    sin_color = without(receta, "tone")
    assert sin_color.tone is None and sin_color.text is not None
    assert sin_color.id != receta.id
    assert "tone: apagado por la artista" in sin_color.notes
    with pytest.raises(EditError, match="usa plan_edits"):
        without(receta, "crop")


# --- Errores de entrada -----------------------------------------------------


def test_errores_de_entrada(biblioteca):
    with pytest.raises(EditError, match="no admite un video"):
        plan_edits(biblioteca["video"], "image")
    with pytest.raises(EditError, match="formato 'tiktok' desconocido"):
        plan_edits(biblioteca["foto"], "tiktok")
    with pytest.raises(EditError, match="operaciones desconocidas: magia"):
        plan_edits(biblioteca["foto"], "image", disabled=frozenset({"magia"}))
    with pytest.raises(EditError, match="solo se editan fotos y videos"):
        plan_edits(biblioteca["musica"], "reel")
    with pytest.raises(EditError, match="debe estar entre 0 y 1"):
        plan_edits(biblioteca["foto"], "image", focus=(1.5, 0.5))


# --- Informe ----------------------------------------------------------------


def test_informe_de_la_receta(biblioteca):
    texto = describe_recipe(plan_edits(biblioteca["horizontal"], "reel", text="Hola"))
    assert "como reel (1080x1920, video)" in texto
    assert "Encuadre: encajada sobre fondo difuminado (recortar quitaría el 65 %)" in texto
    assert 'Texto: "Hola"' in texto
    assert "resolución baja" not in texto  # 1000 px de alto encajados: no se avisa.


# --- Razón del audio (Día 4) ------------------------------------------------


def test_la_razon_del_audio_va_en_la_receta(biblioteca):
    receta = plan_edits(biblioteca["video"], "reel", audio_reason="la voz del ensayo es lo importante")
    assert receta.audio.reason == "la voz del ensayo es lo importante"
    assert "Por qué este audio: la voz del ensayo es lo importante" in describe_recipe(receta)
    # Una foto no lleva audio: la razón se ignora.
    assert plan_edits(biblioteca["foto"], "image", audio_reason="x").audio is None


def test_receta_anterior_sin_razon_se_sigue_leyendo(biblioteca):
    datos = recipe_to_dict(plan_edits(biblioteca["video"], "reel"))
    del datos["audio"]["reason"]  # Como una receta guardada el Día 2.
    assert recipe_from_dict(datos).audio.reason is None


# --- Regresiones encontradas en la prueba real con Hermes (Día 4) -----------


def test_foto_a_reel_con_audio_en_tendencia(biblioteca):
    # Antes fallaba en ffmpeg ("[None]loudnorm"): una foto no tiene audio que normalizar.
    media = biblioteca["dir"]
    receta = plan_edits(biblioteca["foto"], "reel", audio_mode="trending",
                        trending_instruction="A-02 guitarra acústica", audio_reason="es íntima")
    assert receta.audio.mode == "trending" and receta.loudness is False
    assert "audio: el archivo va sin sonido; el audio en tendencia se añade al publicar" in receta.notes
    datos = probe_video(media / apply_recipe(receta, media).output_path)
    assert datos["has_audio"] is False
    assert "audio en tendencia (elígelo al publicar): A-02 guitarra acústica" in describe_recipe(receta)


def test_el_texto_respeta_los_saltos_de_linea():
    # Antes, tres versos se mezclaban en un solo párrafo.
    from genevieve.edits import _wrap
    from PIL import ImageFont
    fuente = ImageFont.truetype(find_font("el mar"), 60)
    versos = "el muelle quedó quieto\n\nel mar se llevó los nombres\nque no vuelven"
    assert _wrap(versos, fuente, 2000) == ["el muelle quedó quieto", "el mar se llevó los nombres", "que no vuelven"]
    # Un verso que no cabe se parte, pero sin mezclarse con el siguiente.
    assert _wrap("uno dos tres\ncuatro", fuente, fuente.getlength("uno dos")) == ["uno dos", "tres", "cuatro"]
