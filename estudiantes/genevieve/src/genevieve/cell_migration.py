"""Migración de cada celda y reparto de los datos de antes del Paso 45.

Qué hace, para cada artista registrada en la recepción:
    1. Aplica las migraciones de migrations_cell/ a SU base (accounts/ART-…/cell.db),
       creándola si no existe.
    2. Copia sus trabajos y sus subidas en camino desde las tablas viejas de la
       base compartida ("jobs" e "incoming_uploads"), si todavía existen.
       Es idempotente: una fila que ya está en la celda no se vuelve a copiar,
       así que correrlo dos veces no duplica nada.
    3. Le asigna su celda en la tabla "cells" (si no la tenía).

Las tablas viejas NO se borran: son el respaldo para volver atrás.

Cuándo corre:
    En el servidor, el servicio "migrate" de docker compose lo corre justo
    después de `alembic upgrade head` (la base de la recepción):

        python -m genevieve.cell_migration

No usa ningún modelo de lenguaje.
"""

# Permite escribir anotaciones como `str | None` sin evaluarlas al cargar.
from __future__ import annotations

# logging: qué hizo con cada celda (solo ids y conteos, nunca contenido).
import logging

# os: la dirección de la base, como la aplicación.
import os

# Path representa una ruta de archivo.
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import MetaData, Table, inspect, select
from sqlalchemy.engine import Engine

from genevieve import jobs, s3_uploads
from genevieve.accounts import DEFAULT_DATABASE_URL, assigned_cell, list_accounts, open_database
from genevieve.cells import cell_db_path, cell_for, close_cell
from genevieve.paths import REPO_ROOT
from genevieve.workspace import DEFAULT_DATA_ROOT, workspace_for

log = logging.getLogger("genevieve.cell_migration")

# Las migraciones de las celdas (se copian a la imagen junto a migrations/).
CELL_MIGRATIONS_DIR = REPO_ROOT / "migrations_cell"

# Tabla vieja de la base compartida → tabla de la celda.
LEGACY_TABLES: tuple[Table, ...] = (jobs.JobRecord.__table__, s3_uploads.IncomingRecord.__table__)


def cell_alembic_config(db_path: Path) -> Config:
    """La configuración de Alembic para la base de UNA celda."""
    config = Config()
    config.set_main_option("script_location", str(CELL_MIGRATIONS_DIR))
    config.attributes["url"] = f"sqlite:///{db_path}"
    return config


def upgrade_cell(db_path: Path) -> None:
    """Aplica las migraciones pendientes a la base de una celda."""
    command.upgrade(cell_alembic_config(db_path), "head")
    db_path.chmod(0o600)


def copy_legacy_rows(control: Engine, cell_engine: Engine, artist_id: str) -> dict[str, int]:
    """Copia a la celda las filas de ESTA artista que siguen en la base compartida."""
    existing = set(inspect(control).get_table_names())
    copied: dict[str, int] = {}
    for table in LEGACY_TABLES:
        if table.name not in existing:
            continue
        # Solo las columnas que la celda conoce (por nombre), de las filas de esta artista.
        legacy = Table(table.name, MetaData(), autoload_with=control)
        columns = [c.name for c in table.columns if c.name in legacy.c]
        with control.connect() as source:
            rows = [dict(r._mapping) for r in source.execute(
                select(*(legacy.c[name] for name in columns)).where(legacy.c.artist_id == artist_id))]
        with cell_engine.begin() as target:
            present = set(target.execute(select(table.c.id)).scalars())
            fresh = [r for r in rows if r["id"] not in present]
            if fresh:
                target.execute(table.insert(), fresh)
        copied[table.name] = len(fresh)
    return copied


def migrate_all(control_url: str = DEFAULT_DATABASE_URL, data_root: Path = DEFAULT_DATA_ROOT) -> list[str]:
    """Migra la celda de cada artista y le copia sus datos. Devuelve un resumen por celda."""
    control = open_database(control_url)
    summary = []
    for account in list_accounts(control):
        workspace = workspace_for(account.id, data_root)
        if not workspace.root.is_dir():
            summary.append(f"{account.id}: sin carpeta, se omite")
            continue
        # La celda se cierra (si estaba abierta en este proceso) antes de migrarla.
        close_cell(account.id, data_root)
        upgrade_cell(cell_db_path(workspace))
        copied = copy_legacy_rows(control, cell_for(account.id, data_root).engine, account.id)
        name = assigned_cell(control, account.id)
        summary.append(f"{name}: " + ", ".join(f"{n} {t}" for t, n in copied.items()) if copied
                       else f"{name}: al día")
    control.dispose()
    return summary


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    url = os.environ.get("GENEVIEVE_DATABASE_URL", DEFAULT_DATABASE_URL)
    data_root = Path(os.environ.get("GENEVIEVE_DATA_ROOT", DEFAULT_DATA_ROOT))
    for line in migrate_all(url, data_root):
        log.info("celda %s", line)


if __name__ == "__main__":
    main()
