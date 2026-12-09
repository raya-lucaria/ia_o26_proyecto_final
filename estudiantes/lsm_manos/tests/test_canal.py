"""Videos de los canales de enseñanza de LSM (alias B y C): los manifiestos y cómo se leen sus señas."""

import json
from pathlib import Path

import pytest

from lsm.palabras import conjunto
from lsm.palabras.extraer import muestras_canal

RESULTADOS = Path(__file__).resolve().parent.parent / "resultados"
MANIFIESTO = RESULTADOS / "canal_lsm_anotaciones.json"
MANIFIESTO_C = RESULTADOS / "canal_c_anotaciones.json"
MANIFIESTO_D = RESULTADOS / "canal_d_anotaciones.json"
MANIFIESTO_E = RESULTADOS / "canal_e_anotaciones.json"
MANIFIESTO_F = RESULTADOS / "canal_f_anotaciones.json"


@pytest.mark.parametrize("manifiesto", [MANIFIESTO, MANIFIESTO_C, MANIFIESTO_D, MANIFIESTO_E, MANIFIESTO_F], ids=["B", "C", "D", "E", "F"])
def test_el_manifiesto_es_coherente(manifiesto):
    datos = json.loads(manifiesto.read_text())
    glosas = {fila["glosa"] for fila in conjunto.leer_vocabulario().values()}
    for v in datos["videos"]:
        assert v["interprete"] in datos["interpretes"] and len(v["interprete"]) == 1, "solo alias"
        assert v["url"].endswith(v["id"])
        tramos = []
        for s in v["senas"]:
            assert s["glosa"] in glosas, s["glosa"]
            assert 0 <= s["t_inicio"] < s["t_fin"]
            if "parte_de" in s:  # p. ej. BUENOS, la primera parte de BUENOS-DIAS: va dentro de su tramo
                padre = [x for x in v["senas"] if x["glosa"] == s["parte_de"]]
                assert padre and padre[0]["t_inicio"] <= s["t_inicio"] and s["t_fin"] <= padre[0]["t_fin"], s
                continue
            tramos.append((s["t_inicio"], s["t_fin"]))
        distintos = sorted(set(tramos))
        for (a1, b1), (a2, b2) in zip(distintos, distintos[1:]):
            assert b1 <= a2, "dos señas distintas no pueden traslaparse"
    texto = manifiesto.read_text().lower()
    assert "nombre\"" not in texto


def test_el_manifiesto_del_canal_c_dice_carpeta_volteo_y_limpieza():
    """Shorts del canal C: sin títulos ni @usuario (la condición del permiso), su carpeta de videos, y por video o por
    seña solo las marcas que entiende extraer.py, con cajas dentro del cuadro."""
    datos = json.loads(MANIFIESTO_C.read_text())
    assert datos["carpeta_videos"] == "datos/crudos/canal_c" and set(datos["interpretes"]) == {"C"}
    assert "@" not in MANIFIESTO_C.read_text() and "titulo" not in MANIFIESTO_C.read_text().lower()
    for v in datos["videos"]:
        assert set(v) <= {"id", "url", "tema", "interprete", "resolucion", "espejo", "acercamiento", "senas",
                          "descartadas"}, v["id"]
        assert v.get("espejo", True) is True and v.get("acercamiento", True) is True  # solo se marcan los que sí
        assert v["url"] == f"https://www.youtube.com/shorts/{v['id']}"
        for s in v["senas"]:
            assert set(s) <= {"glosa", "texto", "t_inicio", "t_fin", "nota", "confianza", "tapar", "manos_juntas"}
            for x0, y0, x1, y1 in s.get("tapar", ()):
                assert 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1
    # los shorts que no se pudieron bajar quedan anotados aparte (id y glosa), no como videos con señas
    bajados = {v["id"] for v in datos["videos"]}
    assert all(set(x) == {"id", "glosa"} and x["id"] not in bajados for x in datos["sin_bajar"]["shorts"])
    muestras = muestras_canal(MANIFIESTO_C)
    assert len(muestras) == sum(len(v["senas"]) for v in datos["videos"])
    assert {m.persona for m in muestras} == {"C"} and {m.dataset for m in muestras} == {"canal"}
    assert all(m.archivos[0].parent == Path("datos/crudos/canal_c") for m in muestras)
    assert len({m.ident for m in muestras}) == len(muestras)


@pytest.mark.parametrize("manifiesto", [MANIFIESTO, MANIFIESTO_C, MANIFIESTO_D, MANIFIESTO_E, MANIFIESTO_F], ids=["B", "C", "D", "E", "F"])
def test_las_descartadas_dicen_por_que_y_no_se_extraen(manifiesto):
    """Una seña descartada queda anotada (glosa, texto del letrero y motivo) y ya no sale como muestra."""
    datos = json.loads(manifiesto.read_text())
    for v in datos["videos"]:
        senas = {(s["glosa"], s["texto"]) for s in v["senas"]}
        for x in v.get("descartadas", ()):
            assert set(x) == {"glosa", "texto", "motivo"} and x["motivo"].strip(), (v["id"], x)
            assert (x["glosa"], x["texto"]) not in senas, (v["id"], x)


def test_blusa_y_pantalon_salen_del_canal_c():
    """Revisión de la integrante (2026-12-08): BLUSA se hace distinto en B y PANTALÓN se queda la de C; en B quedan
    como descartadas y no hay otra en B que les gane a las de C en el avatar."""
    b = json.loads(MANIFIESTO.read_text())
    c = json.loads(MANIFIESTO_C.read_text())
    for glosa in ("BLUSA", "PANTALON"):
        assert not any(s["glosa"] == glosa for v in b["videos"] for s in v["senas"]), glosa
        assert any(x["glosa"] == glosa for v in b["videos"] for x in v.get("descartadas", ())), glosa
        assert any(s["glosa"] == glosa for v in c["videos"] for s in v["senas"]), glosa


def test_una_muestra_por_sena_con_su_tramo(tmp_path):
    manifiesto = tmp_path / "m.json"
    manifiesto.write_text(json.dumps({"videos": [{"id": "abc", "url": "https://x/abc", "interprete": "B", "senas": [
        {"glosa": "YO", "texto": "YO", "t_inicio": 1.0, "t_fin": 2.0},
        {"glosa": "TU", "texto": "TÚ", "t_inicio": 3.0, "t_fin": 4.5}]}]}))
    m = muestras_canal(manifiesto, carpeta=tmp_path)
    assert [(x.dataset, x.clase, x.persona, x.ident, x.tramo) for x in m] == [
        ("canal", "YO", "B", "abc/00", (1.0, 2.0)), ("canal", "TU", "B", "abc/01", (3.0, 4.5))]
    assert m[0].archivos == (tmp_path / "abc.mp4",) and m[0].recorte is None


def test_la_carpeta_el_volteo_y_el_acercamiento_salen_del_manifiesto(tmp_path):
    """Canal C: el manifiesto dice dónde están sus videos y qué videos se voltean o usan el acercamiento; una carpeta
    dada a mano gana, y sin ninguna de las dos es la del canal B."""
    from lsm.palabras.extraer import CARPETA_CANAL
    manifiesto = tmp_path / "m.json"
    datos = {"carpeta_videos": "datos/crudos/canal_c", "videos": [
        {"id": "abc", "interprete": "C", "espejo": True, "acercamiento": True,
         "senas": [{"glosa": "YO", "t_inicio": 1.0, "t_fin": 2.0}]},
        {"id": "def", "interprete": "C", "senas": [{"glosa": "TU", "t_inicio": 1.0, "t_fin": 2.0}]}]}
    manifiesto.write_text(json.dumps(datos))
    volteado, derecho = muestras_canal(manifiesto)
    assert volteado.archivos == (Path("datos/crudos/canal_c/abc.mp4"),) and volteado.espejo and volteado.acercamiento
    assert not derecho.espejo and not derecho.acercamiento
    assert muestras_canal(manifiesto, tmp_path)[0].archivos == (tmp_path / "abc.mp4",)
    del datos["carpeta_videos"]
    manifiesto.write_text(json.dumps(datos))
    assert muestras_canal(manifiesto)[0].archivos == (CARPETA_CANAL / "abc.mp4",)


def test_la_clase_del_canal_ya_es_la_glosa():
    assert conjunto.glosa_de({}, "canal", "NOSOTROS") == "NOSOTROS"


def _sena_con_una_mano(x):
    """Cinco cuadros con hombros fijos y solo la mano derecha (ranura 1), en x (fracción de la imagen)."""
    import numpy as np
    cuerpo = np.full((5, 33, 4), np.nan)
    cuerpo[:, 11, :2], cuerpo[:, 12, :2] = [0.6, 0.4], [0.4, 0.4]
    cuerpo[:, 23, :2], cuerpo[:, 24, :2] = [0.58, 0.9], [0.42, 0.9]
    manos = np.full((5, 2, 21, 3), np.nan)
    manos[:, 1, :, 0], manos[:, 1, :, 1], manos[:, 1, :, 2] = x, 0.7, 0.0
    manos[:, 1, 9, 1] = 0.62  # palma de largo distinto de cero
    return cuerpo, manos


def test_en_el_canal_la_mano_se_queda_en_el_lado_de_la_pose():
    """Una mano derecha que entra sola cerca del centro, un poco hacia el lado izquierdo de la imagen:
    el seguimiento por continuidad la manda al brazo izquierdo; con el lado de la pose se queda en el derecho."""
    import numpy as np
    from lsm.palabras.animaciones import LADO_DE_LA_POSE_EN, con_lado_de_la_pose
    from lsm.palabras.secuencias import preparar_sena
    assert "canal" in LADO_DE_LA_POSE_EN
    cuerpo, manos = _sena_con_una_mano(0.56)
    _, _, _, origen = preparar_sena(cuerpo, manos, 1.0)
    assert (origen[:, 0] == 1).all(), "si esto cambia, la prueba ya no muestra el problema"
    m, _, _, origen = con_lado_de_la_pose(cuerpo, manos, 1.0)
    assert (origen == [-1, 1]).all()
    assert np.isnan(m[:, 0]).all() and np.isfinite(m[:, 1]).all()


