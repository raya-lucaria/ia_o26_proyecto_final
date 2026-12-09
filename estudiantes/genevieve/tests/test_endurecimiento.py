"""Pruebas del Paso 47: celdas endurecidas, secretos fuera, migraciones y respaldos por celda.

La prueba con Docker de verdad (raíz de solo lectura, usuario 10001, etc.) está en
test_celdas_docker.py::test_la_celda_esta_endurecida.
"""

import re
import sqlite3
from pathlib import Path

import httpx
import pytest

from genevieve import backup, cell_main, cell_migration, cell_proxy, cell_runner, cells
from genevieve.cell_proxy import DockerCells, ProxyConfig, cell_spec
from genevieve.workspace import create_workspace
from test_lanzador import DockerFalso

RAIZ = Path(__file__).resolve().parents[1]
LLAVE = "llave-maestra-de-prueba"
A = "ART-aaaaaaaaaaaa"


def _token(artist_id=A):
    return cell_runner.cell_token(LLAVE, artist_id)


# --- La forma endurecida de una celda -------------------------------------------------


def test_la_celda_va_endurecida():
    host = cell_spec(A, _token(), ProxyConfig())["HostConfig"]
    assert host["ReadonlyRootfs"] is True
    assert host["CapDrop"] == ["ALL"] and "CapAdd" not in host
    assert host["SecurityOpt"] == ["no-new-privileges:true"] and host["Privileged"] is False
    assert host["Memory"] == host["MemorySwap"] == 1024 * 2**20   # sin swap extra
    assert host["NanoCpus"] == 1_000_000_000 and host["PidsLimit"] == 256
    assert "noexec" in host["Tmpfs"]["/tmp"] and "nosuid" in host["Tmpfs"]["/tmp"]
    assert host["IpcMode"] == "private" and "Runtime" not in host
    assert cell_spec(A, _token(), ProxyConfig())["User"] == "10001:10001"


def test_limites_y_gvisor_por_configuracion():
    config = ProxyConfig.from_env({"GENEVIEVE_CELL_MEMORY_MB": "512", "GENEVIEVE_CELL_CPUS": "0.5",
                                   "GENEVIEVE_CELL_PIDS": "64", "GENEVIEVE_CELL_RUNTIME": "runsc"})
    host = cell_spec(A, _token(), config)["HostConfig"]
    assert host["Memory"] == 512 * 2**20 and host["NanoCpus"] == 500_000_000 and host["PidsLimit"] == 64
    assert host["Runtime"] == "runsc"


@pytest.mark.parametrize("runtime", ["nvidia", "privileged", "runc --privileged", "kata"])
def test_solo_runtimes_conocidos(runtime):
    with pytest.raises(SystemExit):
        ProxyConfig.from_env({"GENEVIEVE_CELL_RUNTIME": runtime})


def test_la_celda_no_tiene_red_de_salida():
    spec = cell_proxy.network_spec(A)
    assert spec["Internal"] is True and spec["Driver"] == "bridge"
    assert cell_spec(A, _token(), ProxyConfig())["HostConfig"]["NetworkMode"] == spec["Name"]


def test_un_cambio_de_forma_recrea_la_celda():
    docker = DockerFalso()
    cliente = httpx.Client(transport=httpx.MockTransport(docker), base_url="http://docker/v1.45")
    DockerCells(cliente, ProxyConfig()).start(A, _token())
    primera = docker.contenedores[f"celda-{A}"]["spec"]["Labels"][cell_proxy.SHAPE_LABEL]
    # Mismos límites: no se recrea.
    DockerCells(cliente, ProxyConfig()).start(A, _token())
    assert sum(1 for p in docker.peticiones if p == ("POST", "/containers/create")) == 1
    # Límites nuevos (o una celda de antes del endurecimiento): se recrea con la forma nueva.
    DockerCells(cliente, ProxyConfig(memory_bytes=512 * 2**20)).start(A, _token())
    assert docker.contenedores[f"celda-{A}"]["spec"]["Labels"][cell_proxy.SHAPE_LABEL] != primera
    assert docker.contenedores[f"celda-{A}"]["spec"]["HostConfig"]["Memory"] == 512 * 2**20


def test_rotar_la_llave_maestra_recrea_la_celda():
    a = cell_spec(A, cell_runner.cell_token("vieja", A), ProxyConfig())["Labels"][cell_proxy.SHAPE_LABEL]
    b = cell_spec(A, cell_runner.cell_token("nueva", A), ProxyConfig())["Labels"][cell_proxy.SHAPE_LABEL]
    assert a != b


# --- Secretos: nunca dentro de una celda ------------------------------------------------


@pytest.mark.parametrize("secreto", cell_main.FORBIDDEN_ENV)
def test_la_celda_no_arranca_con_secretos(secreto):
    with pytest.raises(SystemExit, match=secreto):
        cell_main.refuse_secrets({secreto: "algo"})
    cell_main.refuse_secrets({secreto: ""})   # vacía no cuenta


