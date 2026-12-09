"""Conexión de SOLO LECTURA con Instagram (Paso 42, fase 1).

Qué hace:
    La artista conecta su cuenta profesional de Instagram y Genevieve trae sus
    publicaciones recientes con sus métricas (alcance, vistas, me gusta,
    comentarios, compartidos y guardados). Se guardan en su posts.json con
    data_origin "real" y pasan por la MISMA validación que todo lo demás
    (metrics_import.import_posts).

Qué NO hace (a propósito):
    - No publica, no comenta, no manda mensajes: este módulo solo tiene funciones de
      LECTURA, y la configuración de Meta ("Genevieve solo lectura", token de usuario)
      pide solo instagram_basic, instagram_manage_insights, pages_show_list y
      pages_read_engagement. Publicar será la fase 2, siempre con aprobación previa.
    - No guarda el token en texto: se cifra con la clave maestra (como la clave de
      OpenRouter, ver key_store.py). Desconectar borra la fila.

Cómo entra (Meta, noviembre de 2026):
    Las apps nuevas ya no pueden usar "Instagram login"; usan "Unified login",
    que es Facebook Login for Business con una CONFIGURACIÓN (config_id) creada en
    el panel de Meta. Esa configuración decide qué permisos se piden.
    La documentación de Meta estaba atrasada al escribir esto; por eso la parte
    que habla con Meta está aislada en MetaGraph y las pruebas usan uno falso.

Cómo está organizado:
    1. Constantes y errores.
    2. La conexión guardada (tabla instagram_connections, cifrada).
    3. Hablar con Meta (protocolo + MetaGraph de verdad).
    4. Convertir lo que da Meta al formato de posts.json.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Protocol
from urllib.parse import urlencode

import httpx
from cryptography.fernet import InvalidToken
from sqlalchemy import DateTime, ForeignKey, String, Text, delete
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Mapped, Session, mapped_column

log = logging.getLogger("genevieve.instagram")

from genevieve.accounts import Base
from genevieve.key_store import KeyStoreError, _fernet

# --- 1. Constantes y errores -----------------------------------------------

# Versión de la Graph API. Meta mantiene cada versión unos dos años; se puede
# cambiar con META_GRAPH_VERSION en .env sin tocar el código.
DEFAULT_GRAPH_VERSION = "v24.0"
GRAPH_HOST = "https://graph.facebook.com"
DIALOG_HOST = "https://www.facebook.com"
# Instagram API with Instagram Login (Paso 51): la artista entra con su Instagram,
# sin Facebook ni página. Permisos de solo lectura.
IG_AUTHORIZE_URL = "https://www.instagram.com/oauth/authorize"
IG_TOKEN_URL = "https://api.instagram.com/oauth/access_token"
IG_GRAPH_HOST = "https://graph.instagram.com"
IG_SCOPES = ("instagram_business_basic", "instagram_business_manage_insights")
HTTP_TIMEOUT = 20

# Cuántas publicaciones recientes se traen en cada actualización. Pocas a propósito:
# cada una pide sus métricas aparte y la artista espera mientras tanto.
MAX_POSTS = 25

# Métricas que se piden a Meta por tipo de publicación. Si Meta no da alguna,
# queda como "no disponible" (None), nunca como 0.
INSIGHT_METRICS = {
    "reel": ("reach", "views", "saved", "shares"),
    "image": ("reach", "views", "saved", "shares"),
    "carousel": ("reach", "views", "saved", "shares"),
}

HASHTAG = re.compile(r"#(\w+)", re.UNICODE)


class InstagramError(Exception):
    """Algo salió mal al hablar con Meta. El mensaje nunca incluye tokens ni secretos."""


# --- 2. La conexión guardada ---------------------------------------------


class InstagramConnectionRecord(Base):
    """El acceso de solo lectura a la cuenta de Instagram de una artista (una por artista)."""

    __tablename__ = "instagram_connections"

    artist_id: Mapped[str] = mapped_column(ForeignKey("artists.id"), primary_key=True)
    ig_user_id: Mapped[str] = mapped_column(String(64))
    username: Mapped[str] = mapped_column(String(64))
    ciphertext: Mapped[str] = mapped_column(Text)
    connected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_import_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


@dataclass(frozen=True)
class Connection:
    """Lo que la interfaz puede mostrar de la conexión (sin el token)."""

    username: str
    connected_at: datetime
    last_import_at: datetime | None


def save_connection(engine: Engine, master_key: str, artist_id: str, ig_user_id: str,
                    username: str, token: str) -> None:
    ciphertext = _fernet(master_key).encrypt(token.encode("utf-8")).decode("ascii")
    with Session(engine) as session, session.begin():
        session.merge(InstagramConnectionRecord(
            artist_id=artist_id, ig_user_id=ig_user_id, username=username[:64], ciphertext=ciphertext,
            connected_at=datetime.now(timezone.utc), last_import_at=None))


def connection_of(engine: Engine, artist_id: str) -> Connection | None:
    with Session(engine) as session:
        record = session.get(InstagramConnectionRecord, artist_id)
        if record is None:
            return None
        return Connection(record.username, record.connected_at, record.last_import_at)


def delete_connection(engine: Engine, artist_id: str) -> None:
    """Desconectar: el token deja de existir en Genevieve."""
    with Session(engine) as session, session.begin():
        session.execute(delete(InstagramConnectionRecord).where(InstagramConnectionRecord.artist_id == artist_id))


def _credentials(engine: Engine, master_key: str, artist_id: str) -> tuple[str, str]:
    """(id de la cuenta de Instagram, token descifrado). Solo para hablar con Meta."""
    with Session(engine) as session:
        record = session.get(InstagramConnectionRecord, artist_id)
        if record is None:
            raise InstagramError("todavía no conectas tu Instagram")
        ig_user_id, ciphertext = record.ig_user_id, record.ciphertext
    try:
        token = _fernet(master_key).decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except (InvalidToken, KeyStoreError):
        raise InstagramError("no se pudo leer la conexión; vuelve a conectar tu Instagram") from None
    return ig_user_id, token


def _store_token(engine: Engine, master_key: str, artist_id: str, token: str) -> None:
    """Guarda (cifrado) un token renovado, sin tocar el resto de la conexión."""
    with Session(engine) as session, session.begin():
        record = session.get(InstagramConnectionRecord, artist_id)
        if record is not None:
            record.ciphertext = _fernet(master_key).encrypt(token.encode("utf-8")).decode("ascii")


def _mark_imported(engine: Engine, artist_id: str) -> None:
    with Session(engine) as session, session.begin():
        record = session.get(InstagramConnectionRecord, artist_id)
        if record is not None:
            record.last_import_at = datetime.now(timezone.utc)


# --- 3. Hablar con Meta -----------------------------------------------------


@dataclass(frozen=True)
class Account:
    ig_user_id: str
    username: str


class InstagramProvider(Protocol):
    """Lo que web.py necesita de Meta (real o falso)."""

    def authorization_url(self, redirect_uri: str, state: str) -> str: ...

    def exchange_code(self, code: str, redirect_uri: str) -> str:
        """Cambia el code por un token de acceso (de larga duración si se puede)."""
        ...

    def find_account(self, token: str) -> Account:
        """La cuenta profesional de Instagram a la que da acceso el token."""
        ...

    def recent_media(self, token: str, ig_user_id: str, limit: int) -> list[dict[str, Any]]:
        """Publicaciones recientes, cada una con su clave "insights" ({métrica: valor})."""
        ...


def _error_detail(response: httpx.Response) -> str:
    """El mensaje de error de Meta (Graph o api.instagram.com), nunca la dirección."""
    try:
        body = response.json()
    except ValueError:
        return ""
    if not isinstance(body, dict):
        return ""
    error = body.get("error")
    if isinstance(error, dict):
        return str(error.get("message") or "")
    return str(body.get("error_message") or error or "")


def _checked(response: httpx.Response) -> dict[str, Any]:
    if response.status_code >= 400:
        raise InstagramError(f"Meta respondió {response.status_code}: {_error_detail(response)[:160]}".rstrip(": "))
    data = response.json()
    return data if isinstance(data, dict) else {}


def _request(url: str, params: dict[str, Any]) -> dict[str, Any]:
    """Una lectura (GET) a Meta. Los errores nunca llevan la dirección (lleva el token)."""
    try:
        response = httpx.get(url, params=params, timeout=HTTP_TIMEOUT)
    except httpx.HTTPError as error:
        raise InstagramError(f"no se pudo hablar con Meta: {type(error).__name__}") from None
    return _checked(response)


def _post_token(params: dict[str, Any]) -> dict[str, Any]:
    """El ÚNICO POST del módulo: cambiar el code por un token, en la dirección fija de Meta.

    Instagram Login exige POST para esto. Una prueba comprueba que no hay otro POST, así
    que no hay forma de publicar, comentar ni mandar mensajes desde aquí.
    """
    try:
        response = httpx.post(IG_TOKEN_URL, data=params, timeout=HTTP_TIMEOUT)
    except httpx.HTTPError as error:
        raise InstagramError(f"no se pudo hablar con Meta: {type(error).__name__}") from None
    return _checked(response)


def _media_with_insights(get, token: str, ig_user_id: str, limit: int) -> list[dict[str, Any]]:
    """Publicaciones recientes y sus métricas. Igual en graph.facebook.com y graph.instagram.com."""
    fields = "id,caption,media_type,media_product_type,timestamp,like_count,comments_count"
    items = get(f"{ig_user_id}/media", {"fields": fields, "limit": limit, "access_token": token}).get("data", [])
    for item in items:
        metrics = INSIGHT_METRICS.get(post_format(item), ())
        item["insights"] = {}
        if not metrics:
            continue
        try:
            rows = get(f"{item['id']}/insights", {"metric": ",".join(metrics), "access_token": token}).get("data", [])
        except InstagramError:
            # Publicaciones viejas o de otro tipo pueden no tener métricas: quedan sin ellas.
            continue
        for row in rows:
            values = row.get("values") or [{}]
            value = row.get("total_value", {}).get("value", values[0].get("value"))
            if isinstance(value, int):
                item["insights"][row.get("name")] = value
    return items


@dataclass
class InstagramLogin:
    """Instagram API with Instagram Login: la artista entra con su Instagram (sin Facebook).

    Es lo que Meta recomienda desde 2024 para cuentas profesionales (de creadora o de
    empresa): no pide página de Facebook. Solo dos permisos, de lectura. Mientras la app
    esté en desarrollo, solo pueden conectarse las cuentas invitadas como "Instagram Tester".
    app_secret nunca se imprime (repr=False).
    """

    app_id: str
    app_secret: str = field(repr=False)
    version: str = DEFAULT_GRAPH_VERSION

    def _get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        return _request(f"{IG_GRAPH_HOST}/{self.version}/{path.lstrip('/')}", params)

    def authorization_url(self, redirect_uri: str, state: str) -> str:
        query = {"client_id": self.app_id, "redirect_uri": redirect_uri, "state": state,
                 "response_type": "code", "scope": ",".join(IG_SCOPES)}
        return f"{IG_AUTHORIZE_URL}?{urlencode(query)}"

    def exchange_code(self, code: str, redirect_uri: str) -> str:
        # Meta a veces pega "#_" al final del code; no es parte de él.
        code = code.removesuffix("#_")
        data = _post_token({"client_id": self.app_id, "client_secret": self.app_secret,
                                               "grant_type": "authorization_code",
                                               "redirect_uri": redirect_uri, "code": code})
        # La respuesta viene plana o dentro de "data": [...], según la versión.
        if isinstance(data.get("data"), list) and data["data"]:
            data = data["data"][0]
        token = data.get("access_token")
        if not isinstance(token, str) or not token:
            raise InstagramError("Meta no devolvió ningún acceso")
        granted = data.get("permissions")
        if isinstance(granted, str):
            granted = granted.split(",")
        if isinstance(granted, list) and "instagram_business_basic" not in granted:
            raise InstagramError("no se dio el permiso para ver tu perfil de Instagram; vuelve a conectar y acéptalo")
        # Token de larga duración (60 días). Si falla, se usa el corto (1 hora).
        try:
            longer = _request(f"{IG_GRAPH_HOST}/access_token",
                              {"grant_type": "ig_exchange_token", "client_secret": self.app_secret,
                               "access_token": token})
            token = longer.get("access_token") or token
        except InstagramError as error:
            log.warning("Instagram: no se pudo alargar el token (%s)", error)
        return token

    def refresh(self, token: str) -> str:
        """Renueva el token de larga duración por otros 60 días (Meta lo permite tras 24 h)."""
        data = _request(f"{IG_GRAPH_HOST}/refresh_access_token",
                        {"grant_type": "ig_refresh_token", "access_token": token})
        return data.get("access_token") or token

    def find_account(self, token: str) -> Account:
        data = self._get("me", {"fields": "user_id,username,account_type", "access_token": token})
        ig_user_id = str(data.get("user_id") or data.get("id") or "")
        if not ig_user_id:
            raise InstagramError("Meta no dijo qué cuenta de Instagram autorizaste; vuelve a conectar")
        if data.get("account_type") == "PERSONAL":
            raise InstagramError("tu Instagram es una cuenta personal. Cámbiala a profesional (de creadora o de "
                                 "empresa) en Instagram → Configuración → Tipo de cuenta, y vuelve a conectar")
        return Account(ig_user_id, str(data.get("username") or ""))

    def recent_media(self, token: str, ig_user_id: str, limit: int) -> list[dict[str, Any]]:
        return _media_with_insights(self._get, token, ig_user_id, limit)


@dataclass
class MetaGraph:
    """Meta de verdad. app_secret nunca se imprime (repr=False)."""

    app_id: str
    app_secret: str = field(repr=False)
    config_id: str = ""
    version: str = DEFAULT_GRAPH_VERSION

    def _get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        return _request(f"{GRAPH_HOST}/{self.version}/{path.lstrip('/')}", params)

    def authorization_url(self, redirect_uri: str, state: str) -> str:
        query = {"client_id": self.app_id, "redirect_uri": redirect_uri, "state": state,
                 "response_type": "code", "override_default_response_type": "true"}
        if self.config_id:
            query["config_id"] = self.config_id
        return f"{DIALOG_HOST}/{self.version}/dialog/oauth?{urlencode(query)}"

    def exchange_code(self, code: str, redirect_uri: str) -> str:
        data = self._get("oauth/access_token", {"client_id": self.app_id, "client_secret": self.app_secret,
                                                "redirect_uri": redirect_uri, "code": code})
        token = data.get("access_token")
        if not isinstance(token, str) or not token:
            raise InstagramError("Meta no devolvió ningún acceso")
        # Con la configuración "Instagram Login Compatible" (unified login) la artista puede
        # entrar con su Instagram, y entonces Meta da un token DE INSTAGRAM ("IG…"), que se lee
        # en graph.instagram.com. Si entra con Facebook, el token es de Facebook ("EAA…").
        log.info("Instagram: Meta dio un token de %s", "Instagram" if _is_instagram_token(token) else "Facebook")
        # Token de larga duración (unos 60 días). Si Meta no lo permite (p. ej. un token
        # de usuario del sistema, que no caduca), se usa el que ya hay.
        try:
            if _is_instagram_token(token):
                longer = _request(f"{IG_GRAPH_HOST}/access_token", {"grant_type": "ig_exchange_token",
                                                                    "client_secret": self.app_secret,
                                                                    "access_token": token})
            else:
                longer = self._get("oauth/access_token", {"grant_type": "fb_exchange_token", "client_id": self.app_id,
                                                          "client_secret": self.app_secret, "fb_exchange_token": token})
            token = longer.get("access_token") or token
        except InstagramError as error:
            log.info("Instagram: no se alargó el token (%s)", error)
        return token

    def _instagram_side(self) -> "InstagramLogin":
        return InstagramLogin(self.app_id, self.app_secret, self.version)

    def refresh(self, token: str) -> str:
        """Los tokens de Instagram se renuevan; los de Facebook se quedan como están."""
        return self._instagram_side().refresh(token) if _is_instagram_token(token) else token

    def find_account(self, token: str) -> Account:
        """La cuenta de Instagram que autorizó la artista.

        Se busca en tres lugares, de lo más directo a lo más general:
        1. debug_token: sus "granular_scopes" dicen a qué cuentas de Instagram da acceso
           el token (sirve también con un token de "usuario del sistema").
        2. Las páginas de Facebook que autorizó (target_ids de pages_show_list): a cada una
           se le pregunta por su instagram_business_account. Esto encuentra páginas que
           viven en un portafolio de negocio, que no salen en me/accounts.
        3. me/accounts, como antes.
        En el registro queda qué encontró cada paso (nombres de permisos y cuántas
        páginas; nunca el token), para saber por qué falló sin repetir la prueba a ciegas.
        """
        if _is_instagram_token(token):
            return self._instagram_side().find_account(token)
        scopes = self._granular_scopes(token)
        ig_ids = _targets(scopes, ("instagram_basic", "instagram_manage_insights"))
        if ig_ids:
            data = self._get(ig_ids[0], {"fields": "id,username", "access_token": token})
            return Account(str(data.get("id") or ig_ids[0]), str(data.get("username") or ""))
        page_ids = _targets(scopes, ("pages_show_list", "pages_read_engagement"))
        for page_id in page_ids:
            try:
                page = self._get(page_id, {"fields": "instagram_business_account{id,username}",
                                           "access_token": token})
            except InstagramError as error:
                log.warning("Instagram: la página autorizada no respondió (%s)", error)
                continue
            account = page.get("instagram_business_account") or {}
            if account.get("id"):
                return Account(str(account["id"]), str(account.get("username") or ""))
        try:
            pages = self._get("me/accounts", {"fields": "instagram_business_account{id,username}",
                                              "access_token": token}).get("data", [])
        except InstagramError as error:
            log.warning("Instagram: me/accounts falló (%s)", error)
            pages = []
        for page in pages:
            account = page.get("instagram_business_account") or {}
            if account.get("id"):
                return Account(str(account["id"]), str(account.get("username") or ""))
        # Unified login: a veces el permiso llega sin la cuenta pegada (sin target_ids).
        # Último intento: preguntarle directo a graph.instagram.com con el mismo token.
        try:
            return self._instagram_side().find_account(token)
        except InstagramError as error:
            log.warning("Instagram: graph.instagram.com tampoco la dio (%s)", error)
        log.warning("Instagram: diagnóstico del token: prefijo %s; %s", token[:3],
                    "; ".join(f"{s.get('scope')}→{len(s.get('target_ids') or [])} cuentas" for s in scopes) or "sin scopes")
        log.warning("Instagram: sin cuenta. Permisos concedidos: %s; páginas autorizadas: %d; "
                    "páginas en me/accounts: %d",
                    sorted({str(s.get("scope")) for s in scopes}) or "ninguno (o debug_token falló)",
                    len(page_ids), len(pages))
        if scopes and not page_ids and not ig_ids:
            raise InstagramError("Meta no compartió ninguna página de Facebook ni cuenta de Instagram. "
                                 "Vuelve a conectar y, cuando Meta lo pregunte, marca tu página y tu "
                                 "cuenta de Instagram")
        raise InstagramError("no encontramos una cuenta profesional de Instagram en lo que autorizaste. "
                             "Revisa que tu Instagram sea profesional (de creadora o de empresa), que esté "
                             "vinculado a una página de Facebook y, al conectar, marca esa página y esa cuenta")

    def _granular_scopes(self, token: str) -> list[dict[str, Any]]:
        """Los permisos del token y a qué cuentas aplica cada uno (debug_token)."""
        try:
            data = self._get("debug_token", {"input_token": token,
                                             "access_token": f"{self.app_id}|{self.app_secret}"}).get("data", {})
        except InstagramError as error:
            log.warning("Instagram: debug_token falló (%s)", error)
            return []
        log.warning("Instagram: debug_token trae: tipo=%s, campos=%s", data.get("type"),
                    sorted(k for k in data if k not in ("granular_scopes", "scopes")))
        return [scope for scope in data.get("granular_scopes") or [] if isinstance(scope, dict)]

    def recent_media(self, token: str, ig_user_id: str, limit: int) -> list[dict[str, Any]]:
        if _is_instagram_token(token):
            return self._instagram_side().recent_media(token, ig_user_id, limit)
        return _media_with_insights(self._get, token, ig_user_id, limit)


# --- 4. De Meta a posts.json ------------------------------------------------


def _is_instagram_token(token: str) -> bool:
    """Los tokens de Instagram empiezan con "IG"; los de Facebook, con "EAA"."""
    return token.startswith("IG")


def _targets(scopes: list[dict[str, Any]], names: tuple[str, ...]) -> list[str]:
    """Los target_ids (sin repetir) de los permisos con esos nombres."""
    ids: list[str] = []
    for scope in scopes:
        if scope.get("scope") in names:
            for target in scope.get("target_ids") or []:
                if str(target) not in ids:
                    ids.append(str(target))
    return ids


def post_format(item: dict[str, Any]) -> str:
    """El formato de Genevieve: reel, carousel o image (las historias no se traen)."""
    product, media = item.get("media_product_type"), item.get("media_type")
    if product == "STORY":
        return "story"
    if product == "REELS" or media == "VIDEO":
        return "reel"
    if media == "CAROUSEL_ALBUM":
        return "carousel"
    return "image"


def to_post(item: dict[str, Any], collected_at: datetime) -> dict[str, Any] | None:
    """Una publicación de Meta en el formato de posts.json; None si no se puede usar."""
    fmt = post_format(item)
    if fmt == "story" or not item.get("id") or not item.get("timestamp"):
        return None
    published = datetime.strptime(item["timestamp"], "%Y-%m-%dT%H:%M:%S%z")
    caption = item.get("caption") or None
    insights = item.get("insights") or {}
    metrics = {"collected_at": collected_at.isoformat(timespec="seconds"),
               "likes": item.get("like_count"), "comments": item.get("comments_count"),
               "reach": insights.get("reach"), "views": insights.get("views"),
               "shares": insights.get("shares"), "saves": insights.get("saved")}
    post = {
        "id": f"IG-{item['id']}",
        "published_at": published.isoformat(timespec="seconds"),
        "format": fmt,
        # Meta no dice si fue colaboración; se marca como no y la artista puede corregirlo.
        "is_collaboration": False,
        "data_origin": "real",
        "caption": caption,
        "hashtags": sorted({tag.lower() for tag in HASHTAG.findall(caption or "")}),
        # Solo las métricas que Meta dio: lo que falta queda fuera ("no disponible").
        "metrics": {key: value for key, value in metrics.items() if value is not None},
    }
    # Los campos opcionales sin valor no se escriben (posts.json no acepta un caption vacío).
    return {key: value for key, value in post.items() if value not in (None, [])}


def import_recent(engine: Engine, master_key: str, artist_id: str, workspace, provider: InstagramProvider):
    """Trae las publicaciones recientes y las guarda (validadas) en posts.json."""
    from genevieve.metrics_import import import_posts

    ig_user_id, token = _credentials(engine, master_key, artist_id)
    refresh = getattr(provider, "refresh", None)
    if refresh is not None:
        # Cada actualización alarga el acceso otros 60 días; si Meta no deja (p. ej. el
        # token tiene menos de 24 h), se sigue con el que hay.
        try:
            renewed = refresh(token)
        except InstagramError as error:
            log.info("Instagram: no se renovó el token (%s)", error)
        else:
            if renewed != token:
                _store_token(engine, master_key, artist_id, renewed)
                token = renewed
    now = datetime.now(timezone.utc)
    posts = [post for post in (to_post(item, now) for item in provider.recent_media(token, ig_user_id, MAX_POSTS))
             if post is not None]
    report = import_posts(workspace, "instagram_api", posts)
    _mark_imported(engine, artist_id)
    return report