# ---------- Limpieza de manos del canal en extraer.py ----------

def _mano_en(x, y, palma=0.04):
    """21 puntos de una mano 2D chica, con la muñeca en (x, y) y los dedos hacia arriba."""
    import numpy as np
    mano = np.zeros((21, 3), np.float32)
    mano[:, 0] = x + np.linspace(-0.3, 0.3, 21) * palma
    mano[:, 1] = y - np.linspace(0, 1.8, 21) * palma
    mano[0, :2], mano[9, :2] = (x, y), (x, y - palma)
    return mano


def _cuerpo(cuadros=1, izq_visible=True, der_visible=True):
    import numpy as np
    cuerpo = np.full((cuadros, 33, 4), np.nan, np.float32)
    cuerpo[:, 11] = [0.6, 0.4, 0, 1]
    cuerpo[:, 12] = [0.4, 0.4, 0, 1]
    cuerpo[:, 15] = [0.6, 0.75, 0, 1] if izq_visible else [0.7, 1.3, 0, 0.1]
    cuerpo[:, 16] = [0.4, 0.75, 0, 1] if der_visible else [0.3, 1.3, 0, 0.1]
    return cuerpo


def test_fraccion_de_piel_separa_piel_de_tela():
    import numpy as np
    from lsm.palabras.extraer import fraccion_de_piel
    imagen = np.full((100, 100, 3), 245, np.uint8)  # tela blanca
    imagen[:, :50] = (224, 172, 140)  # piel (RGB)
    assert fraccion_de_piel(imagen, _mano_en(0.25, 0.8, 0.1)) == 1.0
    assert fraccion_de_piel(imagen, _mano_en(0.75, 0.8, 0.1)) == 0.0


def test_acomodar_quita_lo_que_esta_lejos_de_las_dos_munecas():
    """PIES: el dibujo del pie en la orilla del video, lejos de las dos muñecas que la pose sí ve."""
    import numpy as np
    from lsm.palabras.extraer import acomodar_manos
    manos = np.full((1, 2, 21, 3), np.nan, np.float32)
    manos[0, 1], manos[0, 0] = _mano_en(0.42, 0.74), _mano_en(0.9, 0.3)
    m, m3 = acomodar_manos(_cuerpo(), manos, manos.copy(), 1.0)
    assert np.isfinite(m[0, 1, 0, 0]) and np.isnan(m[0, 0, 0, 0]) and np.isnan(m3[0, 0, 0, 0])


def test_acomodar_junta_dos_manos_encimadas():
    import numpy as np
    from lsm.palabras.extraer import acomodar_manos
    manos = np.full((1, 2, 21, 3), np.nan, np.float32)
    manos[0, 1], manos[0, 0] = _mano_en(0.42, 0.74), _mano_en(0.425, 0.745)
    m, _ = acomodar_manos(_cuerpo(), manos, manos.copy(), 1.0)
    assert np.isfinite(m[0, 1, 0, 0]) and np.isnan(m[0, 0, 0, 0])


def test_con_manos_juntas_no_se_juntan_las_encimadas():
    """PIES: una mano sobre la otra. Marcada a mano en el manifiesto, la regla de las encimadas no se aplica."""
    import numpy as np
    from lsm.palabras.extraer import acomodar_manos
    manos = np.full((1, 2, 21, 3), np.nan, np.float32)
    manos[0, 1], manos[0, 0] = _mano_en(0.42, 0.74), _mano_en(0.425, 0.745)
    m, _ = acomodar_manos(_cuerpo(), manos, manos.copy(), 1.0, manos_juntas=True)
    assert np.isfinite(m[0, 1, 0, 0]) and np.isfinite(m[0, 0, 0, 0])


def test_tapar_pinta_solo_la_caja():
    import numpy as np
    from lsm.palabras.extraer import tapar
    bgr = np.full((100, 200, 3), 7, np.uint8)
    t = tapar(bgr, ((0.5, 0.2, 1.0, 0.6),))
    assert (t[20:60, 100:200] == 128).all() and (t[:20] == 7).all() and (t[60:] == 7).all() and (t[:, :100] == 7).all()
    assert (bgr == 7).all() and tapar(bgr, ()) is bgr  # no toca el original; sin cajas, igual


def test_el_manifiesto_pasa_tapar_y_manos_juntas(tmp_path):
    manifiesto = tmp_path / "m.json"
    manifiesto.write_text(json.dumps({"videos": [{"id": "abc", "interprete": "B", "senas": [
        {"glosa": "PIES", "t_inicio": 1.0, "t_fin": 2.0, "tapar": [[0.7, 0.2, 0.9, 0.7]], "manos_juntas": True},
        {"glosa": "MANO", "t_inicio": 3.0, "t_fin": 4.0}]}]}))
    pies, otra = muestras_canal(manifiesto, tmp_path)
    assert pies.tapar == ((0.7, 0.2, 0.9, 0.7),) and pies.manos_juntas
    assert otra.tapar == () and not otra.manos_juntas


def test_sin_la_otra_muneca_la_unica_mano_es_la_dominante():
    """Pronombres: la mano izquierda está fuera del cuadro; la mano que quedó en la ranura izquierda es la derecha."""
    import numpy as np
    from lsm.palabras.extraer import acomodar_manos
    manos = np.full((1, 2, 21, 3), np.nan, np.float32)
    manos[0, 0] = _mano_en(0.48, 0.6)
    m, m3 = acomodar_manos(_cuerpo(izq_visible=False, der_visible=False), manos, manos.copy(), 1.0)
    assert np.isnan(m[0, 0, 0, 0]) and np.allclose(m[0, 1], manos[0, 0]) and np.allclose(m3[0, 1], manos[0, 0])


def test_sin_la_otra_muneca_se_queda_la_que_sigue_de_donde_iba():
    """Dos manos con la izquierda fuera del cuadro: la segunda (la cara o el cuello) se va."""
    import numpy as np
    from lsm.palabras.extraer import acomodar_manos
    manos = np.full((2, 2, 21, 3), np.nan, np.float32)
    manos[0, 1] = _mano_en(0.30, 0.50)
    manos[1, 1], manos[1, 0] = _mano_en(0.31, 0.51), _mano_en(0.55, 0.45)
    m, _ = acomodar_manos(_cuerpo(2, izq_visible=False), manos, manos.copy(), 1.0)
    assert np.isnan(m[1, 0, 0, 0]) and np.allclose(m[1, 1], manos[1, 1])
    manos[1, 1], manos[1, 0] = manos[1, 0].copy(), manos[1, 1].copy()  # al revés de ranura: mismo resultado
    m, _ = acomodar_manos(_cuerpo(2, izq_visible=False), manos, manos.copy(), 1.0)
    assert np.isnan(m[1, 0, 0, 0]) and np.allclose(m[1, 1], manos[1, 0])


def test_el_canal_se_extrae_solo_con_piel_y_acomodado():
    from lsm.palabras.extraer import SOLO_PIEL_EN
    from lsm.palabras.animaciones import SIN_MANO_AJENA_EN
    assert "canal" in SOLO_PIEL_EN and "canal" not in SIN_MANO_AJENA_EN


def test_la_piel_tambien_se_reconoce_por_el_color_de_la_cara():
    """En videos con otra luz la piel queda fuera del rango fijo; cerca del color de la cara sí cuenta."""
    import cv2
    import numpy as np
    from lsm.palabras.extraer import fraccion_de_piel
    azulada = np.array([[[190, 137, 148]]], np.uint8)  # (Y, Cr, Cb) de la cara en Días y Meses: Cb fuera del rango fijo
    rgb = np.repeat(np.repeat(cv2.cvtColor(azulada, cv2.COLOR_YCrCb2RGB), 100, 0), 100, 1)
    mano = _mano_en(0.5, 0.8, 0.1)
    assert fraccion_de_piel(rgb, mano) == 0.0
    assert fraccion_de_piel(rgb, mano, cara=(185, 135, 150)) == 1.0
    blanca = np.full((100, 100, 3), 245, np.uint8)  # la tela blanca no se parece a ninguna de las dos
    assert fraccion_de_piel(blanca, mano, cara=(185, 135, 150)) == 0.0


def test_el_canal_b_gana_a_los_datasets_pero_no_a_nuestras_grabaciones():
    """Las señas del canal B se cortaron y revisaron a mano: van antes que ITESO, CONADIS y UAEMex, pero después de
    las grabaciones propias."""
    import numpy as np
    from lsm.palabras import animaciones as an
    assert an.PRIORIDAD["propio"] > an.PRIORIDAD["canal-B"] > max(an.PRIORIDAD[d] for d in ("iteso", "conadis", "uaemex"))
    X = np.zeros(4)
    canal = (an.prioridad_de("canal", "canal-B"), X, None, "canal-B/abc/00", 2, 0, 1)
    iteso = (an.prioridad_de("iteso", "iteso-0"), X, None, "iteso-0/clip", 0, 3, 1)
    propio = (an.prioridad_de("propio", "propio-p1"), X, None, "propio-p1/sesion", 2, 0, 1)
    assert an.elegir_candidato([iteso, canal])[3] == "canal-B/abc/00"
    assert an.elegir_candidato([iteso, canal, propio])[3] == "propio-p1/sesion"


