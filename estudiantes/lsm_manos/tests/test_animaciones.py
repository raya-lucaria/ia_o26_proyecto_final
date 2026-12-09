"""Limpieza de trayectorias del avatar (src/lsm/palabras/animaciones.py)."""

import numpy as np

from lsm.palabras import animaciones as an

from lsm.palabras.animaciones import (CABEZA_CENTRO, CORONILLA, adelante_para_no_atravesar, con_quiralidad, con_rampas_al_reposo, descruzar,
                                      en_espacio_de_senas, extremos_en_reposo, reposo, sin_rachas_cortas,
                                      profundidad, quiralidad, sin_saltos)


def test_quita_detecciones_sueltas():
    presente = np.array([0, 1, 0, 1, 1, 1, 0, 1], bool)
    assert sin_rachas_cortas(presente).tolist() == [False, False, False, True, True, True, False, False]


def test_quita_un_salto_aislado():
    trayectoria = np.zeros((8, 3))
    trayectoria[4] = [0.5, 0.5, 0.0]
    assert sin_saltos(trayectoria, np.ones(8, bool)).tolist() == [True] * 4 + [False] + [True] * 3


def test_sale_del_reposo_y_vuelve_en_vez_de_congelarse():
    presente = np.zeros(20, bool)
    presente[8:12] = True
    arriba = np.tile([0.0, 0.0, 0.3], (20, 1))
    t = con_rampas_al_reposo(arriba, presente, 1)
    assert np.allclose(t[0], reposo(1)) and np.allclose(t[-1], reposo(1))
    assert np.allclose(t[8:12], arriba[8:12])


def test_la_muneca_no_pasa_de_la_coronilla():
    assert en_espacio_de_senas(np.array([0.0, 0.5, 0.3]))[1] == CORONILLA


def test_empuja_la_mano_fuera_de_la_cabeza_y_del_torso():
    assert adelante_para_no_atravesar(np.array([CABEZA_CENTRO])) > 0.1
    assert adelante_para_no_atravesar(np.array([[0.0, -0.2, 0.05]])) > 0
    assert adelante_para_no_atravesar(np.array([[0.0, 0.22, 0.3]])) == 0


def test_cuenta_los_extremos_en_reposo():
    manos = np.full((5, 2, 21, 3), np.nan)
    manos[:, 1, 0, 1] = [1.5, 0.2, 0.1, 0.2, 1.4]  # abajo, arriba, abajo
    assert extremos_en_reposo(manos, np.zeros(2), 1.0, 1) == 2
    manos[:, 1, 0, 1] = -0.5  # siempre arriba de los hombros
    assert extremos_en_reposo(manos, np.zeros(2), 1.0, 1) == 0


def puno_derecho():
    """Mano derecha en ejes del avatar (x a la izquierda de la persona), palma a la
    cámara y dedos arriba: el índice queda hacia el centro (+x) y las puntas,
    dobladas hacia la palma (+z)."""
    mano = np.zeros((21, 3))
    nudillos = {5: 0.03, 9: 0.0, 13: -0.015, 17: -0.03}
    for base, x in nudillos.items():
        mano[base] = [x, 0.09, 0.0]
        mano[base + 1:base + 4] = [[x, 0.11, 0.02], [x, 0.09, 0.04], [x, 0.07, 0.04]]
    mano[1:5] = [[0.03, 0.02, 0.01], [0.05, 0.04, 0.02], [0.04, 0.06, 0.04], [0.02, 0.07, 0.05]]
    return mano


def test_la_quiralidad_distingue_derecha_de_izquierda():
    derecha = puno_derecho()
    assert quiralidad(derecha) > 0.1
    assert quiralidad(derecha * [-1, 1, 1]) < -0.1  # su espejo es una mano izquierda


def test_corrige_una_mano_del_lado_equivocado_sin_mover_la_palma():
    izquierda = puno_derecho() * [-1, 1, 1]
    corregida = con_quiralidad(izquierda, derecha=True)
    assert quiralidad(corregida) > 0.1
    np.testing.assert_allclose(corregida[[0, 5, 17]], izquierda[[0, 5, 17]], atol=1e-12)  # la palma se queda
    assert np.array_equal(con_quiralidad(izquierda, derecha=False), izquierda)


