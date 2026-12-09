"""El sitio publicado conserva web/ junto a modelos/ para que las rutas ../modelos/ sirvan."""

import re
import shutil
import hashlib
from pathlib import Path

import pytest

from lsm.publicar_demo import MODELOS, RAIZ, armar_sitio


@pytest.fixture
def proyecto_falso(tmp_path, monkeypatch):
    raiz = tmp_path / "proyecto"
    shutil.copytree(RAIZ / "web", raiz / "web")
    shutil.copy2(RAIZ / "LICENSE", raiz / "LICENSE")
    (raiz / "modelos").mkdir()
    for modelo in MODELOS:
        (raiz / "modelos" / modelo).write_text("{}")
    monkeypatch.setattr("lsm.descargar_modelos.HUELLAS", {
        nombre: (2, hashlib.sha256(b"{}").hexdigest()[:16]) for nombre in MODELOS})
    return raiz


def test_rutas_de_las_paginas_existen_en_el_sitio(proyecto_falso, tmp_path):
    sitio = tmp_path / "sitio"
    armar_sitio(sitio, proyecto_falso)
    for js in (sitio / "web").glob("*.js"):
        for ruta in re.findall(r'"(\.\./modelos/[^"]+)"', js.read_text(encoding="utf-8")):
            assert (sitio / "web" / ruta).resolve().is_file(), f"{js.name} pide {ruta}"
    assert (sitio / ".nojekyll").exists()
    assert "web/index.html" in (sitio / "index.html").read_text(encoding="utf-8")


def test_creditos_citan_los_datasets(proyecto_falso, tmp_path):
    sitio = tmp_path / "sitio"
    armar_sitio(sitio, proyecto_falso)
    leeme = (sitio / "README.md").read_text(encoding="utf-8")
    for doi in ("10.17632/6rj76z6y3n.1", "10.17632/g45jkzys4f.1", "10.5281/zenodo.10067508", "10.5281/zenodo.18330565"):
        assert doi in leeme
    assert "CC BY 4.0" in leeme


def test_falla_si_falta_un_modelo(proyecto_falso, tmp_path):
    (proyecto_falso / "modelos" / "palabras.json").unlink()
    with pytest.raises(FileNotFoundError, match="palabras.json"):
        armar_sitio(tmp_path / "sitio", proyecto_falso)


def test_no_copia_datos_personales_ni_de_mas(proyecto_falso, tmp_path):
    (proyecto_falso / "modelos" / "palabras_solo_uaemex.json").write_text("{}")
    archivos = armar_sitio(tmp_path / "sitio", proyecto_falso)
    nombres = {Path(a).name for a in archivos}
    assert "palabras_solo_uaemex.json" not in nombres
    assert not any(n.endswith((".npz", ".csv", ".jpg", ".mp4")) for n in nombres)


@pytest.mark.parametrize("contenido", ["modelo viejo", "[]"])
def test_rechaza_modelo_distinto_sin_borrar_el_sitio_anterior(proyecto_falso, tmp_path, contenido):
    sitio = tmp_path / "sitio"
    sitio.mkdir()
    anterior = sitio / "anterior.txt"
    anterior.write_text("conservar")
    (proyecto_falso / "modelos" / "palabras.json").write_text(contenido)
    with pytest.raises(ValueError, match="palabras.json"):
        armar_sitio(sitio, proyecto_falso)
    assert anterior.read_text() == "conservar"


def test_publicar_no_contacta_github_si_los_modelos_no_son_validos(proyecto_falso, monkeypatch):
    import lsm.publicar_demo as modulo
    original = modulo.armar_sitio
    monkeypatch.setattr(modulo, "armar_sitio", lambda destino: original(destino, proyecto_falso))
    llamadas = []
    monkeypatch.setattr(modulo, "_asegurar_repo", lambda repo: llamadas.append("repo"))
    monkeypatch.setattr(modulo, "_subir", lambda *args: llamadas.append("push"))
    (proyecto_falso / "modelos" / "palabras.json").write_text("modelo viejo")
    with pytest.raises(ValueError, match="palabras.json"):
        modulo.publicar()
    assert llamadas == []
