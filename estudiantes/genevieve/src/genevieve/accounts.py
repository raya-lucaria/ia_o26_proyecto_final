"""Registro de artistas en una base de datos (Día 6).

Qué guarda:
    Solo lo mínimo para saber QUIÉN existe: id, región, fecha de alta y
    estado. El trabajo creativo (perfil, material, propuestas) vive en la
    carpeta de cada artista (workspace.py), no aquí. El Día 7 añadirá el
    inicio de sesión (correo o Google) enlazado a este id.

Por qué SQLAlchemy:
    Es la biblioteca estándar de Python para bases de datos. Hoy usamos
    SQLite (un solo archivo, sin servidor, gratis). Si Genevieve crece,
    se pasa a PostgreSQL cambiando solo la dirección de la base
    ("sqlite:///..." por "postgresql://..."), sin reescribir consultas.

Estados:
    "activa": puede usar Genevieve.
    "suspendida": existe, pero no puede iniciar trabajos (p. ej. abuso).
    (Borrar la cuenta y sus datos llega el Día 11, con exportar.)
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# dataclass(frozen=True): lo que devuelven las funciones, sin depender de la base.
from dataclasses import dataclass

# datetime y timezone: la fecha de alta, siempre en UTC.
from datetime import datetime, timezone

# Path representa una ruta de archivo.
from pathlib import Path

# SQLAlchemy: create_engine abre la base; event pone las opciones de SQLite; String/DateTime son tipos de
# columna; select arma consultas; Session agrupa operaciones.
from sqlalchemy import DateTime, ForeignKey, String, create_engine, event, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from genevieve.cells import Cell, cell_for, cell_name
from genevieve.paths import PRIVATE_DIR
from genevieve.workspace import (
    DEFAULT_DATA_ROOT,
    Workspace,
    check_artist_id,
    check_region,
    create_workspace,
    new_artist_id,
    workspace_for,
)

# Base de datos por defecto: un archivo SQLite en data/private/ (fuera de Git).
DEFAULT_DATABASE_URL = f"sqlite:///{PRIVATE_DIR / 'genevieve.db'}"

ACTIVE = "activa"
SUSPENDED = "suspendida"
STATUSES = frozenset({ACTIVE, SUSPENDED})


class AccountError(Exception):
    """La artista no existe, no está activa, o el estado pedido no es válido."""


# --- 1. Las tablas ----------------------------------------------------------


class Base(DeclarativeBase):
    """Clase madre de las tablas de la RECEPCIÓN (requisito de SQLAlchemy).

    Desde el Paso 45, lo de cada artista (trabajos, subidas en camino) vive en
    la base de su celda, con otra clase madre (cells.CellBase).
    """


# Nombre explícito para leer el código: la base compartida es la de la recepción.
ControlBase = Base


class ArtistRecord(Base):
    """Una fila de la tabla "artists"."""

    __tablename__ = "artists"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    region: Mapped[str] = mapped_column(String(2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16), default=ACTIVE)


class CellRecord(Base):
    """Una fila de la tabla "cells": a qué celda va cada artista (Paso 45).

    Hoy todas las celdas corren en el mismo proceso y el nombre solo se
    registra. En la Fase 2, la recepción enruta a ese nombre (su contenedor).
    """

    __tablename__ = "cells"

    artist_id: Mapped[str] = mapped_column(ForeignKey("artists.id"), primary_key=True)
    name: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


@dataclass(frozen=True)
class ArtistAccount:
    """Una artista registrada (copia de la fila, para usarla fuera de la base)."""

    id: str
    region: str
    created_at: datetime
    status: str


def _account(record: ArtistRecord) -> ArtistAccount:
    # SQLite no guarda la zona horaria: al releer, la fecha llega "sin zona".
    # Como siempre se guarda en UTC, se le vuelve a poner UTC.
    created = record.created_at
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    return ArtistAccount(record.id, record.region, created, record.status)


# --- 2. API pública ---------------------------------------------------------


def open_database(url: str = DEFAULT_DATABASE_URL) -> Engine:
    """Abre (o crea) la base y sus tablas. Para SQLite crea también la carpeta."""
    if url.startswith("sqlite:///"):
        Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(url)
    if url.startswith("sqlite"):
        # En el servidor, la web y el worker usan la MISMA base a la vez (Día 12):
        # - WAL: quien lee no bloquea a quien escribe (y al revés);
        # - busy_timeout: si la base está ocupada un instante, se espera hasta 5 s
        #   en lugar de fallar con "database is locked".
        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(connection, _record):
            cursor = connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.close()
    # create_all crea las tablas que falten; no toca las que ya existen.
    # (En el servidor, antes de arrancar se aplican las migraciones de Alembic; ver migrations/.)
    Base.metadata.create_all(engine)
    return engine


def register_artist(engine: Engine, region: str, data_root: Path = DEFAULT_DATA_ROOT,
                    now: datetime | None = None) -> tuple[ArtistAccount, Workspace]:
    """Da de alta a una artista: su fila en la base y sus carpetas."""
    check_region(region)
    artist_id = new_artist_id()
    record = ArtistRecord(id=artist_id, region=region, status=ACTIVE,
                          created_at=now or datetime.now(timezone.utc))
    # Primero las carpetas: si fallan, no queda una fila sin carpetas.
    workspace = create_workspace(artist_id, data_root)
    # "with Session(...)" cierra la sesión al terminar; commit() guarda.
    with Session(engine) as session:
        session.add(record)
        session.flush()   # la fila de la artista antes que la de su celda (llave foránea)
        # Su celda queda asignada desde el alta (Paso 45).
        session.add(CellRecord(artist_id=artist_id, name=cell_name(artist_id), created_at=record.created_at))
        session.commit()
        account = _account(record)
    return account, workspace


def assigned_cell(engine: Engine, artist_id: str) -> str:
    """El nombre de la celda de una artista; si no tenía (cuenta de antes del Paso 45), se le asigna."""
    check_artist_id(artist_id)
    with Session(engine) as session, session.begin():
        record = session.get(CellRecord, artist_id)
        if record is None:
            if session.get(ArtistRecord, artist_id) is None:
                raise AccountError(f"no existe la artista {artist_id}")
            record = CellRecord(artist_id=artist_id, name=cell_name(artist_id),
                                created_at=datetime.now(timezone.utc))
            session.add(record)
        return record.name


def get_account(engine: Engine, artist_id: str) -> ArtistAccount:
    """Busca una artista por id. Falla si no existe."""
    check_artist_id(artist_id)
    with Session(engine) as session:
        record = session.get(ArtistRecord, artist_id)
        if record is None:
            raise AccountError(f"no existe la artista {artist_id}")
        return _account(record)


def active_workspace(engine: Engine, artist_id: str,
                     data_root: Path = DEFAULT_DATA_ROOT) -> tuple[ArtistAccount, Workspace]:
    """La cuenta y la carpeta de una artista ACTIVA (lo que usa cada trabajo)."""
    account = get_account(engine, artist_id)
    if account.status != ACTIVE:
        raise AccountError(f"la cuenta {artist_id} está {account.status}")
    return account, workspace_for(artist_id, data_root)


def set_status(engine: Engine, artist_id: str, status: str) -> ArtistAccount:
    """Cambia el estado de una cuenta (activa o suspendida)."""
    if status not in STATUSES:
        raise AccountError(f"estado inválido: {status!r}")
    check_artist_id(artist_id)
    with Session(engine) as session:
        record = session.get(ArtistRecord, artist_id)
        if record is None:
            raise AccountError(f"no existe la artista {artist_id}")
        record.status = status
        session.commit()
        return _account(record)


def list_accounts(engine: Engine) -> tuple[ArtistAccount, ...]:
    """Todas las artistas, de la más antigua a la más reciente."""
    with Session(engine) as session:
        records = session.scalars(select(ArtistRecord).order_by(ArtistRecord.created_at))
        return tuple(_account(r) for r in records)


def active_cell(engine: Engine, artist_id: str, data_root: Path = DEFAULT_DATA_ROOT) -> tuple[ArtistAccount, Cell]:
    """La cuenta y la CELDA de una artista activa (Paso 45).

    La recepción decide primero si la cuenta existe y está activa; solo
    entonces se abre su celda (su carpeta y su base propia).
    """
    account, _workspace = active_workspace(engine, artist_id, data_root)
    return account, cell_for(artist_id, data_root)