def test_la_especificacion_no_lleva_ningun_secreto():
    texto = repr(cell_spec(A, _token(), ProxyConfig.from_env({"GENEVIEVE_SECRET_KEY": LLAVE})))
    for nombre in cell_main.FORBIDDEN_ENV:
        assert nombre not in texto
    assert LLAVE not in texto


# --- Migraciones por celda -----------------------------------------------------------------


def test_la_celda_migra_su_base_al_arrancar(tmp_path):
    raiz = tmp_path / "accounts"
    create_workspace(A, raiz)
    base = cells.cell_db_path(cells.workspace_for(A, raiz)) if hasattr(cells, "workspace_for") else raiz / A / "cell.db"
    # Una base vieja SIN tablas ni versión (como si la hubiera dejado una versión anterior a medias).
    sqlite3.connect(base).execute("CREATE TABLE nada (x)").connection.commit()
    cell_main.migrate_own_database(A, raiz)
    con = sqlite3.connect(base)
    assert con.execute("SELECT version_num FROM alembic_version").fetchone() == (cells.CELL_SCHEMA_HEAD,)
    assert {"jobs", "incoming_uploads"} <= {r[0] for r in con.execute("SELECT name FROM sqlite_master")}
    # Sin base todavía, no hace nada (la crea cell_for al abrir la celda).
    otra = "ART-bbbbbbbbbbbb"
    create_workspace(otra, raiz)
    cell_main.migrate_own_database(otra, raiz)
    assert not (raiz / otra / "cell.db").exists()
    cells.close_all()


def test_una_base_creada_por_la_app_se_migra_sin_errores(tmp_path):
    raiz = tmp_path / "accounts"
    create_workspace(A, raiz)
    cells.cell_for(A, raiz)
    cells.close_all()
    cell_main.migrate_own_database(A, raiz)   # ya sellada en la cabeza: no hay nada que hacer


# --- Respaldos de todas las celdas ------------------------------------------------------------


def test_el_respaldo_diario_incluye_las_celdas(tmp_path, monkeypatch, capsys):
    raiz = tmp_path / "accounts"
    create_workspace(A, raiz)
    cells.cell_for(A, raiz)
    base = tmp_path / "g.db"
    sqlite3.connect(base).execute("CREATE TABLE t (x)").connection.commit()
    monkeypatch.setenv("GENEVIEVE_DATABASE_URL", f"sqlite:///{base}")
    monkeypatch.setenv("GENEVIEVE_DATA_ROOT", str(raiz))
    monkeypatch.setattr(backup, "DEFAULT_SNAPSHOT_DIR", tmp_path / "copias")
    monkeypatch.setattr(backup.snapshot, "__defaults__", (f"sqlite:///{base}", tmp_path / "copias"))
    monkeypatch.setattr(backup.snapshot_cells, "__defaults__", (raiz, tmp_path / "copias"))
    backup.main()
    assert "copias coherentes de las celdas: 1" in capsys.readouterr().out
    assert (tmp_path / "copias" / "cells" / f"{A}.db").exists()
    cells.close_all()


# --- El servidor: quién tiene qué ---------------------------------------------------------------


def _leer(nombre):
    """El archivo sin sus comentarios (lo que cuenta es la configuración, no lo que la explica)."""
    lineas = (RAIZ / nombre).read_text(encoding="utf-8").splitlines()
    return "\n".join(l for l in lineas if not l.lstrip().startswith("#")) + "\n"


def _servicio(compose, nombre):
    return re.search(rf"\n  {nombre}:\n(.*?)(?=\n  \w[\w-]*:\n|\nvolumes:)", compose, re.S).group(1)


def test_solo_el_proxy_tiene_docker_sock():
    compose = _leer("docker-compose.yml")
    assert compose.count("docker.sock") == 2   # una sola línea: origen y destino del montaje
    proxy = _servicio(compose, "cell-proxy")
    assert "/var/run/docker.sock:/var/run/docker.sock" in proxy
    for nombre in ("migrate", "web", "worker", "caddy", "backup"):
        assert "docker.sock" not in _servicio(compose, nombre), nombre
    assert "docker.sock" not in compose.split("services:")[0]


def test_el_proxy_va_endurecido_y_sin_secretos():
    proxy = _servicio(_leer("docker-compose.yml"), "cell-proxy")
    assert "read_only: true" in proxy and "cap_drop: [ALL]" in proxy and "no-new-privileges:true" in proxy
    assert "env_file" not in proxy and "SECRET_KEY" not in proxy and "ports:" not in proxy
    assert "networks: [control]" in proxy


def test_la_red_de_control_no_tiene_internet():
    assert re.search(r"\n  control:\n    internal: true", _leer("docker-compose.yml"))


