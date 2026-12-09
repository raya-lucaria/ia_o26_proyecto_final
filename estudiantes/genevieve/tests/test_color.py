"""Pruebas del estándar de color (Paso 30).

Con clips sintéticos (nunca material real de una artista) comprueban que:
    - se mide la dominante, el contraste y la saturación;
    - el balance de blancos acerca un clip azulado o cálido al neutro, sin pasarse;
    - lo casi blanco y negro no se colorea;
    - una toma contrastada no se aplana;
    - en un reel, clips con luz distinta quedan más parecidos;
    - la corrección se guarda en la receta, se dibuja en video y en foto, y se puede apagar.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_color.py
"""

import json

import pytest
from PIL import Image

from genevieve.color_grade import STANDARD, Grade, Look, StyleTarget, common_brightness, measure_look, plan_grade
from genevieve.edits import apply_recipe, describe_recipe, plan_edits, recipe_from_dict, recipe_to_dict, without
from genevieve.media import ingest_media, run_ffmpeg
from genevieve.montage import ClipChoice, plan_montage

# Gris con textura y un objeto de color: se parece más a una toma real que un color plano.
BASE = "color=c=0x808080:size=640x360:rate=25:duration=2,noise=alls=12:allf=t,drawbox=x=100:y=80:w=200:h=150:color=0xC08040:t=fill"


def _clip(carpeta, nombre, filtro):
    destino = carpeta / nombre
    run_ffmpeg(["-f", "lavfi", "-i", f"{BASE},{filtro}", "-pix_fmt", "yuv420p", str(destino)])
    return destino


@pytest.fixture(scope="module")
def clips(tmp_path_factory):
    carpeta = tmp_path_factory.mktemp("color")
    return {
        "azul": _clip(carpeta, "azul.mp4", "colorchannelmixer=rr=0.85:bb=1.2"),
        "calido": _clip(carpeta, "calido.mp4", "colorchannelmixer=rr=1.2:bb=0.8"),
        "oscuro": _clip(carpeta, "oscuro.mp4", "eq=brightness=-0.25"),
        "claro": _clip(carpeta, "claro.mp4", "eq=brightness=0.2"),
        "gris": _clip(carpeta, "gris.mp4", "hue=s=0"),
        "dir": carpeta,
    }


def _ratio(look):
    return look.blue / look.red


def _corregir(origen, grade, carpeta, nombre):
    destino = carpeta / nombre
    run_ffmpeg(["-i", str(origen), "-vf", ",".join(grade.ffmpeg()) or "null", "-pix_fmt", "yuv420p", str(destino)])
    return measure_look(destino)


# --- Medir y corregir --------------------------------------------------------------------


def test_se_mide_la_dominante(clips):
    assert _ratio(measure_look(clips["azul"])) > 1.1 and _ratio(measure_look(clips["calido"])) < 0.8


@pytest.mark.parametrize("nombre", ["azul", "calido"])
def test_el_balance_acerca_al_neutro_sin_pasarse(clips, nombre):
    antes = measure_look(clips[nombre])
    grade = plan_grade(antes)
    despues = _corregir(clips[nombre], grade, clips["dir"], f"{nombre}_corr.mp4")
    assert abs(_ratio(despues) - 1) < abs(_ratio(antes) - 1)
    # Corrige una parte, no todo: la toma conserva algo de su carácter y no cruza al otro lado.
    assert (_ratio(despues) - 1) * (_ratio(antes) - 1) >= 0 or abs(_ratio(despues) - 1) < 0.03


def test_lo_casi_blanco_y_negro_no_se_colorea(clips):
    grade = plan_grade(measure_look(clips["gris"]))
    assert (grade.red_gain, grade.green_gain, grade.blue_gain, grade.saturation) == (1.0, 1.0, 1.0, 1.0)


def test_una_toma_contrastada_no_se_aplana():
    contrastada = Look(brightness=0.5, low=0.02, high=0.98, red=0.5, green=0.5, blue=0.5, saturation=0.3)
    assert plan_grade(contrastada).contrast == 1.0


