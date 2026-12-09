"""Cómo corre Alembic las migraciones de Genevieve (Día 12).

Por qué existe:
    En local, open_database() crea las tablas que falten (create_all). Eso
    sirve para EMPEZAR, pero no para CAMBIAR una tabla que ya tiene datos
    (añadir una columna, por ejemplo). En el servidor, antes de arrancar
    la web y el worker, se corre "alembic upgrade head": aplica en orden
    los cambios pendientes de migrations/versions/ sin perder datos.

Qué tablas conoce:
    Todas las de Genevieve: se importan aquí sus módulos para que
    Base.metadata las tenga registradas (como hace web.py al arrancar).
"""

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine

# Cada import registra sus tablas en Base.metadata (no se usan de otra forma).
from genevieve import auth, jobs, key_store, preferences, privacy, waitlist  # noqa: F401
from genevieve.accounts import DEFAULT_DATABASE_URL, Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# La misma dirección que usa la aplicación (nunca escrita en alembic.ini).
DATABASE_URL = os.environ.get("GENEVIEVE_DATABASE_URL", DEFAULT_DATABASE_URL)


def run_migrations_offline() -> None:
    """Genera el SQL sin conectarse (para revisarlo a mano)."""
    context.configure(url=DATABASE_URL, target_metadata=Base.metadata, literal_binds=True,
                      render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Aplica las migraciones sobre la base."""
    if DATABASE_URL.startswith("sqlite:///"):
        # Igual que open_database(): la carpeta de la base debe existir.
        os.makedirs(os.path.dirname(DATABASE_URL.removeprefix("sqlite:///")) or ".", exist_ok=True)
    engine = create_engine(DATABASE_URL)
    with engine.connect() as connection:
        # render_as_batch: SQLite no sabe cambiar columnas con ALTER; Alembic copia la tabla.
        context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
