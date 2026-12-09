"""Paso 48: el contrato de CellRunner, el mismo para cada lanzador (pruebas de conformidad).

La recepción solo conoce esta interfaz. Si un lanzador nuevo (p. ej. Fargate, trabajo futuro)
pasa estas pruebas, se puede cambiar por configuración sin tocar el resto de Genevieve.
"""

import inspect

import httpx
import pytest
from fastapi.testclient import TestClient

from genevieve import cell_runner
from genevieve.cell_proxy import DockerCells, ProxyConfig, create_proxy_app
from genevieve.workspace import WorkspaceError, create_workspace
from test_lanzador import DockerFalso, LLAVE
from test_recepcion_celda import LanzadorEnMemoria

A = "ART-aaaaaaaaaaaa"
B = "ART-bbbbbbbbbbbb"
METODOS = ("ensure", "wake", "stop", "remove")


def _en_proceso(tmp_path):
    return cell_runner.InProcessRunner()


def _docker_local(tmp_path):
    docker = DockerFalso()
    cliente = httpx.Client(transport=httpx.MockTransport(docker), base_url="http://docker/v1.45")
    proxy = TestClient(create_proxy_app(DockerCells(cliente, ProxyConfig()), "token-del-proxy"))
    celdas = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200)))
    lanzador = cell_runner.DockerLocalRunner("http://proxy", "token-del-proxy", LLAVE, http=proxy, cell_http=celdas)
    lanzador.docker = docker
    return lanzador


def _en_memoria(tmp_path):
    for artista in (A, B):
        create_workspace(artista, tmp_path)
    return LanzadorEnMemoria(tmp_path)


LANZADORES = {"proceso": _en_proceso, "docker": _docker_local, "memoria": _en_memoria}


@pytest.fixture(params=sorted(LANZADORES))
def lanzador(request, tmp_path):
    return LANZADORES[request.param](tmp_path)


def test_cumple_la_interfaz(lanzador):
    assert isinstance(lanzador.forwards, bool)
    for metodo in METODOS:
        assert list(inspect.signature(getattr(lanzador, metodo)).parameters) == ["artist_id"], metodo


def test_ensure_devuelve_una_direccion_si_reenvia(lanzador):
    direccion = lanzador.ensure(A)
    if lanzador.forwards:
        assert direccion.startswith("http://") and direccion.endswith(":8000")
        assert direccion != lanzador.ensure(B)   # cada artista, su celda
    else:
        assert direccion == ""


def test_ensure_es_idempotente(lanzador):
    assert lanzador.ensure(A) == lanzador.ensure(A)


def test_ciclo_de_vida_completo(lanzador):
    lanzador.ensure(A)
    lanzador.wake(A)
    lanzador.stop(A)
    lanzador.ensure(A)   # vuelve a prender después de apagarse
    lanzador.remove(A)


@pytest.mark.parametrize("artista", ["", "ART-123", "../ART-aaaaaaaaaaaa", "ART-AAAAAAAAAAAA", "x" * 16])
def test_rechaza_ids_raros(tmp_path, artista):
    # Solo los lanzadores reales: el de memoria es un ayudante de pruebas.
    for fabrica in (_en_proceso, _docker_local):
        lanzador = fabrica(tmp_path)
        for metodo in METODOS:
            with pytest.raises((ValueError, WorkspaceError, cell_runner.RunnerError)):
                getattr(lanzador, metodo)(artista)


def test_docker_borrar_no_deja_contenedor(tmp_path):
    lanzador = _docker_local(tmp_path)
    lanzador.ensure(A)
    assert f"celda-{A}" in lanzador.docker.contenedores
    lanzador.remove(A)
    assert f"celda-{A}" not in lanzador.docker.contenedores


# --- Elegir lanzador por configuración ---------------------------------------------------


def test_por_defecto_es_en_proceso():
    assert isinstance(cell_runner.runner_from_env({}, LLAVE), cell_runner.InProcessRunner)
    assert isinstance(cell_runner.runner_from_env({"GENEVIEVE_CELL_RUNNER": "proceso"}, LLAVE),
                      cell_runner.InProcessRunner)


def test_docker_por_configuracion():
    lanzador = cell_runner.runner_from_env({"GENEVIEVE_CELL_RUNNER": "docker",
                                            "GENEVIEVE_CELL_PROXY_URL": "http://cell-proxy:2375",
                                            "GENEVIEVE_CELL_PROXY_TOKEN": "t" * 64}, LLAVE)
    assert isinstance(lanzador, cell_runner.DockerLocalRunner) and lanzador.forwards


def test_fargate_es_trabajo_futuro_y_falla_al_arrancar():
    with pytest.raises(NotImplementedError, match="CELDAS_FARGATE.md"):
        cell_runner.runner_from_env({"GENEVIEVE_CELL_RUNNER": "fargate"}, LLAVE)


def test_fargate_declara_la_misma_interfaz():
    clase = cell_runner.FargateRunner
    assert clase.forwards is True
    for metodo in METODOS:
        assert list(inspect.signature(getattr(clase, metodo)).parameters) == ["self", "artist_id"], metodo


def test_fargate_no_toca_aws():
    import genevieve.cell_runner as modulo
    fuente = inspect.getsource(modulo)
    assert "boto3" not in fuente and "botocore" not in fuente


def test_lanzador_desconocido():
    with pytest.raises(cell_runner.RunnerError):
        cell_runner.runner_from_env({"GENEVIEVE_CELL_RUNNER": "kubernetes"}, LLAVE)


def test_la_app_no_arranca_con_fargate(tmp_path):
    from genevieve.web import settings_from_env
    with pytest.raises(NotImplementedError):
        settings_from_env({"GENEVIEVE_CELL_RUNNER": "fargate", "GENEVIEVE_BASE_URL": "http://localhost:8000",
                           "GENEVIEVE_DATABASE_URL": f"sqlite:///{tmp_path / 'g.db'}",
                           "GENEVIEVE_DATA_ROOT": str(tmp_path), "GENEVIEVE_SECRET_KEY": "x" * 44})
