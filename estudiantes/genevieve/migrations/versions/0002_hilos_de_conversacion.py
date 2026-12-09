"""Hilos de conversación: cada trabajo puede responder a uno anterior (Paso 27).

Revisión: 0002
Anterior: 0001
Fecha: 2026-11-05
"""
from alembic import op
import sqlalchemy as sa


revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Columna nueva y opcional: los trabajos que ya existen quedan como inicio de su propio hilo.
    with op.batch_alter_table('jobs', schema=None) as batch_op:
        batch_op.add_column(sa.Column('parent_id', sa.String(length=16), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('jobs', schema=None) as batch_op:
        batch_op.drop_column('parent_id')