def test_una_mano_que_apunta_a_la_camara_sigue_apuntando_a_la_camara():
    """N12: reflejar z la dejaba apuntando al pecho (HACER, «mano caída»)."""
    izquierda = puno_derecho() * [-1, 1, 1]
    # Girarla para que los nudillos apunten a la cámara (+z en ejes del avatar).
    a = np.radians(80)
    R = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    hacia_camara = izquierda @ R.T
    eje = hacia_camara[9] - hacia_camara[0]
    assert eje[2] > 0.5 * np.linalg.norm(eje)
    corregida = con_quiralidad(hacia_camara, derecha=True)
    nuevo = corregida[9] - corregida[0]
    assert quiralidad(corregida) > 0.1
    assert np.dot(nuevo, eje) / (np.linalg.norm(nuevo) * np.linalg.norm(eje)) > 0.9


def test_la_mano_a_la_altura_de_la_cara_queda_cerca_de_ella():
    nariz_z = 0.10
    assert 0.05 < profundidad(-0.5) - nariz_z < 0.15  # ~12 cm delante de la nariz, como en ITESO
    assert profundidad(1.5) == 0.04  # en reposo, junto al muslo


def test_descruza_las_manos_que_el_seguimiento_intercambio():
    # Manos en ejes de MediaPipe: EJES = (1, −1, −1) es una rotación, no cambia la quiralidad.
    derecha_img, izquierda_img = puno_derecho() * [1, -1, -1], puno_derecho() * [-1, -1, -1]
    manos_3d = np.stack([derecha_img, izquierda_img])[None]  # brazo 0 con la derecha: cruzadas
    manos = np.zeros((1, 2, 21, 3))
    manos[0, 0, 0, 0], manos[0, 1, 0, 0] = 0.4, 0.6  # y la del brazo derecho a la derecha de la imagen
    m, m3 = descruzar(manos, manos_3d)
    assert np.array_equal(m3[0, 1], derecha_img) and m[0, 1, 0, 0] == 0.4
    manos[0, 0, 0, 0], manos[0, 1, 0, 0] = 0.6, 0.4  # sin cruzarse en la imagen no se toca
    assert np.array_equal(descruzar(manos, manos_3d)[1], manos_3d)


def test_el_video_propio_pasa_a_15_fps_y_solo_las_fotos_de_uaemex_se_estiran():
    assert an.cuadros_del_clip("uaemex", 14) == an.CUADROS_UAEMEX
    assert an.cuadros_del_clip("propio", 60) == 30  # 2 s a 30 fps → 2 s a 15 fps
    assert an.cuadros_del_clip("iteso", 40) is None


def test_lo_propio_se_prefiere_sobre_iteso_y_uaemex():
    assert an.PRIORIDAD["propio"] > an.PRIORIDAD["iteso"] > an.PRIORIDAD["uaemex"]
    X = np.zeros((16, 3))
    candidatos = [(an.PRIORIDAD["uaemex"], X, None, "uaemex-01/clip", 0, 2, 1),
                  (an.PRIORIDAD["propio"], X, None, "propio-p1/sesion", 1, 0, 1)]
    assert an.elegir_candidato(candidatos)[3] == "propio-p1/sesion"
    assert an.elegir_candidato(candidatos[::-1])[3] == "propio-p1/sesion"


def test_no_exporta_si_faltan_grabaciones_propias():
    glosas = {"YO": {"origen": "propio-p1/sesion/1"},
              "COMER": {"origen": "uaemex-02/clip/3"}}
    assert an.contar_origenes(glosas) == {"propio": 1, "uaemex": 1}
    an.exigir_cobertura_propia(glosas, 1)
    import pytest
    with pytest.raises(ValueError, match="propias: 1; se requieren 2"):
        an.exigir_cobertura_propia(glosas, 2)


