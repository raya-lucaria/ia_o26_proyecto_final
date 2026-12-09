"""Inicio de sesión sin contraseñas: enlaces por correo, Google y sesiones (Día 7).

Cómo entra una artista:
    1. Enlace por correo ("magic link"): escribe su correo y recibe un
       enlace de un solo uso que caduca a los 15 minutos.
    2. Google (OpenID Connect): ver google_login.py. Aquí solo se decide
       a qué cuenta corresponde lo que Google ya verificó.
    La primera vez que alguien entra, se crea su cuenta (Día 6).
    Con la lista de espera activa (Paso 31), solo si la creadora aprobó
    antes ese correo; quien ya tiene cuenta entra igual que siempre.

Reglas de seguridad de este archivo:
    - Ningún secreto se guarda tal cual en la base: de los enlaces y de
      las sesiones solo se guarda su HUELLA (sha256). Si alguien robara
      la base, no podría usar ni un enlace ni una sesión.
    - Los enlaces y los "estados" de OAuth son de UN SOLO USO y caducan.
    - Límite de intentos: como máximo LINKS_PER_EMAIL enlaces por correo y
      LINKS_PER_IP por dirección IP en cada ventana de 15 minutos.
    - Una cuenta de Google se reconoce por su id permanente ("sub"), no
      por el correo (el correo de una cuenta de Google puede cambiar).
    - Solo se aceptan correos de Google VERIFICADOS por Google.
    - Una cuenta suspendida no puede entrar ni usar una sesión abierta.

Importante: este módulo añade tablas a la misma base de accounts.py.
Hay que importarlo ANTES de llamar a open_database() para que se creen.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# hashlib: la huella sha256 de cada secreto. json: datos de los estados OAuth.
import hashlib
import json

# re: comprobar la forma de un correo.
import re

# secrets: secretos aleatorios imposibles de adivinar.
import secrets

# dataclass(frozen=True): lo que devuelven las funciones.
from dataclasses import dataclass

# datetime, timedelta y timezone: caducidades, siempre en UTC.
from datetime import datetime, timedelta, timezone

# Path representa una ruta de archivo.
from pathlib import Path

# Any: "cualquier tipo", para los datos de un estado OAuth.
from typing import Any

# SQLAlchemy: tipos de columna, consultas y restricciones.
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, delete, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Mapped, Session, mapped_column

from genevieve import waitlist
from genevieve.accounts import ACTIVE, AccountError, Base, get_account, register_artist
from genevieve.workspace import DEFAULT_DATA_ROOT

# --- 1. Reglas --------------------------------------------------------------

LINK_LIFETIME = timedelta(minutes=15)
SESSION_LIFETIME = timedelta(days=30)
OAUTH_STATE_LIFETIME = timedelta(minutes=10)

# Límite de intentos de enlaces por correo.
RATE_WINDOW = timedelta(minutes=15)
LINKS_PER_EMAIL = 5
LINKS_PER_IP = 20

# Región de una cuenta nueva (se podrá cambiar al llenar el perfil).
DEFAULT_REGION = "MX"

# Forma mínima de un correo: algo@algo.algo, sin espacios, máximo 254 caracteres.
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_EMAIL_LENGTH = 254

# Proveedores de identidad.
EMAIL, GOOGLE = "email", "google"


class AuthError(Exception):
    """Un enlace o un estado inválido, caducado o ya usado, o un correo no verificado."""


class RateLimited(AuthError):
    """Demasiados intentos en poco tiempo."""


class NeedsApproval(AuthError):
    """Correo sin cuenta y sin lugar aprobado en la lista de espera (Paso 31)."""


def hash_secret(secret: str) -> str:
    """Huella sha256 de un secreto: es lo único que se guarda en la base."""
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def normalize_email(email: str) -> str:
    """Correo en minúsculas y sin espacios; falla si no tiene forma de correo."""
    email = (email or "").strip().lower()
    if len(email) > MAX_EMAIL_LENGTH or not EMAIL_PATTERN.match(email):
        raise AuthError("eso no parece un correo")
    return email


def _utc(moment: datetime) -> datetime:
    """SQLite devuelve las fechas "sin zona"; como se guardan en UTC, se les pone UTC."""
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=timezone.utc)


def _now(now: datetime | None) -> datetime:
    return now or datetime.now(timezone.utc)


# --- 2. Tablas --------------------------------------------------------------


class IdentityRecord(Base):
    """Una forma de entrar ligada a una artista: su correo o su cuenta de Google."""

    __tablename__ = "identities"
    __table_args__ = (UniqueConstraint("provider", "subject"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider: Mapped[str] = mapped_column(String(16))
    # El correo (para EMAIL) o el "sub" de Google (para GOOGLE).
    subject: Mapped[str] = mapped_column(String(255))
    artist_id: Mapped[str] = mapped_column(ForeignKey("artists.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class LoginLinkRecord(Base):
    """Un enlace por correo pendiente de usar (solo su huella)."""

    __tablename__ = "login_links"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str] = mapped_column(String(255))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SessionRecord(Base):
    """Una sesión abierta (solo la huella del identificador de la cookie)."""

    __tablename__ = "sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    artist_id: Mapped[str] = mapped_column(ForeignKey("artists.id"))
    # Token contra CSRF de esta sesión: va en cada formulario.
    csrf_token: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class OAuthStateRecord(Base):
    """Un "estado" de OAuth (Google u OpenRouter) mientras la artista va y vuelve."""

    __tablename__ = "oauth_states"

    state_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    purpose: Mapped[str] = mapped_column(String(32))
    # Datos que hay que recordar al volver (nonce, code_verifier, artista...).
    data: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class RateEventRecord(Base):
    """Un intento contado por el límite de intentos."""

    __tablename__ = "rate_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # Qué se cuenta: "email:<huella del correo>" o "ip:<huella de la dirección>".
    # Minimización de datos: la tabla no guarda ni correos ni direcciones IP en claro.
    key: Mapped[str] = mapped_column(String(128), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


# --- 3. Límite de intentos --------------------------------------------------


def _check_rate(session: Session, key: str, limit: int, now: datetime) -> None:
    """Cuenta los intentos de la ventana y falla si ya se llegó al límite."""
    since = now - RATE_WINDOW
    # Se borran los intentos viejos: la tabla no crece sin fin.
    session.execute(delete(RateEventRecord).where(RateEventRecord.created_at < since))
    count = session.scalar(select(func.count()).select_from(RateEventRecord)
                           .where(RateEventRecord.key == key, RateEventRecord.created_at >= since))
    if count >= limit:
        raise RateLimited("demasiados intentos; espera unos minutos")
    session.add(RateEventRecord(key=key, created_at=now))


def count_attempt(engine: Engine, key: str, limit: int, now: datetime | None = None) -> None:
    """Cuenta un intento con `key` (ya sin datos en claro) y falla con RateLimited si se pasó del límite."""
    with Session(engine) as session, session.begin():
        _check_rate(session, key, limit, _now(now))


# --- 4. Enlaces por correo --------------------------------------------------


def request_login_link(engine: Engine, email: str, ip: str, now: datetime | None = None,
                       require_approval: bool = False) -> str | None:
    """Crea un enlace de un solo uso para este correo y devuelve su secreto.

    El secreto solo viaja en el correo; en la base queda su huella.
    Falla con RateLimited si hay demasiados intentos del correo o de la IP.
    No dice si el correo ya tiene cuenta (la respuesta a la artista es
    la misma en ambos casos; ver web.py).

    Con require_approval (lista de espera): si el correo no tiene cuenta ni un lugar
    aprobado, NO se crea enlace y devuelve None, para que no se le mande nada. Los
    intentos se cuentan igual, así nadie puede usar el formulario para llenar de
    correos el buzón de otra persona.
    """
    email, now = normalize_email(email), _now(now)
    token = secrets.token_urlsafe(32)
    with Session(engine) as session, session.begin():
        # El correo se cuenta por su huella: la tabla de intentos no guarda correos.
        _check_rate(session, f"email:{hash_secret(email)}", LINKS_PER_EMAIL, now)
        # La IP también se cuenta por su huella (y estas filas se borran a los 15 minutos).
        _check_rate(session, f"ip:{hash_secret(ip)}", LINKS_PER_IP, now)
        if require_approval and not may_sign_in(engine, email):
            return None
        session.add(LoginLinkRecord(token_hash=hash_secret(token), email=email,
                                    expires_at=now + LINK_LIFETIME))
    return token


def may_sign_in(engine: Engine, email: str) -> bool:
    """¿Puede entrar este correo? Sí si ya tiene cuenta o si su lugar fue aprobado."""
    email = normalize_email(email)
    return _find_identity(engine, EMAIL, email) is not None or waitlist.is_approved(engine, email)


def consume_login_link(engine: Engine, token: str, data_root: Path = DEFAULT_DATA_ROOT,
                       now: datetime | None = None, require_approval: bool = False) -> str:
    """Usa un enlace (una sola vez) y devuelve el id de la artista.

    Si es la primera vez que ese correo entra, crea su cuenta (con require_approval,
    solo si su lugar en la lista de espera fue aprobado; si no, NeedsApproval).
    """
    now = _now(now)
    with Session(engine) as session, session.begin():
        link = session.get(LoginLinkRecord, hash_secret(token or ""))
        if link is None or link.used_at is not None or _utc(link.expires_at) < now:
            raise AuthError("el enlace no es válido, ya se usó o caducó; pide uno nuevo")
        link.used_at = now
        email = link.email
    return _artist_for_identity(engine, EMAIL, email, data_root, now, require_approval)


def _find_identity(engine: Engine, provider: str, subject: str) -> str | None:
    with Session(engine) as session:
        return session.scalar(select(IdentityRecord.artist_id).where(
            IdentityRecord.provider == provider, IdentityRecord.subject == subject))


def _add_identity(engine: Engine, provider: str, subject: str, artist_id: str, now: datetime) -> None:
    with Session(engine) as session, session.begin():
        session.add(IdentityRecord(provider=provider, subject=subject, artist_id=artist_id, created_at=now))


def _artist_for_identity(engine: Engine, provider: str, subject: str, data_root: Path,
                         now: datetime, require_approval: bool = False) -> str:
    """La artista de esta identidad; si no existe, una cuenta nueva.

    Este es el ÚNICO lugar donde se crean cuentas al entrar: aquí vive el candado
    de la lista de espera. (subject es siempre un correo verificado: el del enlace
    o el que Google verificó.)
    """
    artist_id = _find_identity(engine, provider, subject)
    if artist_id is None:
        if require_approval and not waitlist.is_approved(engine, subject):
            raise NeedsApproval("todavía no tienes un lugar en Genevieve; pide el tuyo en la lista de espera")
        account, _ = register_artist(engine, DEFAULT_REGION, data_root, now)
        artist_id = account.id
        _add_identity(engine, provider, subject, artist_id, now)
    _require_active(engine, artist_id)
    return artist_id


def _require_active(engine: Engine, artist_id: str) -> None:
    account = get_account(engine, artist_id)
    if account.status != ACTIVE:
        raise AccountError(f"la cuenta está {account.status}")


# --- 5. Google --------------------------------------------------------------


def login_with_google(engine: Engine, claims: dict[str, Any], data_root: Path = DEFAULT_DATA_ROOT,
                      now: datetime | None = None, require_approval: bool = False) -> str:
    """Decide la cuenta de alguien que Google YA verificó (ver google_login.py).

    claims: los datos del token de Google, con la firma ya comprobada.
    - Se exige email_verified: un correo no verificado no sirve para nada.
    - Si esta cuenta de Google ya entró antes, es la misma artista (aunque
      haya cambiado de correo).
    - Si no, pero su correo verificado ya tiene cuenta por enlace, se
      enlaza a esa cuenta.
    - Si no, se crea una cuenta nueva con ambas identidades.
    """
    now = _now(now)
    if claims.get("email_verified") is not True:
        raise AuthError("Google no ha verificado ese correo")
    subject = str(claims.get("sub") or "")
    if not subject:
        raise AuthError("Google no envió el identificador de la cuenta")
    email = normalize_email(str(claims.get("email") or ""))

    artist_id = _find_identity(engine, GOOGLE, subject)
    if artist_id is None:
        artist_id = _artist_for_identity(engine, EMAIL, email, data_root, now, require_approval)
        _add_identity(engine, GOOGLE, subject, artist_id, now)
    _require_active(engine, artist_id)
    return artist_id


# --- 6. Estados de OAuth ----------------------------------------------------


def create_oauth_state(engine: Engine, purpose: str, data: dict[str, Any],
                       now: datetime | None = None) -> str:
    """Guarda lo que hay que recordar mientras la artista va a Google u OpenRouter.

    Devuelve el "state": un secreto que viaja en la dirección de ida y
    vuelve en la de regreso. Sirve para reconocer el regreso y para que
    nadie pueda fabricar uno (protección CSRF de OAuth).
    """
    now = _now(now)
    state = secrets.token_urlsafe(32)
    with Session(engine) as session, session.begin():
        session.add(OAuthStateRecord(state_hash=hash_secret(state), purpose=purpose,
                                     data=json.dumps(data), expires_at=now + OAUTH_STATE_LIFETIME))
    return state


def pop_oauth_state(engine: Engine, state: str, purpose: str, now: datetime | None = None) -> dict[str, Any]:
    """Recupera los datos de un estado (UNA sola vez) y lo borra."""
    now = _now(now)
    with Session(engine) as session, session.begin():
        record = session.get(OAuthStateRecord, hash_secret(state or ""))
        if record is None or record.purpose != purpose:
            raise AuthError("la vuelta no corresponde a ningún inicio; empieza de nuevo")
        expires_at, data = _utc(record.expires_at), record.data
        session.delete(record)
    # La comprobación va DESPUÉS de guardar el borrado: un estado caducado
    # también se borra (si fallara dentro del bloque, el borrado se desharía).
    if expires_at < now:
        raise AuthError("pasó demasiado tiempo; empieza de nuevo")
    return json.loads(data)


# --- 7. Sesiones ------------------------------------------------------------


@dataclass(frozen=True)
class SessionInfo:
    """Una sesión válida: de qué artista es y su token contra CSRF."""

    artist_id: str
    csrf_token: str


def create_session(engine: Engine, artist_id: str, now: datetime | None = None) -> str:
    """Abre una sesión NUEVA y devuelve el secreto que irá en la cookie.

    Siempre se crea una nueva al entrar (nunca se reutiliza una anterior):
    así nadie puede "plantar" una sesión antes de que la artista entre.
    """
    now = _now(now)
    token = secrets.token_urlsafe(32)
    with Session(engine) as session, session.begin():
        session.add(SessionRecord(token_hash=hash_secret(token), artist_id=artist_id,
                                  csrf_token=secrets.token_urlsafe(32), expires_at=now + SESSION_LIFETIME))
    return token


def get_session(engine: Engine, token: str | None, now: datetime | None = None) -> SessionInfo | None:
    """La sesión de una cookie, o None si no existe, caducó o la cuenta no está activa."""
    if not token:
        return None
    now = _now(now)
    with Session(engine) as session:
        record = session.get(SessionRecord, hash_secret(token))
        if record is None or _utc(record.expires_at) < now:
            return None
        info = SessionInfo(record.artist_id, record.csrf_token)
    try:
        _require_active(engine, info.artist_id)
    except AccountError:
        return None
    return info


def delete_session(engine: Engine, token: str | None) -> None:
    """Cierra una sesión en el servidor (la cookie deja de servir aunque alguien la copie)."""
    if not token:
        return
    with Session(engine) as session, session.begin():
        session.execute(delete(SessionRecord).where(SessionRecord.token_hash == hash_secret(token)))


def emails_of(engine: Engine, artist_id: str) -> frozenset[str]:
    """Los correos con los que entra esta artista (para reconocer a la administradora)."""
    with Session(engine) as session:
        return frozenset(session.scalars(select(IdentityRecord.subject).where(
            IdentityRecord.artist_id == artist_id, IdentityRecord.provider == EMAIL)))
