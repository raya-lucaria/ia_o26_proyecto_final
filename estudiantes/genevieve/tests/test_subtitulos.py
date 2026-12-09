"""Pruebas de los subtítulos automáticos (Paso 32).

No cargan Whisper (sería lento y necesita el modelo): las palabras se simulan. Comprueban:
    - las palabras se agrupan en frases cortas, por largo, duración, pausa y punto;
    - una frase dura lo suficiente para leerse, sin pisar a la siguiente;
    - los subtítulos van en la receta, se describen, se guardan y se apagan;
    - solo van si el video conserva la voz original;
    - se dibujan como UNA sola pista (una entrada de ffmpeg, sin importar cuántas frases);
    - en un montaje, cada frase se mueve a donde empieza su clip;
    - sin Whisper instalado, la edición sigue y lo dice.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_subtitulos.py
"""

import json

import pytest

from genevieve import subtitles
from genevieve.edits import apply_recipe, describe_recipe, plan_edits, recipe_from_dict, recipe_to_dict, without
from genevieve.media import MediaError, ingest_media, probe_video, run_ffmpeg
from genevieve.montage import ClipChoice, plan_montage
from genevieve.subtitles import Caption, group_words

VOZ = "0.4*sin(2*PI*220*t)"


def _video(carpeta, nombre, segundos=4, audio=True):
    destino = carpeta / nombre
    args = ["-f", "lavfi", "-i", f"testsrc2=size=640x360:rate=25:duration={segundos}"]
    if audio:
        args += ["-f", "lavfi", "-i", f"aevalsrc='{VOZ}':s=22050:d={segundos}", "-c:a", "aac", "-shortest"]
    run_ffmpeg(args + ["-pix_fmt", "yuv420p", str(destino)])
    return destino


@pytest.fixture(scope="module")
def biblioteca(tmp_path_factory):
    carpeta = tmp_path_factory.mktemp("subtitulos")
    media = carpeta / "media"
    return {"dir": media,
            "voz": ingest_media(_video(carpeta, "voz.mp4"), media, material_id="M-01"),
            "otro": ingest_media(_video(carpeta, "otro.mp4", segundos=3), media, material_id="M-01"),
            "mudo": ingest_media(_video(carpeta, "mudo.mp4", audio=False), media, material_id="M-01")}


FRASES = (Caption(0.2, 1.1, "hola soy Lía"), Caption(1.3, 2.4, "esta canción es del mar"),
          Caption(2.6, 3.5, "gracias por estar"))


# --- Partir en frases -------------------------------------------------------------------------


def test_las_palabras_se_agrupan_en_frases_cortas():
    palabras = [(0.0, 0.3, "Hola,"), (0.3, 0.6, "soy"), (0.6, 0.9, "Lía."),
                (1.0, 1.3, "Esta"), (1.3, 1.6, "canción"), (1.6, 1.9, "la"), (1.9, 2.3, "escribí"),
                (3.5, 3.8, "en"), (3.8, 4.2, "el"), (4.2, 4.6, "mar")]
    frases = group_words(palabras, 5.0)
    assert [f.text for f in frases] == ["Hola, soy Lía.", "Esta canción la escribí", "en el mar"]
    assert all(len(f.text) <= subtitles.MAX_CHARS for f in frases)


def test_una_frase_larga_se_parte_y_dura_lo_justo():
    palabras = [(i * 0.25, i * 0.25 + 0.2, "palabra") for i in range(20)]
    frases = group_words(palabras, 6.0)
    assert len(frases) > 1 and all(len(f.text) <= subtitles.MAX_CHARS for f in frases)
    assert all(f.end - f.start <= subtitles.MAX_SECONDS + 0.01 for f in frases)
    assert all(a.end <= b.start for a, b in zip(frases, frases[1:]))


def test_una_palabra_suelta_alcanza_a_leerse():
    (frase,) = group_words([(1.0, 1.1, "sí")], 5.0)
    assert frase.end - frase.start >= subtitles.MIN_SECONDS