def test_el_canal_c_gana_a_todos_salvo_a_lo_fijado():
    """Decisión de la integrante (2026-12-08, ronda 4): con la misma glosa, el canal C gana a nuestras grabaciones y al
    canal B, aunque la de C no acabe en reposo y las otras sí. Lo fijado a mano (AYUDAR de ITESO) gana a todo."""
    import numpy as np
    from lsm.palabras import animaciones as an
    X = np.zeros(4)
    b = (an.prioridad_de("canal", "canal-B"), X, None, "canal-B/abc/00", 0, 2, 1)
    c = (an.prioridad_de("canal", "canal-C"), X, None, "canal-C/xyz/00", 0, 0, 1)
    iteso = (an.prioridad_de("iteso", "iteso-0"), X, None, "iteso-0/clip", 0, 2, 1)
    uaemex = (an.prioridad_de("uaemex", "uaemex-01"), X, None, "uaemex-01/clip", 0, 2, 1)
    propio = (an.prioridad_de("propio", "propio-p1"), X, None, "propio-p1/sesion", 0, 2, 1)
    assert an.elegir_de_glosa("TIO", [b, iteso, c])[3] == "canal-C/xyz/00"
    assert an.elegir_de_glosa("TIO", [propio, c, b])[3] == "canal-C/xyz/00"
    assert an.elegir_de_glosa("ADULTO", [uaemex, c, iteso])[3] == "canal-C/xyz/00"
    assert an.elegir_de_glosa("TIO", [b, propio])[3] == "propio-p1/sesion", "sin C, lo propio sigue antes que B"
    ayudar = (an.prioridad_de("iteso", "iteso-0"), X, None, an.CLIP_FIJO["AYUDAR"], 1, 0, 1)
    assert an.elegir_de_glosa("AYUDAR", [c, propio, ayudar])[3] == "iteso-0/Ayudar/32"
    mayo_c = (an.prioridad_de("canal", "canal-C"), X, None, an.CLIP_FIJO["MAYO"], 0, 0, 1)
    assert an.elegir_de_glosa("MAYO", [b, propio, mayo_c])[3] == an.CLIP_FIJO["MAYO"]


def test_con_dos_clips_empatados_gana_el_short_de_una_sola_sena():
    """Con dos clips, el medoide no decide (los dos suman la misma distancia) y ganaba el primero del .npz. Gana el
    short de una sola seña sobre el corte de una frase o de un video con varias (NOS-VEMOS); si los dos son iguales en
    eso, el primero. El reposo y el encuadre deciden antes, y con tres o más decide el medoide."""
    import numpy as np
    from lsm.palabras import animaciones as an
    X = np.zeros(4)
    c = an.prioridad_de("canal", "canal-C")
    frase = (c, X, None, "canal-C/xIKfIFwDONM/02", 0, 0, 3)
    suelto = (c, X + 1, None, "canal-C/VZggrzI0n4I/00", 0, 0, 1)
    assert an.elegir_candidato([frase, suelto])[3] == "canal-C/VZggrzI0n4I/00"
    assert an.elegir_candidato([suelto, frase])[3] == "canal-C/VZggrzI0n4I/00"
    otra_frase = (c, X + 1, None, "canal-C/tz4EH6uNSxY/05", 0, 0, 9)
    assert an.elegir_candidato([frase, otra_frase])[3] == "canal-C/xIKfIFwDONM/02", "los dos de varias: el primero"
    frase_en_reposo = (c, X, None, "canal-C/tz4EH6uNSxY/02", 0, 1, 9)  # MAMÁ: el corte de la frase acaba en reposo
    assert an.elegir_candidato([suelto, frase_en_reposo])[3] == "canal-C/tz4EH6uNSxY/02"
    tres = [(c, np.full(4, v), None, f"canal-C/v{k}/00", 0, 0, n) for k, (v, n) in enumerate([(0, 1), (1, 5), (3, 1)])]
    assert an.elegir_candidato(tres)[3] == "canal-C/v1/00", "con tres, el medoide aunque venga de un video con varias"


def test_el_acercamiento_solo_agrega_manos_nuevas_hasta_dos():
    import numpy as np
    from lsm.palabras.extraer import sumar_manos
    mundo = np.zeros((21, 3), np.float32)
    a, b, c = _mano_en(0.42, 0.74), _mano_en(0.6, 0.6), _mano_en(0.3, 0.5)
    casi_a = a + np.float32(0.002)  # la misma mano vista de cerca
    assert len(sumar_manos([(a, mundo)], [(casi_a, mundo)], 1.0)) == 1
    juntas = sumar_manos([(a, mundo)], [(casi_a, mundo), (b, mundo), (c, mundo)], 1.0)
    assert len(juntas) == 2 and juntas[0][0] is a and juntas[1][0] is b
    assert len(sumar_manos([(a, mundo), (c, mundo)], [(b, mundo)], 1.0)) == 2  # ya había dos


def test_las_manos_de_cerca_vuelven_al_cuadro_entero(monkeypatch):
    """La zona ampliada se lee con su propio detector; sus coordenadas regresan a fracciones del cuadro entero."""
    import numpy as np
    from lsm.palabras import extraer as ex

    class Punto:
        def __init__(self, x, y, z): self.x, self.y, self.z = x, y, z

    class Resultado:
        hand_landmarks = [[Punto(0.5, 0.5, 0.1)] * 21]
        hand_world_landmarks = [[Punto(0, 0, 0)] * 21]

    class Detector:
        def detect_for_video(self, imagen, t):
            Detector.forma = imagen.numpy_view().shape
            return Resultado()

    monkeypatch.setattr(ex, "_detector_cerca", Detector())
    monkeypatch.setattr(ex, "_caja_cerca", (0.2, 0.4, 0.6, 1.0))
    [(mano, _)] = ex.manos_de_cerca(np.zeros((100, 200, 3), np.uint8), 0)
    assert np.allclose(mano[0], [0.2 + 0.5 * 0.4, 0.4 + 0.5 * 0.6, 0.1 * 0.4])
    assert Detector.forma[:2] == (int(60 * ex.ACERCAMIENTO), int(80 * ex.ACERCAMIENTO))


def test_por_omision_el_canal_se_limpia_sin_acercamiento():
    """La limpieza la pidió la integrante; el acercamiento trae más confusiones y ella decide mirando la página."""
    from lsm.palabras.extraer import ACERCAR_EN, LIMPIAR_EN
    assert "canal" in LIMPIAR_EN and "canal" not in ACERCAR_EN


def _procesar_sin_cuadros(ex, monkeypatch):
    """procesar con MediaPipe y el video simulados (el video no da cuadros): devuelve lo que recibió _iniciar y si
    se buscó la caja del acercamiento."""
    import numpy as np
    llamadas = {"iniciar": [], "caja": 0}

    class Video:
        def __init__(self, ruta): pass
        def get(self, prop): return 30.0
        def read(self): return False, np.zeros((360, 626, 3), np.uint8)
        def release(self): pass

    def caja(*a, **k):
        llamadas["caja"] += 1
        return None

    monkeypatch.setattr(ex, "_iniciar", lambda *a, **k: llamadas["iniciar"].append(k))
    monkeypatch.setattr(ex, "color_de_la_cara", lambda *a, **k: None)
    monkeypatch.setattr(ex, "caja_de_acercamiento", caja)
    monkeypatch.setattr(ex.cv2, "VideoCapture", Video)
    return llamadas


def test_procesar_solo_acerca_si_el_dataset_esta_en_acercar_en(tmp_path, monkeypatch):
    from lsm.palabras import extraer as ex
    manifiesto = tmp_path / "m.json"
    manifiesto.write_text(json.dumps({"videos": [{"id": "abc", "interprete": "B", "senas": [
        {"glosa": "PIES", "t_inicio": 0.0, "t_fin": 1.0}]}]}))
    [muestra] = muestras_canal(manifiesto, tmp_path)
    llamadas = _procesar_sin_cuadros(ex, monkeypatch)
    monkeypatch.setattr(ex, "ACERCAR_EN", set())
    assert ex.procesar(muestra) == (muestra, None)
    assert llamadas["iniciar"][-1]["acercar"] is False and llamadas["caja"] == 0
    monkeypatch.setattr(ex, "ACERCAR_EN", {"canal"})
    ex.procesar(muestra)
    assert llamadas["iniciar"][-1]["acercar"] is True and llamadas["caja"] == 1


def test_con_espejo_cada_cuadro_se_voltea_despues_de_tapar(tmp_path, monkeypatch):
    """La caja de «tapar» va en coordenadas del video original: se pinta antes de voltear. MediaPipe recibe el cuadro
    volteado (los puntos guardados son del cuadro volteado)."""
    import numpy as np
    from lsm.palabras import extraer as ex
    manifiesto = tmp_path / "m.json"
    manifiesto.write_text(json.dumps({"videos": [{"id": "abc", "interprete": "C", "espejo": True, "senas": [
        {"glosa": "YO", "t_inicio": 0.0, "t_fin": 0.01, "tapar": [[0.0, 0.0, 0.25, 1.0]]}]}]}))
    [muestra] = muestras_canal(manifiesto, tmp_path)
    cuadro = np.zeros((10, 20, 3), np.uint8)
    cuadro[:, 10:] = 200  # la mitad derecha del video es clara
    vistos = []

    class Video:
        def __init__(self, ruta): self.leidos = 0
        def get(self, prop): return 30.0
        def read(self):
            self.leidos += 1
            return (True, cuadro.copy()) if self.leidos == 1 else (False, None)
        def release(self): pass

    def puntos(rgb, t):
        vistos.append(rgb.copy())
        return (np.full((33, 4), np.nan, np.float32), np.full((2, 21, 3), np.nan, np.float32),
                np.full((33, 3), np.nan, np.float32), np.full((2, 21, 3), np.nan, np.float32))

    monkeypatch.setattr(ex, "_iniciar", lambda *a, **k: None)
    monkeypatch.setattr(ex, "color_de_la_cara", lambda *a, **k: None)
    monkeypatch.setattr(ex.cv2, "VideoCapture", Video)
    monkeypatch.setattr(ex, "puntos_de_cuadro", puntos)
    assert ex.procesar(muestra)[1] is not None
    [rgb] = vistos
    assert (rgb[:, :10] == 200).all() and (rgb[:, 10:15] == 0).all() and (rgb[:, 15:] == 128).all()


