"""Pruebas de auth.py, oauth_providers.py y key_store.py (Día 7).

Sin red: las fechas se fijan a mano para probar caducidades, y los tokens
de Google se firman con una clave RSA generada en la prueba.

Para ejecutarlas:
    .venv/bin/python -m pytest -v tests/test_auth.py
"""

# time: la hora de los tokens de Google de prueba.
import time

# datetime, timedelta y timezone: mover el reloj para probar caducidades.
from datetime import datetime, timedelta, timezone

import pytest

# Fernet: claves maestras de prueba.
from cryptography.fernet import Fernet

# joserfc: firmar tokens de prueba como lo haría Google.
from joserfc import jwt
from joserfc.jwk import KeySet, RSAKey

# auth y key_store primero: sus tablas deben existir al abrir la base.
from genevieve import auth, key_store
from genevieve.accounts import SUSPENDED, AccountError, open_database, set_status
from genevieve.oauth_providers import code_challenge, verify_google_id_token

AHORA = datetime(2026, 10, 28, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def motor(tmp_path):
    return open_database(f"sqlite:///{tmp_path / 'g.db'}")


@pytest.fixture
def raiz(tmp_path):
    return tmp_path / "accounts"


# --- Correos y enlaces ------------------------------------------------------


@pytest.mark.parametrize("malo", ["", "sin-arroba", "a@b", "a b@c.d", "x" * 250 + "@a.mx"])
def test_correos_invalidos(malo):
    with pytest.raises(auth.AuthError):
        auth.normalize_email(malo)


def test_correo_se_normaliza():
    assert auth.normalize_email("  Artista@Ejemplo.MX ") == "artista@ejemplo.mx"


def test_enlace_de_un_solo_uso(motor, raiz):
    token = auth.request_login_link(motor, "a@ejemplo.mx", "1.1.1.1", AHORA)
    artista = auth.consume_login_link(motor, token, raiz, AHORA)
    assert artista.startswith("ART-")
    with pytest.raises(auth.AuthError, match="ya se usó"):
        auth.consume_login_link(motor, token, raiz, AHORA)
    # Un segundo enlace del mismo correo entra a la MISMA cuenta.
    otro = auth.request_login_link(motor, "A@ejemplo.mx", "1.1.1.1", AHORA)
    assert auth.consume_login_link(motor, otro, raiz, AHORA) == artista


def test_enlace_caduca(motor, raiz):
    token = auth.request_login_link(motor, "a@ejemplo.mx", "1.1.1.1", AHORA)
    with pytest.raises(auth.AuthError, match="caducó"):
        auth.consume_login_link(motor, token, raiz, AHORA + timedelta(minutes=16))


def test_enlace_inventado(motor, raiz):
    with pytest.raises(auth.AuthError):
        auth.consume_login_link(motor, "inventado", raiz, AHORA)


def test_la_base_no_guarda_el_enlace(motor, raiz, tmp_path):
    token = auth.request_login_link(motor, "a@ejemplo.mx", "1.1.1.1", AHORA)
    assert token.encode() not in (tmp_path / "g.db").read_bytes()


def test_limite_por_correo_y_por_ip(motor):
    for _ in range(auth.LINKS_PER_EMAIL):
        auth.request_login_link(motor, "a@ejemplo.mx", "1.1.1.1", AHORA)
    with pytest.raises(auth.RateLimited):
        auth.request_login_link(motor, "a@ejemplo.mx", "2.2.2.2", AHORA)
    # Pasada la ventana, se puede otra vez.
    auth.request_login_link(motor, "a@ejemplo.mx", "1.1.1.1", AHORA + timedelta(minutes=16))
    # Muchos correos distintos desde la misma IP también se frenan.
    with pytest.raises(auth.RateLimited):
        for numero in range(auth.LINKS_PER_IP + 1):
            auth.request_login_link(motor, f"p{numero}@ejemplo.mx", "9.9.9.9", AHORA)


# --- Sesiones ---------------------------------------------------------------


def test_sesion_caduca_y_se_cierra(motor, raiz):
    artista = auth.consume_login_link(motor, auth.request_login_link(motor, "a@e.mx", "1", AHORA), raiz, AHORA)
    sesion = auth.create_session(motor, artista, AHORA)
    assert auth.get_session(motor, sesion, AHORA).artist_id == artista
    assert auth.get_session(motor, sesion, AHORA + timedelta(days=31)) is None
    auth.delete_session(motor, sesion)
    assert auth.get_session(motor, sesion, AHORA) is None
    assert auth.get_session(motor, None) is None


def test_cuenta_suspendida_no_entra(motor, raiz):
    artista = auth.consume_login_link(motor, auth.request_login_link(motor, "a@e.mx", "1", AHORA), raiz, AHORA)
    sesion = auth.create_session(motor, artista, AHORA)
    set_status(motor, artista, SUSPENDED)
    assert auth.get_session(motor, sesion, AHORA) is None
    with pytest.raises(AccountError):
        auth.consume_login_link(motor, auth.request_login_link(motor, "a@e.mx", "1", AHORA), raiz, AHORA)


# --- Estados de OAuth -------------------------------------------------------


def test_estado_de_un_solo_uso_y_con_proposito(motor):
    estado = auth.create_oauth_state(motor, "google", {"nonce": "n"}, AHORA)
    with pytest.raises(auth.AuthError):
        auth.pop_oauth_state(motor, estado, "openrouter", AHORA)
    assert auth.pop_oauth_state(motor, estado, "google", AHORA) == {"nonce": "n"}
    with pytest.raises(auth.AuthError):
        auth.pop_oauth_state(motor, estado, "google", AHORA)


def test_estado_caducado_se_borra(motor):
    estado = auth.create_oauth_state(motor, "google", {}, AHORA)
    with pytest.raises(auth.AuthError, match="demasiado tiempo"):
        auth.pop_oauth_state(motor, estado, "google", AHORA + timedelta(minutes=11))
    with pytest.raises(auth.AuthError, match="no corresponde"):
        auth.pop_oauth_state(motor, estado, "google", AHORA)


# --- Google: qué cuenta corresponde ------------------------------------------


def _datos(sub="g-1", email="a@ejemplo.mx", verificado=True):
    return {"sub": sub, "email": email, "email_verified": verificado}


def test_google_exige_correo_verificado(motor, raiz):
    with pytest.raises(auth.AuthError, match="no ha verificado"):
        auth.login_with_google(motor, _datos(verificado=False), raiz, AHORA)


def test_google_se_reconoce_por_sub_no_por_correo(motor, raiz):
    artista = auth.login_with_google(motor, _datos(), raiz, AHORA)
    # La artista cambió el correo de su cuenta de Google: sigue siendo ella.
    assert auth.login_with_google(motor, _datos(email="nuevo@ejemplo.mx"), raiz, AHORA) == artista
    # Otra cuenta de Google es otra artista.
    assert auth.login_with_google(motor, _datos(sub="g-2", email="otra@ejemplo.mx"), raiz, AHORA) != artista


def test_google_enlaza_la_cuenta_creada_por_correo(motor, raiz):
    por_correo = auth.consume_login_link(motor, auth.request_login_link(motor, "a@ejemplo.mx", "1", AHORA),
                                         raiz, AHORA)
    assert auth.login_with_google(motor, _datos(), raiz, AHORA) == por_correo


# --- Google: verificación del token ------------------------------------------


@pytest.fixture(scope="module")
def llaves():
    """Una clave RSA "de Google" y otra de un impostor."""
    google = RSAKey.generate_key(2048, parameters={"kid": "g1", "alg": "RS256", "use": "sig"}, private=True)
    impostor = RSAKey.generate_key(2048, parameters={"kid": "g1", "alg": "RS256", "use": "sig"}, private=True)
    publicas = KeySet([google]).as_dict(private=False)
    return google, impostor, publicas


def _token(clave, **cambios):
    datos = {"iss": "https://accounts.google.com", "aud": "mi-cliente", "sub": "g-1",
             "email": "a@ejemplo.mx", "email_verified": True, "nonce": "n-1",
             "exp": int(time.time()) + 300, "iat": int(time.time())}
    datos.update(cambios)
    return jwt.encode({"alg": "RS256", "kid": "g1"}, datos, clave)


def test_token_de_google_valido(llaves):
    google, _, publicas = llaves
    datos = verify_google_id_token(_token(google), publicas, "mi-cliente", "n-1")
    assert datos["sub"] == "g-1" and datos["email_verified"] is True


@pytest.mark.parametrize("cambios, nonce", [
    ({"aud": "otra-app"}, "n-1"),                         # token para otra aplicación
    ({"iss": "https://falso.example"}, "n-1"),            # no lo emitió Google
    ({"exp": int(time.time()) - 10}, "n-1"),              # caducado
    ({}, "otro-nonce"),                                   # token robado de otro inicio
])
def test_token_de_google_invalido(llaves, cambios, nonce):
    google, _, publicas = llaves
    with pytest.raises(auth.AuthError, match="no es válido"):
        verify_google_id_token(_token(google, **cambios), publicas, "mi-cliente", nonce)


def test_token_firmado_por_otro_no_vale(llaves):
    _, impostor, publicas = llaves
    with pytest.raises(auth.AuthError, match="no es válido"):
        verify_google_id_token(_token(impostor), publicas, "mi-cliente", "n-1")


def test_challenge_de_pkce():
    # Ejemplo oficial del RFC 7636 (apéndice B).
    assert code_challenge("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk") == \
        "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"


# --- Clave cifrada ----------------------------------------------------------


def test_clave_cifrada_en_la_base(motor, raiz, tmp_path):
    maestra = Fernet.generate_key().decode()
    artista = auth.login_with_google(motor, _datos(), raiz, AHORA)
    clave = "sk-or-v1-" "CLAVE-DE-PRUEBA-1234567890"
    key_store.save_model_key(motor, maestra, artista, clave)
    assert clave.encode() not in (tmp_path / "g.db").read_bytes()
    assert key_store.model_for(motor, maestra, artista).api_key == clave
    # Con otra clave maestra no se puede descifrar.
    with pytest.raises(key_store.KeyStoreError, match="descifrar"):
        key_store.model_for(motor, Fernet.generate_key().decode(), artista)
    key_store.delete_model_key(motor, artista)
    assert not key_store.has_model_key(motor, artista)
    with pytest.raises(key_store.KeyStoreError, match="no ha conectado"):
        key_store.model_for(motor, maestra, artista)


def test_clave_maestra_ausente_o_mal_formada(motor):
    with pytest.raises(key_store.KeyStoreError, match="falta"):
        key_store.save_model_key(motor, "", "ART-000000000000", "x")
    with pytest.raises(key_store.KeyStoreError, match="formato"):
        key_store.save_model_key(motor, "no-es-fernet", "ART-000000000000", "x")
