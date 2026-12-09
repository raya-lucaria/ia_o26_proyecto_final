"""Datos de web/revision_manos.html (lsm.palabras.revision_manos), con señas inventadas y sin video."""

import json

import numpy as np
import pytest

from lsm.palabras import extraer as ex
from lsm.palabras import revision_manos as rm

CUADROS = 12  # a 15 fps, los cuadros 0 a 11 caben en el tramo de 0 a 11/15 s


def _mano(x, y, palma=0.04):
    """21 puntos de una mano abierta con la muñeca en (x, y)."""
    mano = np.zeros((21, 3), np.float32)
    mano[0, :2] = x, y
    for dedo, grados in enumerate((-55, -22, 0, 18, 36)):
        u = np.array([np.sin(np.radians(grados)), -np.cos(np.radians(grados))])
        for k in range(4):
            mano[1 + 4 * dedo + k, :2] = (x, y) + u * palma * (1 + 0.35 * k)
    return mano


def _cuerpo():
    """Hombros en x = 0.6 (izquierdo) y 0.4 (derecho), muñecas de la pose en 0.65 y 0.35, visibles."""
    cuerpo = np.full((CUADROS, 33, 4), np.nan, np.float32)
    cuerpo[:, 0] = [0.5, 0.2, 0, 1]
    cuerpo[:, 11], cuerpo[:, 12] = [0.6, 0.4, 0, 1], [0.4, 0.4, 0, 1]
    cuerpo[:, 15], cuerpo[:, 16] = [0.65, 0.75, 0, 1], [0.35, 0.75, 0, 1]
    return cuerpo


def _senas():
    """{glosa: manos (F, 2, 21, 3)} sin limpiar. BRAZO: las dos manos, pero en los cuadros 5 y 6 la derecha no se ve
    y la izquierda sale en su ranura. YO: solo la derecha, nada que limpiar (no sale en la página). PIES: manos
    juntas."""
    vacia = np.full((CUADROS, 2, 21, 3), np.nan, np.float32)
    brazo, yo, pies = vacia.copy(), vacia.copy(), vacia.copy()
    for f in range(CUADROS):
        brazo[f, 0], brazo[f, 1] = _mano(0.62 + 0.002 * f, 0.7), _mano(0.36, 0.7)
        yo[f, 1] = _mano(0.35, 0.72)
        pies[f, 0], pies[f, 1] = _mano(0.5, 0.8), _mano(0.5, 0.78, palma=0.035)
    for f in (5, 6):
        brazo[f, 1], brazo[f, 0] = brazo[f, 0].copy(), np.nan
    return {"BRAZO": brazo, "YO": yo, "PIES": pies}


def _escena(tmp_path, copia_en_yo=False):
    """El manifiesto, los cuatro .npz y los videos, que no están. Con `copia_en_yo`, el acercamiento agrega una copia
    de la mano derecha en la ranura izquierda del cuadro 9 de YO."""
    manifiesto = tmp_path / "m.json"
    t_fin = (CUADROS - 1) / 15
    manifiesto.write_text(json.dumps({"videos": [{"id": "-vid", "interprete": "B", "resolucion": "626x360, 15 fps",
                                                  "senas": [
        {"glosa": "BRAZO", "texto": "brazo", "t_inicio": 0.0, "t_fin": t_fin, "nota": "dos manos"},
        {"glosa": "YO", "texto": "yo", "t_inicio": 1.0, "t_fin": 1.0 + t_fin},
        {"glosa": "PIES", "texto": "pies", "t_inicio": 2.0, "t_fin": 2.0 + t_fin, "manos_juntas": True,
         "tapar": [[0.8, 0.5, 1.0, 1.0]]}]}]}))
    muestras = ex.muestras_canal(manifiesto, tmp_path / "videos")
    senas = _senas()
    cerca = {g: m.copy() for g, m in senas.items()}
    if copia_en_yo:
        cerca["YO"][9, 0] = _mano(0.35, 0.72, palma=0.028)
    archivos = {}
    for base, manos in (("antes", senas), ("acercamiento", cerca)):
        archivos[base] = tmp_path / f"{base}.npz"
        ex.guardar(archivos[base], [(m, ([_cuerpo(), manos[m.clase], _cuerpo()[:, :, :3], manos[m.clase] * 2], 626 / 360))
                                    for m in muestras])
        archivos[base + "_limpia"] = tmp_path / f"{base}_limpia.npz"
        ex.limpiar_archivo(archivos[base], archivos[base + "_limpia"], manifiesto)
    return {"manifiesto": manifiesto, "archivos": archivos, "videos": tmp_path / "videos", "salida": tmp_path / "web"}


@pytest.fixture
def escena(tmp_path):
    return _escena(tmp_path)


def _generar(escena, **k):
    return rm.generar(escena["archivos"], escena["manifiesto"], escena["salida"], escena["videos"], **k)


def _manos_del_cuadro(datos, version, f):
    """[(ranura, estado, puntos (21, 2))] de un cuadro, como los lee la página."""
    e = rm.ESCALA
    return [(fila[1], fila[2] if len(fila) > 2 else rm.NORMAL, np.array(datos["manos"][fila[0]]).reshape(21, 2) / e)
            for fila in datos["versiones"][version]["cuadros"][f]]


