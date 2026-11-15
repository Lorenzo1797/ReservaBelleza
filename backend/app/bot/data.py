"""Acceso a datos del bot (síncrono; los handlers lo ejecutan en un hilo)."""

import datetime as dt

from sqlalchemy import select

from app.database import _session_factory
from app.models import Appointment, Client
from app.repositories import users as users_repo
from app.services.notification_service import format_when
from app.timeutil import now_utc


def mark_bot_started(telegram_id: int, display_name: str) -> None:
    with _session_factory()() as db:
        user = users_repo.upsert_telegram_user(db, telegram_id, display_name)
        if user.bot_started_at is None:
            user.bot_started_at = now_utc()
            db.commit()


def upcoming_lines(telegram_id: int, limit: int = 5) -> list[str]:
    with _session_factory()() as db:
        client = db.scalar(select(Client).where(Client.telegram_user_id == telegram_id))
        if client is None:
            return []
        rows = db.scalars(
            select(Appointment)
            .where(
                Appointment.client_id == client.id,
                Appointment.status.in_(["PENDING", "CONFIRMED"]),
                Appointment.start_at >= now_utc() - dt.timedelta(hours=1),
            )
            .order_by(Appointment.start_at)
            .limit(limit)
        ).all()
        label = {"PENDING": "pendiente", "CONFIRMED": "confirmada"}
        return [
            f"• {format_when(a.start_at)} — {a.service_name_snapshot} ({label[a.status]})" for a in rows
        ]
