"""Pruebas del Paso 46: lanzador de celdas y socket proxy (sin Docker real).

Docker se reemplaza por un "Docker de mentira" (httpx.MockTransport) que
guarda lo que le piden. Así se comprueba que el proxy:
    - solo crea contenedores con la imagen y las opciones fijas;
    - monta SOLO la carpeta de la artista y le da una red propia e interna;
    - nunca pasa la llave maestra a una celda;
    - rechaza ids o tokens manipulados y peticiones sin su token.
Las pruebas con Docker de verdad están en test_celdas_docker.py.
"""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from genevieve import cell_proxy, cell_runner
from genevieve.cell_proxy import DockerCells, ProxyConfig, cell_spec, create_proxy_app, network_name

LLAVE = "llave-maestra-de-prueba-que-nunca-debe-salir"
A, B = "ART-aaaaaaaaaaaa", "ART-bbbbbbbbbbbb"


class DockerFalso:
    """Imita las rutas de la API de Docker que usa el proxy."""

    def __init__(self):
        self.contenedores, self.redes, self.peticiones = {}, {}, []
        self.imagen = "sha256:imagen1"

    def __call__(self, request: httpx.Request) -> httpx.Response:
        ruta, metodo = request.url.path.removeprefix("/v1.45"), request.method
        self.peticiones.append((metodo, ruta))
        cuerpo = json.loads(request.content) if request.content else {}
        if metodo == "GET" and ruta.startswith("/networks/"):
            red = self.redes.get(ruta.split("/")[2])
            return httpx.Response(200, json=red) if red else httpx.Response(404)
        if metodo == "POST" and ruta == "/networks/create":
            self.redes[cuerpo["Name"]] = {"Name": cuerpo["Name"], "Internal": cuerpo["Internal"],
                                          "Labels": cuerpo["Labels"], "Containers": {}}
            return httpx.Response(201, json={"Id": "x"})
        if metodo == "POST" and ruta.endswith("/connect"):
            red = self.redes[ruta.split("/")[2]]
            red["Containers"][cuerpo["Container"]] = {"Name": cuerpo["Container"]}
            return httpx.Response(200)
        if metodo == "POST" and ruta.endswith("/disconnect"):
            return httpx.Response(200)
        if metodo == "DELETE" and ruta.startswith("/networks/"):
            return httpx.Response(204) if self.redes.pop(ruta.split("/")[2], None) else httpx.Response(404)
        if metodo == "GET" and ruta.startswith("/images/"):
            return httpx.Response(200, json={"Id": self.imagen})
        if metodo == "POST" and ruta == "/containers/create":
            nombre = request.url.params["name"]
            self.contenedores[nombre] = {"spec": cuerpo, "Image": self.imagen, "State": "created",
                                         "Config": {"Env": cuerpo["Env"], "Labels": cuerpo["Labels"]}}
            return httpx.Response(201, json={"Id": nombre})
        if metodo == "GET" and ruta == "/containers/json":
            return httpx.Response(200, json=[{"Labels": c["Config"]["Labels"], "State": c["State"]}
                                             for c in self.contenedores.values()])
        if ruta.startswith("/containers/") and ruta.endswith("/json") and metodo == "GET":
            c = self.contenedores.get(ruta.split("/")[2])
            return httpx.Response(200, json=c) if c else httpx.Response(404)
        if metodo == "POST" and ruta.endswith("/start"):
            c = self.contenedores.get(ruta.split("/")[2])
            if c is None:
                return httpx.Response(404)
            ya = c["State"] == "running"
            c["State"] = "running"
            return httpx.Response(304 if ya else 204)
        if metodo == "POST" and ruta.endswith("/stop"):
            c = self.contenedores.get(ruta.split("/")[2])
            if c is None:
                return httpx.Response(404)
            c["State"] = "exited"
            return httpx.Response(204)
        if metodo == "DELETE" and ruta.startswith("/containers/"):
            return httpx.Response(204) if self.contenedores.pop(ruta.split("/")[2], None) else httpx.Response(404)
        if metodo == "GET" and ruta == "/containers/json":
            return httpx.Response(200, json=[{"Labels": c["Config"]["Labels"], "State": c["State"]}
                                             for c in self.contenedores.values()])
        return httpx.Response(500)


@pytest.fixture
def docker():
    return DockerFalso()


