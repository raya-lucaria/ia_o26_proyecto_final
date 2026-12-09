"""CONADIS: el manifiesto de anotaciones, el recorte y el tramo de cada short (sin MediaPipe)."""

import json

import cv2
import numpy as np

from lsm.palabras import extraer
from lsm.palabras.animaciones import CONADIS_EN_AVATAR, PRIORIDAD, REPETICION_FIJA, sin_mano_ajena
from lsm.palabras.conjunto import glosa_de


def manifiesto(tmp_path):
    ruta = tmp_path / "anotaciones.json"
    ruta.write_text(json.dumps({"videos": [
        {"id": "a1", "glosa": "GRACIAS", "interprete": "A", "usable": True,
         "recorte": {"x0": 0.25, "y0": 0.0, "x1": 0.75, "y1": 0.5}, "t_inicio": 0.5, "t_fin": 1.0},
        {"id": "b2", "glosa": "HOLA", "interprete": "B", "usable": False,
         "recorte": {"x0": 0, "y0": 0, "x1": 1, "y1": 1}, "t_inicio": 0, "t_fin": 1},
    ]}))
    return ruta


def test_el_manifiesto_da_solo_los_usables_con_su_recorte_y_tramo(tmp_path):
    [m] = extraer.muestras_conadis(manifiesto(tmp_path), carpeta=tmp_path)
    assert (m.dataset, m.clase, m.persona, m.ident) == ("conadis", "GRACIAS", "A", "a1")
    assert m.archivos == (tmp_path / "a1.mp4",)
    assert m.recorte == (0.25, 0.0, 0.75, 0.5) and m.tramo == (0.5, 1.0)


def test_recortar_deja_la_caja_pedida():
    bgr = np.zeros((100, 200, 3), np.uint8)
    assert extraer.recortar(bgr, (0.25, 0.0, 0.75, 0.5)).shape == (50, 100, 3)
    assert extraer.recortar(bgr, None) is bgr


def test_procesar_lee_solo_el_tramo_y_recorta(tmp_path, monkeypatch):
    video = tmp_path / "a1.mp4"
    escritor = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), 30, (200, 100))
    for _ in range(60):  # 2 s a 30 fps
        escritor.write(np.zeros((100, 200, 3), np.uint8))
    escritor.release()
    vistos = []
    monkeypatch.setattr(extraer, "_iniciar", lambda *a, **k: None)
    monkeypatch.setattr(extraer, "puntos_de_cuadro", lambda rgb, t: (vistos.append((rgb.shape, t)) or
                        (np.zeros((33, 4)), np.zeros((2, 21, 3)), np.zeros((33, 3)), np.zeros((2, 21, 3)))))
    [m] = extraer.muestras_conadis(manifiesto(tmp_path), carpeta=tmp_path)
    _, (por_cuadro, aspecto) = extraer.procesar(m)
    tiempos = [t for _, t in vistos]
    assert all(500 <= t <= 1000 for t in tiempos) and len(tiempos) == 8  # 0.5–1.0 s a 15 fps
    assert {s for s, _ in vistos} == {(50, 100, 3)} and aspecto == 2.0


def test_en_conadis_la_clase_ya_es_la_glosa_y_el_avatar_la_prefiere_a_uaemex():
    assert glosa_de({}, "conadis", "GRACIAS") == "GRACIAS"
    assert PRIORIDAD["conadis"] > PRIORIDAD["uaemex"]


def test_conadis_solo_entra_al_avatar_en_las_glosas_donde_se_ve_mejor():
    assert CONADIS_EN_AVATAR == {"POR-FAVOR", "BUENAS-NOCHES", "BUENOS-DIAS", "GRACIAS", "POLICIA", "BOMBERO"}
    assert not CONADIS_EN_AVATAR & {"BUENAS-TARDES", "NOS-VEMOS"}


def test_se_quita_la_mano_puesta_en_el_brazo_ajeno_y_se_quedan_dos_manos_juntas():
    cuerpo = np.full((2, 33, 4), np.nan)
    cuerpo[:, 15, :2], cuerpo[:, 16, :2] = [0.7, 0.8], [0.3, 0.5]  # muñeca izquierda abajo, derecha arriba
    manos = np.full((2, 2, 21, 3), np.nan)
    manos[:, :, :, 2] = 0.0
    manos[0, 1, :, :2] = [0.31, 0.49]  # la mano derecha, en su brazo
    manos[0, 0, :, :2] = [0.33, 0.50]  # su copia, puesta en el brazo izquierdo (muñeca a 0.5)
    limpia = sin_mano_ajena(cuerpo, manos)
    assert np.isnan(limpia[0, 0]).all() and np.isfinite(limpia[0, 1]).all()
    cuerpo[1, 15, :2] = [0.36, 0.52]  # cuadro 1: las dos muñecas del cuerpo juntas (manos juntas de verdad)
    manos[1, 1, :, :2], manos[1, 0, :, :2] = [0.31, 0.49], [0.35, 0.51]
    assert np.isfinite(sin_mano_ajena(cuerpo, manos)[1]).all()


def test_buenas_tardes_usa_la_repeticion_de_uaemex_mas_parecida_a_la_sena():
    assert REPETICION_FIJA["BUENAS-TARDES"] == "uaemex-06/06002"


def test_la_repeticion_fijada_solo_decide_dentro_de_su_dataset():
    """BUENAS-TARDES fija una repetición de UAEMex: las otras de UAEMex se descartan, las de otros datasets no (una
    grabación propia sigue ganando). PAPA y CARPINTERO pasaron a CLIP_FIJO (test_animaciones.py)."""
    from lsm.palabras.animaciones import no_es_la_fijada
    assert set(REPETICION_FIJA) == {"BUENAS-TARDES"}
    assert no_es_la_fijada("BUENAS-TARDES", "uaemex", "uaemex-10/10002")
    assert not no_es_la_fijada("BUENAS-TARDES", "uaemex", "uaemex-06/06002")
    assert not no_es_la_fijada("BUENAS-TARDES", "propio", "propio-p4/sesion_p4_2026-12-03-19-02/0012")
    assert not no_es_la_fijada("MAMA", "propio", "propio-p1/x/0001")
