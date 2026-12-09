"""Subida directa a S3: los archivos en camino por la zona de llegada (Paso 44).

Revisión: 0005
Anterior: 0004
Fecha: 2026-12-08
"""
from alembic import op
import sqlalchemy as sa


revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Tabla nueva: no toca nada de lo que ya existe.
    op.create_table(
        'incoming_uploads',
        sa.Column('id', sa.String(length=16), nullable=False),
        sa.Column('artist_id', sa.String(length=16), nullable=False),
        sa.Column('object_key', sa.String(length=128), nullable=False),
        sa.Column('upload_id', sa.Text(), nullable=False),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('kind', sa.String(length=8), nullable=False),
        sa.Column('declared_size', sa.Integer(), nullable=False),
        sa.Column('part_size', sa.Integer(), nullable=False),
        sa.Column('part_count', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('message', sa.Text(), nullable=True),
        sa.Column('part_checksums', sa.Text(), nullable=False),
        sa.Column('sha256', sa.String(length=64), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('seen', sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(['artist_id'], ['artists.id'], ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_incoming_uploads_artist_id'), 'incoming_uploads', ['artist_id'], unique=False)
    op.create_index(op.f('ix_incoming_uploads_status'), 'incoming_uploads', ['status'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_incoming_uploads_status'), table_name='incoming_uploads')
    op.drop_index(op.f('ix_incoming_uploads_artist_id'), table_name='incoming_uploads')
    op.drop_table('incoming_uploads')