def test_mover_frases_para_un_montaje():
    assert subtitles.shift(FRASES[:1], 2.5) == (Caption(2.7, 3.6, "hola soy Lía"),)


# --- En la receta -----------------------------------------------------------------------------


def test_los_subtitulos_van_en_la_receta_y_se_apagan(biblioteca):
    receta = plan_edits(biblioteca["voz"], "reel", audio_reason="su voz", captions=FRASES)
    assert receta.captions == FRASES and "Subtítulos de tu voz: 3 frases" in describe_recipe(receta)
    assert recipe_from_dict(json.loads(json.dumps(recipe_to_dict(receta)))) == receta
    assert without(receta, "subtitles").captions == ()
    apagados = plan_edits(biblioteca["voz"], "reel", audio_reason="su voz", captions=FRASES,
                          disabled=frozenset({"subtitles"}))
    assert apagados.captions == () and "subtítulos: apagados" in apagados.notes
    vieja = recipe_to_dict(receta)
    del vieja["captions"]                       # receta guardada antes del Paso 32
    assert recipe_from_dict(vieja).captions == ()


def test_sin_la_voz_original_no_hay_subtitulos(biblioteca):
    sin_voz = plan_edits(biblioteca["voz"], "reel", audio_mode="none", captions=FRASES)
    assert sin_voz.captions == () and any("no lleva la voz original" in n for n in sin_voz.notes)
    mudo = plan_edits(biblioteca["mudo"], "reel", captions=FRASES)
    assert mudo.captions == ()


# --- Dibujar ----------------------------------------------------------------------------------


def _comandos(monkeypatch, modulo):
    vistos = []
    real = modulo.run_ffmpeg
    monkeypatch.setattr(modulo, "run_ffmpeg", lambda args: vistos.append(list(args)) or real(args))
    return vistos


def test_un_video_con_subtitulos_se_dibuja_con_una_sola_pista(biblioteca, monkeypatch):
    from genevieve import edits
    comandos = _comandos(monkeypatch, edits)
    muchas = tuple(Caption(i * 0.3, i * 0.3 + 0.25, f"frase {i}") for i in range(12))
    receta = plan_edits(biblioteca["voz"], "reel", audio_reason="su voz", captions=muchas)
    resultado = apply_recipe(receta, biblioteca["dir"])
    video = probe_video(biblioteca["dir"] / resultado.output_path)
    assert (video["width"], video["height"]) == (1080, 1920) and video["has_audio"]
    final = comandos[-1]
    # 12 frases, pero ffmpeg recibe UNA sola entrada de subtítulos (memoria constante).
    assert final.count("concat") == 1 and final.count("-i") <= 3


def test_la_franja_tiene_texto_y_el_resto_es_transparente():
    from genevieve.edits import find_font, render_caption_strip
    franja = render_caption_strip("hola soy Lía", find_font("hola soy Lía"), 1080, 250)
    assert franja.size == (1080, 250)
    assert franja.getpixel((5, 5))[3] == 0 and franja.getpixel((540, 125))[3] > 0
    vacia = render_caption_strip("", find_font("a"), 1080, 250)
    assert vacia.getbbox() is None


def test_en_un_montaje_cada_frase_va_donde_empieza_su_clip(biblioteca, monkeypatch):
    from genevieve import edits, montage
    comandos = _comandos(monkeypatch, montage)
    comandos_finales = _comandos(monkeypatch, edits)
    clips = [ClipChoice(biblioteca["voz"], 0.0, 2.0, captions=(Caption(0.2, 1.0, "primera"),
                                                                Caption(1.5, 2.6, "se corta al final"))),
             ClipChoice(biblioteca["otro"], 0.0, 2.0, captions=(Caption(0.5, 1.5, "segunda"),))]
    receta = plan_montage(clips, audio_reason="su voz")
    assert receta.captions == (Caption(0.2, 1.0, "primera"), Caption(1.5, 2.0, "se corta al final"),
                               Caption(2.5, 3.5, "segunda"))
    resultado = apply_recipe(receta, biblioteca["dir"])
    assert probe_video(biblioteca["dir"] / resultado.output_path)["has_audio"]
    assert any("concat" in c for c in comandos)                      # los clips se unen copiando
    assert comandos_finales[-1].count("concat") == 1                 # y los subtítulos son UNA pista
    con_musica = plan_montage(clips, audio_mode="none")
    assert con_musica.captions == ()


