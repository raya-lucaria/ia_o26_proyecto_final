"""Pruebas de los fundidos de entrada y salida (src/genevieve/fades.py)."""

import subprocess

import imageio_ffmpeg
import pytest
from PIL import Image, ImageStat

from genevieve.fades import MAX_FADE_SECONDS, FadeError, fade_filters


def test_clip_de_diez_segundos_con_el_valor_por_defecto():
    fades = fade_filters(10)
    assert fades.seconds == 0.5
    assert fades.video == "fade=t=in:st=0:d=0.500,fade=t=out:st=9.500:d=0.500"
    assert fades.audio == "afade=t=in:st=0:d=0.500,afade=t=out:st=9.500:d=0.500"


def test_pedir_mas_del_tope_usa_el_tope():
    assert fade_filters(10, 3).seconds == MAX_FADE_SECONDS == 1.0


def test_clip_corto_usa_la_mitad_para_que_no_se_enciman():
    fades = fade_filters(0.6, 0.5)
    assert fades.seconds == pytest.approx(0.3)
    assert "fade=t=out:st=0.300:d=0.300" in fades.video


def test_sin_audio_no_hay_filtro_de_audio():
    fades = fade_filters(10, has_audio=False)
    assert fades.audio is None
    assert fades.video == fade_filters(10).video


def test_cero_segundos_deja_todo_igual():
    fades = fade_filters(10, 0)
    assert (fades.seconds, fades.video, fades.audio) == (0.0, "null", "anull")


@pytest.mark.parametrize("duration", [0, -1, float("nan"), float("inf")])
def test_duraciones_imposibles_son_un_error(duration):
    with pytest.raises(FadeError):
        fade_filters(duration)


def test_segundos_negativos_son_un_error():
    with pytest.raises(FadeError):
        fade_filters(10, -1)


def test_ffmpeg_aplica_el_fundido_de_verdad(tmp_path):
    """Un clip blanco de 2 s: con el fundido, el primer cuadro sale casi negro y el del centro no."""
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    original, faded = tmp_path / "prueba.mp4", tmp_path / "fundido.mp4"
    subprocess.run([ffmpeg, "-v", "error", "-f", "lavfi", "-i", "color=c=white:s=320x240:d=2",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=2", "-shortest", str(original)],
                   check=True)
    fades = fade_filters(2)
    subprocess.run([ffmpeg, "-v", "error", "-i", str(original), "-vf", fades.video, "-af", fades.audio,
                    str(faded)], check=True)

    def brightness(second):
        frame = tmp_path / f"cuadro-{second}.png"
        subprocess.run([ffmpeg, "-v", "error", "-ss", str(second), "-i", str(faded), "-frames:v", "1",
                        str(frame)], check=True)
        return ImageStat.Stat(Image.open(frame).convert("L")).mean[0]

    assert brightness(0) < 30
    assert brightness(1) > 200