def test_restic_no_copia_bases_vivas_de_las_celdas():
    respaldo = _servicio(_leer("docker-compose.yml"), "backup")
    assert "--exclude '/data/accounts/*/cell.db'" in respaldo
    assert "--exclude '/data/accounts/*/cell.db-wal'" in respaldo


def test_caddy_no_deja_entrar_a_interno():
    caddy = _leer("deploy/Caddyfile")
    assert "@interno path /interno/*" in caddy and "respond @interno 404" in caddy
    assert caddy.index("respond @interno 404") < caddy.index("reverse_proxy web:8000")


# --- Exportar y borrar con celdas en contenedores ---------------------------------------------


def test_exportar_con_celdas_trae_lo_que_hizo_la_celda(tmp_path):
    import io
    import json
    import shutil as sh
    import zipfile

    from genevieve import jobs, key_store
    from genevieve.mailer import OutboxMailer
    from genevieve.paths import REPO_ROOT
    from genevieve.web import Settings, create_app
    from test_recepcion_celda import LLAVE as LLAVE_RC, LanzadorEnMemoria, _navegador
    from test_web import BASE, GoogleFalso, OpenRouterFalso, _csrf, _entrar

    lanzador = LanzadorEnMemoria(tmp_path / "accounts")
    app = create_app(Settings(base_url=BASE, database_url=f"sqlite:///{tmp_path / 'g.db'}",
                              data_root=tmp_path / "accounts", master_key=LLAVE_RC, google=GoogleFalso(),
                              openrouter=OpenRouterFalso(), mailer=OutboxMailer(), runner=lanzador))
    cliente = _navegador(app)
    _entrar(cliente)
    artist_id = re.search(r"ART-[0-9a-f]{12}", cliente.get("/").text).group(0)
    key_store.save_model_key(app.state.engine, LLAVE_RC, artist_id, "sk-or-v1-falsa")
    sh.copy(REPO_ROOT / "data" / "synthetic" / "artist_profile.json", tmp_path / "accounts" / artist_id)
    assert cliente.post("/trabajos", data={"csrf_token": _csrf(cliente), "task": "desde la celda",
                                           "autonomy": 1}).status_code == 303
    zip_ = zipfile.ZipFile(io.BytesIO(cliente.get("/cuenta/exportar").content))
    cuenta = json.loads(zip_.read("cuenta.json"))
    assert [j["task"] for j in cuenta["jobs"]] == ["desde la celda"]
    assert "carpeta/artist_profile.json" in zip_.namelist()
    assert not any("cell.db" in n for n in zip_.namelist())
    cells.close_all()


# --- Paso 49: lo que encontró la demo con el stack completo ---------------------------------


def test_la_recepcion_crea_la_carpeta_de_tendencias_si_hay_celdas(tmp_path):
    # En un volumen nuevo no existía `shared/` y Docker no podía prender ninguna celda.
    from genevieve.web import Settings, create_app
    from test_recepcion_celda import LanzadorEnMemoria

    compartida = tmp_path / "shared"
    create_app(Settings(base_url="http://localhost:8000", database_url=f"sqlite:///{tmp_path / 'g.db'}",
                        data_root=tmp_path / "accounts", shared_root=compartida,
                        runner=LanzadorEnMemoria(tmp_path / "accounts")))
    assert compartida.is_dir()


def test_sin_celdas_no_crea_nada_de_mas(tmp_path):
    from genevieve.web import Settings, create_app

    create_app(Settings(base_url="http://localhost:8000", database_url=f"sqlite:///{tmp_path / 'g.db'}",
                        data_root=tmp_path / "accounts", shared_root=tmp_path / "shared"))
    assert not (tmp_path / "shared").exists()


def test_el_proxy_registra_el_motivo_de_docker():
    falso = DockerFalso()

    def docker(request):
        if request.url.path.endswith("/start"):
            return httpx.Response(404, json={"message": "cannot access path /x/shared"})
        return falso(request)
    cliente = httpx.Client(transport=httpx.MockTransport(docker), base_url="http://docker/v1.45")
    with pytest.raises(RuntimeError, match="cannot access path"):
        DockerCells(cliente, ProxyConfig()).start(A, _token())


def test_la_demo_es_solo_local():
    demo = _leer("docker-compose.demo.yml")
    assert '"127.0.0.1:8000:8000"' in demo                    # solo esta computadora
    assert "docker.sock" not in demo and "env_file" not in demo
    assert "GENEVIEVE_ENV: local" in demo
    assert 'profiles: ["solo-servidor"]' in demo              # sin Caddy
    # El compose del servidor sigue igual por defecto: imagen, volumen y .env de siempre.
    compose = _leer("docker-compose.yml")
    assert "${GENEVIEVE_IMAGE:-genevieve:local}" in compose
    assert "${GENEVIEVE_DATA_VOLUME:-genevieve-os_genevieve-data}" in compose
    assert "env_file: ${GENEVIEVE_ENV_FILE:-.env}" in compose
