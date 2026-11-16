"""normaliza el nombre del check de inicio bloqueado

La migración 0004 creó el check como ck_appointment_ck_appointment_blocked_start (la convención de nombres
antepone ck_<tabla>_ al nombre ya prefijado). El modelo declara ck_appointment_blocked_start.

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-15 21:30:00
"""
from typing import Sequence, Union

from alembic import op


revision: str = '0005'
down_revision: Union[str, None] = '0004'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_WRONG = "ck_appointment_ck_appointment_blocked_start"
_RIGHT = "ck_appointment_blocked_start"


def upgrade() -> None:
    op.execute(f"ALTER TABLE appointment RENAME CONSTRAINT {_WRONG} TO {_RIGHT}")


def downgrade() -> None:
    op.execute(f"ALTER TABLE appointment RENAME CONSTRAINT {_RIGHT} TO {_WRONG}")