def test_el_acercamiento_por_video_voltea_su_caja(tmp_path, monkeypatch):
    """Un video marcado con «acercamiento» lo usa aunque el canal no esté en ACERCAR_EN; si además va en espejo, la zona
    (medida en el cuadro original) se voltea como el cuadro."""
    from lsm.palabras import extraer as ex
    manifiesto = tmp_path / "m.json"
    manifiesto.write_text(json.dumps({"videos": [{"id": "abc", "interprete": "C", "espejo": True, "acercamiento": True,
                                                  "senas": [{"glosa": "ESPOSO", "t_inicio": 0.0, "t_fin": 1.0}]}]}))
    [muestra] = muestras_canal(manifiesto, tmp_path)
    llamadas = _procesar_sin_cuadros(ex, monkeypatch)
    monkeypatch.setattr(ex, "ACERCAR_EN", set())
    monkeypatch.setattr(ex, "caja_de_acercamiento", lambda *a, **k: (0.1, 0.2, 0.5, 1.0))
    ex.procesar(muestra)
    assert llamadas["iniciar"][-1]["acercar"] is True
    assert ex._caja_cerca == pytest.approx((0.5, 0.2, 0.9, 1.0))
    monkeypatch.setattr(ex, "_caja_cerca", None)


def test_sin_la_otra_muneca_se_queda_la_mano_entera_y_no_un_pedazo():
    """BIEN del canal C: al bajar la mano al pecho MediaPipe ve además una manita en la punta de los dedos. Su «muñeca»
    queda más cerca de donde iba la muñeca, pero es un pedazo (cae dentro de la mano y es mucho más chica) y la mano
    entera es del tamaño de la del cuadro anterior: se queda la entera, en la ranura dominante."""
    import numpy as np
    from lsm.palabras.extraer import acomodar_manos
    cuerpo = _cuerpo(2, izq_visible=False)
    manos = np.full((2, 2, 21, 3), np.nan, np.float32)
    manos[0, 1] = _mano_abierta(0.45, 0.50, 0.06)
    manos[1, 0] = _mano_abierta(0.42, 0.62, 0.06)  # la mano entera, más abajo
    manos[1, 1] = _mano_abierta(0.42, 0.53, 0.012)  # el pedazo, entre sus dedos y más cerca de donde iba la muñeca
    m, m3 = acomodar_manos(cuerpo, manos, manos * 2, 1.0)
    assert np.allclose(m[1, 1], manos[1, 0]) and np.allclose(m3[1, 1], manos[1, 0] * 2) and np.isnan(m[1, 0, 0, 0])


def test_sin_la_otra_muneca_un_puno_frente_a_la_cara_no_cambia_por_la_cara():
    """Si la mano de antes era chica (un puño frente a la cara), la detección grande que la contiene (la cara) no gana:
    se queda la que sigue de donde iba, como siempre."""
    import numpy as np
    from lsm.palabras.extraer import acomodar_manos
    cuerpo = _cuerpo(2, izq_visible=False)
    manos = np.full((2, 2, 21, 3), np.nan, np.float32)
    manos[0, 1] = _mano_abierta(0.50, 0.30, 0.012)
    manos[1, 1] = _mano_abierta(0.50, 0.30, 0.012)  # el puño, donde iba
    manos[1, 0] = _mano_abierta(0.50, 0.40, 0.06)  # la cara, grande y alrededor del puño (no encimada)
    m, _ = acomodar_manos(cuerpo, manos, manos.copy(), 1.0)
    assert np.allclose(m[1, 1], manos[1, 1]) and np.isnan(m[1, 0, 0, 0])


def test_extraer_limpiar_usa_el_manifiesto_que_se_le_da(tmp_path, monkeypatch):
    """`extraer limpiar` lee manos_juntas del manifiesto: con --manifiesto, el del canal C."""
    from lsm.palabras import extraer as ex
    vistos = []
    monkeypatch.setattr(ex, "limpiar_archivo", lambda entrada, salida, manifiesto: vistos.append(manifiesto) or {})
    ex.main(["limpiar", str(tmp_path / "a.npz"), str(tmp_path / "b.npz")])
    ex.main(["limpiar", str(tmp_path / "a.npz"), str(tmp_path / "b.npz"), "--manifiesto", str(MANIFIESTO_C)])
    assert vistos == [ex.MANIFIESTO_CANAL, MANIFIESTO_C]


@pytest.mark.parametrize("opciones, acercar, limpiar", [
    ([], set(), {"canal"}),
    (["--acercamiento"], {"canal"}, {"canal"}),
    (["--acercamiento", "--sin-limpieza"], {"canal"}, set()),
])
def test_acercamiento_y_limpieza_llegan_a_los_procesos_hijos(tmp_path, monkeypatch, opciones, acercar, limpiar):
    """Los procesos hijos arrancan con el módulo recién importado (en macOS, «spawn»): lo que main elige tiene que
    llegarles al iniciar, no basta con cambiar ACERCAR_EN en el padre. El ejecutor simulado hace lo mismo que un hijo
    nuevo: deja los valores por omisión, corre el inicio que le dio main y luego procesa."""
    from lsm.palabras import extraer as ex
    manifiesto = tmp_path / "m.json"
    manifiesto.write_text(json.dumps({"videos": [{"id": "abc", "interprete": "B", "senas": [
        {"glosa": "PIES", "t_inicio": 0.0, "t_fin": 1.0}]}]}))
    monkeypatch.setattr(ex, "ACERCAR_EN", set(ex.ACERCAR_EN))
    monkeypatch.setattr(ex, "LIMPIAR_EN", set(ex.LIMPIAR_EN))
    vistos, iniciados = [], []

    class Ejecutor:
        def __init__(self, procesos, initializer, initargs):
            self.inicio = initializer, initargs

        def __enter__(self):
            ex.ACERCAR_EN, ex.LIMPIAR_EN = set(), {"canal"}  # un hijo nuevo: el módulo como se importa
            self.inicio[0](*self.inicio[1])
            return self

        def __exit__(self, *a):
            return False

        def map(self, f, muestras, chunksize=1):
            return [f(m) for m in muestras]

    monkeypatch.setattr(ex, "ProcessPoolExecutor", Ejecutor)
    monkeypatch.setattr(ex, "_iniciar", lambda *a, **k: iniciados.append(a))
    monkeypatch.setattr(ex, "procesar", lambda m: (vistos.append((set(ex.ACERCAR_EN), set(ex.LIMPIAR_EN))), (m, None))[1])
    monkeypatch.setattr(ex, "guardar", lambda salida, r: (0, len(r)))
    ex.main(["canal", str(manifiesto), str(tmp_path / "s.npz"), "--procesos", "1", *opciones])
    assert vistos == [(acercar, limpiar)] and iniciados == [("imagen", ex.CONFIANZA_MANOS, False, False)]


# ---------- Limpieza de confusiones (limpiar_confusiones): casos sintéticos ----------
# Hombros en x = 0.4 y 0.6 (un ancho de hombro = 0.2 de la imagen, aspecto 1): el brazo derecho (ranura 1) sale a la
# izquierda de la imagen, el izquierdo (ranura 0) a la derecha. Muñecas de la pose en (0.35, 0.75) y (0.65, 0.75).

def _mano_abierta(x, y, palma=0.04):
    """21 puntos de una mano abierta (un abanico de cinco dedos hacia arriba) con la muñeca en (x, y)."""
    import numpy as np
    mano = np.zeros((21, 3), np.float32)
    mano[0, :2] = x, y
    for dedo, grados in enumerate((-55, -22, 0, 18, 36)):
        u = np.array([np.sin(np.radians(grados)), -np.cos(np.radians(grados))])
        for k in range(4):
            mano[1 + 4 * dedo + k, :2] = (x, y) + u * palma * (1 + 0.35 * k)
    return mano


def _escena(cuadros, der=None, izq=None, pose_izq=(0.65, 0.75), pose_der=(0.35, 0.75), visibles=True,
            vis_izq=None):
    """(cuerpo, manos, manos_3d): `der` e `izq` son {cuadro: (x, y)} de la mano en la ranura 1 y en la 0.
    `vis_izq(cuadro)`, si se da, es la visibilidad de la muñeca izquierda de la pose en ese cuadro."""
    import numpy as np
    cuerpo = np.full((cuadros, 33, 4), np.nan, np.float32)
    cuerpo[:, 11], cuerpo[:, 12] = [0.6, 0.4, 0, 1], [0.4, 0.4, 0, 1]
    vis = 1.0 if visibles else 0.1
    for f in range(cuadros):
        cuerpo[f, 15] = [*(pose_izq(f) if callable(pose_izq) else pose_izq), 0, vis if vis_izq is None else vis_izq(f)]
        cuerpo[f, 16] = [*(pose_der(f) if callable(pose_der) else pose_der), 0, vis]
    manos = np.full((cuadros, 2, 21, 3), np.nan, np.float32)
    for s, donde in ((1, der or {}), (0, izq or {})):
        for f, (x, y) in donde.items():
            manos[f, s] = _mano_abierta(x, y)
    return cuerpo, manos, manos * 2


