"""Celdas: la asignación artista → celda en la recepción (Paso 45).

Revisión: 0006
Anterior: 0005
Fecha: 2026-12-08

Qué hace:
    Crea la tabla "cells". Los trabajos ("jobs") y las subidas en camino
    ("incoming_uploads") pasan a la base de la celda de cada artista; los
    COPIA el comando `python -m genevieve.cell_migration` (que corre después
    de esta migración). Aquí las tablas viejas NO se borran: quedan como
    respaldo para volver atrás. Una migración posterior las quitará cuando
    el despliegue esté confirmado.
"""
from alembic import op
import sqlalchemy as sa


revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Tabla nueva: no toca nada de lo que ya existe.
    op.create_table(
        'cells',
        sa.Column('artist_id', sa.String(length=16), nullable=False),
        sa.Column('name', sa.String(length=32), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['artist_id'], ['artists.id'], ),
        sa.PrimaryKeyConstraint('artist_id'),
    )


def downgrade() -> None:
    op.drop_table('cells')
