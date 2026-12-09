"""Pruebas del montaje: varios clips en un solo reel (src/genevieve/montage.py).

Los clips son videos y fotos SINTÉTICOS generados con ffmpeg en carpetas
temporales; el modelo es el FALSO. Nada sale a internet y no se gastan tokens.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_montage.py
"""

# date: para revisar la propuesta. json: comparar recetas.
from datetime import date

import pytest
from PIL import Image

from genevieve import library
from genevieve.agent_runner import AgentJob
from genevieve.artist import load_artist_profile
from genevieve.edits import EditError, apply_recipe, describe_recipe, load_derived
from genevieve.harness import GenevieveHarness
from genevieve.mcp_server import create_server
from genevieve.media import ingest_media, link_media, load_catalog, probe_video, run_ffmpeg
from genevieve.model_client import ModelReply, ScriptedModel, call
from genevieve.montage import ClipChoice, plan_montage
from genevieve.paths import REPO_ROOT
from genevieve.posts import load_posts
from genevieve.proposals import check_proposal, load_proposals
from genevieve.recommendations import parse_recommendation

from test_harness import _recomendacion

SINTETICOS = REPO_ROOT / "data" / "synthetic"


def _video(carpeta, nombre, segundos=3, sonido=True, color="blue"):
    destino = carpeta / nombre
    args = ["-f", "lavfi", "-i", f"color=c={color}:size=640x360:rate=25:duration={segundos}"]
    if sonido:
        args += ["-f", "lavfi", "-i", f"sine=frequency=330:duration={segundos}", "-c:a", "aac", "-shortest"]
    run_ffmpeg(args + ["-pix_fmt", "yuv420p", str(destino)])
    return destino


@pytest.fixture
def biblioteca(tmp_path):
    """Dos videos (uno con sonido, otro sin) y una foto, vinculados a M-01; una pista de música."""
    media = tmp_path / "media"
    con = ingest_media(_video(tmp_path, "ensayo1.mp4", 4, True, "blue"), media, material_id="M-01")
    sin = ingest_media(_video(tmp_path, "ensayo2.mp4", 3, False, "red"), media, material_id="M-01")
    Image.new("RGB", (900, 1200), (40, 90, 60)).save(tmp_path / "foto.jpg", "JPEG")
    foto = ingest_media(tmp_path / "foto.jpg", media, material_id="M-01")
    run_ffmpeg(["-f", "lavfi", "-i", "sine=frequency=220:duration=20", "-c:a", "aac", str(tmp_path / "m.m4a")])
    musica = ingest_media(tmp_path / "m.m4a", media)
    return {"dir": media, "con": con, "sin": sin, "foto": foto, "musica": musica, "tmp": tmp_path}


# --- Planear ------------------------------------------------------------------


def test_planear_un_montaje(biblioteca):
    receta = plan_montage([ClipChoice(biblioteca["con"], 1.0, 2.0), ClipChoice(biblioteca["sin"]),
                           ClipChoice(biblioteca["foto"])], text="el ensayo", audio_reason="su propia voz")
    assert [s.media_id for s in receta.segments] == [biblioteca[k].id for k in ("con", "sin", "foto")]
    # El video sin "seconds" usa lo que queda (3 s); la foto, 3 s.
    assert [(s.trim.start, s.trim.duration) for s in receta.segments] == [(1.0, 2.0), (0.0, 3.0), (0.0, 3.0)]
    assert receta.trim.duration == 8.0 and (receta.width, receta.height) == (1080, 1920)
    assert receta.audio.mode == "original" and receta.source_media_ids == tuple(biblioteca[k].id for k in ("con", "sin", "foto"))
    assert "montaje de 3 clips" in describe_recipe(receta)
    # La misma elección da la misma receta (y el mismo id).
    assert plan_montage([ClipChoice(biblioteca["con"], 1.0, 2.0), ClipChoice(biblioteca["sin"]),
                         ClipChoice(biblioteca["foto"])], text="el ensayo", audio_reason="su propia voz").id == receta.id


