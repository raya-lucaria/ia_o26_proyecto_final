"""Lista de espera: Genevieve es solo para artistas con obra 100 % humana (Paso 31).

Por qué existe:
    Genevieve trata de la convivencia óptima entre la IA y lo propio del ser
    humano: la IA ayuda a MOSTRAR la obra, nunca a crearla. Para cuidar eso
    desde el día uno, una cuenta nueva solo se crea si su correo fue aprobado
    a mano por la creadora. Quien ya tenía cuenta sigue entrando igual.

Qué guarda (lo mínimo para decidir):
    correo, nombre artístico, disciplina, un enlace opcional a su obra, lo que
    cuenta de su obra y sus dos compromisos (es artista; su obra es humana).
    Una solicitud rechazada se BORRA: no hay razón para conservar esos datos.
    Una aprobada se conserva como constancia del compromiso que aceptó.

Estados:
    "pendiente" → "aprobada" (o se borra al rechazarla).
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import DateTime, String, Text, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Mapped, Session, mapped_column

from genevieve.accounts import Base

PENDING = "pendiente"
APPROVED = "aprobada"

# Disciplinas (la clave se guarda; el nombre se traduce en la página).
DISCIPLINES = {
    "musica": "Música",
    "artes_visuales": "Artes visuales (pintura, escultura, gráfica)",
    "ilustracion": "Ilustración",
    "fotografia": "Fotografía",
    "danza": "Danza",
    "escena": "Teatro o performance",
    "cine": "Cine o video",
    "escritura": "Escritura o poesía",
    "diseno": "Diseño, moda u oficios",
    "otra": "Otra",
}

# Topes de cada campo: suficiente para presentarse, sin convertir la tabla en un archivo.
MAX_NAME = 80
MAX_LINK = 300
MAX_STATEMENT = 1200
MIN_STATEMENT = 20


class WaitlistError(ValueError):
    """La solicitud no está completa o no es válida."""


class AccessRequestRecord(Base):
    """Una fila de la tabla "access_requests"."""

    __tablename__ = "access_requests"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    # Normalizado (minúsculas, sin espacios) como en auth.normalize_email: uno por correo.
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    artist_name: Mapped[str] = mapped_column(String(MAX_NAME))
    discipline: Mapped[str] = mapped_column(String(32))
    link: Mapped[str] = mapped_column(String(MAX_LINK), default="")
    statement: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default=PENDING)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


@dataclass(frozen=True)
class AccessRequest:
    id: str
    email: str
    artist_name: str
    discipline: str
    link: str
    statement: str
    status: str
    created_at: datetime


def _utc(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _copy(record: AccessRequestRecord) -> AccessRequest:
    return AccessRequest(record.id, record.email, record.artist_name, record.discipline, record.link,
                         record.statement, record.status, _utc(record.created_at))


def _clean(text: str, limit: int) -> str:
    return " ".join((text or "").split())[:limit]


def submit(engine: Engine, email: str, artist_name: str, discipline: str, link: str, statement: str,
           is_artist: bool, human_work: bool, now: datetime | None = None) -> None:
    """Guarda (o actualiza, si sigue pendiente) la solicitud de este correo.

    email ya viene normalizado y validado (auth.normalize_email).
    La respuesta a quien la envía es SIEMPRE la misma: no revela si el correo
    ya tenía solicitud, ya estaba aprobado o ya tenía cuenta.
    """
    if not (is_artist and human_work):
        raise WaitlistError("Para pedir tu lugar, confirma que eres artista y que tu obra es 100 % humana.")
    name = _clean(artist_name, MAX_NAME)
    if not name:
        raise WaitlistError("Escribe tu nombre artístico.")
    if discipline not in DISCIPLINES:
        raise WaitlistError("Elige tu disciplina.")
    link = (link or "").strip()
    if link and not (link.startswith("https://") and " " not in link and len(link) <= MAX_LINK):
        raise WaitlistError("El enlace a tu obra debe empezar con https:// (o déjalo vacío).")
    text = (statement or "").strip()[:MAX_STATEMENT]
    if len(text) < MIN_STATEMENT:
        raise WaitlistError("Cuéntame un poco más de tu obra (unas líneas bastan).")
    now = now or datetime.now(timezone.utc)
    with Session(engine) as session, session.begin():
        record = session.scalar(select(AccessRequestRecord).where(AccessRequestRecord.email == email))
        if record is None:
            session.add(AccessRequestRecord(id=f"ESP-{secrets.token_hex(6)}", email=email, artist_name=name,
                                            discipline=discipline, link=link, statement=text, status=PENDING,
                                            created_at=now))
        elif record.status == PENDING:
            record.artist_name, record.discipline, record.link, record.statement = name, discipline, link, text
        # Si ya estaba aprobada, no se cambia nada (y la respuesta es la misma).


def is_approved(engine: Engine, email: str) -> bool:
    with Session(engine) as session:
        return session.scalar(select(AccessRequestRecord.status).where(AccessRequestRecord.email == email)) == APPROVED


def list_requests(engine: Engine, status: str = PENDING) -> tuple[AccessRequest, ...]:
    """Las solicitudes en ese estado, de la más antigua a la más reciente (primero quien llegó antes)."""
    with Session(engine) as session:
        records = session.scalars(select(AccessRequestRecord).where(AccessRequestRecord.status == status)
                                  .order_by(AccessRequestRecord.created_at))
        return tuple(_copy(r) for r in records)


def approve(engine: Engine, request_id: str, now: datetime | None = None) -> AccessRequest | None:
    """Aprueba una solicitud pendiente. Devuelve la solicitud (para avisarle) o None si no existe."""
    with Session(engine) as session, session.begin():
        record = session.get(AccessRequestRecord, request_id)
        if record is None or record.status != PENDING:
            return None
        record.status, record.decided_at = APPROVED, now or datetime.now(timezone.utc)
        return _copy(record)


def reject(engine: Engine, request_id: str) -> bool:
    """Rechaza una solicitud pendiente borrándola por completo (minimización de datos)."""
    with Session(engine) as session, session.begin():
        record = session.get(AccessRequestRecord, request_id)
        if record is None or record.status != PENDING:
            return False
        session.delete(record)
        return True