def test_una_glosa_propia_fijada_a_otro_clip_sigue_contando_como_cubierta():
    """PAPA usa el canal C (por CLIP_FIJO y porque el C va antes que lo propio), pero su sesión propia sí se pasó:
    --min-glosas-propias no debe fallar."""
    glosas = {"YO": {"origen": "propio-p1/sesion/1"}, "PAPA": {"origen": an.CLIP_FIJO["PAPA"]}}
    candidatos = {"YO": [(None, None, None, "propio-p1/sesion/1", 0, 0, 1)],
                  "PAPA": [(None, None, None, "propio-p1/sesion/16", 0, 0, 1), (None, None, None, an.CLIP_FIJO["PAPA"], 0, 0, 1)]}
    an.exigir_cobertura_propia(glosas, 2, candidatos)
    import pytest
    with pytest.raises(ValueError, match="propias: 1; se requieren 2"):
        an.exigir_cobertura_propia(glosas, 2)


def test_los_clips_fijados_son_los_que_eligio_la_integrante():
    """Revisiones del 2026-12-08: PAPÁ con una sola mano (canal C), MAYO y PANTALÓN del canal C, AYUDAR y CONSTRUIR de
    ITESO (los del canal B no sirven), CARPINTERO del canal D y CORRER del canal C."""
    assert an.CLIP_FIJO == {
        "PAPA": "canal-C/Zav7eyTr6po/00", "MAYO": "canal-C/dkLoFfU4uio/00", "PANTALON": "canal-C/_cxw20l5pz0/02",
        "AYUDAR": "iteso-0/Ayudar/32", "CONSTRUIR": "canal-E/1eMsvIOpuuI/00", "DEPORTE": "canal-F/K_bdRepc4dA/00", "CARPINTERO": "canal-D/bDt77K_llS8/00",
        "CORRER": "canal-C/SDySXhAhJTA/00"}
    assert not set(an.CLIP_FIJO) & set(an.REPETICION_FIJA), "cada glosa se fija de una sola forma"


def test_el_clip_fijo_gana_aunque_otra_fuente_tenga_mas_prioridad():
    """CLIP_FIJO le gana al canal C y a una grabación propia (AYUDAR de ITESO), y entre los clips del C elige el
    fijado aunque otro acabe mejor en reposo (PAPÁ). Si el clip fijado no está entre las candidatas (no se pasó su
    .npz), decide la regla normal y clips_fijos_faltantes lo reporta para el aviso."""
    X = np.zeros((16, 3))
    propia = (an.prioridad_de("propio", "propio-p1"), X, None, "propio-p1/sesion/0016", 0, 2, 1)
    papa_c = (an.prioridad_de("canal", "canal-C"), X, None, an.CLIP_FIJO["PAPA"], 1, 0, 1)
    otra_c = (an.prioridad_de("canal", "canal-C"), X, None, "canal-C/tz4EH6uNSxY/01", 0, 2, 9)
    ayudar_c = (an.prioridad_de("canal", "canal-C"), X, None, "canal-C/mjzVw-jU1hU/00", 0, 2, 1)
    ayudar = (an.prioridad_de("iteso", "iteso-0"), X, None, an.CLIP_FIJO["AYUDAR"], 1, 0, 1)
    assert an.elegir_de_glosa("AYUDAR", [propia, ayudar_c, ayudar])[3] == an.CLIP_FIJO["AYUDAR"]
    assert an.elegir_de_glosa("AYUDAR", [propia, ayudar_c])[3] == "canal-C/mjzVw-jU1hU/00"
    assert an.elegir_de_glosa("PAPA", [propia, otra_c, papa_c])[3] == an.CLIP_FIJO["PAPA"]
    assert an.elegir_de_glosa("PAPA", [propia, otra_c])[3] == "canal-C/tz4EH6uNSxY/01"
    assert an.elegir_de_glosa("MAMA", [propia, papa_c])[3] == an.CLIP_FIJO["PAPA"], "sin fijar decide la prioridad"
    assert an.clips_fijos_faltantes({"AYUDAR": [propia, ayudar_c], "MAMA": [propia]}) == [
        ("AYUDAR", an.CLIP_FIJO["AYUDAR"])]
    assert an.clips_fijos_faltantes({"PAPA": [otra_c, papa_c]}) == []


