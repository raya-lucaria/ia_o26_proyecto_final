"""La app: predice, rechaza lo inválido sin traza y no depende de `datos/`."""
import json
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

import pytest

import main
from app.prediccion import ENTRENAMIENTO, LARGO_MAXIMO, PESOS, Predictor, SmilesInvalido

RAIZ = Path(__file__).resolve().parent.parent
CAFEINA = "CN1C=NC2=C1C(=O)N(C(=O)N2C)C"


@pytest.fixture(scope="module")
def predictor():
    return Predictor()


@pytest.fixture(scope="module")
def url(predictor):
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), main.crear_manejador(predictor))
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{servidor.server_port}"
    servidor.shutdown()
    servidor.server_close()


def pedir(direccion):
    try:
        with urllib.request.urlopen(direccion) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def test_cafeina_da_una_probabilidad(predictor):
    r = predictor.predecir(CAFEINA)
    assert len(r["por_modelo"]) == 5
    assert all(0 <= p <= 1 for p in r["por_modelo"])
    assert r["probabilidad"] == pytest.approx(sum(r["por_modelo"]) / 5)
    assert r["desviacion"] >= 0
    # La cafeína está en B3DB: su vecino más parecido es ella misma.
    assert r["etiqueta_b3db"] is not None
    assert r["similitud_maxima"] == 1.0


def test_una_sal_predice_lo_mismo_que_su_molecula(predictor):
    """La entrada pasa por la misma estandarización que el entrenamiento."""
    sal = predictor.predecir("CC(=O)Oc1ccccc1C(=O)[O-].[Na+]")
    neutra = predictor.predecir("CC(=O)Oc1ccccc1C(=O)O")
    assert sal["estandarizada"]
    assert sal["por_modelo"] == neutra["por_modelo"]


@pytest.mark.parametrize("texto", ["", "   ", "hola", "C1CC", "C(C)(C)(C)(C)C", "C" * (LARGO_MAXIMO + 1)])
def test_smiles_invalido(predictor, texto):
    with pytest.raises(SmilesInvalido):
        predictor.predecir(texto)


def test_pagina_y_api(url):
    estado, html = pedir(url + "/")
    assert estado == 200 and "no apta para uso clínico" in html and "<svg" not in html
    estado, html = pedir(f"{url}/?smiles={quote(CAFEINA)}")
    assert estado == 200 and "<svg" in html and "~0.49" in html
    assert "Lo superan 5 de los 5 modelos" in html
    estado, cuerpo = pedir(f"{url}/api/prediccion?smiles={quote(CAFEINA)}")
    assert estado == 200 and 0 <= json.loads(cuerpo)["probabilidad"] <= 1


def test_smiles_invalido_en_la_pagina_sin_traza_ni_html_inyectado(url):
    estado, html = pedir(f"{url}/?smiles={quote('<script>x</script>')}")
    assert estado == 400
    assert "no es un SMILES válido" in html
    assert "Traceback" not in html and "<script>" not in html


def test_los_archivos_de_la_app_caben_en_el_repo():
    pesos = sorted(PESOS.iterdir())
    assert [p.name for p in pesos] == [f"fold_{k}.joblib" for k in range(5)]
    assert all(p.stat().st_size < 5 * 1024 * 1024 for p in [*pesos, ENTRENAMIENTO])


def test_la_app_no_lee_datos_ni_modelos(tmp_path):
    """Corre en una copia sin `datos/` ni `modelos/`, vigilando cada `open`."""
    ocultos = shutil.ignore_patterns("__pycache__")
    for carpeta in ("app", "src"):
        shutil.copytree(RAIZ / carpeta, tmp_path / carpeta, ignore=ocultos)
    shutil.copy(RAIZ / "main.py", tmp_path)
    codigo = f"""
import sys
from pathlib import Path
raiz = Path.cwd().resolve()
abiertos = []
sys.addaudithook(lambda e, a: abiertos.append(a[0]) if e == "open" and isinstance(a[0], str) else None)
import main
main.bloque_resultado(main.Predictor().predecir({CAFEINA!r}))
propios = [Path(p).resolve().relative_to(raiz) for p in abiertos if Path(p).resolve().is_relative_to(raiz)]
assert any(p.parts[:2] == ("app", "pesos") for p in propios), propios
assert not [p for p in propios if p.parts[0] in ("datos", "modelos")], propios
"""
    r = subprocess.run([sys.executable, "-c", codigo], cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
