"""Tablas de la celda: trabajos y subidas en camino de UNA artista (Paso 45).

Revisión: c0001
Anterior:
Fecha: 2026-12-08

Son las mismas columnas que tenían "jobs" e "incoming_uploads" en la base
compartida (migraciones 0001, 0002 y 0005), sin la llave foránea a "artists":
esa tabla vive en la recepción.
"""
from alembic import op
import sqlalchemy as sa


revision = 'c0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'jobs',
        sa.Column('id', sa.String(length=16), nullable=False),
        sa.Column('artist_id', sa.String(length=16), nullable=False),
        sa.Column('task', sa.Text(), nullable=False),
        sa.Column('autonomy', sa.Integer(), nullable=False),
        sa.Column('media_ids', sa.Text(), nullable=False),
        sa.Column('publish_languages', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('stop_reason', sa.Text(), nullable=True),
        sa.Column('final_text', sa.Text(), nullable=True),
        sa.Column('proposal_ids', sa.Text(), nullable=False),
        sa.Column('notes', sa.Text(), nullable=False),
        sa.Column('steps', sa.Integer(), nullable=False),
        sa.Column('tool_calls', sa.Integer(), nullable=False),
        sa.Column('failures', sa.Integer(), nullable=False),
        sa.Column('parent_id', sa.String(length=16), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_jobs_artist_id'), 'jobs', ['artist_id'], unique=False)
    op.create_index(op.f('ix_jobs_status'), 'jobs', ['status'], unique=False)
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
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_incoming_uploads_artist_id'), 'incoming_uploads', ['artist_id'], unique=False)
    op.create_index(op.f('ix_incoming_uploads_status'), 'incoming_uploads', ['status'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_incoming_uploads_status'), table_name='incoming_uploads')
    op.drop_index(op.f('ix_incoming_uploads_artist_id'), table_name='incoming_uploads')
    op.drop_table('incoming_uploads')
    op.drop_index(op.f('ix_jobs_status'), table_name='jobs')
    op.drop_index(op.f('ix_jobs_artist_id'), table_name='jobs')
    op.drop_table('jobs')
