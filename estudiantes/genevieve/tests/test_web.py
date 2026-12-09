"""Pruebas de la aplicación web (src/genevieve/web.py), de punta a punta (Día 7).

Se usa el cliente de pruebas de FastAPI sobre "https://testserver", con
Google y OpenRouter FALSOS y el buzón de prueba: nada sale a internet y
no se gasta ningún token.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_web.py
"""

# re: sacar el enlace del correo de prueba.
import re

# parse_qs y urlsplit: leer los parámetros de una dirección.
from urllib.parse import parse_qs, urlsplit

import pytest

# Fernet: la clave maestra de prueba.
from cryptography.fernet import Fernet

# El cliente de pruebas de FastAPI (usa httpx, sin red).
from fastapi.testclient import TestClient

from genevieve import key_store
from genevieve.accounts import SUSPENDED, set_status
from genevieve.auth import AuthError
from genevieve.mailer import OutboxMailer
from genevieve.web import SESSION_COOKIE, Settings, create_app, safe_next

BASE = "https://testserver"
CLAVE = "sk-or-v1-" "CLAVE-FALSA-DE-LA-ARTISTA-000"


class GoogleFalso:
    """Imita a Google: devuelve los datos que se le digan, si el nonce coincide."""

    def __init__(self):
        self.datos = {"sub": "g-1", "email": "a@ejemplo.mx", "email_verified": True}
        self.nonces = []

    def authorization_url(self, state, nonce, verifier):
        self.nonces.append(nonce)
        return f"https://google.test/auth?state={state}"

    def fetch_claims(self, code, verifier, nonce):
        if code != "buen-codigo" or nonce not in self.nonces:
            raise AuthError("code rechazado")
        return dict(self.datos)


class OpenRouterFalso:
    def authorization_url(self, callback_url, verifier):
        return f"https://openrouter.test/auth?callback_url={callback_url}"

    def exchange_code(self, code, verifier):
        if code != "buen-codigo":
            raise AuthError("no se pudo conectar con OpenRouter")
        return CLAVE


@pytest.fixture
def app(tmp_path):
    settings = Settings(base_url=BASE, database_url=f"sqlite:///{tmp_path / 'g.db'}",
                        data_root=tmp_path / "accounts", master_key=Fernet.generate_key().decode(),
                        google=GoogleFalso(), openrouter=OpenRouterFalso(), mailer=OutboxMailer())
    return create_app(settings)


def _cliente(app):
    """Un navegador de prueba que manda Origin como lo haría un navegador real."""
    return TestClient(app, base_url=BASE, headers={"origin": BASE}, follow_redirects=False)


@pytest.fixture
def cliente(app):
    return _cliente(app)


def _pedir_enlace(cliente, correo="a@ejemplo.mx", next="/"):
    respuesta = cliente.post("/entrar/correo", data={"email": correo, "next": next})
    assert respuesta.status_code == 200, respuesta.text
    cuerpo = cliente.app.state.settings.mailer.sent[-1].body
    enlace = re.search(r"https://testserver/entrar/enlace\?\S+", cuerpo).group(0)
    parametros = parse_qs(urlsplit(enlace).query)
    return parametros["t"][0], parametros["next"][0]


def _entrar(cliente, correo="a@ejemplo.mx", consentir=True):
    """Entra con un enlace. consentir=True acepta además el aviso de privacidad (Día 11),
    como haría la artista antes de subir material o pedirle algo a Genevieve."""
    token, next = _pedir_enlace(cliente, correo)
    respuesta = cliente.post("/entrar/enlace", data={"t": token, "next": next})
    assert respuesta.status_code == 303, respuesta.text
    if consentir:
        csrf = re.search(r'name="csrf_token" value="([^"]+)"', cliente.get("/consentimiento").text).group(1)
        aceptado = cliente.post("/consentimiento", data={"csrf_token": csrf, "next": "/",
                                                        "acepto_aviso": "1", "acepto_modelo": "1",
                                                        "acepto_terminos": "1", "mayor_de_edad": "1",
                                                        "obra_propia": "1"})
        assert aceptado.status_code == 303, aceptado.text
    return respuesta


def _csrf(cliente):
    return re.search(r'name="csrf_token" value="([^"]+)"', cliente.get("/").text).group(1)


# --- Enlace por correo ------------------------------------------------------


