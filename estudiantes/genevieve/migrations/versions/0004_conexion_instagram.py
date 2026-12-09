"""Conexión de solo lectura con Instagram: el token cifrado de cada artista (Paso 42).

Revisión: 0004
Anterior: 0003
Fecha: 2026-11-07
"""
from alembic import op
import sqlalchemy as sa


revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Tabla nueva: no toca nada de lo que ya existe.
    op.create_table(
        'instagram_connections',
        sa.Column('artist_id', sa.String(length=16), nullable=False),
        sa.Column('ig_user_id', sa.String(length=64), nullable=False),
        sa.Column('username', sa.String(length=64), nullable=False),
        sa.Column('ciphertext', sa.Text(), nullable=False),
        sa.Column('connected_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('last_import_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['artist_id'], ['artists.id'], ),
        sa.PrimaryKeyConstraint('artist_id'),
    )


def downgrade() -> None:
    op.drop_table('instagram_connections')
