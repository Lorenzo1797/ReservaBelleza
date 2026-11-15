"""snapshot de servicio en citas y activación de roles de personal

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-14 22:30:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0002'
down_revision: Union[str, None] = '0001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('appointment', sa.Column('service_name_snapshot', sa.String(length=120), nullable=True))
    op.add_column('appointment', sa.Column('price_snapshot', sa.Numeric(precision=12, scale=2), nullable=True))
    op.add_column('appointment', sa.Column('duration_minutes_snapshot', sa.Integer(), nullable=True))
    # Citas existentes: la mejor aproximación disponible es el servicio actual.
    op.execute(
        "UPDATE appointment a SET service_name_snapshot = s.name, price_snapshot = s.price, "
        "duration_minutes_snapshot = s.duration_minutes FROM service s WHERE s.id = a.service_id"
    )
    op.alter_column('appointment', 'service_name_snapshot', nullable=False)
    op.alter_column('appointment', 'price_snapshot', nullable=False)
    op.alter_column('appointment', 'duration_minutes_snapshot', nullable=False)
    op.create_check_constraint(op.f('ck_appointment_price_snapshot'), 'appointment', 'price_snapshot >= 0')
    op.create_check_constraint(
        op.f('ck_appointment_duration_snapshot'), 'appointment', 'duration_minutes_snapshot > 0'
    )
    op.add_column(
        'business_role', sa.Column('active', sa.Boolean(), server_default=sa.text('true'), nullable=False)
    )


def downgrade() -> None:
    op.drop_column('business_role', 'active')
    op.drop_constraint(op.f('ck_appointment_duration_snapshot'), 'appointment', type_='check')
    op.drop_constraint(op.f('ck_appointment_price_snapshot'), 'appointment', type_='check')
    op.drop_column('appointment', 'duration_minutes_snapshot')
    op.drop_column('appointment', 'price_snapshot')
    op.drop_column('appointment', 'service_name_snapshot')
