"""Pruebas del Paso 46: la recepción reenvía a la celda y la celda solo atiende a su artista.

Sin Docker: cada celda es la MISMA aplicación en modo celda, corriendo en
memoria, y la recepción le habla por un transporte httpx en memoria que
reparte por nombre de celda (como haría la red de Docker).
"""

import json
import re
import shutil

import httpx
import pytest
from fastapi.testclient import TestClient

from genevieve import cell_main, cell_runner, cells, jobs, key_store
from genevieve.cell_main import Activity, CellIdentity, ReceptionClient
from genevieve.model_client import ModelError
from genevieve.paths import REPO_ROOT
from genevieve.web import ArtistContext, Settings, cell_settings_from_env, create_app, is_cell_path
from test_web import BASE, GoogleFalso, OpenRouterFalso, _csrf, _entrar
from genevieve.mailer import OutboxMailer
from cryptography.fernet import Fernet

LLAVE = Fernet.generate_key().decode()


class LanzadorEnMemoria:
    """Un lanzador que "prende" celdas en memoria y les reenvía por un transporte httpx."""

    forwards = True

    def __init__(self, data_root):
        self.data_root = data_root
        self.apps, self.prendidas, self.quitadas, self.vistas = {}, [], [], []
        self.transport = httpx.ASGITransport(app=self._repartir)

    async def _repartir(self, scope, receive, send):
        if scope["type"] == "http":
            host = dict(scope["headers"]).get(b"host", b"").decode().split(":")[0]
            self.vistas.append({k.decode(): v.decode() for k, v in scope["headers"]})
            await self.apps[host](scope, receive, send)
        else:
            await self.apps[next(iter(self.apps))](scope, receive, send)

    def ensure(self, artist_id):
        nombre = cells.cell_name(artist_id).lower()   # los nombres de red no distinguen mayúsculas
        if nombre not in self.apps:
            identidad = CellIdentity(artist_id, cell_runner.cell_token(LLAVE, artist_id), "http://recepcion")
            self.apps[nombre] = create_app(Settings(base_url=BASE, database_url="", data_root=self.data_root,
                                                    cell=identidad))
            self.prendidas.append(artist_id)
        return f"http://{cells.cell_name(artist_id)}:8000"

    def wake(self, artist_id):
        self.ensure(artist_id)

    def stop(self, artist_id):
        pass

    def remove(self, artist_id):
        self.quitadas.append(artist_id)


@pytest.fixture
def lanzador(tmp_path):
    return LanzadorEnMemoria(tmp_path / "accounts")


@pytest.fixture
def recepcion(tmp_path, lanzador):
    settings = Settings(base_url=BASE, database_url=f"sqlite:///{tmp_path / 'g.db'}",
                        data_root=tmp_path / "accounts", master_key=LLAVE, google=GoogleFalso(),
                        openrouter=OpenRouterFalso(), mailer=OutboxMailer(), runner=lanzador)
    yield create_app(settings)
    cells.close_all()


def _navegador(app):
    return TestClient(app, base_url=BASE, headers={"origin": BASE}, follow_redirects=False)


@pytest.fixture
def artista(recepcion):
    cliente = _navegador(recepcion)
    _entrar(cliente)
    artist_id = re.search(r"ART-[0-9a-f]{12}", cliente.get("/").text).group(0)
    return cliente, artist_id


# --- Qué rutas son de la celda -----------------------------------------------------


@pytest.mark.parametrize("ruta,es_celda", [
    ("/", True), ("/material", True), ("/material/MED-0123456789ab/ficha", True), ("/trabajos/JOB-1", True),
    ("/propuestas/x/aprobar", True), ("/editado/DER-0123456789ab", True), ("/perfil/crear", True),
    ("/material/s3/iniciar", False), ("/entrar", False), ("/ajustes", False), ("/cuenta/borrar", False),
    ("/admin/lista-de-espera", False), ("/interno/celda/ART-0123456789ab/contexto", False), ("/static/app.css", False),
])
def test_rutas_de_la_celda(ruta, es_celda):
    assert is_cell_path(ruta) is es_celda


# --- Reenvío ------------------------------------------------------------------------


def test_el_inicio_lo_dibuja_su_celda(artista, lanzador):
    cliente, artist_id = artista
    respuesta = cliente.get("/")
    assert respuesta.status_code == 200 and artist_id in respuesta.text
    assert lanzador.prendidas == [artist_id]
    # Las cabeceras de seguridad las pone la recepción también a lo reenviado.
    assert "content-security-policy" in respuesta.headers