@pytest.mark.parametrize("problema, motivo", [
    ("un_clip", "entre 2 y 10 clips"),
    ("musica_como_clip", "solo lleva videos y fotos"),
    ("muy_largo", "un reel admite hasta 30 s"),
    ("sin_musica", "necesita una pista de música"),
])
def test_montajes_invalidos(biblioteca, problema, motivo):
    clips = {
        "un_clip": [ClipChoice(biblioteca["con"])],
        "musica_como_clip": [ClipChoice(biblioteca["con"]), ClipChoice(biblioteca["musica"])],
        "muy_largo": [ClipChoice(biblioteca["foto"], seconds=20), ClipChoice(biblioteca["foto"], seconds=15)],
        "sin_musica": [ClipChoice(biblioteca["con"]), ClipChoice(biblioteca["sin"])],
    }[problema]
    with pytest.raises(EditError, match=motivo):
        plan_montage(clips, audio_mode="music_mix" if problema == "sin_musica" else None)


def test_sin_sonido_no_se_mezcla(biblioteca):
    receta = plan_montage([ClipChoice(biblioteca["sin"]), ClipChoice(biblioteca["foto"])],
                          audio_mode="music_mix", music=biblioteca["musica"], audio_reason="su sencillo")
    assert receta.audio.mode == "music_replace" and any("va solo tu música" in n for n in receta.notes)
    assert plan_montage([ClipChoice(biblioteca["sin"]), ClipChoice(biblioteca["foto"])]).audio.mode == "none"


# --- Dibujar --------------------------------------------------------------------


def test_dibujar_el_montaje(biblioteca):
    receta = plan_montage([ClipChoice(biblioteca["con"], 1.0, 2.0), ClipChoice(biblioteca["sin"]),
                           ClipChoice(biblioteca["foto"], seconds=2.0)], text="el ensayo", audio_reason="su voz")
    resultado = apply_recipe(receta, biblioteca["dir"])
    datos = probe_video(biblioteca["dir"] / resultado.output_path)
    assert (datos["width"], datos["height"]) == (1080, 1920) and datos["has_audio"]
    assert abs(datos["duration"] - 7.0) < 0.3
    # Se relee igual desde su receta guardada.
    (guardada,) = load_derived(biblioteca["dir"])
    assert guardada.recipe == receta
    # Los originales no cambian.
    assert {m.sha256 for m in load_catalog(biblioteca["dir"])} >= {biblioteca[k].sha256 for k in ("con", "sin", "foto")}


def test_montaje_con_su_musica(biblioteca):
    receta = plan_montage([ClipChoice(biblioteca["con"]), ClipChoice(biblioteca["sin"])],
                          music=biblioteca["musica"], audio_reason="es su sencillo")
    assert receta.audio.mode == "music_replace"
    resultado = apply_recipe(receta, biblioteca["dir"])
    assert probe_video(biblioteca["dir"] / resultado.output_path)["has_audio"]


# --- Guardrails: cada clip cuenta ------------------------------------------------


def _revisar(biblioteca, derivadas, rec):
    return check_proposal(
        rec, tuple(derivadas), None, profile=load_artist_profile(SINTETICOS / "artist_profile.json"),
        posts=load_posts(SINTETICOS / "posts.json"), catalog=load_catalog(biblioteca["dir"]),
        derived=load_derived(biblioteca["dir"]), today=date.today())


def test_cada_clip_pasa_por_los_limites(biblioteca):
    rec = parse_recommendation({**_recomendacion(), "format": "reel"})
    receta = plan_montage([ClipChoice(biblioteca["con"]), ClipChoice(biblioteca["sin"])], audio_reason="su voz")
    der = apply_recipe(receta, biblioteca["dir"]).id
    assert _revisar(biblioteca, [der], rec).allowed
    # Si UN clip no tiene ficha, el montaje no pasa.
    link_media(biblioteca["sin"].id, None, biblioteca["dir"])
    assert any(f"viene de {biblioteca['sin'].id}, que no está vinculado" in b
               for b in _revisar(biblioteca, [der], rec).blocking)
    # Si UN clip es material bloqueado por un límite (M-03, B-02), tampoco.
    link_media(biblioteca["sin"].id, "M-03", biblioteca["dir"])
    bloqueada = _revisar(biblioteca, [der], parse_recommendation({**_recomendacion(), "format": "reel",
                                                                   "material_ids": ["M-01", "M-03"]}))
    assert any("B-02" in b for b in bloqueada.blocking)