@pytest.fixture
def celdas(docker):
    cliente = httpx.Client(transport=httpx.MockTransport(docker), base_url="http://docker/v1.45")
    return DockerCells(cliente, ProxyConfig(data_volume="vol-datos", reception_container="genevieve-web"))


def _token(artist_id):
    return cell_runner.cell_token(LLAVE, artist_id)


# --- El token de cada celda -------------------------------------------------------


def test_cada_celda_tiene_su_propio_token():
    assert _token(A) != _token(B) and len(_token(A)) == 64
    assert cell_runner.token_matches(LLAVE, A, _token(A))
    assert not cell_runner.token_matches(LLAVE, A, _token(B))   # el de otra no sirve
    assert not cell_runner.token_matches(LLAVE, A, "")
    assert not cell_runner.token_matches("otra-llave", A, _token(A))
    assert LLAVE not in _token(A)


# --- La forma fija de una celda ---------------------------------------------------


def test_la_celda_monta_solo_su_carpeta_y_tiene_red_propia():
    spec = cell_spec(A, _token(A), ProxyConfig(data_volume="vol-datos"))
    montajes = spec["HostConfig"]["Mounts"]
    assert {m["VolumeOptions"]["Subpath"] for m in montajes} == {f"accounts/{A}", "shared"}
    compartido = next(m for m in montajes if m["VolumeOptions"]["Subpath"] == "shared")
    assert compartido["ReadOnly"] is True
    assert spec["HostConfig"]["NetworkMode"] == network_name(A) == f"genevieve-celda-{A}"
    assert spec["Image"] == "genevieve:local" and spec["Cmd"] == ["python", "-m", "genevieve.cell_main"]
    assert not spec["HostConfig"].get("Privileged")
    # Nada de docker.sock, ni montajes del servidor.
    assert all(m["Type"] == "volume" for m in montajes)
    assert "docker.sock" not in json.dumps(spec)


def test_la_llave_maestra_nunca_entra_a_la_celda():
    spec = cell_spec(A, _token(A), ProxyConfig())
    texto = json.dumps(spec)
    assert LLAVE not in texto and "GENEVIEVE_SECRET_KEY" not in texto
    assert f"GENEVIEVE_CELL_TOKEN={_token(A)}" in spec["Env"]


@pytest.mark.parametrize("artista,token", [
    ("../ART-aaaaaaaaaaaa", "a" * 64), ("ART-AAAAAAAAAAAA", "a" * 64), (A, "corto"), (A, "z" * 64), (A, ""),
])
def test_ids_y_tokens_manipulados_se_rechazan(artista, token):
    with pytest.raises(ValueError):
        cell_spec(artista, token, ProxyConfig())


def test_la_red_de_cada_celda_es_interna():
    assert cell_proxy.network_spec(A)["Internal"] is True


# --- El proxy frente a Docker -----------------------------------------------------


def test_arrancar_crea_red_contenedor_y_conecta_la_recepcion(celdas, docker):
    celdas.start(A, _token(A))
    red = docker.redes[network_name(A)]
    assert red["Internal"] and "genevieve-web" in red["Containers"]
    assert docker.contenedores[f"celda-{A}"]["State"] == "running"
    # Otra artista: otra red, sin la celda de A dentro.
    celdas.start(B, _token(B))
    assert f"celda-{A}" not in docker.redes[network_name(B)]["Containers"]
    assert network_name(A) != network_name(B)


def test_arrancar_dos_veces_no_duplica(celdas, docker):
    celdas.start(A, _token(A))
    celdas.start(A, _token(A))
    assert len([p for p in docker.peticiones if p == ("POST", "/containers/create")]) == 1


def test_imagen_nueva_recrea_la_celda(celdas, docker):
    celdas.start(A, _token(A))
    docker.imagen = "sha256:imagen2"   # se desplegó una versión nueva
    celdas.start(A, _token(A))
    assert docker.contenedores[f"celda-{A}"]["Image"] == "sha256:imagen2"


def test_no_toca_un_contenedor_ajeno_con_el_mismo_nombre(celdas, docker):
    docker.contenedores[f"celda-{A}"] = {"Image": docker.imagen, "State": "running",
                                        "Config": {"Env": [f"GENEVIEVE_CELL_TOKEN={_token(A)}"], "Labels": {}}}
    with pytest.raises(RuntimeError):
        celdas.start(A, _token(A))