def test_sin_sesion_no_se_prende_ninguna_celda(recepcion, lanzador):
    respuesta = _navegador(recepcion).get("/material")
    assert respuesta.status_code == 303 and respuesta.headers["location"].startswith("/entrar")
    assert lanzador.prendidas == []


def test_la_cookie_de_sesion_no_viaja_a_la_celda(artista, lanzador):
    cliente, artist_id = artista
    cliente.get("/")
    vistas = lanzador.vistas[-1]
    assert "__Host-genevieve=" not in vistas.get("cookie", "")
    assert vistas["x-genevieve-celda-token"] == cell_runner.cell_token(LLAVE, artist_id)
    contexto = ArtistContext.decode(vistas["x-genevieve-contexto"])
    assert contexto.artist_id == artist_id and contexto.has_consent and not contexto.model_connected


def test_el_navegador_no_puede_hacerse_pasar_por_la_recepcion(artista, lanzador):
    cliente, artist_id = artista
    falso = ArtistContext("ART-000000000000", "x", "MX", True, True, False).encode()
    cliente.get("/", headers={"X-Genevieve-Contexto": falso, "X-Genevieve-Celda-Token": "a" * 64})
    vistas = lanzador.vistas[-1]
    assert ArtistContext.decode(vistas["x-genevieve-contexto"]).artist_id == artist_id
    assert vistas["x-genevieve-celda-token"] == cell_runner.cell_token(LLAVE, artist_id)


def test_dos_artistas_dos_celdas(recepcion, lanzador):
    a, b = _navegador(recepcion), _navegador(recepcion)
    _entrar(a, "a@ejemplo.mx")
    _entrar(b, "b@ejemplo.mx")
    id_a = re.search(r"ART-[0-9a-f]{12}", a.get("/").text).group(0)
    id_b = re.search(r"ART-[0-9a-f]{12}", b.get("/").text).group(0)
    assert sorted(lanzador.prendidas) == sorted([id_a, id_b])


def test_pedir_un_trabajo_lo_guarda_en_su_celda(artista, recepcion):
    cliente, artist_id = artista
    # Sin llave de modelo, la recepción (por el contexto) no deja encolar.
    sin_llave = cliente.post("/trabajos", data={"csrf_token": _csrf(cliente), "task": "hola", "autonomy": 1})
    assert sin_llave.status_code == 400 and "OpenRouter" in sin_llave.text
    key_store.save_model_key(recepcion.state.engine, LLAVE, artist_id, "sk-or-v1-falsa")
    carpeta = recepcion.state.settings.data_root / artist_id
    shutil.copy(REPO_ROOT / "data" / "synthetic" / "artist_profile.json", carpeta / "artist_profile.json")
    pedido = cliente.post("/trabajos", data={"csrf_token": _csrf(cliente), "task": "hola", "autonomy": 1})
    assert pedido.status_code == 303
    celda = cells.cell_for(artist_id, recepcion.state.settings.data_root).engine
    assert [j.task for j in jobs.list_jobs(celda, artist_id)] == ["hola"]


def test_un_formulario_sin_csrf_lo_rechaza_la_celda(artista):
    cliente, _ = artista
    assert cliente.post("/perfil/objetivo", data={"description": "x"}).status_code == 403


def test_borrar_la_cuenta_quita_su_celda(artista, lanzador):
    cliente, artist_id = artista
    from test_web import _csrf as csrf_de
    csrf = re.search(r'name="csrf_token" value="([^"]+)"', cliente.get("/cuenta/borrar").text).group(1)
    respuesta = cliente.post("/cuenta/borrar", data={"csrf_token": csrf, "confirm": "BORRAR"})
    assert respuesta.status_code == 303 and lanzador.quitadas == [artist_id]


def test_si_la_celda_no_prende_se_avisa(recepcion, lanzador, artista, monkeypatch):
    cliente, _ = artista

    def falla(artist_id):
        raise cell_runner.RunnerError("no")

    monkeypatch.setattr(lanzador, "ensure", falla)
    respuesta = cliente.get("/material")
    assert respuesta.status_code == 503 and "despertando" in respuesta.text


# --- La celda por dentro -------------------------------------------------------------


@pytest.fixture
def celda(tmp_path):
    artist_id = "ART-aaaaaaaaaaaa"
    from genevieve.workspace import create_workspace
    create_workspace(artist_id, tmp_path / "accounts")
    identidad = CellIdentity(artist_id, cell_runner.cell_token(LLAVE, artist_id), "http://recepcion")
    app = create_app(Settings(base_url=BASE, database_url="", data_root=tmp_path / "accounts", cell=identidad))
    yield app, artist_id
    cells.close_all()