def test_entrar_con_enlace_de_punta_a_punta(cliente):
    assert cliente.get("/").headers["location"] == "/entrar"
    token, _ = _pedir_enlace(cliente)
    # Abrir el enlace (GET) no lo gasta: un programa de correo puede abrirlo solo.
    assert cliente.get(f"/entrar/enlace?t={token}").status_code == 200
    assert cliente.get(f"/entrar/enlace?t={token}").status_code == 200
    respuesta = cliente.post("/entrar/enlace", data={"t": token, "next": "/"})
    assert respuesta.status_code == 303 and respuesta.headers["location"] == "/"
    # Cookie con todas sus protecciones.
    cookie = respuesta.headers["set-cookie"]
    for bandera in (f"{SESSION_COOKIE}=", "HttpOnly", "Secure", "SameSite=lax", "Path=/"):
        assert bandera in cookie, bandera
    assert "Tu cuenta: ART-" in cliente.get("/").text
    # El mismo enlace no sirve dos veces.
    assert cliente.post("/entrar/enlace", data={"t": token, "next": "/"}).status_code == 400


def test_misma_respuesta_exista_o_no_la_cuenta(cliente, app):
    _entrar(cliente, "existe@ejemplo.mx")
    otro = _cliente(app)
    conocida = otro.post("/entrar/correo", data={"email": "existe@ejemplo.mx"}).text
    desconocida = otro.post("/entrar/correo", data={"email": "nadie@ejemplo.mx"}).text
    assert conocida == desconocida


def test_correo_invalido_y_limite_de_intentos(cliente):
    assert cliente.post("/entrar/correo", data={"email": "no-es-correo"}).status_code == 400
    for _ in range(5):
        cliente.post("/entrar/correo", data={"email": "a@ejemplo.mx"})
    assert cliente.post("/entrar/correo", data={"email": "a@ejemplo.mx"}).status_code == 429


def test_la_sesion_cambia_al_entrar(cliente):
    _entrar(cliente)
    primera = cliente.cookies.get(SESSION_COOKIE)
    _entrar(cliente)
    assert cliente.cookies.get(SESSION_COOKIE) != primera


@pytest.mark.parametrize("destino, esperado", [
    ("/conectar/openrouter", "/conectar/openrouter"),
    ("https://malo.example/robar", "/"),
    ("//malo.example", "/"),
    ("/\\malo.example", "/"),
    ("", "/"),
])
def test_solo_redirecciones_internas(destino, esperado):
    assert safe_next(destino) == esperado


def test_el_enlace_no_lleva_a_otro_sitio(cliente):
    token, next = _pedir_enlace(cliente, next="https://malo.example")
    assert next == "/"
    respuesta = cliente.post("/entrar/enlace", data={"t": token, "next": "https://malo.example"})
    assert respuesta.headers["location"] == "/"


# --- Origen, CSRF y cabeceras ----------------------------------------------


def test_post_desde_otro_sitio_se_rechaza(app):
    sin_origen = TestClient(app, base_url=BASE, follow_redirects=False)
    assert sin_origen.post("/entrar/correo", data={"email": "a@ejemplo.mx"}).status_code == 403
    ajeno = TestClient(app, base_url=BASE, headers={"origin": "https://malo.example"}, follow_redirects=False)
    assert ajeno.post("/entrar/correo", data={"email": "a@ejemplo.mx"}).status_code == 403
    # Sin Origin pero con Referer de la misma dirección (algunos navegadores) sí pasa.
    con_referer = TestClient(app, base_url=BASE, headers={"referer": f"{BASE}/entrar"}, follow_redirects=False)
    assert con_referer.post("/entrar/correo", data={"email": "a@ejemplo.mx"}).status_code == 200


def test_salir_pide_csrf_y_cierra_en_el_servidor(cliente):
    _entrar(cliente)
    cookie = cliente.cookies.get(SESSION_COOKIE)
    assert cliente.post("/salir", data={"csrf_token": "falso"}).status_code == 403
    assert cliente.post("/salir", data={"csrf_token": _csrf(cliente)}).status_code == 303
    # Aunque alguien hubiera copiado la cookie, ya no sirve.
    cliente.cookies.set(SESSION_COOKIE, cookie, domain="testserver.local")
    assert cliente.get("/").headers["location"] == "/entrar"


def test_cabeceras_de_seguridad(cliente):
    cabeceras = cliente.get("/entrar").headers
    assert "frame-ancestors 'none'" in cabeceras["content-security-policy"]
    assert cabeceras["x-frame-options"] == "DENY" and cabeceras["x-content-type-options"] == "nosniff"


def test_cuenta_suspendida_pierde_la_sesion(cliente, app):
    _entrar(cliente)
    artista = re.search(r"ART-[0-9a-f]{12}", cliente.get("/").text).group(0)
    set_status(app.state.engine, artista, SUSPENDED)
    assert cliente.get("/").headers["location"] == "/entrar"


# --- Google -----------------------------------------------------------------


def _ir_a_google(cliente):
    respuesta = cliente.get("/entrar/google?next=/")
    assert respuesta.status_code == 303
    return parse_qs(urlsplit(respuesta.headers["location"]).query)["state"][0]


