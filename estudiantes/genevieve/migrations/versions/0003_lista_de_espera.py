"""Lista de espera: solicitudes de acceso que la creadora aprueba a mano (Paso 31).

Revisión: 0003
Anterior: 0002
Fecha: 2026-11-07
"""
from alembic import op
import sqlalchemy as sa


revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Tabla nueva: no toca a las artistas ni a las cuentas que ya existen.
    op.create_table(
        'access_requests',
        sa.Column('id', sa.String(length=16), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('artist_name', sa.String(length=80), nullable=False),
        sa.Column('discipline', sa.String(length=32), nullable=False),
        sa.Column('link', sa.String(length=300), nullable=False),
        sa.Column('statement', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('access_requests', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_access_requests_email'), ['email'], unique=True)


def downgrade() -> None:
    with op.batch_alter_table('access_requests', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_access_requests_email'))
    op.drop_table('access_requests')
