"""Proveedores externos de OAuth: Google (entrar) y OpenRouter (conectar el modelo) (Día 7).

Por qué están separados de la aplicación web:
    Cada proveedor es un objeto con dos métodos: la dirección a la que se
    manda a la artista, y lo que se hace cuando vuelve. La aplicación web
    (web.py) solo conoce esos dos métodos. Así las pruebas usan
    proveedores FALSOS, sin red, y el código real queda aislado aquí.

Google (OpenID Connect con PKCE):
    1. Se manda a la artista a Google con un "state", un "nonce" y un
       "code_challenge" (PKCE).
    2. Google la devuelve con un "code". El servidor lo cambia, de servidor
       a servidor, por un "id_token": un JWT firmado por Google.
    3. verify_google_id_token() comprueba la FIRMA con las claves públicas
       de Google y que el token sea para esta aplicación (aud), lo emitió
       Google (iss), no caducó (exp) y trae el mismo nonce (contra la
       reutilización de un token robado).

OpenRouter (OAuth PKCE):
    1. Se manda a la artista a openrouter.ai/auth con un code_challenge.
    2. OpenRouter la devuelve con un "code", que el servidor cambia por una
       clave API de la cuenta de ELLA. La aplicación nunca ve su contraseña.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# base64 y hashlib: calcular el code_challenge de PKCE (sha256 en base64url).
import base64
import hashlib

# secrets: el code_verifier aleatorio.
import secrets

# time: la hora actual para comprobar que el token no caducó.
import time

# urlencode: armar la dirección de OpenRouter con sus parámetros.
from urllib.parse import urlencode

# dataclass: configuración y proveedores. field: ocultar el secreto en repr().
from dataclasses import dataclass, field

# Any: "cualquier tipo", para los datos JSON. Protocol: interfaz sin herencia.
from typing import Any, Protocol

# httpx: peticiones HTTP de servidor a servidor.
import httpx

# Authlib: el cliente OAuth 2 (arma la dirección de Google y cambia el code por tokens).
from authlib.integrations.httpx_client import OAuth2Client

# joserfc (viene con Authlib, de los mismos autores): verifica JWT firmados.
from joserfc import jwt
from joserfc.errors import JoseError
from joserfc.jwk import KeySet

from genevieve.auth import AuthError

GOOGLE_AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ["https://accounts.google.com", "accounts.google.com"]

OPENROUTER_AUTHORIZE_URL = "https://openrouter.ai/auth"
OPENROUTER_KEYS_URL = "https://openrouter.ai/api/v1/auth/keys"

# Segundos máximos de espera en las peticiones a los proveedores.
HTTP_TIMEOUT = 15


def new_code_verifier() -> str:
    """El secreto de PKCE: se queda en el servidor y solo se manda al cambiar el code."""
    return secrets.token_urlsafe(48)


def code_challenge(verifier: str) -> str:
    """El "challenge" de PKCE (método S256): sha256 del verifier, en base64url sin "=".

    Va en la dirección de ida. Quien intercepte el "code" de vuelta no puede
    usarlo sin el verifier, que nunca salió del servidor.
    """
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


# --- 1. Google --------------------------------------------------------------


class GoogleProvider(Protocol):
    """Lo que web.py necesita de Google (real o falso)."""

    def authorization_url(self, state: str, nonce: str, verifier: str) -> str: ...

    def fetch_claims(self, code: str, verifier: str, nonce: str) -> dict[str, Any]:
        """Cambia el code por el id_token y devuelve sus datos YA verificados."""
        ...


def verify_google_id_token(id_token: str, jwks: dict[str, Any], client_id: str, nonce: str,
                           now: float | None = None) -> dict[str, Any]:
    """Comprueba firma, emisor, audiencia, caducidad y nonce de un id_token de Google.

    jwks: las claves públicas de Google (formato JWK Set).
    Devuelve los datos ("claims") si todo es correcto; si no, AuthError.
    """
    try:
        token = jwt.decode(id_token, KeySet.import_key_set(jwks), algorithms=["RS256"])
        registry = jwt.JWTClaimsRegistry(
            now=int(now if now is not None else time.time()),
            iss={"essential": True, "values": GOOGLE_ISSUERS},
            aud={"essential": True, "value": client_id},
            exp={"essential": True},
            sub={"essential": True},
            nonce={"essential": True, "value": nonce},
        )
        registry.validate(token.claims)
    except (JoseError, ValueError) as error:
        raise AuthError(f"el token de Google no es válido: {error}") from None
    return dict(token.claims)


@dataclass
class GoogleOIDC:
    """Google de verdad. Necesita el cliente OAuth creado en Google Cloud."""

    client_id: str
    client_secret: str = field(repr=False)
    redirect_uri: str
    # Claves públicas de Google, guardadas en memoria tras la primera descarga.
    _jwks: dict[str, Any] | None = field(default=None, repr=False)

    def _client(self) -> OAuth2Client:
        return OAuth2Client(self.client_id, self.client_secret, scope="openid email",
                            redirect_uri=self.redirect_uri, code_challenge_method="S256",
                            timeout=HTTP_TIMEOUT)

    def authorization_url(self, state: str, nonce: str, verifier: str) -> str:
        url, _ = self._client().create_authorization_url(
            GOOGLE_AUTHORIZE_URL, state=state, nonce=nonce, code_verifier=verifier)
        return url

    def fetch_claims(self, code: str, verifier: str, nonce: str) -> dict[str, Any]:
        try:
            token = self._client().fetch_token(GOOGLE_TOKEN_URL, code=code, code_verifier=verifier,
                                               grant_type="authorization_code")
            if self._jwks is None:
                self._jwks = httpx.get(GOOGLE_JWKS_URL, timeout=HTTP_TIMEOUT).raise_for_status().json()
        except Exception as error:  # Red, respuesta inválida o code rechazado.
            raise AuthError(f"no se pudo completar el inicio con Google: {type(error).__name__}") from None
        if "id_token" not in token:
            raise AuthError("Google no devolvió el id_token")
        return verify_google_id_token(token["id_token"], self._jwks, self.client_id, nonce)


# --- 2. OpenRouter ----------------------------------------------------------


class OpenRouterProvider(Protocol):
    """Lo que web.py necesita de OpenRouter (real o falso)."""

    def authorization_url(self, callback_url: str, verifier: str) -> str: ...

    def exchange_code(self, code: str, verifier: str) -> str:
        """Cambia el code por la clave API de la artista."""
        ...


@dataclass
class OpenRouterPKCE:
    """OpenRouter de verdad (no necesita registrar ninguna aplicación)."""

    def authorization_url(self, callback_url: str, verifier: str) -> str:
        query = urlencode({"callback_url": callback_url, "code_challenge": code_challenge(verifier),
                           "code_challenge_method": "S256"})
        return f"{OPENROUTER_AUTHORIZE_URL}?{query}"

    def exchange_code(self, code: str, verifier: str) -> str:
        try:
            response = httpx.post(OPENROUTER_KEYS_URL, timeout=HTTP_TIMEOUT, json={
                "code": code, "code_verifier": verifier, "code_challenge_method": "S256"})
            response.raise_for_status()
            key = response.json().get("key")
        except Exception as error:
            # Solo el tipo de error: la respuesta podría contener la clave.
            raise AuthError(f"no se pudo conectar con OpenRouter: {type(error).__name__}") from None
        if not isinstance(key, str) or not key:
            raise AuthError("OpenRouter no devolvió ninguna clave")
        return key