def _limpiar(cuerpo, manos, manos_3d, **k):
    from lsm.palabras.extraer import limpiar_confusiones
    ev = []
    m, m3 = limpiar_confusiones(cuerpo, manos, manos_3d, 1.0, eventos=ev, **k)
    return m, m3, ev


def test_limpieza_quita_la_copia_que_la_pose_pone_en_el_otro_brazo():
    """REGLA, CALOR: la mano derecha también sale (más chica, encima de ella misma) en la ranura izquierda, siete
    cuadros seguidos; la pose dice que la mano está en el brazo derecho, así que se va la de la ranura izquierda."""
    import numpy as np
    from lsm.palabras.extraer import limpiar_confusiones
    cuerpo, manos, m3 = _escena(10, der={f: (0.35, 0.72) for f in range(10)})
    for f in range(2, 9):
        manos[f, 0] = _mano_abierta(0.35, 0.72, palma=0.028)
    m3 = manos * 2
    m, m3b, ev = _limpiar(cuerpo, manos, m3)
    assert ev == [("copia", f, 0) for f in range(2, 9)] and np.isnan(m[:, 0]).all() and np.isnan(m3b[:, 0]).all()
    assert np.array_equal(m[:, 1], manos[:, 1], equal_nan=True)
    # Determinista y de una vez: limpiar lo limpio ya no cambia nada.
    assert np.array_equal(limpiar_confusiones(cuerpo, m, m3b, 1.0)[0], m, equal_nan=True)


def test_limpieza_sin_pose_quita_la_copia_de_pocos_cuadros():
    """Sin muñecas de la pose decide la continuidad: se va la copia de un cuadro, no la mano que dura toda la seña."""
    import numpy as np
    cuerpo, manos, m3 = _escena(10, izq={f: (0.62, 0.7) for f in range(10)}, visibles=False)
    manos[6, 1] = _mano_abierta(0.62, 0.7, palma=0.028)
    m, _, ev = _limpiar(cuerpo, manos, m3)
    assert ev == [("copia", 6, 1)] and np.isnan(m[6, 1]).all() and np.array_equal(m[:, 0], manos[:, 0], equal_nan=True)


def test_limpieza_regresa_un_cambio_de_lado_de_pocos_cuadros():
    """BRAZO: la mano izquierda, quieta, sale en la ranura derecha dos cuadros y regresa."""
    import numpy as np
    izq = {f: (0.62 + 0.002 * f, 0.7) for f in range(12)}
    cuerpo, manos, m3 = _escena(12, izq=izq)
    manos[5, 1], manos[5, 0] = manos[5, 0].copy(), np.nan
    manos[6, 1], manos[6, 0] = manos[6, 0].copy(), np.nan
    m3 = manos * 2
    m, m3b, ev = _limpiar(cuerpo, manos, m3)
    assert sorted(ev) == [("cambio", 5, 1), ("cambio", 6, 1)]
    assert np.isfinite(m[:, 0, 0, 0]).all() and np.isnan(m[:, 1, 0, 0]).all() and np.allclose(m3b[5, 0], m[5, 0] * 2)


def test_limpieza_regresa_las_dos_manos_cruzadas_un_cuadro():
    """HERMANO, ABRAZAR: en un cuadro los dos colores se cruzan y luego regresan."""
    import numpy as np
    cuerpo, manos, m3 = _escena(10, der={f: (0.36, 0.7) for f in range(10)}, izq={f: (0.64, 0.7) for f in range(10)})
    original = manos.copy()
    manos[4] = manos[4, ::-1].copy()
    m, _, ev = _limpiar(cuerpo, manos, manos * 2)
    assert sorted(ev) == [("cambio", 4, 0), ("cambio", 4, 1)] and np.array_equal(m, original, equal_nan=True)


def test_limpieza_quita_una_aparicion_aislada_del_otro_lado():
    """ELLA, JOVEN: dos cuadros de una «mano izquierda» del lado derecho del cuerpo, lejos de todo."""
    import numpy as np
    cuerpo, manos, m3 = _escena(10, der={f: (0.35, 0.72) for f in range(10)})
    manos[4, 0], manos[5, 0] = _mano_abierta(0.42, 0.35), _mano_abierta(0.42, 0.36)
    m, _, ev = _limpiar(cuerpo, manos, manos * 2)
    assert sorted(ev) == [("aislada", 4, 0), ("aislada", 5, 0)] and np.isnan(m[:, 0]).all()


def test_limpieza_quita_un_cuadro_de_la_otra_mano_en_medio_de_la_trayectoria():
    """SEMANA, MERCADO: la ranura derecha venía con la mano derecha y un cuadro salta a la izquierda y regresa."""
    import numpy as np
    cuerpo, manos, m3 = _escena(10, der={f: (0.35, 0.72) for f in range(10) if f != 5}, visibles=False)
    manos[5, 1] = _mano_abierta(0.75, 0.8)
    m, _, ev = _limpiar(cuerpo, manos, manos * 2)
    assert ev == [("aislada", 5, 1)] and np.isnan(m[5]).all()


def test_limpieza_no_toca_dos_manos_que_se_cruzan_de_verdad():
    """ABRAZAR, BRAZO: las dos manos se cruzan de verdad (pasan una junto a la otra y terminan cada una del otro lado
    del cuerpo) y la pose las sigue. Cada mano se queda en su ranura todo el clip: ni copia, ni cambio de lado, ni
    aparición aislada."""
    import numpy as np
    der = {f: (0.30 + 0.03 * f, 0.62) for f in range(14)}
    izq = {f: (0.69 - 0.03 * f, 0.66) for f in range(14)}
    cuerpo, manos, m3 = _escena(14, der=der, izq=izq, pose_der=lambda f: der[f], pose_izq=lambda f: izq[f])
    m, _, ev = _limpiar(cuerpo, manos, m3)
    assert ev == [] and np.array_equal(m, manos, equal_nan=True)


def test_limpieza_no_quita_copias_con_manos_juntas():
    """PIES (marcada manos_juntas): una mano encima de la otra se queda aunque la de abajo salga pocos cuadros."""
    import numpy as np
    cuerpo, manos, m3 = _escena(10, der={f: (0.5, 0.7) for f in range(10)}, visibles=False)
    for f in (3, 4, 5):
        manos[f, 0] = _mano_abierta(0.5, 0.7, palma=0.03)
    m, _, ev = _limpiar(cuerpo, manos, manos * 2, manos_juntas=True)
    assert ev == [] and np.array_equal(m, manos, equal_nan=True)
    _, _, ev = _limpiar(cuerpo, manos, manos * 2)  # sin la marca, la de pocos cuadros sería una copia
    assert sorted(ev) == [("copia", 3, 0), ("copia", 4, 0), ("copia", 5, 0)]


def test_limpieza_no_toca_una_segunda_mano_real_de_pocos_cuadros():
    """SEMANA con acercamiento: la mano izquierda aparece al final, de su lado del cuerpo, junto a la derecha."""
    import numpy as np
    izq = {f: (0.56, 0.78) for f in (8, 9, 10, 11)}
    cuerpo, manos, m3 = _escena(12, der={f: (0.45, 0.7) for f in range(12)}, izq=izq, visibles=False)
    m, _, ev = _limpiar(cuerpo, manos, m3)
    assert ev == [] and np.array_equal(m, manos, equal_nan=True)


def test_limpieza_no_quita_una_mano_rapida_de_su_lado():
    """AVIÓN, PARED: la mano derecha se mueve tan rápido que cada cuadro queda lejos del anterior; sigue de su lado
    del cuerpo, así que no es una aparición aislada."""
    import numpy as np
    der = {f: (0.25 + 0.02 * (f % 2), 0.2 + 0.12 * f) for f in range(6)}  # 0.6 anchos de hombro por cuadro
    cuerpo, manos, m3 = _escena(6, der=der, visibles=False)
    m, _, ev = _limpiar(cuerpo, manos, m3)
    assert ev == [] and np.array_equal(m, manos, equal_nan=True)