def _candidatos_falsos(monkeypatch, filas, F=10, sin_3d=()):
    """candidatos_por_glosa sobre un .npz falso. `filas` = [(dataset, persona, clase, ident, altura)]: F cuadros por
    seña con las dos manos siempre `altura` bajo el centro (centro 0 y escala 1: 1.5 queda más abajo que ARRIBA).
    Las señas cuyo ident está en `sin_3d` no traen puntos 3D de las manos (como el corpus22)."""
    n = len(filas)
    manos = np.full((n * F, 2, 21, 3), 0.5)
    manos[..., 1] = np.repeat([f[4] for f in filas], F)[:, None, None]
    manos_3d = np.zeros((n * F, 2, 21, 3))
    manos_3d[np.repeat([f[3] in sin_3d for f in filas], F)] = np.nan
    z = {"cuerpo": np.zeros((n * F, 33, 4)), "manos": manos, "cuerpo_3d": np.zeros((n * F, 33, 3)),
         "manos_3d": manos_3d, "inicio": np.arange(n + 1) * F, "aspecto": np.ones(n),
         "dataset": np.array([f[0] for f in filas]), "persona": np.array([f[1] for f in filas]),
         "clase": np.array([f[2] for f in filas]), "ident": np.array([f[3] for f in filas])}
    sin_cambio = lambda cuerpo, m, aspecto, respaldo=None: (
        m, np.zeros(2), 1.0, np.where(np.isfinite(m[:, :, 0, 0]), np.array([0, 1]), -1))
    monkeypatch.setattr(an, "leer_secuencias", lambda ruta: z)
    monkeypatch.setattr(an, "leer_vocabulario", dict)
    monkeypatch.setattr(an, "dominancia_por_persona", lambda z, personas, respaldo: {p: 1 for p in personas})
    monkeypatch.setattr(an, "con_lado_de_la_pose", sin_cambio)
    monkeypatch.setattr(an, "preparar_sena", sin_cambio)
    monkeypatch.setattr(an, "sin_mano_ajena", lambda cuerpo, m: m)
    monkeypatch.setattr(an, "secuencia", lambda *args, **kwargs: np.zeros((16, 4)))
    return an.candidatos_por_glosa(["falso.npz"])


def test_un_clip_fijado_entra_aunque_la_mano_no_se_levante(monkeypatch):
    """PANTALÓN se hace a la altura de la cadera: el filtro de mano levantada (MINIMO_ARRIBA) lo quitaba. Fijado entra;
    otro igual de abajo y sin fijar se sigue quitando."""
    assert an.CLIP_FIJO["PANTALON"] == "canal-C/_cxw20l5pz0/02"
    candidatos = _candidatos_falsos(monkeypatch, [("canal", "C", "PANTALON", "_cxw20l5pz0/02", 1.5),
                                                  ("canal", "C", "FALDA", "otro/00", 1.5)])
    assert [c[3] for c in candidatos["PANTALON"]] == ["canal-C/_cxw20l5pz0/02"]
    assert "FALDA" not in candidatos


def test_un_clip_sin_puntos_3d_de_las_manos_no_entra_salvo_fijado(monkeypatch):
    """El corpus22 solo trae los puntos de la imagen: sin los 3D el avatar no tiene qué forma de mano poner, así que
    su clip no entra (con la prioridad de los datasets, empataría con ITESO). Uno fijado a mano sí entra."""
    filas = [("corpus22", "c22_01", "CASA", "casa/00", 0.5), ("iteso", "?", "CASA", "casa/01", 0.5),
             ("corpus22", "c22_02", "YO", "yo/00", 0.5)]
    monkeypatch.setitem(an.CLIP_FIJO, "YO", "corpus22-c22_02/yo/00")
    monkeypatch.setattr(an, "glosa_de", lambda vocabulario, dataset, clase: clase)
    monkeypatch.setattr(an, "personas_de", lambda z: np.array([f"{d}-{p}" for d, p in zip(z["dataset"], z["persona"])]))
    candidatos = _candidatos_falsos(monkeypatch, filas, sin_3d={"casa/00", "yo/00"})
    assert [c[3] for c in candidatos["CASA"]] == ["iteso-?/casa/01"]
    assert [c[3] for c in candidatos["YO"]] == ["corpus22-c22_02/yo/00"]
    assert not an.tiene_forma_3d(np.full((5, 2, 21, 3), np.nan)) and an.tiene_forma_3d(np.zeros((5, 2, 21, 3)))