# El iPhone no reproduce H.264 por encima del nivel 5.2 (en la práctica: 4.2 es seguro).
NIVEL_MAXIMO_IPHONE = 42


def _nivel_h264(ruta) -> int:
    """El nivel H.264 que declara el MP4 (byte 3 del registro avcC: 40 = nivel 4.0)."""
    datos = ruta.read_bytes()
    inicio = datos.index(b"avcC") + 4
    return datos[inicio + 3]


def test_un_montaje_con_subtitulos_se_puede_ver_en_el_iphone(biblioteca):
    # Paso 36: la pista de subtítulos hacía que ffmpeg perdiera los 30 cuadros por segundo;
    # el codificador suponía 1000, marcaba el video como nivel 6.1 y Safari no lo reproducía.
    clips = [ClipChoice(biblioteca["voz"], 0.0, 2.0, captions=(Caption(0.2, 1.0, "primera"),)),
             ClipChoice(biblioteca["otro"], 0.0, 2.0, captions=(Caption(0.5, 1.5, "segunda"),))]
    resultado = apply_recipe(plan_montage(clips, audio_reason="su voz"), biblioteca["dir"])
    assert _nivel_h264(biblioteca["dir"] / resultado.output_path) <= NIVEL_MAXIMO_IPHONE


def test_un_video_con_subtitulos_se_puede_ver_en_el_iphone(biblioteca):
    receta = plan_edits(biblioteca["voz"], "reel", audio_reason="su voz", captions=FRASES)
    resultado = apply_recipe(receta, biblioteca["dir"])
    assert _nivel_h264(biblioteca["dir"] / resultado.output_path) <= NIVEL_MAXIMO_IPHONE


# --- Escuchar ---------------------------------------------------------------------------------


def test_sin_whisper_la_edicion_sigue_y_lo_dice(biblioteca, monkeypatch):
    monkeypatch.setattr(subtitles, "available", lambda: False)
    with pytest.raises(MediaError, match="no están disponibles"):
        subtitles.transcribe(biblioteca["dir"] / biblioteca["voz"].working_path, biblioteca["dir"], 0.0, 2.0)


def test_la_transcripcion_corre_aparte_y_se_guarda(biblioteca, monkeypatch, tmp_path):
    """Simula el proceso aparte: se llama UNA vez y la segunda vez se lee la caché."""
    import subprocess
    llamadas = []
    real = subprocess.run

    class Resultado:
        returncode, stderr = 0, ""
        stdout = json.dumps([[0.1, 0.4, "Hola,"], [0.4, 0.8, "soy"], [0.8, 1.2, "Lía."]])

    def falso(args, **kwargs):
        if args[1:3] != ["-m", "genevieve.subtitles"]:
            return real(args, **kwargs)          # ffmpeg (sacar el audio) corre de verdad
        llamadas.append(args)
        assert kwargs["timeout"] == subtitles.TIMEOUT
        return Resultado()

    monkeypatch.setattr(subtitles, "available", lambda: True)
    monkeypatch.setattr(subprocess, "run", falso)
    media = tmp_path / "media"
    fuente = biblioteca["dir"] / biblioteca["voz"].working_path
    primera = subtitles.transcribe(fuente, media, 0.0, 2.0)
    segunda = subtitles.transcribe(fuente, media, 0.0, 2.0)
    assert primera == segunda == (Caption(0.1, 1.2, "Hola, soy Lía."),) and len(llamadas) == 1