def test_limpiar_archivo_es_el_ultimo_paso_de_procesar(tmp_path, monkeypatch):
    """procesar limpia después de acomodar_manos, y limpiar_archivo sobre el .npz guardado sin limpiar da lo mismo
    (así no hay que volver a correr MediaPipe). MediaPipe y el video se simulan: la mano izquierda, quieta, sale en
    la ranura derecha en los cuadros 5 y 6, y en los cuadros 0 a 3 la pose no ve su muñeca, así que acomodar_manos
    la pasa a la ranura derecha. La limpieza la regresa en todos; si limpiara antes de acomodar_manos, los cuadros
    0 a 3 se quedarían en la ranura derecha."""
    import numpy as np
    from lsm.palabras import extraer as ex
    cuerpo, manos, _ = _escena(12, izq={f: (0.62 + 0.002 * f, 0.7) for f in range(12)},
                               vis_izq=lambda f: 0.1 if f < 4 else 1.0)
    for f in (5, 6):
        manos[f, 1], manos[f, 0] = manos[f, 0].copy(), np.nan
    m3 = manos * 2
    manifiesto = tmp_path / "m.json"
    manifiesto.write_text(json.dumps({"videos": [{"id": "abc", "interprete": "B", "senas": [
        {"glosa": "BRAZO", "t_inicio": 0.0, "t_fin": 0.75}]}]}))
    [muestra] = muestras_canal(manifiesto, tmp_path)
    cola = [(cuerpo[f], manos[f], cuerpo[f, :, :3], m3[f]) for f in range(12)]

    class Video:  # a 15 cuadros por segundo, del 0 al 11 caben en el tramo de 0 a 0.75 s
        def __init__(self, ruta): self.i = 0
        def get(self, prop): return 15.0
        def read(self): self.i += 1; return self.i <= 20, np.zeros((360, 626, 3), np.uint8)
        def release(self): pass

    monkeypatch.setattr(ex, "_iniciar", lambda *a, **k: None)
    monkeypatch.setattr(ex, "color_de_la_cara", lambda *a, **k: None)
    monkeypatch.setattr(ex, "caja_de_acercamiento", lambda *a, **k: None)
    monkeypatch.setattr(ex.cv2, "VideoCapture", Video)
    monkeypatch.setattr(ex, "puntos_de_cuadro", lambda rgb, t=None: cola.pop(0))
    _, (campos, aspecto) = ex.procesar(muestra)
    assert not cola and np.isfinite(campos[1][:, 0, 0, 0]).all() and np.isnan(campos[1][:, 1, 0, 0]).all()
    acomodadas = ex.acomodar_manos(cuerpo, manos, m3, aspecto)
    assert np.isfinite(acomodadas[0][:4, 1, 0, 0]).all(), "acomodar_manos pasa la izquierda a la ranura derecha"
    al_reves = ex.acomodar_manos(cuerpo, *ex.limpiar_confusiones(cuerpo, manos, m3, aspecto), aspecto)[0]
    assert np.isfinite(al_reves[:4, 1, 0, 0]).all(), "en el otro orden quedaría mal: por eso la limpieza va al final"
    ex.guardar(tmp_path / "s.npz", [(muestra, ([cuerpo, acomodadas[0], cuerpo[:, :, :3], acomodadas[1]], aspecto))])
    cambios = ex.limpiar_archivo(tmp_path / "s.npz", tmp_path / "l.npz", manifiesto)
    z = np.load(tmp_path / "l.npz")
    assert sorted(cambios["abc/00"]) == [("cambio", f, 1) for f in (0, 1, 2, 3, 5, 6)]
    assert np.array_equal(z["manos"], campos[1], equal_nan=True) and np.array_equal(z["manos_3d"], campos[3], equal_nan=True)
    assert sorted(z.files) == sorted(np.load(tmp_path / "s.npz").files)


# ---------- Limpieza: la mano que empieza o termina en la otra ranura, copias y ranuras ocupadas ----------

def _mano_rayita(x, y, vertical=False):
    """Una detección colapsada en una raya: los 21 puntos casi en una línea, de lado (REGLA: junto a la muñeca) o
    hacia arriba desde la muñeca, sobre el dedo medio de una mano abierta (CALOR con acercamiento)."""
    import numpy as np
    mano = np.zeros((21, 3), np.float32)
    if vertical:
        mano[:, 0], mano[:, 1] = x + np.linspace(0, 0.003, 21), y - np.linspace(0, 0.08, 21)
    else:
        mano[:, 0], mano[:, 1] = x + np.linspace(0, 0.03, 21), y - np.linspace(0, 0.004, 21)
    return mano


def test_limpieza_regresa_la_mano_que_empieza_en_la_ranura_que_puso_acomodar_manos():
    """TECHO, MESA, ABRAZAR: la mano izquierda sube; mientras la pose no ve su muñeca, acomodar_manos la pone en la
    ranura derecha (roja) y después sale azul. Es la misma mano todo el clip: queda azul desde el principio, con su
    manos_3d. Si la pose sí ve la muñeca izquierda en esos cuadros, la ranura no la puso acomodar_manos y un tramo
    de seis cuadros no se cambia solo por continuidad."""
    import numpy as np
    izq = {f: (0.62, 0.95 - 0.02 * f) for f in range(14)}
    cuerpo, manos, _ = _escena(14, izq=izq, pose_izq=(0.95, 0.98), vis_izq=lambda f: 0.1 if f < 6 else 1.0)
    cuerpo[6:, 15, :2] = [0.65, 0.75]
    for f in range(6):
        manos[f, 1], manos[f, 0] = manos[f, 0].copy(), np.nan
    m, m3, ev = _limpiar(cuerpo, manos, manos * 2)
    assert sorted(ev) == [("cambio", f, 1) for f in range(6)]
    assert np.isfinite(m[:, 0, 0, 0]).all() and np.isnan(m[:, 1, 0, 0]).all() and np.allclose(m3[:6, 0], m[:6, 0] * 2)
    cuerpo[:6, 15, 3] = 1.0  # la pose ve la muñeca (lejos, en la orilla): ya no es la regla de acomodar_manos
    _, _, ev = _limpiar(cuerpo, manos, manos * 2)
    assert ev == []


def test_limpieza_regresa_la_orilla_de_una_pista_si_la_pose_dice_el_otro_brazo():
    """PARED: la mano izquierda sale roja siete cuadros al principio y azul después; en esos cuadros la pose ve la
    muñeca izquierda junto a la mano. El tramo es largo para la continuidad sola, pero la pose lo apoya."""
    import numpy as np
    izq = {f: (0.62, 0.9 - 0.03 * f) for f in range(16)}
    cuerpo, manos, _ = _escena(16, izq=izq, pose_izq=lambda f: (0.65, 0.93 - 0.03 * f))
    for f in range(7):
        manos[f, 1], manos[f, 0] = manos[f, 0].copy(), np.nan
    m, _, ev = _limpiar(cuerpo, manos, manos * 2)
    assert sorted(ev) == [("cambio", f, 1) for f in range(7)] and np.isnan(m[:, 1, 0, 0]).all()


def test_limpieza_regresa_las_dos_manos_cruzadas_al_final():
    """LENGUA-DE-SEÑAS, NOS-VEMOS: en los dos últimos cuadros los colores de las dos manos se cruzan. Sin pose
    (las muñecas no se ven) decide la continuidad: se intercambian."""
    import numpy as np
    cuerpo, manos, _ = _escena(10, der={f: (0.36, 0.7) for f in range(10)}, izq={f: (0.64, 0.7) for f in range(10)},
                               pose_der=(0.1, 0.98), pose_izq=(0.9, 0.98))  # la pose ve las muñecas, lejos
    original = manos.copy()
    manos[8:] = manos[8:, ::-1].copy()
    m3 = manos * 2
    m3[8:, 0] = 5.0  # el manos_3d de la derecha, que en esos cuadros está en la ranura izquierda
    m, m3b, ev = _limpiar(cuerpo, manos, m3)
    assert sorted(ev) == sorted([("cambio", f, s) for f in (8, 9) for s in (0, 1)])
    assert np.array_equal(m, original, equal_nan=True) and np.allclose(m3b[8:, 1], 5.0)


def test_limpieza_primero_el_tramo_de_en_medio_con_la_pose_a_favor():
    """AYUDAR: la palma izquierda sale azul (la pose la pone en el brazo izquierdo), luego roja diez cuadros y azul
    otra vez los tres últimos. En los diez la pose cruza las muñecas y pone la derecha sobre la palma: no se le cree.
    El tramo largo de en medio vuelve a azul; los tres últimos no se pasan a rojo aunque sean pocos."""
    import numpy as np
    izq = {f: (0.6, 0.72) for f in range(17)}
    cruzada = lambda f: f >= 4  # desde el cuadro 4 la pose cruza las muñecas y pone la derecha sobre la palma
    cuerpo, manos, _ = _escena(17, izq=izq, pose_izq=lambda f: (0.45, 0.7) if cruzada(f) else (0.62, 0.74),
                               pose_der=lambda f: (0.6, 0.74) if cruzada(f) else (0.35, 0.75))
    for f in range(4, 14):
        manos[f, 1], manos[f, 0] = manos[f, 0].copy(), np.nan
    m, _, ev = _limpiar(cuerpo, manos, manos * 2)
    assert sorted(ev) == [("cambio", f, 1) for f in range(4, 14)]
    assert np.isfinite(m[:, 0, 0, 0]).all() and np.isnan(m[:, 1, 0, 0]).all()


def test_limpieza_de_una_copia_se_queda_la_deteccion_completa_en_la_ranura_de_la_pose():
    """CALOR con acercamiento: la mano derecha sale dos veces, abierta en la ranura izquierda y colapsada en una raya
    en la derecha. La pose dice brazo derecho: la mano se queda en la ranura derecha, pero con los puntos (y el
    manos_3d) de la detección abierta, no los de la raya."""
    import numpy as np
    cuerpo, manos, _ = _escena(10, der={f: (0.35, 0.72) for f in range(10)})
    manos[4, 0], manos[4, 1] = _mano_abierta(0.35, 0.72), _mano_rayita(0.35, 0.72, vertical=True)
    m3 = manos * 2
    m3[4, 0] = 7.0
    m, m3b, ev = _limpiar(cuerpo, manos, m3)
    assert ev == [("copia", 4, 0)] and np.isnan(m[4, 0]).all()
    assert np.allclose(m[4, 1], _mano_abierta(0.35, 0.72)) and np.allclose(m3b[4, 1], 7.0)


def test_limpieza_quita_la_copia_que_la_pose_pone_en_un_brazo_aunque_no_vea_el_otro():
    """LEER: la misma palma izquierda sale en las dos ranuras; la pose ve la muñeca izquierda junto a las dos y no ve
    la derecha (abajo del cuadro). Las dos detecciones dicen brazo izquierdo: es una copia aunque las dos pistas
    sean largas."""
    import numpy as np
    cuerpo, manos, _ = _escena(12, izq={f: (0.62, 0.7) for f in range(12)}, pose_der=(0.35, 1.2))
    for f in range(12):
        manos[f, 1] = _mano_abierta(0.625, 0.705, palma=0.03)
    m, _, ev = _limpiar(cuerpo, manos, manos * 2)
    assert sorted(ev) == [("copia", f, 1) for f in range(12)] and np.isnan(m[:, 1]).all()


