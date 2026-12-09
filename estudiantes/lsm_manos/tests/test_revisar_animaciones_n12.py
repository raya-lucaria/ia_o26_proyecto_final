"""N12: las medidas nuevas de revisar_animaciones (giros bruscos, volteos y huecos cortos)."""

import numpy as np

from lsm.palabras.revisar_animaciones import HUECO_CORTO, giros_y_volteos, huecos

MANO = np.zeros((21, 3))
MANO[5], MANO[9], MANO[17] = [0.03, 0.08, 0], [0, 0.09, 0], [-0.03, 0.07, 0]


def girada(grados):
    a = np.radians(grados)
    R = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
    return (MANO @ R.T).tolist()


def clip(manos_derecha):
    return {"cuadros": [{"cuerpo": [], "manos": [None, m]} for m in manos_derecha]}


def test_un_giro_suave_no_cuenta_y_un_volteo_si():
    suave = clip([girada(g) for g in range(0, 100, 10)])  # 10° por cuadro
    assert giros_y_volteos(suave) == (0, 0)
    volteo = clip([girada(0), girada(5), girada(170), girada(10), girada(15)])
    assert giros_y_volteos(volteo) == (2, 1)  # va (>60°) y regresa (>60°); el que regresa no es volteo


def test_un_giro_brusco_que_se_queda_no_es_volteo():
    assert giros_y_volteos(clip([girada(0), girada(90), girada(95)])) == (1, 0)


def test_los_huecos_cortos_son_los_que_tienen_mano_a_los_dos_lados():
    m = girada(0)
    manos = [None, None, m, None, None, m] + [None] * (HUECO_CORTO + 1) + [m, None]
    sin, cortos = huecos(clip(manos))
    assert sin == manos.count(None) + len(manos)  # la mano izquierda nunca está
    assert cortos == 2  # solo el hueco de 2; el de 7 es largo y los de las orillas no tienen dos lados


# ---------- Los arreglos de animaciones.py ----------

from lsm.palabras.animaciones import HUECO_CORTO as HUECO, huecos_cortos, interpolar_manos, sin_volteos


def test_sin_volteos_quita_solo_el_cuadro_que_va_y_regresa():
    formas = np.array([girada(g) for g in (0, 5, 170, 10, 15, 100, 105)])
    limpio = sin_volteos(formas, np.ones(len(formas), bool))
    assert limpio.tolist() == [True, True, False, True, True, True, True]  # 15→100 se queda: no regresa


def test_huecos_cortos_con_mano_a_los_dos_lados():
    presente = np.array([0, 1, 0, 0, 1] + [0] * (HUECO + 1) + [1, 0], bool)
    assert huecos_cortos(presente).tolist() == [False, False, True, True] + [False] * (HUECO + 4)


def test_interpolar_manos_gira_en_el_hueco_sin_aplastar():
    formas = np.full((5, 2, 21, 3), np.nan)
    formas[0, 1], formas[4, 1] = girada(0), girada(120)
    lleno = interpolar_manos(formas)
    for t, g in zip(range(5), (0, 30, 60, 90, 120)):
        np.testing.assert_allclose(lleno[t, 1], girada(g), atol=1e-9)
    assert np.isnan(lleno[:, 0]).all()  # la mano que nunca se vio sigue sin forma


# ---------- Elegir la repetición más creíble de UAEMex ----------

from lsm.palabras import animaciones as A


def clip_simple(giros, sin_mano=(), doblada=()):
    """Clip de la mano derecha que gira `giros` grados por cuadro (acumulados); en `doblada`
    la mano apunta hacia atrás del antebrazo."""
    cuadros, g = [], 0
    for k, paso in enumerate(giros):
        g += paso
        cuerpo = [[0.0, 0.0, 0.0] for _ in A.CUERPO_INDICES]
        cuerpo[A._CODO], cuerpo[A._MUNECA] = [0, -0.3, 0], [0.0, -0.3 + 0.01 * k, 0.25]
        mano = np.array(girada(g)) @ np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]).T  # dedos hacia +z (adelante)
        if k in doblada:
            mano = mano * [1, 1, -1]  # dedos hacia atrás: 180° de doblez
        mano = (mano + cuerpo[A._MUNECA]).tolist()
        cuadros.append({"cuerpo": cuerpo, "manos": [None, None if k in sin_mano else mano]})
    return cuadros


def test_el_costo_sube_con_giros_rapidos_mano_doblada_y_mano_ausente():
    tranquilo = A.costo_de_clip(clip_simple([5] * 10))
    assert tranquilo < 0.01
    assert A.costo_de_clip(clip_simple([5, 40, 5, 40, 5, 40, 5, 5, 5, 5])) > tranquilo
    assert A.costo_de_clip(clip_simple([5] * 10, doblada={3, 4, 5})) > tranquilo
    assert A.costo_de_clip(clip_simple([5] * 10, sin_mano={3, 4, 5})) > tranquilo


