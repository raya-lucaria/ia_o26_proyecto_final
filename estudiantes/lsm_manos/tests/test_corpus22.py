"""corpus22 (Zenodo 23744039): la conversión, que solo sirva de validación y la validación ampliada."""

import json
from pathlib import Path

import numpy as np
import pytest

from lsm.palabras import conjunto
from lsm.palabras.experimentos import validacion
from lsm.palabras.importar_corpus22 import ASPECTO, GLOSAS, POSE, estimar_aspecto, sesiones
from lsm.palabras.importar_propios import resultados_de_dict
from lsm.palabras.secuencias import HOMBRO_DER, HOMBRO_IZQ

RAIZ = Path(__file__).resolve().parents[1]


def clip_falso(carpeta, nombre, n=3, relleno=150):
    """Un clip con el formato del zip: normalizado, con su origen y escala, máscara y largo."""
    carpeta.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(0)
    original = rng.random((n, 51, 3)).astype(np.float32)
    original[:, 42 + 2] = [0.6, 0.5, 0.0]  # hombro izquierdo de la persona, a la derecha de la imagen
    original[:, 42 + 3] = [0.4, 0.5, 0.0]
    norma = np.zeros((relleno, 4), np.float32)
    norma[:n, :3], norma[:n, 3] = [0.5, 0.5, 0.0], 0.2
    x = np.zeros((relleno, 153), np.float32)
    x[:n] = ((original - norma[:n, None, :3]) / norma[:n, None, 3:]).reshape(n, 153)
    mascara = np.ones((relleno, 3), bool)
    mascara[1, 1] = False  # sin mano derecha en el cuadro 1
    mascara[2, 2] = False  # sin pose en el cuadro 2
    np.save(carpeta / f"{nombre}.npy", x)
    np.save(carpeta / f"{nombre}_norm.npy", norma)
    np.save(carpeta / f"{nombre}_mask.npy", mascara)
    (carpeta / f"{nombre}_len.txt").write_text(str(n))
    return original


def test_deshace_la_normalizacion_y_arma_la_sesion(tmp_path):
    original = clip_falso(tmp_path / "Interprete_03" / "como", "como_001")
    clip_falso(tmp_path / "Interprete_03" / "hola", "hola_001")  # no es glosa nuestra: no entra
    (sesion,) = sesiones(tmp_path).items()
    nombre, s = sesion
    assert nombre == "sesion_c22_03" and s["alias"] == "c22_03" and s["aspecto"] == ASPECTO
    (m,) = s["muestras"]
    assert m["glosa"] == "COMO-PREGUNTA" and m["origen"] == "Interprete_03/como/como_001"
    c0, c1, c2 = m["cuadros"]
    assert np.allclose(c0["manos"][0], original[0, :21], atol=1e-5)
    assert np.allclose(c0["manos"][1], original[0, 21:42], atol=1e-5)
    assert c1["manos"][1] is None and c2["cuerpo"] is None
    assert np.allclose(c0["cuerpo"][11][:3], [0.6, 0.5, 0.0], atol=1e-5) and c0["cuerpo"][11][3] == 1.0
    assert c0["cuerpo"][0] == [None] * 4, "la nariz no viene en el corpus"
    ((muestra, (por_cuadro, aspecto)),) = resultados_de_dict(s, nombre, "corpus22")
    assert (muestra.dataset, muestra.clase, muestra.persona, muestra.ident) == (
        "corpus22", "COMO-PREGUNTA", "c22_03", "sesion_c22_03/0000")
    cuerpo, manos, cuerpo3d, manos3d = por_cuadro
    assert cuerpo.shape == (3, 33, 4) and np.isnan(cuerpo[0, 0]).all() and np.isnan(cuerpo[2]).all()
    assert np.isnan(manos[1, 1]).all() and np.isnan(cuerpo3d).all() and np.isnan(manos3d).all()
    assert aspecto == ASPECTO


