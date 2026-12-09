"""Cómo corre Alembic las migraciones de la base de UNA celda (Paso 45).

Por qué hay dos carpetas de migraciones:
    migrations/       la base de la RECEPCIÓN (cuentas, sesiones, llaves...).
    migrations_cell/  la base de cada CELDA (accounts/ART-…/cell.db: trabajos
                      y subidas en camino). Hay una base de estas por artista,
                      así que no se corre a mano: la corre, para cada una,
                      `python -m genevieve.cell_migration`.

Qué base migra:
    La que le pasa cell_migration en config.attributes["url"] (o, a mano,
    la variable GENEVIEVE_CELL_DATABASE_URL).
"""

import os

from alembic import context
from sqlalchemy import create_engine

# Cada import registra sus tablas en CellBase.metadata.
from genevieve import jobs, s3_uploads  # noqa: F401
from genevieve.cells import CellBase

config = context.config
URL = config.attributes.get("url") or os.environ.get("GENEVIEVE_CELL_DATABASE_URL")
if not URL:
    raise SystemExit("Falta la dirección de la base de la celda (GENEVIEVE_CELL_DATABASE_URL).")


def run_migrations_online() -> None:
    engine = create_engine(URL)
    with engine.connect() as connection:
        # render_as_batch: SQLite no sabe cambiar columnas con ALTER; Alembic copia la tabla.
        context.configure(connection=connection, target_metadata=CellBase.metadata, render_as_batch=True)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run_migrations_online()
