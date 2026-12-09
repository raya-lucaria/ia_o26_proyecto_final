"""La revisión debe detectar modelos alterados y páginas faltantes."""

import hashlib
from io import BytesIO
from urllib.error import HTTPError

import pytest

from lsm.revisar_demo import revisar


def test_revisa_paginas_y_huellas():
    modelo = b"modelo correcto"
    archivos = {"index.html": b"<!doctype html><title>Inicio</title>",
                "web/index.html": b"<!doctype html><title>Demo</title>",
                "modelos/palabras.json": modelo}
    huellas = {"palabras.json": (len(modelo), hashlib.sha256(modelo).hexdigest()[:16])}

    def abrir(url, timeout):
        return BytesIO(archivos[url.removeprefix("https://demo/")])

    resultado = revisar("https://demo/", ["index.html", "web/index.html"], huellas, abrir)
    assert len(resultado["archivos"]) == 3
    assert resultado["archivos"][-1]["bytes"] == len(modelo)

    archivos["modelos/palabras.json"] = b"modelo alterado"
    with pytest.raises(ValueError, match="tamaño/SHA-256 incorrectos"):
        revisar("https://demo/", ["index.html", "web/index.html"], huellas, abrir)


def test_informa_pagina_ausente():
    def abrir(url, timeout):
        raise HTTPError(url, 404, "Not Found", None, None)

    with pytest.raises(ValueError, match="web/grabar.html: HTTP Error 404"):
        revisar("https://demo/", ["web/grabar.html"], {}, abrir)


def test_informe_conserva_huellas_y_errores_sin_dar_por_buena_la_demo():
    def abrir(url, timeout):
        return BytesIO(b"modelo viejo")
    r = revisar("https://demo/", [], {"palabras.json": (2, "abcd")}, abrir, estricto=False)
    assert r["correcto"] is False
    assert r["archivos"] == []
    assert r["errores"][0]["bytes"] == len(b"modelo viejo")
    assert r["errores"][0]["sha256"] == hashlib.sha256(b"modelo viejo").hexdigest()
    assert r["errores"][0]["esperado"] == (2, "abcd")


def test_cli_guarda_informe_y_sale_con_error(tmp_path, monkeypatch):
    import json
    import lsm.revisar_demo as modulo
    ruta = tmp_path / "informe.json"
    monkeypatch.setattr("sys.argv", ["revisar_demo", "--salida", str(ruta)])
    monkeypatch.setattr(modulo, "revisar", lambda **kwargs: {
        "correcto": False, "errores": [{"ruta": "modelos/palabras.json", "error": "huella distinta"}]})
    with pytest.raises(SystemExit) as e:
        modulo.main()
    assert e.value.code == 1
    assert json.loads(ruta.read_text())["correcto"] is False
