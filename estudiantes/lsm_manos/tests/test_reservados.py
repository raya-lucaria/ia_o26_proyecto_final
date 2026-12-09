"""Nada que entrene el modelo publicado puede tocar la prueba final (B1): uaemex-10, uaemex-11
y todas las sesiones p4. Con datos sintéticos: ninguna prueba abre datos reservados."""

import json
import sys

import numpy as np
import pytest

from lsm.palabras import exportar, importar_propios
from lsm.palabras.conjunto import Secuencias
from lsm.palabras.reservados import rechazar_reservadas

# p1 y p2 con una sesión de desarrollo y una de T5 (validación): T5 no se bloquea.
LIMPIAS = {"uaemex-01": "uaemex-01/0", "iteso-0": "Comer/12", "propio-p1": "sesion_p1_2026-12-05-16-41",
           "propio-p2": "sesion_p2_2026-12-02-22-49"}


def _datos(extra=()):
    """Tres señas por persona; `extra` agrega (persona, sesión) a los limpios."""
    filas = [(p, s) for p, s in [*LIMPIAS.items(), *extra] for _ in range(3)]
    persona = np.array([p for p, _ in filas])
    ident = np.array([f"{s}/{k:04d}" for k, (_, s) in enumerate(filas)])
    glosa = np.array([f"G{k % 3}" for k in range(len(filas))])
    return Secuencias(np.zeros((len(filas), 2, 2)), glosa, persona, np.array([p.split("-")[0] for p in persona]),
                      ident)


def test_los_datos_de_desarrollo_y_de_validacion_pasan():
    rechazar_reservadas(_datos())


@pytest.mark.parametrize("persona", ["uaemex-10", "uaemex-11", "propio-p4"])
def test_atrapa_a_cada_persona_reservada(persona):
    with pytest.raises(ValueError, match=persona):
        rechazar_reservadas(_datos([(persona, f"{persona}/x")]))


def test_atrapa_una_sesion_p4_importada_con_otro_alias():
    with pytest.raises(ValueError, match="sesion_p4_2026-12-06-10-00"):
        rechazar_reservadas(_datos([("propio-p1", "sesion_p4_2026-12-06-10-00")]))


class _NoEntrenar:
    """Si entrenar_final llega a entrenar, la prueba falla con otro error (no ValueError)."""

    def __init__(self, *a, **k):
        pass

    def ajustar(self, *a, **k):
        raise AssertionError("entrenó con datos reservados")


@pytest.mark.parametrize("extra", [("propio-p4", "sesion_p4_2026-12-03-19-02"),
                                   ("propio-p1", "sesion_p4_2026-12-06-10-00")])
def test_entrenar_final_falla_antes_de_entrenar(monkeypatch, extra):
    """Una sesión p4 que viniera en --propios: uaemex-10 y 11 se quitan, la p4 no se puede quitar."""
    datos = _datos([extra, ("uaemex-10", "uaemex-10/x"), ("uaemex-11", "uaemex-11/x")])
    monkeypatch.setattr(exportar, "cargar", lambda *a, **k: datos)
    monkeypatch.setattr(exportar, "MODELO_PAGINA", _NoEntrenar)
    with pytest.raises(ValueError, match="sesion_p4_"):
        exportar.entrenar_final(["uaemex.npz", "propios.npz"], "recortes.npz")


def test_entrenar_final_sin_reservadas_entrena_sin_uaemex_10_ni_11(monkeypatch):
    datos = _datos([("uaemex-10", "uaemex-10/x"), ("uaemex-11", "uaemex-11/x")])
    visto = {}

    class Modelo(_NoEntrenar):
        def ajustar(self, X, y, K, persona):
            visto["personas"] = set(persona)
            return self

    monkeypatch.setattr(exportar, "cargar", lambda *a, **k: datos)
    monkeypatch.setattr(exportar, "MODELO_PAGINA", Modelo)
    monkeypatch.setattr(exportar, "modelo_a_json", lambda modelo, glosas: {"glosas": glosas})
    monkeypatch.setattr(exportar, "compactar", lambda d: d)
    assert exportar.entrenar_final(["uaemex.npz"], "recortes.npz") == {"glosas": ["G0", "G1", "G2"]}
    assert visto["personas"] == set(LIMPIAS)


