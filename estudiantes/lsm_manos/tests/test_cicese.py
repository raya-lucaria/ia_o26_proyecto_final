"""CICESE: nombres de los videos, qué glosas entran y que las demás no lleguen al conjunto."""

import numpy as np
import pytest

from lsm.palabras import conjunto
from lsm.palabras.extraer import muestras_cicese


def test_muestras_del_cicese(tmp_path):
    for glosa, sujetos in (("GRACIAS", (0, 11)), ("DOLOR", (3,))):
        carpeta = tmp_path / "Mexican Sign Language Glosses" / glosa
        carpeta.mkdir(parents=True)
        for s in sujetos:
            (carpeta / f"{glosa}_{s}.mp4").write_bytes(b"")
    m = muestras_cicese(tmp_path)
    assert [(x.dataset, x.clase, x.persona, x.ident) for x in m] == [
        ("cicese", "DOLOR", "3", "DOLOR/DOLOR_3"), ("cicese", "GRACIAS", "0", "GRACIAS/GRACIAS_0"),
        ("cicese", "GRACIAS", "11", "GRACIAS/GRACIAS_11")]


def test_la_enye_escrita_como_ny_se_acepta(tmp_path):
    carpeta = tmp_path / "DAÑAR"
    carpeta.mkdir()
    (carpeta / "DANYAR_0.mp4").write_bytes(b"")
    (m,) = muestras_cicese(tmp_path)
    assert (m.clase, m.persona, m.ident) == ("DAÑAR", "0", "DAÑAR/DAÑAR_0")


def test_un_video_con_el_nombre_de_otra_glosa_se_salta(tmp_path):
    """Como TEMPERATURA/, que trae copias de FIEBRE_*.mp4: no se sabe cuál etiqueta es la buena."""
    carpeta = tmp_path / "TEMPERATURA"
    carpeta.mkdir()
    (carpeta / "FIEBRE_2.mp4").write_bytes(b"")
    (carpeta / "TEMPERATURA_3.mp4").write_bytes(b"")
    assert [m.ident for m in muestras_cicese(tmp_path)] == ["TEMPERATURA/TEMPERATURA_3"]


def test_un_video_sin_sujeto_falla(tmp_path):
    carpeta = tmp_path / "GRACIAS"
    carpeta.mkdir()
    (carpeta / "GRACIAS.mp4").write_bytes(b"")
    with pytest.raises(ValueError, match="CICESE"):
        muestras_cicese(tmp_path)


def test_el_mapa_del_cicese():
    exactas = conjunto.leer_mapa_cicese()
    vocabulario = {fila["glosa"] for fila in conjunto.leer_vocabulario().values()}
    assert exactas["POR_FAVOR"] == "POR-FAVOR" and exactas["NOS_VEMOS"] == "NOS-VEMOS"
    assert set(exactas.values()) <= vocabulario, "todas las que entran son glosas nuestras"
    assert exactas["CARRO"] == "COCHE", "las comprobadas entran"
    assert "HOLA" not in exactas and "ROSTRO" not in exactas and "ESTAR" not in exactas, "fuera, rechazadas y nuevas no"
    rechazadas = conjunto.leer_mapa_cicese(tipos=("rechazada",))
    assert rechazadas["ROSTRO"] == "CARA" and set(rechazadas.values()) <= vocabulario
    assert conjunto.glosa_de({}, "cicese", "DOLOR") is None and conjunto.glosa_de({}, "cicese", "YO") == "YO"


def test_cargar_deja_fuera_las_glosas_del_cicese_que_no_son_nuestras(tmp_path, monkeypatch):
    clases = np.array(["YO", "DOLOR", "GRACIAS"])
    z = {"dataset": np.array(["cicese"] * 3), "clase": clases, "persona": np.array(["0", "0", "1"]),
         "ident": np.array(["YO/YO_0", "DOLOR/DOLOR_0", "GRACIAS/GRACIAS_1"])}
    monkeypatch.setattr(conjunto, "leer_secuencias", lambda ruta: z)
    monkeypatch.setattr(conjunto, "_secuencias_de", lambda z, t, nariz=False: (np.arange(3)[:, None, None] * np.ones((3, 2, 2)),
                                                                   np.array(["cicese-0", "cicese-0", "cicese-1"])))
    datos = conjunto.cargar([tmp_path / "cicese.npz"])
    assert datos.glosa.tolist() == ["YO", "GRACIAS"] and datos.persona.tolist() == ["cicese-0", "cicese-1"]
    assert datos.X[:, 0, 0].tolist() == [0, 2]


def test_la_enye_en_cualquier_forma_unicode():
    import unicodedata
    nfd = unicodedata.normalize("NFD", "BAÑO")
    assert nfd != "BAÑO" and conjunto.glosa_de({}, "cicese", nfd) == "BAÑO" == conjunto.glosa_de({}, "cicese", "BAÑO")


def test_comprobar_probables():
    from lsm.palabras.revisar_cicese import comprobar_probables
    indice = {"COCHE": 0, "CARA": 1, "OTRA": 2}
    orden = np.array([[0, 2, 1], [2, 0, 1], [2, 1, 0], [2, 1, 0]])  # top-5 = todo con 3 glosas: usar top-1 y top-2
    clase = np.array(["CARRO", "CARRO", "ROSTRO", "ROSTRO"])
    r = comprobar_probables(orden[:, :2], clase, {"CARRO": "COCHE", "ROSTRO": "CARA"}, indice, umbral=0.75)
    assert r["CARRO"]["top1"] == 0.5 and r["CARRO"]["top5"] == 1.0 and r["CARRO"]["comprobada"]
    assert r["ROSTRO"]["top5"] == 1.0 and r["ROSTRO"]["top1"] == 0.0
    r = comprobar_probables(orden[:, :1], clase, {"ROSTRO": "CARA"}, indice, umbral=0.75)
    assert not r["ROSTRO"]["comprobada"]