def test_estima_la_proporcion_con_la_forma_de_la_palma():
    """Una mano rígida que gira, vista en un video de proporción 1.5 (x y z van en anchos de imagen)."""
    rng = np.random.default_rng(1)
    mano = rng.normal(size=(21, 3))
    vistas = []
    for _ in range(200):
        q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
        girada = mano @ q.T
        vistas.append(girada * [1 / 1.5, 1.0, 1 / 1.5])
    assert estimar_aspecto(np.array(vistas))["estimado"] == pytest.approx(1.5, abs=0.011)


def test_los_puntos_de_pose_van_a_sus_indices_de_mediapipe():
    assert (POSE[2], POSE[3]) == (HOMBRO_IZQ, HOMBRO_DER) and (POSE[6], POSE[7]) == (15, 16)


def test_sus_glosas_son_nuestras_y_su_clase_ya_es_la_glosa():
    vocabulario = {f["glosa"] for f in conjunto.leer_vocabulario().values()}
    assert set(GLOSAS.values()) <= vocabulario and len(GLOSAS) == 9
    assert conjunto.glosa_de({}, "corpus22", "YO") == "YO"


def test_sin_centro_de_respaldo_por_persona():
    """Cada clip tiene su encuadre: no se usa el centro de la persona en todas sus señas."""
    z = {"dataset": np.array(["corpus22"])}
    assert conjunto.centros_por_persona(z, np.array(["corpus22-c22_01"])) == {}


def test_es_validacion_y_nunca_entrena(monkeypatch):
    monkeypatch.setattr(validacion, "sesiones_t5", lambda: frozenset({"sesion_p1_x/0000"}))
    dataset = np.array(["propio", "propio", "corpus22", "uaemex"])
    ident = np.array(["sesion_p1_x/0000", "sesion_p1_viejo/0000", "sesion_c22_01/0000", "01/001"])
    assert validacion.es_validacion(dataset, ident).tolist() == [True, False, True, False]
    validacion.comprobar_entrenamiento(dataset[[1, 3]], ident[[1, 3]])
    with pytest.raises(ValueError, match="validación"):
        validacion.comprobar_entrenamiento(dataset, ident)


def test_el_macro_pesa_igual_a_cada_persona():
    persona = np.array(["propio-p1"] * 2 + ["propio-p2"] * 2 + ["corpus22-c22_01"] * 6
                       + [f"corpus22-c22_0{i}" for i in range(2, 6)])
    y = np.zeros(len(persona), int)
    P = np.tile([[0.0, 1.0]], (len(persona), 1))
    P[:2] = [1.0, 0.0]          # p1 acierta todo
    P[4:10] = [1.0, 0.0]        # c22_01 también, con 6 señas
    r = validacion.resumir(P, y, persona)
    assert r["top1_por_persona"]["propio-p1"] == 1.0 and r["top1_por_persona"]["propio-p2"] == 0.0
    assert r["top1_macro"] == pytest.approx(2 / 7) and r["top1_por_sena"] == pytest.approx(8 / 14)
    assert r["top1_macro_t5"] == 0.5 and r["top1_macro_corpus22"] == pytest.approx(1 / 5)
    with pytest.raises(ValueError, match="faltan"):
        validacion.top1_macro(P[:4], y[:4], persona[:4])


@pytest.mark.skipif(not (RAIZ / "datos" / "secuencias_corpus22.npz").exists(), reason="sin datos/")
def test_los_datos_convertidos(monkeypatch):
    monkeypatch.chdir(RAIZ)
    z = conjunto.leer_secuencias(validacion.CORPUS22)
    personas, cuantas = np.unique(z["persona"], return_counts=True)
    assert dict(zip(personas.tolist(), cuantas.tolist())) == {
        "c22_01": 360, "c22_02": 63, "c22_03": 69, "c22_04": 46, "c22_05": 149}
    assert set(z["dataset"]) == {"corpus22"} and set(z["clase"]) == set(GLOSAS.values())
    revision = json.loads((RAIZ / "resultados" / "corpus22_validacion.json").read_text())
    assert {p: v["senas"] for p, v in revision["por_persona"].items()} == dict(zip(personas.tolist(), cuantas.tolist()))