# --- Herramienta MCP y harness ---------------------------------------------------


def test_el_harness_exige_mirar_cada_clip_y_respeta_lo_elegido(biblioteca):
    servidor = create_server(media_dir=biblioteca["dir"], proposals_path=biblioteca["tmp"] / "p.jsonl")
    con, sin, foto = biblioteca["con"].id, biblioteca["sin"].id, biblioteca["foto"].id
    montar = call("assemble_reel", {"clips": [{"media_id": con}, {"media_id": sin}], "audio_reason": "su voz"})
    modelo = ScriptedModel([
        ModelReply(None, (montar,)),                                    # sin mirar: rechazado
        ModelReply(None, (call("look_at_media", {"media_id": con}), call("look_at_media", {"media_id": sin}))),
        ModelReply(None, (montar,)),                                    # ya miró ambos: se monta
        ModelReply(None, (call("assemble_reel", {"clips": [{"media_id": con}, {"media_id": foto}]}),)),
        ModelReply("Listo."),
    ])
    GenevieveHarness(servidor, modelo).run(AgentJob("Un reel del ensayo.", media_ids=(con, sin)))
    respuestas = [m["content"] for m in modelo.seen[-1] if m["role"] == "tool"]
    assert "antes de montar, mira cada clip" in respuestas[0]
    assert "Versión editada creada: DER-" in respuestas[3] and "montaje de 2 clips" in respuestas[3]
    # La foto no estaba entre lo que eligió la artista.
    assert "no está entre el material que eligió la artista" in respuestas[4]


def test_la_herramienta_pide_razon_del_audio(biblioteca):
    import asyncio
    from mcp import Client

    servidor = create_server(media_dir=biblioteca["dir"])

    async def llamar():
        async with Client(servidor) as cliente:
            return await cliente.call_tool("assemble_reel", {"clips": [{"media_id": biblioteca["con"].id},
                                                                      {"media_id": biblioteca["sin"].id}]})
    resultado = asyncio.run(llamar())
    assert resultado.is_error and "falta audio_reason" in resultado.content[0].text


def test_de_punta_a_punta_hasta_la_propuesta(biblioteca):
    propuestas = biblioteca["tmp"] / "p.jsonl"
    servidor = create_server(media_dir=biblioteca["dir"], proposals_path=propuestas)
    con, sin = biblioteca["con"].id, biblioteca["sin"].id

    def guardar(mensajes):
        import re
        texto = next(m["content"] for m in reversed(mensajes) if m["role"] == "tool")
        der = re.search(r"DER-[0-9a-f]{12}", texto).group(0)
        return ModelReply(None, (call("save_proposal", {"recommendation": {**_recomendacion(), "format": "reel"},
                                                         "derived_ids": [der], "caption": "ensayo abierto"}),))

    modelo = ScriptedModel([
        ModelReply(None, (call("look_at_media", {"media_id": con}), call("look_at_media", {"media_id": sin}))),
        ModelReply(None, (call("assemble_reel", {"clips": [{"media_id": con, "seconds": 3},
                                                           {"media_id": sin, "seconds": 2}],
                                                 "text": "ensayo abierto", "audio_reason": "su voz en vivo"}),)),
        guardar,
        ModelReply("Te preparé un reel con dos momentos del ensayo."),
    ])
    resultado = GenevieveHarness(servidor, modelo).run(AgentJob("Un reel del ensayo.", media_ids=(con, sin)))
    assert resultado.failures == 0 and len(resultado.proposal_ids) == 1
    (propuesta,) = load_proposals(propuestas)
    assert propuesta.recommendation.format == "reel"