def test_detener_y_borrar(celdas, docker):
    celdas.start(A, _token(A))
    celdas.stop(A)
    assert docker.contenedores[f"celda-{A}"]["State"] == "exited"
    celdas.remove(A)
    assert f"celda-{A}" not in docker.contenedores and network_name(A) not in docker.redes
    celdas.remove(A)   # borrar algo que ya no existe no falla


# --- La API del proxy -------------------------------------------------------------


@pytest.fixture
def proxy(celdas):
    return TestClient(create_proxy_app(celdas, "token-del-proxy"))


AUT = {"Authorization": "Bearer token-del-proxy"}


def test_el_proxy_exige_su_token(proxy, docker):
    assert proxy.post(f"/celdas/{A}/arrancar", json={"token": _token(A)}).status_code == 401
    assert proxy.post(f"/celdas/{A}/arrancar", json={"token": _token(A)},
                      headers={"Authorization": "Bearer otro"}).status_code == 401
    assert proxy.get("/celdas").status_code == 401
    assert docker.peticiones == []


def test_el_proxy_no_acepta_otra_imagen_ni_opciones(proxy, docker):
    # Lo que venga de más en la petición se ignora: la forma la decide cell_spec().
    r = proxy.post(f"/celdas/{A}/arrancar", headers=AUT, json={
        "token": _token(A), "Image": "alpine", "HostConfig": {"Privileged": True, "Binds": ["/:/host"]}})
    assert r.status_code == 200
    spec = docker.contenedores[f"celda-{A}"]["spec"]
    assert spec["Image"] == "genevieve:local" and not spec["HostConfig"].get("Privileged")
    assert "Binds" not in spec["HostConfig"]


def test_el_proxy_rechaza_ids_raros(proxy, docker):
    assert proxy.post("/celdas/ART-xyz/arrancar", headers=AUT, json={"token": _token(A)}).status_code == 400
    assert proxy.post(f"/celdas/{A}/arrancar", headers=AUT, json={"token": "no"}).status_code == 400
    assert not docker.contenedores


def test_el_proxy_lista_solo_celdas(proxy):
    proxy.post(f"/celdas/{A}/arrancar", headers=AUT, json={"token": _token(A)})
    assert proxy.get("/celdas", headers=AUT).json() == {"celdas": [{"artist_id": A, "state": "running"}]}


def test_el_proxy_no_expone_docker(proxy):
    for ruta in ("/containers/json", "/v1.45/containers/json", "/images/json", "/docs", "/openapi.json"):
        assert proxy.get(ruta, headers=AUT).status_code == 404


# --- El lanzador de la recepción --------------------------------------------------


def test_lanzador_en_proceso_no_reenvia():
    lanzador = cell_runner.runner_from_env({}, LLAVE)
    assert isinstance(lanzador, cell_runner.InProcessRunner) and not lanzador.forwards
    with pytest.raises(Exception):
        lanzador.ensure("../malo")


def test_lanzador_docker_prende_y_espera_a_la_celda(proxy):
    salud = []

    def celda(request):
        salud.append(request.headers.get(cell_runner.TOKEN_HEADER))
        return httpx.Response(200 if len(salud) > 1 else 503)

    lanzador = cell_runner.DockerLocalRunner("http://proxy", "token-del-proxy", LLAVE, http=proxy,
                                             cell_http=httpx.Client(transport=httpx.MockTransport(celda)))
    assert lanzador.ensure(A) == f"http://celda-{A}:8000"
    assert salud[-1] == _token(A)   # la celda comprueba que es la recepción quien pregunta
    lanzador.stop(A)
    lanzador.remove(A)


def test_lanzador_docker_falla_con_claridad_si_la_celda_no_responde(proxy):
    lanzador = cell_runner.DockerLocalRunner("http://proxy", "token-del-proxy", LLAVE, http=proxy,
                                             cell_http=httpx.Client(transport=httpx.MockTransport(
                                                 lambda r: httpx.Response(503))), start_timeout=0.3)
    with pytest.raises(cell_runner.RunnerError, match="no respondió"):
        lanzador.ensure(A)


def test_lanzador_desconocido():
    with pytest.raises(cell_runner.RunnerError):
        cell_runner.runner_from_env({"GENEVIEVE_CELL_RUNNER": "kubernetes"}, LLAVE)