def test_los_topes():
    extrema = Look(brightness=0.5, low=0.45, high=0.55, red=0.9, green=0.3, blue=0.1, saturation=0.9)
    grade = plan_grade(extrema, strength=1.0)
    assert 0.8 <= min(grade.red_gain, grade.green_gain, grade.blue_gain) and max(grade.red_gain, grade.green_gain, grade.blue_gain) <= 1.25
    assert grade.contrast <= 1.3 and grade.saturation >= 0.85


def test_el_estilo_de_la_artista_mueve_la_meta():
    neutra = Look(brightness=0.5, low=0.1, high=0.85, red=0.5, green=0.5, blue=0.5, saturation=0.3)
    calida = plan_grade(neutra, StyleTarget(warmth=0.12))
    assert calida.red_gain > 1.0 > calida.blue_gain


# --- Reel parejo -------------------------------------------------------------------------


def test_en_un_reel_la_luz_queda_mas_pareja(clips):
    oscuro, claro = measure_look(clips["oscuro"]), measure_look(clips["claro"])
    comun = common_brightness([oscuro, claro])
    o = _corregir(clips["oscuro"], plan_grade(oscuro, STANDARD, 0.8, match_brightness=comun), clips["dir"], "o.mp4")
    c = _corregir(clips["claro"], plan_grade(claro, STANDARD, 0.8, match_brightness=comun), clips["dir"], "c.mp4")
    assert abs(o.brightness - c.brightness) < abs(oscuro.brightness - claro.brightness) * 0.6


def test_el_montaje_lleva_un_color_por_clip(clips, tmp_path):
    media = tmp_path / "media"
    a = ingest_media(clips["oscuro"], media, material_id="M-01")
    b = ingest_media(clips["claro"], media, material_id="M-01")
    looks = {m.id: measure_look(media / m.working_path) for m in (a, b)}
    receta = plan_montage([ClipChoice(a, look=looks[a.id]), ClipChoice(b, look=looks[b.id])], audio_reason="x")
    assert all(s.grade is not None and s.tone is None for s in receta.segments)
    assert receta.segments[0].grade.gamma > 1.0 > receta.segments[1].grade.gamma  # el oscuro se aclara y el claro baja
    assert "luz igualada" in describe_recipe(receta)
    resultado = apply_recipe(receta, media)
    assert (media / resultado.output_path).exists()


# --- En la receta --------------------------------------------------------------------------


def test_la_receta_guarda_el_color_y_se_apaga(clips, tmp_path):
    media = tmp_path / "media"
    info = ingest_media(clips["azul"], media, material_id="M-01")
    look = measure_look(media / info.working_path)
    receta = plan_edits(info, "reel", look=look, audio_reason="x")
    assert receta.grade is not None and receta.grade.balances and receta.enhance.saturation == 1.0
    assert recipe_from_dict(json.loads(json.dumps(recipe_to_dict(receta)))) == receta
    assert without(receta, "color").grade is None
    assert plan_edits(info, "reel", look=look, disabled=frozenset({"color"}), audio_reason="x").grade is None
    vieja = recipe_to_dict(receta)
    del vieja["grade"]
    assert recipe_from_dict(vieja).grade is None


def test_una_foto_se_corrige_igual(tmp_path):
    foto = tmp_path / "foto.jpg"
    Image.new("RGB", (900, 1200), (110, 120, 170)).save(foto)  # azulada
    media = tmp_path / "media"
    info = ingest_media(foto, media, material_id="M-01")
    look = measure_look(media / info.working_path)
    receta = plan_edits(info, "image", look=look)
    resultado = apply_recipe(receta, media)
    with Image.open(media / resultado.output_path) as editada:
        r, g, b = editada.convert("RGB").resize((1, 1)).getpixel((0, 0))
    assert b / r < 170 / 110


def test_una_correccion_neutra_no_cambia_nada():
    assert Grade().is_neutral and Grade().ffmpeg() == []