def test_entrar_con_google(cliente):
    estado = _ir_a_google(cliente)
    respuesta = cliente.get(f"/entrar/google/vuelta?state={estado}&code=buen-codigo")
    assert respuesta.status_code == 303 and "Tu cuenta: ART-" in cliente.get("/").text
    # El mismo state no sirve dos veces.
    assert cliente.get(f"/entrar/google/vuelta?state={estado}&code=buen-codigo").status_code == 400


def test_vuelta_de_google_en_otro_navegador(cliente, app):
    estado = _ir_a_google(cliente)
    # Otro navegador (sin la cookie del inicio) intenta usar ese state.
    assert _cliente(app).get(f"/entrar/google/vuelta?state={estado}&code=buen-codigo").status_code == 400


def test_google_con_correo_sin_verificar(cliente, app):
    app.state.settings.google.datos["email_verified"] = False
    estado = _ir_a_google(cliente)
    respuesta = cliente.get(f"/entrar/google/vuelta?state={estado}&code=buen-codigo")
    assert respuesta.status_code == 400 and "no ha verificado" in respuesta.text


def test_sin_google_configurado(tmp_path):
    app = create_app(Settings(base_url=BASE, database_url=f"sqlite:///{tmp_path / 'g.db'}",
                              data_root=tmp_path / "accounts"))
    cliente = _cliente(app)
    assert "Entrar con Google" not in cliente.get("/entrar").text
    assert cliente.get("/entrar/google").status_code == 404


# --- Conectar OpenRouter ----------------------------------------------------


def _conectar(cliente, code="buen-codigo"):
    respuesta = cliente.get("/conectar/openrouter")
    assert respuesta.status_code == 303
    callback = parse_qs(urlsplit(respuesta.headers["location"]).query)["callback_url"][0]
    estado = parse_qs(urlsplit(callback).query)["state"][0]
    assert callback.startswith(f"{BASE}/conectar/openrouter/vuelta")
    return cliente.get(f"/conectar/openrouter/vuelta?state={estado}&code={code}"), estado


def test_conectar_pide_sesion(cliente):
    assert cliente.get("/conectar/openrouter").headers["location"] == "/entrar?next=/conectar/openrouter"


def test_conectar_y_desconectar_openrouter(cliente, app, tmp_path):
    _entrar(cliente)
    respuesta, _ = _conectar(cliente)
    assert respuesta.status_code == 303
    inicio = cliente.get("/").text
    assert "está conectada" in inicio and CLAVE not in inicio
    # En la base solo hay texto cifrado.
    assert CLAVE.encode() not in (tmp_path / "g.db").read_bytes()
    artista = re.search(r"ART-[0-9a-f]{12}", inicio).group(0)
    settings = app.state.settings
    assert key_store.model_for(app.state.engine, settings.master_key, artista).api_key == CLAVE

    # Desconectar sin token de formulario no hace nada; con token, borra la clave.
    assert cliente.post("/desconectar/openrouter", data={}).status_code == 403
    assert cliente.post("/desconectar/openrouter", data={"csrf_token": _csrf(cliente)}).status_code == 303
    assert not key_store.has_model_key(app.state.engine, artista)


def test_code_rechazado_no_guarda_nada(cliente, app):
    _entrar(cliente)
    respuesta, _ = _conectar(cliente, code="malo")
    assert respuesta.status_code == 400
    assert "Conectar con OpenRouter" in cliente.get("/").text


def test_la_conexion_de_una_artista_no_sirve_a_otra(app):
    artista_a, artista_b = _cliente(app), _cliente(app)
    _entrar(artista_a, "a@ejemplo.mx")
    _entrar(artista_b, "b@ejemplo.mx")
    respuesta = artista_a.get("/conectar/openrouter")
    callback = parse_qs(urlsplit(respuesta.headers["location"]).query)["callback_url"][0]
    estado = parse_qs(urlsplit(callback).query)["state"][0]
    # B consigue el state Y la cookie de A, y aun así no puede llevarse la conexión.
    artista_b.cookies.set("__Host-genevieve-oauth", estado, domain="testserver.local")
    vuelta = artista_b.get(f"/conectar/openrouter/vuelta?state={estado}&code=buen-codigo")
    assert vuelta.status_code == 403
    assert "Conectar con OpenRouter" in artista_b.get("/").text


def test_sin_clave_maestra_no_se_conecta(tmp_path):
    app = create_app(Settings(base_url=BASE, database_url=f"sqlite:///{tmp_path / 'g.db'}",
                              data_root=tmp_path / "accounts", mailer=OutboxMailer()))
    cliente = _cliente(app)
    _entrar(cliente)
    assert cliente.get("/conectar/openrouter").status_code == 503
