"""Entrega de notificaciones pendientes y programación de recordatorios (proceso del bot)."""

import asyncio
import datetime as dt
import logging
from collections.abc import Awaitable, Callable

from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Appointment, Notification, NotificationEvent, NotificationStatus as N, User
from app.services import notification_service
from app.timeutil import now_utc

logger = logging.getLogger("reservabelleza.notifications")

Sender = Callable[[int, str], Awaitable[None]]

MAX_ATTEMPTS = 5
LEASE = dt.timedelta(minutes=2)


def _backoff(attempts: int) -> dt.timedelta:
    return dt.timedelta(seconds=min(30 * 2 ** (attempts - 1), 1800))


def _claim(db: Session, now: dt.datetime, limit: int) -> list[int]:
    """Reserva filas con SKIP LOCKED y un arrendamiento corto: dos procesos nunca envían la misma."""
    rows = db.scalars(
        select(Notification)
        .where(Notification.status == N.PENDING.value, Notification.next_attempt_at <= now)
        .order_by(Notification.id)
        .limit(limit)
        .with_for_update(skip_locked=True)
    ).all()
    for row in rows:
        row.next_attempt_at = now + LEASE
    ids = [r.id for r in rows]
    db.commit()
    return ids


def _skip_reason(db: Session, row: Notification) -> str | None:
    appt = db.get(Appointment, row.appointment_id)
    if appt is None:
        return "appointment_missing"
    if row.event_type == NotificationEvent.REMINDER.value:
        if appt.status != "CONFIRMED" or appt.start_at != row.appointment_start_at:
            return "appointment_changed"
        if appt.reminder_sent_at is not None:
            return "already_reminded"
    user = db.scalar(select(User).where(User.telegram_user_id == row.recipient_telegram_id))
    if user is None or user.bot_started_at is None:
        return "bot_not_started"
    return None


async def deliver_pending(db: Session, sender: Sender, *, limit: int = 20, now: dt.datetime | None = None) -> int:
    now = now or now_utc()
    sent = 0
    for nid in _claim(db, now, limit):
        row = db.get(Notification, nid)
        db.refresh(row)
        if row.status != N.PENDING.value:
            continue
        reason = _skip_reason(db, row)
        if reason:
            row.status, row.last_error = N.SKIPPED.value, reason
            db.commit()
            continue
        try:
            await sender(row.recipient_telegram_id, row.text)
        except TelegramForbiddenError:
            row.status, row.last_error = N.SKIPPED.value, "forbidden"
        except TelegramRetryAfter as exc:
            row.next_attempt_at = now_utc() + dt.timedelta(seconds=int(exc.retry_after) + 1)
            row.last_error = "retry_after"
        except Exception as exc:  # noqa: BLE001 - se registra solo el tipo, nunca datos sensibles
            row.attempts += 1
            row.last_error = type(exc).__name__[:100]
            if row.attempts >= MAX_ATTEMPTS:
                row.status = N.FAILED.value
            else:
                row.next_attempt_at = now_utc() + _backoff(row.attempts)
            logger.warning("Fallo al enviar la notificación %s: %s", nid, type(exc).__name__)
        else:
            row.status, row.sent_at, row.last_error = N.SENT.value, now_utc(), None
            if row.event_type == NotificationEvent.REMINDER.value:
                appt = db.get(Appointment, row.appointment_id)
                if appt is not None:
                    appt.reminder_sent_at = row.sent_at
            sent += 1
        db.commit()
    return sent


async def run_loop(session_factory: Callable[[], Session], sender: Sender, settings) -> None:
    """Ciclo infinito: nunca termina por un error puntual."""
    last_scan = dt.datetime.min.replace(tzinfo=dt.timezone.utc)
    while True:
        try:
            with session_factory() as db:
                now = now_utc()
                if (now - last_scan).total_seconds() >= settings.reminder_scan_seconds:
                    notification_service.enqueue_due_reminders(db, now)
                    last_scan = now
                await deliver_pending(db, sender)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Ciclo de notificaciones falló: %s", type(exc).__name__)
        await asyncio.sleep(settings.notification_poll_seconds)
