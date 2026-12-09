"""Pruebas del mapa del video, los cortes al ritmo y las mejoras sin IA generativa (Paso 28).

Con videos sintéticos hechos con ffmpeg (nunca material real de una artista):
    - un pulso de 120 BPM se mide como ~120 y sus golpes caen cada 0.5 s;
    - la sección fuerte del audio se encuentra;
    - los candidatos no se traslapan y caben en el video;
    - la acción a la derecha del cuadro mueve el foco a la derecha;
    - el mapa se guarda y se reutiliza;
    - el montaje acepta candidatos y ajusta los cortes al pulso de la música;
    - las mejoras se planean, se guardan en la receta y se dibujan.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_mapa_y_mejoras.py
"""

import asyncio
import json

import pytest
from mcp import Client

from genevieve.edits import Enhance, apply_recipe, describe_recipe, plan_edits, recipe_from_dict, recipe_to_dict, without
from genevieve.mcp_server import create_server
from genevieve.media import ingest_media, probe_video, run_ffmpeg
from genevieve.video_map import analyze_video, beat_length, snap_to_beat

# Golpe grave cada 0.5 s (120 BPM) y, de 4 a 8 s, una nota aguda encima: la sección fuerte.
CANCION = "0.9*sin(2*PI*80*t)*exp(-25*mod(t,0.5))+0.4*sin(2*PI*660*t)*between(t,4,8)"


def _video(carpeta, nombre, segundos=10, audio=CANCION, tamano="640x360", fuente=None):
    destino = carpeta / nombre
    video = fuente or f"testsrc2=size={tamano}:rate=25:duration={segundos}"
    args = ["-f", "lavfi", "-i", video]
    if audio:
        args += ["-f", "lavfi", "-i", f"aevalsrc='{audio}':s=22050:d={segundos}", "-c:a", "aac", "-shortest"]
    run_ffmpeg(args + ["-t", str(segundos), "-pix_fmt", "yuv420p", str(destino)])
    return destino


@pytest.fixture(scope="module")
def biblioteca(tmp_path_factory):
    carpeta = tmp_path_factory.mktemp("mapa")
    media = carpeta / "media"
    cancion = ingest_media(_video(carpeta, "cancion.mp4"), media, material_id="M-01")
    mudo = ingest_media(_video(carpeta, "mudo.mp4", segundos=6, audio=None), media, material_id="M-01")
    # Un cuadro blanco que se mueve solo en la parte DERECHA del encuadre.
    derecha = ingest_media(_video(carpeta, "derecha.mp4", segundos=6, audio=None, fuente=(
        "color=c=black:size=640x360:rate=25:duration=6,"
        "drawbox=x=500:y='mod(t*120,280)':w=60:h=60:color=white:t=fill")), media, material_id="M-01")
    return {"dir": media, "cancion": cancion, "mudo": mudo, "derecha": derecha, "tmp": carpeta}


# --- Mapa del video ------------------------------------------------------------------------


def test_el_pulso_se_mide_y_los_golpes_caen_a_tiempo(biblioteca):
    mapa = analyze_video(biblioteca["cancion"], biblioteca["dir"])
    assert mapa.tempo is not None and abs(mapa.tempo - 120) < 3
    intervalos = [b - a for a, b in zip(mapa.beats, mapa.beats[1:])]
    assert all(abs(i - 0.5) < 0.03 for i in intervalos)


def test_la_seccion_fuerte_se_encuentra(biblioteca):
    mapa = analyze_video(biblioteca["cancion"], biblioteca["dir"])
    inicio, fin = mapa.loudest
    assert 3 <= inicio <= 5 and fin <= 9