def test_cada_candidato_del_canal_c_sabe_cuantas_senas_se_cortaron_de_su_short(monkeypatch):
    """Para desempatar entre dos clips del canal C (elegir_candidato) se cuentan las señas cortadas de cada short en todo
    el .npz, aunque sean de otra glosa o no pasen los filtros. Fuera de CANALES_DE_SHORTS (el B, ITESO) siempre es 1."""
    assert an.CANALES_DE_SHORTS == {"canal-C"}
    filas = [("canal", "C", "NOS-VEMOS", "frase/02", 0.5), ("canal", "C", "MUJER", "frase/01", 0.5),
             ("canal", "C", "BONITO", "frase/00", 1.5), ("canal", "C", "NOS-VEMOS", "suelto/00", 0.5),
             ("canal", "B", "NOS-VEMOS", "largo/07", 0.5), ("canal", "B", "MUJER", "largo/03", 0.5),
             ("iteso", "0", "NOS-VEMOS", "Nos/1", 0.5), ("iteso", "0", "NOS-VEMOS", "Nos/2", 0.5)]
    monkeypatch.setattr(an, "glosa_de", lambda vocabulario, dataset, clase: clase)
    monkeypatch.setattr(an, "personas_de", lambda z: np.array([f"{d}-{p}" for d, p in zip(z["dataset"], z["persona"])]))
    candidatos = _candidatos_falsos(monkeypatch, filas)
    assert "BONITO" not in candidatos  # la mano no se levanta, pero su corte cuenta para el short
    assert {c[3]: c[6] for c in candidatos["NOS-VEMOS"]} == {
        "canal-C/frase/02": 3, "canal-C/suelto/00": 1, "canal-B/largo/07": 1, "iteso-0/Nos/1": 1, "iteso-0/Nos/2": 1}
    assert an.video_de("canal-C/frase/02") == "canal-C/frase"


def test_la_prioridad_es_canal_c_propias_canal_b_datasets_uaemex():
    """Una sola tabla por origen (decisión de la integrante, 2026-12-08): canal C > propias > canal B > ITESO = CONADIS =
    corpus22 > UAEMex. Los canales D, E y F solo entran por CLIP_FIJO (CARPINTERO, CONSTRUIR, DEPORTE): van al final."""
    p = an.PRIORIDAD
    assert p["canal-C"] > p["propio"] > p["canal-B"] > p["iteso"] == p["conadis"] == p["corpus22"] > p["uaemex"]
    solo_fijos = ("canal-D", "canal-E", "canal-F")
    assert max(p[k] for k in solo_fijos) < min(v for k, v in p.items() if k not in solo_fijos)
    assert an.prioridad_de("canal", "canal-C") == p["canal-C"] and an.prioridad_de("canal", "canal-D") == p["canal-D"]
    assert an.prioridad_de("corpus22", "corpus22-c22_01") == p["iteso"]
    assert an.prioridad_de("propio", "propio-p4") == p["propio"]
    import pytest
    with pytest.raises(KeyError):
        an.prioridad_de("canal", "canal-G")  # un canal nuevo necesita su lugar en la tabla
    X = np.zeros((16, 3))
    carpintero_b = (an.prioridad_de("canal", "canal-B"), X, None, "canal-B/abc/03", 0, 2, 1)
    carpintero_d = (an.prioridad_de("canal", "canal-D"), X, None, an.CLIP_FIJO["CARPINTERO"], 0, 2, 1)
    otro_d = (an.prioridad_de("canal", "canal-D"), X, None, "canal-D/otro/00", 0, 2, 1)
    iteso = (an.prioridad_de("iteso", "iteso-0"), X, None, "iteso-0/clip", 0, 0, 1)
    assert an.elegir_de_glosa("CARPINTERO", [carpintero_b, carpintero_d])[3] == an.CLIP_FIJO["CARPINTERO"]
    assert an.elegir_de_glosa("MESA", [otro_d, iteso])[3] == "iteso-0/clip"