def test_limpieza_no_quita_dos_manos_reales_encimadas_si_la_pose_dice_dos_brazos():
    """BARCO, CUARTO: las dos manos se enciman de verdad y la pose pone cada una en su brazo: no es copia."""
    import numpy as np
    from lsm.palabras.extraer import _dentro_de_la_otra, DENTRO
    cuerpo, _, _ = _escena(10, pose_der=(0.46, 0.75), pose_izq=(0.56, 0.75))
    manos = np.full((10, 2, 21, 3), np.nan, np.float32)
    manos[:, 1], manos[:, 0] = _mano_abierta(0.475, 0.72, palma=0.06), _mano_abierta(0.525, 0.72, palma=0.06)
    assert _dentro_de_la_otra(manos[0, 0], manos[0, 1], np.ones(2), 0.2) >= DENTRO  # encimadas como una copia
    m, _, ev = _limpiar(cuerpo, manos, manos * 2)
    assert ev == [] and np.array_equal(m, manos, equal_nan=True)


def test_limpieza_pasa_la_aparicion_aislada_al_brazo_de_la_muneca_que_estima_la_pose():
    """JOVEN, GRACIAS: la mano izquierda sale tres cuadros en la ranura derecha (acomodar_manos la movió porque la
    pose no veía la muñeca izquierda). La muñeca que estima la pose, aunque con visibilidad baja, está junto a la
    mano: pasa a la ranura izquierda en vez de quitarla. Lejos de esa muñeca (el hombro en ELLA) se quita."""
    import numpy as np
    cuerpo, manos, _ = _escena(12, der={f: (0.35, 0.72) for f in range(12) if not 4 <= f <= 6},
                               vis_izq=lambda f: 0.3)
    for f in (4, 5, 6):
        manos[f, 1] = _mano_abierta(0.66, 0.72)
    m, _, ev = _limpiar(cuerpo, manos, manos * 2)
    assert sorted(ev) == [("cambio", f, 1) for f in (4, 5, 6)]
    assert np.allclose(m[4:7, 0], manos[4:7, 1]) and np.isnan(m[4:7, 1]).all()
    lejos = manos.copy()
    for f in (4, 5, 6):
        lejos[f, 1] = _mano_abierta(0.68, 0.38)  # el hombro izquierdo, lejos de la muñeca
    m, _, ev = _limpiar(cuerpo, lejos, lejos * 2)
    assert sorted(ev) == [("aislada", f, 1) for f in (4, 5, 6)] and np.isnan(m[4:7]).all()


def test_limpieza_no_quita_una_mano_rapida_que_la_pose_pone_en_su_brazo():
    """La mano derecha va rápido al hombro izquierdo tres cuadros y regresa; la muñeca derecha de la pose va con ella
    (sin cruzarse con la izquierda, que está abajo y lejos): no es una aparición aislada."""
    import numpy as np
    der = {f: (0.35, 0.72) for f in range(12)}
    der.update({f: (0.7, 0.45) for f in (4, 5, 6)})
    cuerpo, manos, _ = _escena(12, der=der, pose_der=lambda f: (0.69, 0.48) if 4 <= f <= 6 else (0.35, 0.75),
                               pose_izq=(0.9, 0.95))
    m, _, ev = _limpiar(cuerpo, manos, manos * 2)
    assert ev == [] and np.array_equal(m, manos, equal_nan=True)


def test_limpieza_le_hace_lugar_a_la_mano_quitando_un_pedazo_que_estorba():
    """AYUDAR con acercamiento: la palma izquierda sale roja un cuadro, entre cuadros azules, y en ese cuadro la
    ranura izquierda tiene un pedacito de un cuadro sobre los dedos. Se quita el pedacito y la palma vuelve a azul;
    no se pisa una mano con otra ni se queda la palma roja."""
    import numpy as np
    izq = {f: (0.62, 0.72) for f in range(10)}
    cuerpo, manos, _ = _escena(10, izq=izq, visibles=False)
    manos[5, 1], manos[5, 0] = manos[5, 0].copy(), _mano_abierta(0.66, 0.6, palma=0.01)
    m, _, ev = _limpiar(cuerpo, manos, manos * 2)
    assert sorted(ev) == [("cambio", 5, 1), ("estorbo", 5, 0)]
    assert np.allclose(m[5, 0], _mano_abierta(0.62, 0.72)) and np.isnan(m[:, 1]).all()


def test_limpieza_con_la_ranura_ocupada_decide_la_pose():
    """ADIÓS, cuadros 13 a 15: una «mano» falsa en la cara sale roja toda la seña, salvo un cuadro en que sale azul;
    la mano derecha que saluda sale roja ese cuadro y azul el siguiente. En el primero la cara quiere volver a rojo,
    pero ahí está la mano que la pose pone en el brazo derecho: no hay lugar y se quita la cara. En el segundo la
    mano que saluda vuelve a rojo y se quita la cara, que la pose no pone en ningún brazo."""
    import numpy as np
    cara, real = (0.5, 0.25), (0.3, 0.4)
    cuerpo, manos, _ = _escena(12, der={f: cara for f in range(12)}, pose_der=(0.31, 0.43), pose_izq=(0.75, 0.95))
    manos[6, 0], manos[6, 1], manos[7, 0] = manos[6, 1].copy(), _mano_abierta(*real), _mano_abierta(*real)
    m, _, ev = _limpiar(cuerpo, manos, manos * 2)
    assert sorted(ev) == [("cambio", 7, 0), ("estorbo", 7, 1), ("sin_lugar", 6, 0)]
    assert np.isnan(m[:, 0]).all() and np.allclose(m[6:8, 1], _mano_abierta(*real))


def test_limpieza_dos_detecciones_juntas_de_la_misma_mano_se_queda_la_completa():
    """REGLA: la mano derecha entera sale azul seis cuadros y en la ranura roja hay, esos mismos cuadros, una raya
    junto a su muñeca. La continuidad y la pose dicen que la mano entera es la derecha (así sale antes y después),
    pero la raya ocupa la ranura y la pose también la pone en el brazo derecho. Como están juntas son la misma mano:
    queda roja con los puntos de la mano entera, y la raya se va."""
    import numpy as np
    der = {f: (0.40, 0.7) for f in range(14)}
    cuerpo, manos, _ = _escena(14, der=der, pose_der=(0.39, 0.72), pose_izq=(0.75, 0.95))
    for f in range(4, 10):
        manos[f, 0], manos[f, 1] = manos[f, 1].copy(), _mano_rayita(0.37, 0.72)
    m, _, ev = _limpiar(cuerpo, manos, manos * 2)
    assert sorted(ev) == [("copia", f, 0) for f in range(4, 10)]
    assert np.isnan(m[:, 0]).all() and np.allclose(m[:, 1], _mano_abierta(0.40, 0.7))


def test_limpieza_con_manos_juntas_no_cambia_ni_lados():
    """PIES: con las manos encimadas tampoco se cambian colores, aunque haya un cruce de dos cuadros."""
    import numpy as np
    cuerpo, manos, _ = _escena(10, der={f: (0.48, 0.7) for f in range(10)}, izq={f: (0.52, 0.7) for f in range(10)},
                               visibles=False)
    manos[4:6] = manos[4:6, ::-1].copy()
    m, _, ev = _limpiar(cuerpo, manos, manos * 2, manos_juntas=True)
    assert ev == [] and np.array_equal(m, manos, equal_nan=True)
    _, _, ev = _limpiar(cuerpo, manos, manos * 2)
    assert ev, "sin la marca sí se cambiarían"


def test_limpiar_archivo_solo_toca_el_canal_y_respeta_manos_juntas(tmp_path):
    """Una seña de otro dataset queda idéntica, y una del canal marcada manos_juntas en el manifiesto también."""
    import numpy as np
    from lsm.palabras import extraer as ex
    cuerpo, manos, _ = _escena(10, der={f: (0.36, 0.7) for f in range(10)}, izq={f: (0.64, 0.7) for f in range(10)},
                               visibles=False)
    manos[4] = manos[4, ::-1].copy()
    manifiesto = tmp_path / "m.json"
    manifiesto.write_text(json.dumps({"videos": [{"id": "abc", "interprete": "B", "senas": [
        {"glosa": "BRAZO", "t_inicio": 0.0, "t_fin": 0.6}, {"glosa": "PIES", "t_inicio": 1.0, "t_fin": 1.6,
                                                              "manos_juntas": True}]}]}))
    canal = muestras_canal(manifiesto, tmp_path)
    otro = ex.Muestra(archivos=[tmp_path / "x.mp4"], clase="BRAZO", persona="p1", dataset="cicese", ident="x/00")
    campos = [cuerpo, manos, cuerpo[:, :, :3], manos * 2]
    ex.guardar(tmp_path / "s.npz", [(canal[0], (campos, 1.0)), (canal[1], (campos, 1.0)), (otro, (campos, 1.0))])
    cambios = ex.limpiar_archivo(tmp_path / "s.npz", tmp_path / "l.npz", manifiesto)
    z, s = np.load(tmp_path / "l.npz"), np.load(tmp_path / "s.npz")
    assert list(cambios) == ["abc/00"]
    assert np.array_equal(z["manos"][10:], s["manos"][10:], equal_nan=True)
    assert not np.array_equal(z["manos"][:10], s["manos"][:10], equal_nan=True)


def test_limpieza_regresa_una_orilla_mas_larga_que_su_vecino_si_la_pose_lo_dice():
    """LENGUA-DE-SEÑAS: la mano izquierda sale azul dos cuadros y roja los nueve últimos; en esos dos y en tres de los
    nueve la pose la pone en el brazo izquierdo. Aunque el tramo rojo es más largo que el azul, vuelve a azul."""
    import numpy as np
    izq = {f: (0.66, 0.72) for f in range(11)}
    cuerpo, manos, _ = _escena(11, izq=izq, pose_der=(0.3, 1.2), pose_izq=lambda f: (0.67, 0.75) if f in (0, 1, 7, 8, 9)
                               else (0.75, 1.2))
    for f in range(2, 11):
        manos[f, 1], manos[f, 0] = manos[f, 0].copy(), np.nan
    m, _, ev = _limpiar(cuerpo, manos, manos * 2)
    assert sorted(ev) == [("cambio", f, 1) for f in range(2, 11)] and np.isnan(m[:, 1]).all()