def test_los_candidatos_caben_y_no_se_traslapan(biblioteca):
    mapa = analyze_video(biblioteca["cancion"], biblioteca["dir"])
    assert 1 <= len(mapa.candidates) <= 5
    assert [c.id for c in mapa.candidates] == [f"C{i}" for i in range(1, len(mapa.candidates) + 1)]
    for c in mapa.candidates:
        assert 0 <= c.start and c.start + c.seconds <= mapa.duration + 0.06 and 0 <= c.score <= 1
    for a, b in zip(mapa.candidates, mapa.candidates[1:]):
        assert b.start >= a.start and min(a.start + a.seconds, b.start + b.seconds) - b.start <= 0.3 * min(a.seconds, b.seconds) + 1e-6


def test_sin_sonido_no_hay_pulso_pero_si_candidatos(biblioteca):
    mapa = analyze_video(biblioteca["mudo"], biblioteca["dir"])
    assert not mapa.has_audio and mapa.tempo is None and mapa.candidates


def test_la_accion_a_la_derecha_mueve_el_foco(biblioteca):
    mapa = analyze_video(biblioteca["derecha"], biblioteca["dir"])
    assert all(c.focus_x > 0.6 for c in mapa.candidates)


def test_el_mapa_se_guarda_y_se_reutiliza(biblioteca):
    primero = analyze_video(biblioteca["mudo"], biblioteca["dir"])
    archivo = biblioteca["dir"] / "analysis" / f"{biblioteca['mudo'].id}.json"
    assert archivo.exists()
    datos = json.loads(archivo.read_text())
    datos["brightness"] = 0.123  # si se reutiliza, se lee tal cual
    archivo.write_text(json.dumps(datos))
    assert analyze_video(biblioteca["mudo"], biblioteca["dir"]).brightness == 0.123
    # Con otra versión del análisis, se recalcula.
    datos["version"] = -1
    archivo.write_text(json.dumps(datos))
    assert analyze_video(biblioteca["mudo"], biblioteca["dir"]).brightness == primero.brightness


def test_redondear_al_golpe():
    golpes = (0.5, 1.0, 1.5, 2.0)
    assert snap_to_beat(1.2, golpes) == 1.0 and snap_to_beat(1.2, ()) == 1.2
    assert beat_length(3.1, 120) == 3.0     # 6 golpes
    assert beat_length(0.2, 120) == 1.0     # nunca menos de 1 s
    assert beat_length(3.1, None) == 3.1    # sin pulso, sin cambios


# --- Herramientas: map_video y montaje al ritmo -------------------------------------------


def _llamar(servidor, herramienta, argumentos):
    async def run():
        async with Client(servidor) as cliente:
            return await cliente.call_tool(herramienta, argumentos)
    return asyncio.run(run())


def test_map_video_entrega_candidatos_e_imagen(biblioteca):
    servidor = create_server(media_dir=biblioteca["dir"], proposals_path=biblioteca["tmp"] / "p.jsonl")
    resultado = _llamar(servidor, "map_video", {"media_id": biblioteca["cancion"].id})
    textos = [b.text for b in resultado.content if b.type == "text"]
    assert not resultado.is_error and "Pulso: ~" in textos[0] and "C1 ·" in textos[0]
    assert any(b.type == "image" for b in resultado.content)


def test_el_montaje_usa_candidatos_y_corta_al_ritmo(biblioteca):
    servidor = create_server(media_dir=biblioteca["dir"], proposals_path=biblioteca["tmp"] / "p.jsonl")
    cancion, mudo = biblioteca["cancion"], biblioteca["mudo"]
    resultado = _llamar(servidor, "assemble_reel", {
        "clips": [{"media_id": cancion.id, "candidate": "C1"}, {"media_id": mudo.id, "seconds": 2.3}],
        "audio_mode": "music_replace", "music_media_id": cancion.id, "audio_reason": "su canción"})
    texto = resultado.content[0].text
    assert not resultado.is_error, texto
    assert "Cortes ajustados al pulso" in texto and "Mejoras (sin inventar nada)" in texto
    # 2.3 s son ~5 golpes de 0.5 s; desde 4 golpes se redondea a pares: 6 golpes = 3 s.
    import re
    inicio, fin = map(float, re.search(rf"2\. {mudo.id}: ([\d.]+)–([\d.]+) s", texto).groups())
    assert abs((fin - inicio) - 3.0) < 0.05