def test_el_indice_y_las_senas_salen_en_archivos_chicos(escena):
    salida = escena["salida"]
    (salida / "senas").mkdir(parents=True)
    (salida / "senas" / "vieja.json").write_text("{}")  # de una corrida anterior: se borra
    indice = _generar(escena)
    assert json.loads((salida / "indice.json").read_text()) == indice
    assert [s["ident"] for s in indice["senas"]] == ["-vid/00", "-vid/02"], "YO no tiene nada que revisar"
    assert sorted(p.name for p in (salida / "senas").iterdir()) == ["-vid_00.json", "-vid_02.json"]
    assert all(p.stat().st_size < rm.TOPE for p in salida.rglob("*.json"))
    assert indice["elegida"] == "antes_limpia" and [v["clave"] for v in indice["versiones"]] == [
        "antes", "antes_limpia", "acercamiento", "acercamiento_limpia"]
    brazo, pies = indice["senas"]
    assert brazo["nota"] == "dos manos" and brazo["dos_manos"] and not brazo["manos_juntas"]
    assert pies["manos_juntas"] and pies["tapar"] == [[0.8, 0.5, 1.0, 1.0]]
    assert brazo["aspecto"] == round(626 / 360, 4) and brazo["cuadros"] == CUADROS


def test_las_coordenadas_compactas_regresan_a_los_puntos(escena):
    indice = _generar(escena)
    datos = json.loads((escena["salida"] / indice["senas"][0]["archivo"]).read_text())
    assert all(isinstance(x, int) for mano in datos["manos"] for x in mano)
    z = rm.cargar(escena["archivos"]["antes"])
    a, _ = rm.cortes(z)[0]
    for f in range(CUADROS):
        for s, estado, puntos in _manos_del_cuadro(datos, "antes", f):
            assert estado == rm.NORMAL and np.abs(puntos - z["manos"][a + f, s, :, :2]).max() <= 0.5 / rm.ESCALA + 1e-6
    assert len(datos["poses"]) == 1, "la pose no cambia con el acercamiento: se guarda una vez"
    nariz = datos["poses"][0][0][:2]
    assert nariz == [500, 200]
    assert datos["t0"] == 0.0 and datos["dt"] == pytest.approx(1 / 15, abs=1e-6)


def test_la_limpieza_se_marca_en_la_linea_de_tiempo(escena):
    indice = _generar(escena)
    brazo, pies = indice["senas"]
    assert brazo["confusiones"]["antes"] == [{"tipo": "cambio de lado", "desde": 5, "hasta": 6}]
    datos = json.loads((escena["salida"] / brazo["archivo"]).read_text())
    limpia = datos["versiones"]["antes_limpia"]
    assert limpia["cambios"] == {"5": ["cambio de lado"], "6": ["cambio de lado"]}
    assert datos["versiones"]["antes"]["cambios"] == limpia["cambios"], "también en la versión sin limpiar"
    assert [(s, estado) for s, estado, _ in _manos_del_cuadro(datos, "antes_limpia", 5)] == [(0, rm.MOVIDA)]
    assert [(s, estado) for s, estado, _ in _manos_del_cuadro(datos, "antes", 5)] == [(1, rm.NORMAL)]
    assert pies["confusiones"] == {"antes": [], "acercamiento": []} and all(not q for q in pies["quedan"].values())


def test_una_copia_que_quita_la_limpieza_sale_como_quitada(tmp_path):
    """En YO con acercamiento la copia del cuadro 9 cuenta como confusión: la seña de una mano entra a la página, y
    en la versión limpia la copia sale como quitada (con su motivo) y en la versión sin limpiar, como mano normal."""
    escena = _escena(tmp_path, copia_en_yo=True)
    indice = _generar(escena)
    yo = next(s for s in indice["senas"] if s["glosa"] == "YO")
    assert not yo["dos_manos"] and yo["confusiones"]["acercamiento"] == [{"tipo": "copia", "desde": 9, "hasta": 9}]
    datos = json.loads((escena["salida"] / yo["archivo"]).read_text())
    assert sorted((s, estado) for s, estado, _ in _manos_del_cuadro(datos, "acercamiento", 9)) == [(0, 0), (1, 0)]
    filas = datos["versiones"]["acercamiento_limpia"]["cuadros"][9]
    assert [f[:3] for f in filas if len(f) > 2] == [[filas[-1][0], 0, rm.QUITADA]] and filas[-1][3] == "copia"


def test_se_niega_si_la_version_limpia_no_es_la_limpieza_de_su_base(escena):
    escena["archivos"]["antes_limpia"] = escena["archivos"]["antes"]
    with pytest.raises(ValueError, match="extraer limpiar"):
        _generar(escena)


@pytest.mark.parametrize("base", rm.BASES)
def test_se_niega_si_la_base_ya_esta_limpia(escena, base):
    """Limpiar dos veces no cambia nada: con el archivo limpio como base (p. ej. datos/secuencias_canal.npz, que ya sale
    limpio) pasaría la comprobación de arriba y la página diría que la limpieza no cambia nada."""
    escena["archivos"][base] = escena["archivos"][base + "_limpia"]
    with pytest.raises(ValueError, match="--sin-limpieza"):
        _generar(escena)
    assert not (escena["salida"] / "indice.json").exists()


def test_sin_video_los_tiempos_salen_del_manifiesto():
    class Muestra:
        tramo, archivos, ident = (2.0, 2.0 + 11 / 15), ("no/existe.mp4",), "x/00"
    assert rm.tiempos(Muestra, CUADROS, 15.0, {}) == pytest.approx((2.0, 1 / 15, "aproximado"))
    t0, dt, fuente = rm.tiempos(Muestra, 20, 15.0, {})  # no cuadran: se reparten en el tramo
    assert (t0, fuente) == (2.0, "aproximado") and dt == pytest.approx((11 / 15) / 19)
    assert rm.fps_del_manifiesto({"resolucion": "626x360, 29 fps"}) == 29.0 and rm.fps_del_manifiesto({}) == 30.0
