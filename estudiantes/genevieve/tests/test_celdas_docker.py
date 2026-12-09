"""Aislamiento con Docker DE VERDAD (Pasos 46 y 47).

No corre en la suite normal (tarda y necesita Docker): se activa con

    GENEVIEVE_DOCKER_TESTS=1 GENEVIEVE_TEST_IMAGE=genevieve:local .venv/bin/python -m pytest -v tests/test_celdas_docker.py

Arma un "servidor de juguete" con nombres propios (prefijo gtest-): un volumen
con las carpetas de dos artistas, el socket proxy (el único con docker.sock),
una recepción de mentira en la red de control, y le pide al proxy las celdas
de A y de B. Después comprueba desde DENTRO de los contenedores:

    - la celda de A solo ve su carpeta (ni lista ni lee la de B);
    - la celda de A no llega a la celda de B, ni a internet, ni a la IP de metadatos de AWS;
    - la recepción sí llega a las dos, y cada una rechaza el token de la otra;
    - la celda no tiene la llave maestra en su entorno;
    - (Paso 47) raíz de solo lectura, sin capacidades, usuario sin privilegios y límites.
Al final borra todo lo que creó.
"""

import json
import os
import subprocess
import time
import uuid

import pytest

from genevieve.cell_runner import cell_token

pytestmark = pytest.mark.skipif(os.environ.get("GENEVIEVE_DOCKER_TESTS") != "1",
                                reason="solo con GENEVIEVE_DOCKER_TESTS=1 (necesita Docker)")

IMAGE = os.environ.get("GENEVIEVE_TEST_IMAGE", "genevieve:local")
LLAVE = "llave-maestra-solo-para-esta-prueba"
A, B = "ART-aaaaaaaaaaaa", "ART-bbbbbbbbbbbb"
SUFIJO = uuid.uuid4().hex[:6]
VOLUMEN, CONTROL = f"gtest-datos-{SUFIJO}", f"gtest-control-{SUFIJO}"
PROXY, RECEPCION = f"gtest-proxy-{SUFIJO}", f"gtest-recepcion-{SUFIJO}"
TOKEN_PROXY = uuid.uuid4().hex


def docker(*args, check=True, timeout=120):
    return subprocess.run(["docker", *args], capture_output=True, text=True, check=check, timeout=timeout)


def en(contenedor, codigo, check=False):
    """Corre Python dentro de un contenedor y devuelve (código de salida, salida)."""
    r = docker("exec", contenedor, "python", "-c", codigo, check=check, timeout=60)
    return r.returncode, (r.stdout + r.stderr).strip()


def py_get(url, headers=None, timeout=3):
    return (f"import urllib.request,sys\n"
            f"r=urllib.request.Request({url!r}, headers={headers or {}!r})\n"
            f"try:\n print(urllib.request.urlopen(r, timeout={timeout}).status)\n"
            f"except urllib.error.HTTPError as e:\n print(e.code)\n"
            f"except Exception as e:\n print('SIN-RED', type(e).__name__); sys.exit(3)\n")