def _sesion(carpeta, nombre, alias):
    """Sesión sintética de grabar.html: dos repeticiones de tres cuadros."""
    cuadro = {"cuerpo": [[0.5, 0.5, 0.0, 1.0]] * 33, "manos": [[[0.4, 0.6, 0.0]] * 21, None],
              "cuerpo3d": [[0.0, 0.0, 0.0]] * 33, "manos3d": [[[0.0, 0.0, 0.0]] * 21, None]}
    ruta = carpeta / f"{nombre}.json"
    ruta.write_text(json.dumps({"alias": alias, "aspecto": 4 / 3,
                                "muestras": [{"glosa": g, "cuadros": [cuadro] * 3} for g in ("YO", "COMER")]}))
    return ruta


def test_importar_sesiones_no_reservadas(tmp_path):
    salida = tmp_path / "secuencias_propias.npz"
    sesiones = [_sesion(tmp_path, "sesion_p1_2026-12-05-16-41", "p1"), _sesion(tmp_path, "sesion_p2_x", "p2")]
    assert importar_propios.importar(sesiones, salida) == (4, 2)
    with np.load(salida) as z:
        assert sorted(set(z["persona"])) == ["p1", "p2"]


@pytest.mark.parametrize("nombre, alias", [("sesion_p4_2026-12-03-19-02", "p4"),  # la de B1
                                           ("sesion_p4_2026-12-06-10-00", "p1"),  # alias cambiado
                                           ("sesion_renombrada", "p4")])  # archivo renombrado
def test_importar_rechaza_p4_sin_la_opcion(tmp_path, nombre, alias):
    salida = tmp_path / "secuencias_propias.npz"
    sesiones = [_sesion(tmp_path, "sesion_p1_x", "p1"), _sesion(tmp_path, nombre, alias)]
    with pytest.raises(ValueError, match=nombre):
        importar_propios.importar(sesiones, salida)
    assert not salida.exists()


def test_prueba_final_convierte_solo_las_p4_a_un_archivo_aparte(tmp_path):
    p4 = [_sesion(tmp_path, "sesion_p4_2026-12-03-19-02", "p4"), _sesion(tmp_path, "sesion_p4_2026-12-06-10-00", "p4")]
    salida = tmp_path / "secuencias_prueba_final.npz"
    assert importar_propios.importar(p4, salida, prueba_final=True) == (4, 1)
    with np.load(salida) as z:
        assert set(z["persona"]) == {"p4"}
    with pytest.raises(ValueError, match="prueba_final"):  # sin la opción, ni se escribe ahí ni se pisa
        importar_propios.importar([_sesion(tmp_path, "sesion_p1_x", "p1")], salida)
    with np.load(salida) as z:
        assert set(z["persona"]) == {"p4"}
    mezcla = tmp_path / "mezcla_prueba_final.npz"
    with pytest.raises(ValueError, match="sesion_p1_x"):
        importar_propios.importar(p4 + [_sesion(tmp_path, "sesion_p1_x", "p1")], mezcla, prueba_final=True)
    for nombre in ("secuencias_propias.npz", "otra.npz"):
        with pytest.raises(ValueError, match="prueba_final"):
            importar_propios.importar(p4, tmp_path / nombre, prueba_final=True)
        assert not (tmp_path / nombre).exists()
    assert not mezcla.exists()


@pytest.mark.parametrize("nombre, opcion, esperado", [
    ("sesion_p4_2026-12-03-19-02", [], None),
    ("sesion_p4_2026-12-03-19-02", ["--prueba-final"], "datos/secuencias_prueba_final.npz"),
    ("sesion_p1_2026-12-05-16-41", [], "datos/secuencias_propias.npz")])
def test_main_por_omision(tmp_path, monkeypatch, nombre, opcion, esperado):
    """Sin la opción, una p4 detiene el programa y una p1 va a secuencias_propias.npz (el uso de
    siempre); con la opción, la p4 va a secuencias_prueba_final.npz."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "datos").mkdir()
    ruta = _sesion(tmp_path, nombre, nombre.split("_")[1])
    monkeypatch.setattr(sys, "argv", ["importar_propios", str(ruta), *opcion])
    if esperado is None:
        with pytest.raises(SystemExit):
            importar_propios.main()
    else:
        importar_propios.main()
        assert (tmp_path / esperado).is_file()
    assert sorted(p.name for p in (tmp_path / "datos").iterdir()) == ([] if esperado is None else [esperado[6:]])