def test_limpieza_si_la_ranura_esta_ocupada_por_la_otra_mano_de_su_lado_se_intercambian():
    """LENGUA-DE-SEÑAS, al final: la mano izquierda (la pose lo dice) sale roja y en la ranura azul hay una mano de
    pocos cuadros del lado derecho del cuerpo, que la pose no ve. No se quita: se intercambian."""
    import numpy as np
    izq = {f: (0.66, 0.72) for f in range(12)}
    cuerpo, manos, _ = _escena(12, izq=izq, pose_der=(0.3, 1.2), pose_izq=(0.67, 0.75))
    for f in range(8, 12):
        manos[f, 1], manos[f, 0] = manos[f, 0].copy(), _mano_abierta(0.33, 0.85)
    m, _, ev = _limpiar(cuerpo, manos, manos * 2)
    assert sorted(ev) == sorted([("cambio", f, s) for f in range(8, 12) for s in (0, 1)])
    assert np.allclose(m[8:, 0], _mano_abierta(0.66, 0.72)) and np.allclose(m[8:, 1], _mano_abierta(0.33, 0.85))


def test_limpieza_repite_hasta_que_ya_no_cambia_nada():
    """LEER: la palma izquierda sale roja (acomodar_manos: la pose no ve su muñeca) y, en el cuadro en que la pose
    ya la ve, sale en las dos ranuras; después, azul. Quitar la copia une las dos pistas, y solo en la segunda pasada
    se ve que los primeros cuadros son la misma mano azul."""
    import numpy as np
    izq = {f: (0.62, 0.72) for f in range(12)}
    cuerpo, manos, _ = _escena(12, izq=izq, pose_der=(0.3, 1.2), vis_izq=lambda f: 0.1 if f < 5 else 1.0)
    for f in range(5):
        manos[f, 1], manos[f, 0] = manos[f, 0].copy(), np.nan
    manos[5, 1] = _mano_abierta(0.622, 0.722, palma=0.035)
    m, _, ev = _limpiar(cuerpo, manos, manos * 2)
    assert ("copia", 5, 1) in ev and np.isfinite(m[:, 0, 0, 0]).all() and np.isnan(m[:, 1]).all()


def test_limpieza_mueve_una_pista_corta_que_la_pose_pone_en_el_otro_brazo():
    """ADIÓS, cuadro 3: la mano que saluda sale un cuadro en la ranura izquierda; está cerca de donde iba la derecha
    (así que no es una aparición aislada), pero no tan cerca como para seguir su pista. La pose la pone claro en el
    brazo derecho y la ranura derecha está libre: pasa a roja."""
    import numpy as np
    cuerpo, manos, _ = _escena(10, der={f: (0.32, 0.5) for f in (0, 1, 2, 7, 8, 9)}, pose_izq=(0.68, 0.95),
                               pose_der=lambda f: (0.3, 0.45) if f == 4 else (0.32, 0.53))
    manos[4, 0] = _mano_abierta(0.3, 0.42)
    m, _, ev = _limpiar(cuerpo, manos, manos * 2)
    assert ev == [("cambio", 4, 0)] and np.allclose(m[4, 1], _mano_abierta(0.3, 0.42)) and np.isnan(m[4, 0]).all()


def test_limpieza_no_quita_una_pista_corta_que_sigue_a_una_mano_rapida():
    """AVIÓN: la mano derecha va rápido al otro lado del cuerpo (dos cuadros sin verla y, al reaparecer, más lejos
    de lo que aguanta su pista) y regresa. La pista corta sigue a la mano de antes: no es una aparición aislada."""
    import numpy as np
    der = {f: (0.40 + 0.025 * f, 0.7) for f in range(5)}
    der.update({6: (0.62, 0.7), 7: (0.64, 0.7)})
    der.update({f: (0.40, 0.7) for f in range(10, 14)})
    cuerpo, manos, _ = _escena(14, der=der, pose_der=(0.1, 0.98), pose_izq=(0.9, 0.98))
    m, _, ev = _limpiar(cuerpo, manos, manos * 2)
    assert ev == [] and np.array_equal(m, manos, equal_nan=True)


def test_limpieza_no_decide_cuando_no_hay_por_que():
    """Sin pose que lo diga: dos detecciones encimadas igual de cortas no se tocan (no se sabe cuál sobra), ni un
    tramo de dos cuadros entre dos de dos cuadros, ni una «mano» al principio de la seña que no interrumpe nada."""
    import numpy as np
    cuerpo, manos, _ = _escena(10, der={f: (0.5, 0.72) for f in (4, 5, 6)}, visibles=False)
    for f in (4, 5, 6):
        manos[f, 0] = _mano_abierta(0.502, 0.722, palma=0.035)
    assert _limpiar(cuerpo, manos, manos * 2)[2] == []
    cuerpo, manos, _ = _escena(6, izq={f: (0.62, 0.7) for f in range(6)}, visibles=False)
    for f in (2, 3):
        manos[f, 1], manos[f, 0] = manos[f, 0].copy(), np.nan
    assert _limpiar(cuerpo, manos, manos * 2)[2] == []
    cuerpo, manos, _ = _escena(12, der={f: (0.35, 0.72) for f in range(6, 12)}, pose_der=(0.1, 0.98),
                               pose_izq=(0.9, 0.98))
    manos[0, 1], manos[1, 1] = _mano_abierta(0.7, 0.4), _mano_abierta(0.7, 0.41)
    assert _limpiar(cuerpo, manos, manos * 2)[2] == []


def test_limpieza_no_cambia_un_tramo_que_la_pose_pone_en_su_ranura():
    """La mano derecha se va (los dos cuadros de la orilla la pose no ve su muñeca) y en su lugar aparece la izquierda
    dos cuadros; la continuidad las junta en una pista, pero la pose pone esos dos cuadros en el brazo izquierdo: se
    quedan azules."""
    import numpy as np
    der = {f: (0.5, 0.7) for f in list(range(5)) + list(range(7, 12))}
    cuerpo, manos, _ = _escena(12, der=der, izq={5: (0.52, 0.7), 6: (0.52, 0.7)},
                               pose_der=lambda f: (0.3, 0.9) if f in (5, 6) else (0.49, 0.73),
                               pose_izq=lambda f: (0.53, 0.73) if f in (5, 6) else (0.75, 0.95))
    cuerpo[[4, 7], 16, 3] = 0.1
    m, _, ev = _limpiar(cuerpo, manos, manos * 2)
    assert ev == [] and np.array_equal(m, manos, equal_nan=True)


def test_limpieza_regresa_la_orilla_larga_que_puso_acomodar_manos_si_la_pose_dice_el_brazo_al_final():
    """BAILAR: la mano izquierda, abajo a su lado, sale roja muchos cuadros (la pose no ve su muñeca y
    acomodar_manos la pasa a la derecha) y azul los dos últimos, en los que la pose ya ve su muñeca junto a ella. Es
    la misma mano: queda azul toda la seña, aunque el tramo rojo sea más largo que el azul."""
    import numpy as np
    for rojos in (9, 20):  # 20 cuadros: más que PUENTE, pero la ranura la puso acomodar_manos
        izq = {f: (0.66, 0.9) for f in range(rojos + 2)}
        cuerpo, manos, _ = _escena(rojos + 2, izq=izq, pose_der=(0.3, 1.2), pose_izq=(0.67, 0.93),
                                   vis_izq=lambda f: 0.3 if f < rojos else 1.0)
        for f in range(rojos):
            manos[f, 1], manos[f, 0] = manos[f, 0].copy(), np.nan
        m, _, ev = _limpiar(cuerpo, manos, manos * 2)
        assert sorted(ev) == [("cambio", f, 1) for f in range(rojos)] and np.isnan(m[:, 1]).all()


def test_el_canal_d_es_un_solo_video_para_carpintero():
    """Del canal D (señas venezolanas) solo se usa un video, para CARPINTERO, de 0 a 3 s."""
    datos = json.loads(MANIFIESTO_D.read_text())
    assert datos["carpeta_videos"] == "datos/crudos/canal_d" and set(datos["interpretes"]) == {"D"}
    assert "@" not in MANIFIESTO_D.read_text()
    [m] = muestras_canal(MANIFIESTO_D)
    assert (m.clase, m.persona, m.ident, m.tramo) == ("CARPINTERO", "D", "bDt77K_llS8/00", (0.0, 3.0))
    assert m.archivos[0] == Path("datos/crudos/canal_d/bDt77K_llS8.mp4")


@pytest.mark.parametrize("manifiesto, alias, glosa, ident", [
    (MANIFIESTO_E, "E", "CONSTRUIR", "1eMsvIOpuuI/00"), (MANIFIESTO_F, "F", "DEPORTE", "K_bdRepc4dA/00")])
def test_los_canales_e_y_f_son_un_solo_video(manifiesto, alias, glosa, ident):
    """De los canales E y F solo se usa un video, elegido por la integrante (2026-12-08), sin @usuario ni títulos."""
    datos = json.loads(manifiesto.read_text())
    assert set(datos["interpretes"]) == {alias} and "@" not in manifiesto.read_text()
    [m] = muestras_canal(manifiesto)
    assert (m.clase, m.persona, m.ident) == (glosa, alias, ident)
    assert m.archivos[0].parent == Path(datos["carpeta_videos"])

