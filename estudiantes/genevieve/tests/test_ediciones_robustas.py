"""Pruebas de lo que hacía fallar las ediciones en el servidor (Paso 27).

Los trabajos de edición se detenían por "demasiados fallos" aunque el reel ya
estaba hecho: el modelo mandaba la propuesta con una FORMA distinta a la
esperada (project_id "none", ids de la biblioteca en vez de fichas, frases como
evidencia, JSON como texto). Estas pruebas comprueban que esa forma se traduce
sin aflojar ningún guardrail, y que el reel puede llevar de fondo el sonido de
uno de sus clips (la canción en vivo) sincronizado.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_ediciones_robustas.py
"""

import json

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from genevieve.edits import describe_recipe
from genevieve.mcp_server import normalize_recommendation
from genevieve.montage import ClipChoice, plan_montage

from test_montage import _video, biblioteca  # noqa: F401  (biblioteca es un fixture)
from test_web import app  # noqa: F401  (fixture)


def _rec(**cambios):
    return {"id": "prop-1", "material_ids": ["M-01"], "project_id": "P-01", "evidence": [], **cambios}


# --- Forma de la propuesta ------------------------------------------------------------


@pytest.mark.parametrize("sin_proyecto", ["", "none", "None", "-", "n/a", "ninguno", None])
def test_sin_proyecto_se_entiende_de_cualquier_forma(biblioteca, sin_proyecto):
    datos = normalize_recommendation(_rec(project_id=sin_proyecto), ())
    assert "project_id" not in datos


def test_un_proyecto_real_no_se_toca():
    assert normalize_recommendation(_rec(project_id="P-01"), ())["project_id"] == "P-01"


def test_los_ids_de_la_biblioteca_se_traducen_a_su_ficha(biblioteca):
    con, sin = biblioteca["con"], biblioteca["sin"]  # los dos videos están vinculados a M-01
    datos = normalize_recommendation(_rec(material_ids=[con.id, sin.id]), (con, sin))
    assert datos["material_ids"] == ["M-01"]  # traducidos y sin repetidos


def test_un_archivo_sin_ficha_se_queda_para_que_el_guardrail_lo_explique(biblioteca):
    musica = biblioteca["musica"]  # sin ficha
    assert normalize_recommendation(_rec(material_ids=[musica.id]), (musica,))["material_ids"] == [musica.id]


def test_las_frases_no_cuentan_como_evidencia():
    dato = {"attribute": "format", "measure": "reach", "group": "reel", "n": 3, "median": 1.0, "post_ids": ["P1"]}
    datos = normalize_recommendation(_rec(evidence=["a la gente le gustan los reels", dato]), ())
    assert datos["evidence"] == [dato]


def test_la_propuesta_como_texto_json_se_lee():
    assert normalize_recommendation(json.dumps(_rec()), ())["id"] == "prop-1"
    with pytest.raises(ToolError):
        normalize_recommendation("esto no es JSON", ())


# --- Audio del reel: la canción de un clip en todo el reel -----------------------------


def test_el_sonido_de_un_clip_puede_ser_la_musica_del_reel(biblioteca):
    con, sin = biblioteca["con"], biblioteca["sin"]
    receta = plan_montage([ClipChoice(con, 1.0, 2.0), ClipChoice(sin)], audio_mode="music_replace",
                          music=con, audio_reason="la canción en vivo de fondo")
    assert receta.audio.music_media_id == con.id
    # Arranca donde arranca ese clip: la voz queda sincronizada con la imagen.
    assert receta.audio.music_start == 1.0


def test_un_video_sin_sonido_no_sirve_de_musica(biblioteca):
    from genevieve.edits import EditError
    with pytest.raises(EditError, match="no tiene sonido"):
        plan_montage([ClipChoice(biblioteca["con"]), ClipChoice(biblioteca["sin"])], audio_mode="music_replace",
                     music=biblioteca["sin"], audio_reason="x")


def test_un_clip_de_baja_resolucion_se_avisa(biblioteca):
    # Los videos de prueba miden 640x360: más chicos que 720 por su lado corto.
    receta = plan_montage([ClipChoice(biblioteca["con"]), ClipChoice(biblioteca["foto"])], audio_reason="su voz")
    assert "baja resolución" in describe_recipe(receta)


def test_el_reel_con_la_cancion_de_un_clip_se_dibuja(biblioteca):
    from genevieve.edits import apply_recipe
    from genevieve.media import probe_video
    con, sin = biblioteca["con"], biblioteca["sin"]
    receta = plan_montage([ClipChoice(con, 1.0, 2.0), ClipChoice(sin)], audio_mode="music_replace",
                          music=con, audio_reason="la canción en vivo de fondo")
    resultado = apply_recipe(receta, biblioteca["dir"])
    video = probe_video(biblioteca["dir"] / resultado.output_path)
    assert video["has_audio"] and abs(video["duration"] - 5.0) < 0.3


# --- Solo obra hecha por personas -------------------------------------------------------


def test_un_archivo_que_declara_ia_se_rechaza(tmp_path):
    from PIL import Image, PngImagePlugin
    from genevieve.uploads import declares_ai
    datos = PngImagePlugin.PngInfo()
    datos.add_text("XMP", "<Iptc4xmpExt:DigitalSourceType>http://cv.iptc.org/newscodes/digitalsourcetype/"
                          "trainedAlgorithmicMedia</Iptc4xmpExt:DigitalSourceType>")
    hecha_con_ia, foto = tmp_path / "ia.png", tmp_path / "foto.png"
    Image.new("RGB", (60, 60), "red").save(hecha_con_ia, pnginfo=datos)
    Image.new("RGB", (60, 60), "red").save(foto)
    assert declares_ai(hecha_con_ia) and not declares_ai(foto)


def test_la_biblioteca_rechaza_la_subida_hecha_con_ia(app):  # noqa: F811
    import io
    from PIL import Image, PngImagePlugin
    from test_web import _cliente, _csrf, _entrar
    cliente = _cliente(app)
    _entrar(cliente)
    datos = PngImagePlugin.PngInfo()
    datos.add_text("Software", "Midjourney v7")
    archivo = io.BytesIO()
    Image.new("RGB", (60, 60), "red").save(archivo, "PNG", pnginfo=datos)
    respuesta = cliente.post("/material", data={"csrf_token": _csrf(cliente)},
                             files=[("files", ("obra.png", archivo.getvalue()))])
    assert respuesta.status_code == 400 and "obra hecha por personas" in respuesta.text