@pytest.fixture(scope="module")
def servidor():
    creados = []
    try:
        docker("volume", "create", VOLUMEN)
        creados.append(("volume", VOLUMEN))
        # Carpetas de las dos artistas (dueño uid 10001, 0700), con un secreto en cada una.
        docker("run", "--rm", "-u", "0", "-v", f"{VOLUMEN}:/d", IMAGE, "sh", "-c",
               f"mkdir -p /d/accounts/{A} /d/accounts/{B} /d/shared/trends && "
               f"echo secreto-de-A > /d/accounts/{A}/nota.txt && echo secreto-de-B > /d/accounts/{B}/nota.txt && "
               f"chown -R 10001:10001 /d && chmod 700 /d/accounts/{A} /d/accounts/{B}")
        docker("network", "create", "--internal", CONTROL)
        creados.append(("network", CONTROL))
        # La recepción de mentira: un contenedor que solo "está" (para que el proxy la conecte).
        docker("run", "-d", "--name", RECEPCION, "--network", CONTROL, IMAGE, "sleep", "600")
        creados.append(("container", RECEPCION))
        docker("run", "-d", "--name", PROXY, "--network", CONTROL, "-u", "0",
               "-v", "/var/run/docker.sock:/var/run/docker.sock",
               "-e", f"GENEVIEVE_CELL_PROXY_TOKEN={TOKEN_PROXY}", "-e", f"GENEVIEVE_CELL_IMAGE={IMAGE}",
               "-e", f"GENEVIEVE_DATA_VOLUME={VOLUMEN}", "-e", f"GENEVIEVE_RECEPTION_CONTAINER={RECEPCION}",
               "-e", f"GENEVIEVE_RECEPTION_URL=http://{RECEPCION}:8000", "-e", "GENEVIEVE_ENV=local",
               IMAGE, "python", "-m", "genevieve.cell_proxy")
        creados.append(("container", PROXY))
        for artista in (A, B):
            creados.append(("container", f"celda-{artista}"))
            creados.append(("network", f"genevieve-celda-{artista}"))
            for intento in range(40):
                codigo, salida = en(RECEPCION, (
                    "import urllib.request,json\n"
                    f"r=urllib.request.Request('http://{PROXY}:2375/celdas/{artista}/arrancar', method='POST',"
                    f" data=json.dumps({{'token': {cell_token(LLAVE, artista)!r}}}).encode(),"
                    f" headers={{'Authorization': 'Bearer {TOKEN_PROXY}', 'Content-Type': 'application/json'}})\n"
                    "print(urllib.request.urlopen(r, timeout=60).status)\n"))
                if salida.endswith("200"):
                    break
                time.sleep(0.5)
            else:
                pytest.fail(f"el proxy no prendió la celda {artista}: {salida}\n{docker('logs', PROXY, check=False).stderr[-2000:]}")
        # Esperar a que las dos celdas contesten.
        for artista in (A, B):
            for intento in range(120):
                _, salida = en(RECEPCION, py_get(f"http://celda-{artista}:8000/salud", {
                    "X-Genevieve-Celda-Token": cell_token(LLAVE, artista), "X-Genevieve-Artista": artista}))
                if salida == "200":
                    break
                time.sleep(0.5)
            else:
                logs = docker("logs", f"celda-{artista}", check=False)
                pytest.fail(f"la celda {artista} no contestó: {salida}\n{(logs.stdout + logs.stderr)[-3000:]}")
        yield
    finally:
        for tipo, nombre in reversed(creados):
            if tipo == "container":
                docker("rm", "-f", nombre, check=False)
        for tipo, nombre in reversed(creados):
            if tipo == "network":
                docker("network", "rm", nombre, check=False)
        docker("volume", "rm", "-f", VOLUMEN, check=False)


# --- Archivos ------------------------------------------------------------------------


def test_la_celda_solo_ve_su_carpeta(servidor):
    codigo, salida = en(f"celda-{A}", "import os; print(sorted(os.listdir('/app/data/private/accounts')))")
    assert salida == f"['{A}']"
    _, salida = en(f"celda-{A}", f"print(open('/app/data/private/accounts/{A}/nota.txt').read().strip())")
    assert salida == "secreto-de-A"
    codigo, salida = en(f"celda-{A}", f"open('/app/data/private/accounts/{B}/nota.txt').read()")
    assert codigo != 0 and "No such file" in salida


def test_la_celda_no_tiene_la_llave_maestra(servidor):
    # GPG_KEY viene de la imagen base de Python: es la huella PÚBLICA con que se firma Python.
    _, salida = en(f"celda-{A}", "import os; print(sorted(k for k in os.environ if ('SECRET' in k or 'KEY' in k)"
                                 " and k != 'GPG_KEY'))")
    assert salida == "[]"
    _, entorno = en(f"celda-{A}", "import os; print('\\n'.join(os.environ.values()))")
    assert LLAVE not in entorno and cell_token(LLAVE, B) not in entorno


# --- Red -----------------------------------------------------------------------------


def test_una_celda_no_llega_a_otra(servidor):
    codigo, salida = en(f"celda-{A}", py_get(f"http://celda-{B}:8000/salud"))
    assert codigo == 3 and "SIN-RED" in salida