def test_un_candidato_que_no_existe_se_explica(biblioteca):
    servidor = create_server(media_dir=biblioteca["dir"], proposals_path=biblioteca["tmp"] / "p.jsonl")
    resultado = _llamar(servidor, "assemble_reel", {
        "clips": [{"media_id": biblioteca["cancion"].id, "candidate": "C9"}, {"media_id": biblioteca["mudo"].id}],
        "audio_reason": "x"})
    assert resultado.is_error and "map_video" in resultado.content[0].text


# --- Mejoras ------------------------------------------------------------------------------


def test_las_mejoras_se_planean_segun_el_material(biblioteca):
    receta = plan_edits(biblioteca["cancion"], "reel", audio_reason="su voz", stabilize=True)
    assert receta.enhance == Enhance(audio_cleanup=True, saturation=1.06, sharpen=0.6, stabilize=True)
    assert "estabilizado" in describe_recipe(receta) and "sonido más limpio" in describe_recipe(receta)
    assert plan_edits(biblioteca["cancion"], "reel", disabled=frozenset({"enhance"}), audio_reason="x").enhance is None
    sin_temblor = plan_edits(biblioteca["cancion"], "reel", disabled=frozenset({"stabilize"}), stabilize=True,
                             audio_reason="x")
    assert sin_temblor.enhance.stabilize is False
    assert without(receta, "stabilize").enhance.stabilize is False and without(receta, "enhance").enhance is None


def test_la_receta_guarda_sus_mejoras_y_lee_las_viejas(biblioteca):
    receta = plan_edits(biblioteca["cancion"], "reel", audio_reason="su voz", stabilize=True)
    assert recipe_from_dict(json.loads(json.dumps(recipe_to_dict(receta)))) == receta
    vieja = recipe_to_dict(receta)
    del vieja["enhance"]  # una receta guardada antes del Paso 28
    assert recipe_from_dict(vieja).enhance is None


def test_un_video_mejorado_se_dibuja(biblioteca):
    receta = plan_edits(biblioteca["cancion"], "reel", audio_reason="su voz", stabilize=True)
    resultado = apply_recipe(receta, biblioteca["dir"])
    video = probe_video(biblioteca["dir"] / resultado.output_path)
    assert (video["width"], video["height"]) == (1080, 1920) and video["has_audio"]


# --- Memoria del montaje (Paso 28: en el servidor, 4 clips mataban a ffmpeg) -------------------


def test_un_montaje_largo_nunca_decodifica_todos_los_clips_a_la_vez(biblioteca, monkeypatch):
    """Cada comando de ffmpeg trabaja con un clip, o con el reel ya unido: la memoria no crece con los clips."""
    import genevieve.montage as montaje
    from genevieve.montage import ClipChoice, plan_montage
    comandos = []
    real = montaje.run_ffmpeg
    monkeypatch.setattr(montaje, "run_ffmpeg", lambda args: comandos.append(list(args)) or real(args))
    from genevieve import edits
    monkeypatch.setattr(edits, "run_ffmpeg", lambda args: comandos.append(list(args)) or real(args))
    clips = [ClipChoice(biblioteca[k], 0.5 * i, 1.5) for i, k in enumerate(("cancion", "mudo", "derecha", "cancion", "mudo"))]
    receta = plan_montage(clips, text="cinco clips", audio_reason="su voz")
    resultado = apply_recipe(receta, biblioteca["dir"])
    assert all("concat=n=" not in " ".join(c) for c in comandos)       # nunca el filtro que decodifica todo
    assert max(c.count("-i") for c in comandos) <= 3                    # a lo más: video unido, texto y audio
    video = probe_video(biblioteca["dir"] / resultado.output_path)
    assert video["has_audio"] and abs(video["duration"] - 7.5) < 0.3
