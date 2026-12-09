"""Celdas: la parte de Genevieve que pertenece a UNA sola artista (Paso 45).

Por qué existe:
    Genevieve se divide en dos mitades (Fase 1 del aislamiento por artista):

    - La RECEPCIÓN (control plane): entrar, cuentas, lista de espera,
      sesiones, consentimientos, llaves cifradas y la asignación
      artista → celda. Vive en la base compartida (data/private/genevieve.db).
    - La CELDA: todo lo de una artista. Su carpeta (perfil, material,
      propuestas, decisiones, trazas) y SU PROPIA base SQLite
      (accounts/ART-…/cell.db) con sus trabajos y sus subidas en camino.

    Hoy las dos mitades corren en el mismo proceso. La separación ya es real
    en los datos: la base de una celda no contiene sesiones ni llaves, y la de
    la recepción no contiene trabajos. Eso permite, en la Fase 2, poner cada
    celda en su propio contenedor montando SOLO su carpeta.

Reglas:
    - cell_for() es la ÚNICA puerta a los datos de una artista: valida el id
      (workspace_for) antes de abrir cualquier archivo.
    - Las tablas de celda heredan de CellBase, nunca de la Base de la
      recepción: así es imposible crear "jobs" en la base compartida o
      "sessions" en una celda.
    - Las tablas de celda NO tienen llave foránea a "artists" (esa tabla vive
      en otra base). Conservan la columna artist_id como defensa en
      profundidad: cada consulta sigue filtrando por ella.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# threading.Lock: la web atiende peticiones en varios hilos; el caché de bases se protege.
import threading

# dataclass(frozen=True): la celda como objeto de datos inmutable.
from dataclasses import dataclass

# Path representa una ruta de archivo.
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase

from genevieve.workspace import DEFAULT_DATA_ROOT, Workspace, workspace_for

# Nombre del archivo de la base de cada celda, dentro de la carpeta de la artista.
CELL_DB_NAME = "cell.db"

# La última migración de migrations_cell/. Una base de celda NUEVA se crea con
# create_all (rápido) y se marca con esta versión, para que Alembic sepa que ya
# está al día (si no, la siguiente migración intentaría crear tablas que existen).
# Una prueba comprueba que coincide con la cabeza de migrations_cell/.
CELL_SCHEMA_HEAD = "c0001"


class CellError(Exception):
    """La celda pedida no existe (p. ej. la cuenta se borró)."""


class CellBase(DeclarativeBase):
    """Clase madre de las tablas que viven en la base de UNA artista."""


def cell_name(artist_id: str) -> str:
    """Nombre de la celda de una artista (en la Fase 2, el nombre de su contenedor)."""
    return f"celda-{artist_id}"


@dataclass(frozen=True)
class Cell:
    """Lo de una artista: su carpeta y su base propia."""

    artist_id: str
    workspace: Workspace
    engine: Engine

    @property
    def name(self) -> str:
        return cell_name(self.artist_id)


def cell_db_path(workspace: Workspace) -> Path:
    return workspace.root / CELL_DB_NAME


def cell_db_files(workspace: Workspace) -> tuple[Path, ...]:
    """El archivo de la base y sus compañeros de WAL (no son obras: no se exportan)."""
    base = cell_db_path(workspace)
    return (base, base.with_name(base.name + "-wal"), base.with_name(base.name + "-shm"))


def _sqlite_engine(path: Path) -> Engine:
    engine = create_engine(f"sqlite:///{path}")

    # Como la base compartida: WAL (la web y el worker leen y escriben a la vez)
    # y busy_timeout (esperar 5 s en lugar de fallar con "database is locked").
    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

    return engine


def _stamp(engine: Engine) -> None:
    """Marca una base de celda recién creada con la versión de esquema actual."""
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE IF NOT EXISTS alembic_version "
                                   "(version_num VARCHAR(32) NOT NULL PRIMARY KEY)")
        connection.exec_driver_sql("DELETE FROM alembic_version")
        connection.exec_driver_sql("INSERT INTO alembic_version (version_num) VALUES (?)", (CELL_SCHEMA_HEAD,))


# Caché de motores por archivo: abrir una base cuesta poco, pero cada motor guarda
# conexiones; reutilizarlo evita abrir cientos. La llave es la ruta absoluta.
_ENGINES: dict[Path, Engine] = {}
_LOCK = threading.Lock()


def _registered_tables() -> None:
    """Importa los módulos con tablas de celda para que CellBase las conozca."""
    from genevieve import jobs, s3_uploads  # noqa: F401


def cell_for(artist_id: str, data_root: Path = DEFAULT_DATA_ROOT) -> Cell:
    """La celda de una artista. Crea su base (y sus tablas) si aún no existe.

    No comprueba si la cuenta está activa: eso lo decide la recepción
    (accounts.active_workspace) ANTES de pedir la celda.
    """
    workspace = workspace_for(artist_id, data_root)   # valida el id y la ruta
    if not workspace.root.is_dir():
        # Nunca se crea aquí: una carpeta borrada (cuenta borrada) no debe "revivir".
        raise CellError(f"la celda de {artist_id} no existe")
    path = cell_db_path(workspace)
    with _LOCK:
        engine = _ENGINES.get(path)
        if engine is None:
            is_new = not path.exists()
            engine = _sqlite_engine(path)
            _registered_tables()
            CellBase.metadata.create_all(engine)
            if is_new:
                _stamp(engine)
            path.chmod(0o600)   # solo el servidor la lee (como la carpeta, 0700)
            _ENGINES[path] = engine
    return Cell(artist_id, workspace, engine)


def close_cell(artist_id: str, data_root: Path = DEFAULT_DATA_ROOT) -> None:
    """Cierra la base de una celda (antes de borrar su carpeta)."""
    path = cell_db_path(workspace_for(artist_id, data_root))
    with _LOCK:
        engine = _ENGINES.pop(path, None)
    if engine is not None:
        engine.dispose()


def close_all() -> None:
    """Cierra todas las bases de celda abiertas (lo usan las pruebas al terminar)."""
    with _LOCK:
        engines = list(_ENGINES.values())
        _ENGINES.clear()
    for engine in engines:
        engine.dispose()
