"""cola de notificaciones y marca de bot iniciado

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-15 10:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0003'
down_revision: Union[str, None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('app_user', sa.Column('bot_started_at', sa.DateTime(timezone=True), nullable=True))
    op.create_table(
        'notification',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('event_type', sa.String(length=20), nullable=False),
        sa.Column('appointment_id', sa.Integer(), nullable=False),
        sa.Column('recipient_telegram_id', sa.BigInteger(), nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('dedupe_key', sa.String(length=160), nullable=False),
        sa.Column('status', sa.String(length=10), server_default=sa.text("'PENDING'"), nullable=False),
        sa.Column('attempts', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('appointment_start_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('next_attempt_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('sent_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_error', sa.String(length=120), nullable=True),
        sa.CheckConstraint(
            "status IN ('PENDING', 'SENT', 'FAILED', 'SKIPPED')", name=op.f('ck_notification_status')
        ),
        sa.CheckConstraint(
            "event_type IN ('REQUEST_RECEIVED', 'REQUEST_FOR_STAFF', 'CONFIRMED', 'RESCHEDULED', "
            "'CANCELLED', 'REMINDER')",
            name=op.f('ck_notification_event_type'),
        ),
        sa.ForeignKeyConstraint(
            ['appointment_id'], ['appointment.id'],
            name=op.f('fk_notification_appointment_id_appointment'), ondelete='CASCADE',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_notification')),
        sa.UniqueConstraint('dedupe_key', name=op.f('uq_notification_dedupe_key')),
    )
    op.create_index(
        'ix_notification_status_next_attempt_at', 'notification', ['status', 'next_attempt_at'], unique=False
    )


def downgrade() -> None:
    op.drop_index('ix_notification_status_next_attempt_at', table_name='notification')
    op.drop_table('notification')
    op.drop_column('app_user', 'bot_started_at')
