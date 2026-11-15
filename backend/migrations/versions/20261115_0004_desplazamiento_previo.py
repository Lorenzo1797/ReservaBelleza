"""desplazamiento previo: inicio bloqueado de la cita

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-15 16:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0004'
down_revision: Union[str, None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('appointment', sa.Column('blocked_start_at', sa.DateTime(timezone=True), nullable=True))
    # El margen previo es igual al posterior: blocked_end_at - service_end_at (0 en citas presenciales).
    op.execute("UPDATE appointment SET blocked_start_at = start_at - (blocked_end_at - service_end_at)")
    op.alter_column('appointment', 'blocked_start_at', nullable=False)
    op.create_check_constraint('ck_appointment_blocked_start', 'appointment', 'blocked_start_at <= start_at')


def downgrade() -> None:
    op.drop_constraint('ck_appointment_blocked_start', 'appointment', type_='check')
    op.drop_column('appointment', 'blocked_start_at')