def _cabeceras(artist_id, token=None, contexto=True):
    c = {cell_runner.TOKEN_HEADER: token or cell_runner.cell_token(LLAVE, artist_id), cell_runner.ARTIST_HEADER: artist_id,
         "origin": BASE}
    if contexto:
        c[cell_runner.CONTEXT_HEADER] = ArtistContext(artist_id, "csrf-de-prueba", "MX", False, True, False).encode()
    return c


def test_la_celda_no_abre_la_base_de_la_recepcion(celda):
    app, _ = celda
    assert app.state.engine is None


def test_la_celda_exige_su_token(celda):
    app, artist_id = celda
    cliente = TestClient(app, base_url=BASE, follow_redirects=False)
    assert cliente.get("/salud").status_code == 403
    assert cliente.get("/salud", headers=_cabeceras(artist_id, token="b" * 64)).status_code == 403
    otra = "ART-bbbbbbbbbbbb"
    assert cliente.get("/salud", headers={**_cabeceras(artist_id), cell_runner.ARTIST_HEADER: otra}).status_code == 403
    assert cliente.get("/salud", headers=_cabeceras(artist_id)).status_code == 200


def test_la_celda_no_atiende_rutas_de_la_recepcion(celda):
    app, artist_id = celda
    cliente = TestClient(app, base_url=BASE, follow_redirects=False)
    for ruta in ("/entrar", "/ajustes", "/cuenta/exportar", "/admin/lista-de-espera", "/material/s3/estado",
                 "/interno/celda/ART-aaaaaaaaaaaa/contexto"):
        assert cliente.get(ruta, headers=_cabeceras(artist_id)).status_code == 404, ruta


def test_la_celda_dibuja_con_el_contexto(celda):
    app, artist_id = celda
    cliente = TestClient(app, base_url=BASE, follow_redirects=False)
    assert cliente.get("/", headers=_cabeceras(artist_id)).status_code == 200
    # Sin contexto no hay sesión: a entrar (en la recepción).
    assert cliente.get("/", headers=_cabeceras(artist_id, contexto=False)).status_code == 303


def test_un_contexto_de_otra_artista_no_vale(celda):
    app, artist_id = celda
    cliente = TestClient(app, base_url=BASE, follow_redirects=False)
    cabeceras = _cabeceras(artist_id)
    cabeceras[cell_runner.CONTEXT_HEADER] = ArtistContext("ART-bbbbbbbbbbbb", "x", "MX", True, True, False).encode()
    assert cliente.get("/", headers=cabeceras).status_code == 303


def test_la_configuracion_de_la_celda_no_tiene_secretos():
    env = {"GENEVIEVE_CELL_ARTIST": "ART-aaaaaaaaaaaa", "GENEVIEVE_CELL_TOKEN": "c" * 64,
           "GENEVIEVE_SECRET_KEY": LLAVE, "GENEVIEVE_BASE_URL": BASE}
    settings = cell_settings_from_env(env)
    assert settings.master_key == "" and settings.cell.artist_id == "ART-aaaaaaaaaaaa"
    with pytest.raises(SystemExit):
        cell_settings_from_env({"GENEVIEVE_CELL_ARTIST": "ART-aaaaaaaaaaaa"})


# --- Lo que la celda le pide a la recepción ---------------------------------------------


def test_contexto_interno_solo_con_el_token_de_esa_celda(artista, recepcion):
    cliente, artist_id = artista
    interno = TestClient(recepcion, base_url="http://genevieve-web:8000")
    ruta = f"/interno/celda/{artist_id}/contexto"
    assert interno.get(ruta).status_code == 403
    assert interno.get(ruta, headers={cell_runner.TOKEN_HEADER: cell_runner.cell_token(LLAVE, "ART-bbbbbbbbbbbb")}
                       ).status_code == 403
    datos = interno.get(ruta, headers={cell_runner.TOKEN_HEADER: cell_runner.cell_token(LLAVE, artist_id)}).json()
    assert datos == {"region": "MX", "language": "es", "model_connected": False}
    assert LLAVE not in json.dumps(datos)


def _relevo(tmp_path, respuestas):
    """La recepción con un OpenRouter de mentira detrás del intermediario."""
    vistas = []

    def openrouter(request):
        vistas.append(request)
        return httpx.Response(200, json=respuestas)

    settings = Settings(base_url=BASE, database_url=f"sqlite:///{tmp_path / 'r.db'}", data_root=tmp_path / "accounts",
                        master_key=LLAVE, mailer=OutboxMailer(),
                        model_relay_transport=httpx.MockTransport(openrouter))
    return create_app(settings), vistas