def test_un_clip_fijado_de_conadis_entra_aunque_no_este_en_conadis_en_avatar(monkeypatch):
    """El filtro de CONADIS (solo las glosas de CONADIS_EN_AVATAR) tampoco quita un clip fijado; uno sin fijar, sí."""
    monkeypatch.setitem(an.CLIP_FIJO, "HOLA", "conadis-1/hola/00")
    assert "HOLA" not in an.CONADIS_EN_AVATAR and "ADIOS" not in an.CONADIS_EN_AVATAR
    candidatos = _candidatos_falsos(monkeypatch, [("conadis", "1", "HOLA", "hola/00", 0.5),
                                                  ("conadis", "1", "ADIOS", "adios/00", 0.5)])
    assert [c[3] for c in candidatos["HOLA"]] == ["conadis-1/hola/00"]
    assert "ADIOS" not in candidatos


def test_un_clip_fijado_de_los_canales_b_o_c_se_usa_entero(monkeypatch):
    """PANTALÓN acaba con las manos en la cadera: sin_reposo_largo le quitaba la bajada. Un clip fijado del B o del C ya
    viene cortado a la seña y se usa entero; el D (CARPINTERO trae 1.2 s de reposo), ITESO y los no fijados se recortan."""
    candidatos = _candidatos_falsos(monkeypatch, [("canal", "C", "PANTALON", "_cxw20l5pz0/02", 1.5),
                                                  ("canal", "D", "CARPINTERO", "bDt77K_llS8/00", 0.5),
                                                  ("canal", "C", "FALDA", "otro/00", 0.5)])
    entero = {glosa: lista[0][2][-1] for glosa, lista in candidatos.items()}
    assert entero == {"PANTALON": True, "CARPINTERO": False, "FALDA": False}
    # Las manos arriba los primeros 4 cuadros y abajo los otros 10: recortado quedan 4 + 3 de margen; entero, los 14.
    manos = np.full((14, 2, 21, 3), 0.5)
    manos[4:, :, :, 1] = 1.5
    manos_3d = np.full((14, 2, 21, 3), np.nan)
    assert len(an.clip_de_muestra(manos, manos_3d, np.zeros(2), 1.0, False, "canal")) == 7
    assert len(an.clip_de_muestra(manos, manos_3d, np.zeros(2), 1.0, False, "canal", True)) == 14


def test_remuestrear_manos_gira_la_mano_sin_encogerla():
    rng = np.random.default_rng(0)
    mano = rng.normal(size=(21, 3)) * 0.03
    mano[0] = 0
    mano[9] = [0, 0.09, 0]
    giro = np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]], float)  # 90° en y, luego 90° en x
    giro = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float) @ giro
    formas = np.stack([np.stack([mano, mano]), np.stack([mano @ giro.T, mano @ giro.T])])
    medio = an.remuestrear_manos(formas, 3)[1, 0]
    lineal = an.remuestrear_en_tiempo(formas, 3)[1, 0]
    largo = np.linalg.norm(mano[9] - mano[0])
    assert abs(np.linalg.norm(medio[9] - medio[0]) - largo) < 1e-6  # el slerp conserva la mano
    assert np.linalg.norm(lineal[9] - lineal[0]) < 0.9 * largo  # el promedio la encogía
    np.testing.assert_allclose(an.remuestrear_manos(formas, 3)[[0, 2]], formas, atol=1e-9)  # los extremos no cambian