def test_gana_la_alternativa_creible_si_es_casi_igual_de_tipica(monkeypatch):
    malo = clip_simple([5, 40] * 5)
    clips = {"medoide": malo, "limpia": clip_simple([5] * 10), "otra1": malo, "otra2": malo, "otra3": malo}
    monkeypatch.setattr(A, "clip_de_muestra", lambda *datos: clips[datos[0]])
    # Features: el medoide en el centro de un anillo; "limpia" pegada a él (casi igual de típica).
    angulos = np.radians([90, 210, 330])
    X = np.vstack([[0, 0], [0.02, 0], np.c_[np.cos(angulos), np.sin(angulos)]])
    nombres = ["medoide", "limpia", "otra1", "otra2", "otra3"]
    lista = [(1, x, (n,), n, 0, 2, 1) for x, n in zip(X, nombres)]
    assert A.medoide(X) == 0
    k, _ = A.mas_plausible(lista)
    assert lista[k][3] == "limpia"
    # Si la limpia casi no se moviera, no podría ganar: se queda el medoide.
    quieta = [dict(c, cuerpo=clips["limpia"][0]["cuerpo"]) for c in clips["limpia"]]
    clips["limpia"] = quieta
    k, _ = A.mas_plausible(lista)
    assert lista[k][3] == "medoide"


def test_sin_volteos_quita_volteos_de_dos_y_tres_cuadros_aunque_haya_un_hueco():
    formas = np.array([girada(g) for g in (0, 5, 170, 165, 10, 15, 175, 170, 168, 20, 25)])
    presente = np.ones(len(formas), bool)
    presente[7] = False  # un hueco dentro del segundo volteo
    limpio = sin_volteos(formas, presente)
    assert limpio.tolist() == [True, True, False, False, True, True, False, False, False, True, True]


# ---------- Que las piezas estén conectadas en clip_de_muestra y elegir_candidato ----------

def _girar_x(mano, grados):
    """Gira una mano (ejes del avatar) alrededor del eje x: los dedos van de arriba hacia la
    cámara, así que mezclar puntos en línea recta acortaría la palma."""
    a = np.radians(grados)
    R = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    return mano @ R.T


def test_clip_de_muestra_quita_el_volteo_y_rellena_el_hueco_girando():
    from test_animaciones import puno_derecho
    F = 20
    angulos = [3.0 * t for t in range(12)] + [None, None, None] + [33 + 100 + 3.0 * (t - 15) for t in range(15, F)]
    angulos[8] = angulos[7] + 170  # volteo de un cuadro
    manos = np.full((F, 2, 21, 3), np.nan)
    manos[:, 1] = [0.4, 0.45, 0.0]  # mano derecha a la altura del pecho en la imagen
    manos_3d = np.full((F, 2, 21, 3), np.nan)
    for t, g in enumerate(angulos):
        if g is not None:
            manos_3d[t, 1] = _girar_x(puno_derecho(), g) * A.EJES  # a ejes «world» de MediaPipe
    cuadros = A.clip_de_muestra(manos, manos_3d, np.array([0.5, 0.4]), 0.2, False, "iteso")
    derecha = [np.array(c["manos"][1]) if c["manos"][1] is not None else None for c in cuadros]
    assert len(cuadros) == F and all(m is not None for m in derecha), "el hueco de 3 cuadros se rellena"
    marcos = [A.marco_de_mano(m - m[0]) for m in derecha]
    assert A.angulo_entre(marcos[7], marcos[8]) < 20, "el volteo se quitó"
    largo = lambda m: np.linalg.norm(m[9] - m[0])
    assert abs(largo(derecha[13]) - largo(derecha[11])) < 0.05 * largo(derecha[11]), "girando, la palma no se aplasta"


def test_elegir_candidato_usa_la_regla_creible_solo_en_uaemex(monkeypatch):
    llamadas = []
    monkeypatch.setattr(A, "mas_plausible", lambda lista: (llamadas.append(len(lista)) or (1, None)))
    X = np.zeros((16, 3))
    uaemex = [(1, X, None, "uaemex-06/a", 0, 2, 1), (1, X + 1, None, "uaemex-01/b", 0, 2, 1)]
    assert A.elegir_candidato(uaemex)[3] == "uaemex-01/b" and llamadas == [2]
    iteso = [(2, X, None, "iteso-0/a", 0, 2, 1), (2, X + 1, None, "iteso-0/b", 0, 2, 1)]
    A.elegir_candidato(iteso)
    assert llamadas == [2], "en ITESO (video) sigue el medoide"