def test_el_intermediario_agrega_la_llave_y_exige_modelos_gratuitos(tmp_path):
    app, vistas = _relevo(tmp_path, {"choices": [{"message": {"content": "hola"}}]})
    from genevieve.accounts import register_artist
    cuenta, _ = register_artist(app.state.engine, "MX", tmp_path / "accounts")
    key_store.save_model_key(app.state.engine, LLAVE, cuenta.id, "sk-or-v1-de-la-artista")
    interno = TestClient(app, base_url="http://genevieve-web:8000")
    ruta = f"/interno/celda/{cuenta.id}/modelo/chat/completions"
    token = cell_runner.cell_token(LLAVE, cuenta.id)
    cuerpo = {"model": "x/y:free", "models": ["x/y:free"], "messages": [{"role": "user", "content": "hi"}],
              "max_tokens": 999999, "provider": {"allow": "todo"}}
    assert interno.post(ruta, json=cuerpo).status_code == 403
    r = interno.post(ruta, json=cuerpo, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200 and r.json()["choices"][0]["message"]["content"] == "hola"
    enviado = vistas[-1]
    assert enviado.headers["authorization"] == "Bearer sk-or-v1-de-la-artista"
    assert set(json.loads(enviado.content)) == {"model", "models", "messages"}   # nada de campos extra
    caro = interno.post(ruta, json={**cuerpo, "model": "openai/gpt-5"}, headers={"Authorization": f"Bearer {token}"})
    assert caro.status_code == 400 and len(vistas) == 1


def test_la_celda_usa_el_intermediario_como_modelo(tmp_path):
    app, vistas = _relevo(tmp_path, {"choices": [{"message": {"content": "listo"}}]})
    from genevieve.accounts import register_artist
    cuenta, _ = register_artist(app.state.engine, "MX", tmp_path / "accounts")
    key_store.save_model_key(app.state.engine, LLAVE, cuenta.id, "sk-or-v1-de-la-artista")
    identidad = CellIdentity(cuenta.id, cell_runner.cell_token(LLAVE, cuenta.id), "http://genevieve-web:8000")
    modelo = ReceptionClient(identidad).model()
    assert modelo.api_key == identidad.token and "sk-or" not in repr(modelo)
    # El cliente real usa urllib; aquí basta con comprobar que apunta a la recepción.
    assert modelo.base_url == f"http://genevieve-web:8000/interno/celda/{cuenta.id}/modelo"


# --- El worker y el apagado de la celda ---------------------------------------------------


class RecepcionFalsa:
    def __init__(self, contexto):
        self.contexto = contexto

    def context(self):
        if isinstance(self.contexto, Exception):
            raise self.contexto
        return self.contexto

    def model(self):
        raise ModelError("sin red en la prueba")


def test_el_worker_de_la_celda(celda):
    app, artist_id = celda
    cell = cells.cell_for(artist_id, app.state.settings.data_root)
    assert cell_main.run_once(cell, RecepcionFalsa({})) is None
    jobs.enqueue(cell.engine, artist_id, "uno")
    hecho = cell_main.run_once(cell, RecepcionFalsa({"model_connected": False}))
    assert hecho.status == "error" and "OpenRouter" in hecho.stop_reason
    jobs.enqueue(cell.engine, artist_id, "dos")
    hecho = cell_main.run_once(cell, RecepcionFalsa(cell_main.ReceptionError("caída")))
    assert hecho.status == "error" and "vuelve a pedirlo" in hecho.stop_reason
    jobs.enqueue(cell.engine, artist_id, "tres")
    hecho = cell_main.run_once(cell, RecepcionFalsa({"model_connected": True, "region": "MX", "language": "es"}))
    assert hecho.status == "error" and "primero crea tu perfil" in hecho.stop_reason


def test_la_celda_se_apaga_sola_sin_uso_y_sin_trabajos(celda):
    app, artist_id = celda
    cell = cells.cell_for(artist_id, app.state.settings.data_root)
    actividad = Activity()
    assert not cell_main.should_stop(actividad, cell, idle_seconds=900)
    actividad.last -= 1000
    assert cell_main.should_stop(actividad, cell, idle_seconds=900)
    jobs.enqueue(cell.engine, artist_id, "pendiente")
    assert not cell_main.should_stop(actividad, cell, idle_seconds=900)   # con trabajo pendiente, sigue


def test_cada_peticion_cuenta_como_uso_pero_la_revision_de_salud_no(celda):
    app, artist_id = celda
    cliente = TestClient(app, base_url=BASE, follow_redirects=False)
    app.state.activity.last -= 1000
    cliente.get("/salud", headers=_cabeceras(artist_id))
    assert app.state.activity.idle_for() > 900   # la recepción preguntando "¿estás?" no la mantiene prendida
    cliente.get("/", headers=_cabeceras(artist_id))
    assert app.state.activity.idle_for() < 5