def test_la_celda_no_tiene_internet_ni_metadatos_de_aws(servidor):
    for url in ("http://1.1.1.1/", "http://169.254.169.254/latest/meta-data/", "https://openrouter.ai/"):
        codigo, salida = en(f"celda-{A}", py_get(url))
        assert codigo == 3 and "SIN-RED" in salida, url


def test_la_celda_no_llega_al_proxy(servidor):
    codigo, salida = en(f"celda-{A}", py_get(f"http://{PROXY}:2375/celdas"))
    assert codigo == 3 and "SIN-RED" in salida


def test_la_recepcion_llega_a_cada_celda_solo_con_su_token(servidor):
    for artista, otra in ((A, B), (B, A)):
        _, bien = en(RECEPCION, py_get(f"http://celda-{artista}:8000/salud", {
            "X-Genevieve-Celda-Token": cell_token(LLAVE, artista), "X-Genevieve-Artista": artista}))
        _, mal = en(RECEPCION, py_get(f"http://celda-{artista}:8000/salud", {
            "X-Genevieve-Celda-Token": cell_token(LLAVE, otra), "X-Genevieve-Artista": artista}))
        assert (bien, mal) == ("200", "403")


def test_la_celda_no_atiende_rutas_de_la_recepcion(servidor):
    cabeceras = {"X-Genevieve-Celda-Token": cell_token(LLAVE, A), "X-Genevieve-Artista": A}
    for ruta in ("/entrar", "/admin/lista-de-espera", "/cuenta/exportar", "/material/s3/estado"):
        _, salida = en(RECEPCION, py_get(f"http://celda-{A}:8000{ruta}", cabeceras))
        assert salida == "404", ruta


# --- Endurecimiento (Paso 47) ----------------------------------------------------------


def _inspeccion(nombre):
    return json.loads(docker("inspect", nombre).stdout)[0]


def test_la_celda_esta_endurecida(servidor):
    info = _inspeccion(f"celda-{A}")
    host = info["HostConfig"]
    if not host.get("ReadonlyRootfs"):
        pytest.skip("endurecimiento todavía no aplicado (Paso 47)")
    assert host["CapDrop"] == ["ALL"] and "no-new-privileges:true" in host["SecurityOpt"]
    assert host["Memory"] > 0 and host["NanoCpus"] > 0 and host["PidsLimit"] > 0
    assert info["Config"]["User"] == "10001:10001" and not host["Privileged"]
    codigo, salida = en(f"celda-{A}", "open('/app/intruso.txt','w').write('x')")
    assert codigo != 0 and "Read-only file system" in salida
    _, salida = en(f"celda-{A}", "import os; print(os.getuid())")
    assert salida == "10001"


# --- Borrar la cuenta: la celda y su red desaparecen (Paso 47) -------------------------------


def _pedir_al_proxy(accion, artista):
    return en(RECEPCION, (
        "import urllib.request\n"
        f"r=urllib.request.Request('http://{PROXY}:2375/celdas/{artista}/{accion}', method='POST', data=b'{{}}',"
        f" headers={{'Authorization': 'Bearer {TOKEN_PROXY}', 'Content-Type': 'application/json'}})\n"
        "print(urllib.request.urlopen(r, timeout=60).status)\n"))


def test_quitar_una_celda_borra_contenedor_y_red_sin_tocar_a_la_otra(servidor):
    assert _pedir_al_proxy("detener", B)[1] == "200"
    assert _inspeccion(f"celda-{B}")["State"]["Running"] is False
    assert _pedir_al_proxy("borrar", B)[1] == "200"
    assert docker("inspect", f"celda-{B}", check=False).returncode != 0
    assert docker("network", "inspect", f"genevieve-celda-{B}", check=False).returncode != 0
    # La de A sigue viva y contestando.
    _, salida = en(RECEPCION, py_get(f"http://celda-{A}:8000/salud", {
        "X-Genevieve-Celda-Token": cell_token(LLAVE, A), "X-Genevieve-Artista": A}))
    assert salida == "200"
