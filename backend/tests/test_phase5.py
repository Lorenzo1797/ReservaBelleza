"""Fase 5: informes, notificaciones, recordatorios y comandos del bot (TEST-106 en adelante)."""

import datetime as dt
from unittest.mock import AsyncMock, MagicMock

from aiogram.exceptions import TelegramForbiddenError
from aiogram.types import Message
from sqlalchemy import func, select

from app.models import Appointment, Notification, User
from app.services import notification_dispatcher as dispatcher
from app.services import notification_service as notifications
from app.timeutil import now_utc

from .conftest import ADMIN_ID, sign_init_data
from .support import CLIENT2_TG, CLIENT_TG, PRO_A_TG, RECEPTIONIST_TG, at, day_plus, world  # noqa: F401
from .test_appointments_api import _patch


def _notes(db, **filters):
    db.expire_all()
    stmt = select(Notification).order_by(Notification.id)
    for k, v in filters.items():
        stmt = stmt.where(getattr(Notification, k) == v)
    return db.scalars(stmt).all()


def _start_bot(db, *telegram_ids):
    for tg in telegram_ids:
        db.scalar(select(User).where(User.telegram_user_id == tg)).bot_started_at = now_utc()
    db.commit()


class FakeSender:
    def __init__(self, error: Exception | None = None):
        self.sent: list[tuple[int, str]] = []
        self.error = error

    async def __call__(self, chat_id: int, text: str) -> None:
        if self.error:
            raise self.error
        self.sent.append((chat_id, text))


def _confirmed_in(db, world, hours: float, who=CLIENT_TG) -> int:
    """Cita CONFIRMED que empieza dentro de `hours` (se ajusta directamente en BD)."""
    appt_id = world.book(who).json()["id"]
    assert _patch(world, ADMIN_ID, appt_id, action="CONFIRM").status_code == 200
    appt = db.get(Appointment, appt_id)
    start = (now_utc() + dt.timedelta(hours=hours)).replace(second=0, microsecond=0)
    appt.start_at, appt.service_end_at = start, start + dt.timedelta(hours=1)
    appt.blocked_start_at = appt.start_at
    appt.blocked_end_at = appt.service_end_at
    db.commit()
    return appt_id


# ---- Informes ---------------------------------------------------------------

def test_106_report_counts_statuses_and_top_services(world):
    day = day_plus(3).isoformat()
    a = world.book(CLIENT_TG, "S60", at(3, 9)).json()["id"]
    world.book(CLIENT2_TG, "S60", at(3, 11))
    c = world.book(CLIENT_TG, "S30", at(3, 14)).json()["id"]
    _patch(world, ADMIN_ID, a, action="CONFIRM")
    _patch(world, ADMIN_ID, c, action="CANCEL")
    r = world.request("GET", f"/api/reports/summary?from={day}&to={day}", ADMIN_ID)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["total"] == 3
    assert body["by_status"] == {"PENDING": 1, "CONFIRMED": 1, "COMPLETED": 0, "CANCELLED": 1, "NO_SHOW": 0}
    assert body["top_services"] == [{"service_id": world.service_ids["S60"], "name": "S60", "appointments": 2}]


def test_107_occupancy_uses_union_of_blocked_time_over_working_windows(world):
    day = day_plus(4).isoformat()
    world.book(CLIENT_TG, "S60", at(4, 9))  # 60 min en profesional A
    cancelled = world.book(CLIENT2_TG, "S30", at(4, 15)).json()["id"]
    _patch(world, ADMIN_ID, cancelled, action="CANCEL")  # no cuenta
    body = world.request("GET", f"/api/reports/summary?from={day}&to={day}", ADMIN_ID).json()
    by_id = {o["professional_id"]: o for o in body["occupancy"]}
    assert by_id[world.pro_a] == {
        "professional_id": world.pro_a,
        "name": "Profesional A",
        "booked_minutes": 60,
        "available_minutes": 720,  # 08:00-20:00
        "occupancy_percent": 8.3,
    }
    assert by_id[world.pro_b]["booked_minutes"] == 0


def test_108_report_is_admin_only_and_validates_range(world):
    url = "/api/reports/summary"
    assert world.http.get(url).status_code == 401
    for who in (RECEPTIONIST_TG, PRO_A_TG, CLIENT_TG):
        assert world.request("GET", url, who).status_code == 403
    assert world.request("GET", url, ADMIN_ID).status_code == 200  # mes actual por defecto
    bad = world.request("GET", "/api/reports/summary?from=2030-02-02&to=2030-02-01", ADMIN_ID)
    assert bad.status_code == 400 and bad.json()["code"] == "invalid_range"


# ---- Notificaciones ---------------------------------------------------------

def test_109_client_request_notifies_client_and_alerts_staff(world, db):
    assert world.book(CLIENT_TG).status_code == 201
    rows = _notes(db)
    by_event = {}
    for n in rows:
        by_event.setdefault(n.event_type, set()).add(n.recipient_telegram_id)
    assert by_event["REQUEST_RECEIVED"] == {CLIENT_TG}
    assert by_event["REQUEST_FOR_STAFF"] == {ADMIN_ID, RECEPTIONIST_TG}
    assert all(n.status == "PENDING" for n in rows)
    assert "S60" in next(n for n in rows if n.event_type == "REQUEST_RECEIVED").text


def test_110_confirm_cancel_reschedule_and_create_and_confirm_enqueue(world, db):
    appt = world.book(CLIENT_TG).json()["id"]
    _patch(world, RECEPTIONIST_TG, appt, action="CONFIRM")
    _patch(world, RECEPTIONIST_TG, appt, action="RESCHEDULE", start_at=at(3, 12))
    _patch(world, RECEPTIONIST_TG, appt, action="CANCEL")
    events = [n.event_type for n in _notes(db, recipient_telegram_id=CLIENT_TG)]
    assert events == ["REQUEST_RECEIVED", "CONFIRMED", "RESCHEDULED", "CANCELLED"]
    assert "Antes:" in _notes(db, event_type="RESCHEDULED")[0].text

    direct = world.request(
        "POST", "/api/appointments", RECEPTIONIST_TG,
        json={
            "service_id": world.service_ids["S30"], "professional_id": world.pro_a, "start_at": at(5, 10),
            "modality": "IN_PLACE", "confirm": True, "client": {"name": "Sin Telegram", "phone": "3000000000"},
        },
    )
    assert direct.status_code == 201
    # un cliente sin Telegram no genera avisos y tampoco alerta al personal
    assert len(_notes(db)) == 4 + 2


def test_111_same_event_is_not_duplicated(world, db):
    appt = world.book(CLIENT_TG).json()["id"]
    first = len(_notes(db))
    assert _patch(world, ADMIN_ID, appt, action="CONFIRM").status_code == 200
    assert _patch(world, ADMIN_ID, appt, action="CONFIRM").status_code == 409  # no se vuelve a confirmar
    assert len(_notes(db)) == first + 1
    keys = [n.dedupe_key for n in _notes(db)]
    assert len(keys) == len(set(keys))


async def test_112_dispatch_sends_only_to_users_who_started_the_bot(world, db):
    world.book(CLIENT_TG)
    sender = FakeSender()
    _start_bot(db, CLIENT_TG)
    sent = await dispatcher.deliver_pending(db, sender)
    assert sent == 1 and [c for c, _ in sender.sent] == [CLIENT_TG]
    rows = {n.event_type + str(n.recipient_telegram_id): n for n in _notes(db)}
    assert rows[f"REQUEST_RECEIVED{CLIENT_TG}"].status == "SENT"
    staff = rows[f"REQUEST_FOR_STAFF{ADMIN_ID}"]
    assert (staff.status, staff.last_error) == ("SKIPPED", "bot_not_started")
    assert await dispatcher.deliver_pending(db, sender) == 0  # nada pendiente: no reenvía


async def test_113_send_failure_never_undoes_the_booking_and_is_retried(world, db):
    r = world.book(CLIENT_TG)
    assert r.status_code == 201
    _start_bot(db, CLIENT_TG)
    failing = FakeSender(error=RuntimeError("red caída"))
    now = now_utc() + dt.timedelta(minutes=1)
    await dispatcher.deliver_pending(db, failing, now=now)
    row = _notes(db, recipient_telegram_id=CLIENT_TG)[0]
    assert (row.status, row.attempts, row.last_error) == ("PENDING", 1, "RuntimeError")
    assert row.next_attempt_at > now_utc()  # espera antes de reintentar
    assert db.get(Appointment, r.json()["id"]).status == "PENDING"

    row.attempts = dispatcher.MAX_ATTEMPTS - 1
    row.next_attempt_at = now
    db.commit()
    await dispatcher.deliver_pending(db, failing, now=now + dt.timedelta(seconds=1))
    assert _notes(db, recipient_telegram_id=CLIENT_TG)[0].status == "FAILED"


async def test_114_user_who_blocked_the_bot_is_skipped_without_retry(world, db):
    world.book(CLIENT_TG)
    _start_bot(db, CLIENT_TG)
    await dispatcher.deliver_pending(db, FakeSender(error=TelegramForbiddenError(MagicMock(), "blocked")))
    row = _notes(db, recipient_telegram_id=CLIENT_TG)[0]
    assert (row.status, row.last_error) == ("SKIPPED", "forbidden")


def test_115_queue_failure_does_not_break_the_booking(world, db, monkeypatch):
    monkeypatch.setattr(notifications, "_enqueue", MagicMock(side_effect=RuntimeError("boom")))
    r = world.book(CLIENT_TG)
    assert r.status_code == 201
    assert db.scalar(select(func.count()).select_from(Appointment)) == 1
    assert _notes(db) == []


# ---- Recordatorios ----------------------------------------------------------

async def test_116_reminder_is_enqueued_once_and_marks_reminder_sent_at_only_after_sending(world, db):
    appt_id = _confirmed_in(db, world, 5)
    _start_bot(db, CLIENT_TG)
    now = now_utc()
    assert notifications.enqueue_due_reminders(db, now) == 1
    assert notifications.enqueue_due_reminders(db, now) == 0  # sin duplicados
    assert db.get(Appointment, appt_id).reminder_sent_at is None  # aún no se envió

    failing = FakeSender(error=RuntimeError("x"))
    await dispatcher.deliver_pending(db, failing, now=now + dt.timedelta(minutes=1))
    db.expire_all()
    assert db.get(Appointment, appt_id).reminder_sent_at is None

    sender = FakeSender()
    await dispatcher.deliver_pending(db, sender, now=now + dt.timedelta(hours=1))
    db.expire_all()
    assert db.get(Appointment, appt_id).reminder_sent_at is not None
    assert any("Recordatorio" in t for _, t in sender.sent)
    assert notifications.enqueue_due_reminders(db, now + dt.timedelta(minutes=10)) == 0


def test_117_reminder_window_and_states(world, db):
    far = _confirmed_in(db, world, 30)  # fuera de las 24 h
    pending = world.book(CLIENT2_TG, start=at(2, 15)).json()["id"]
    cancelled = _confirmed_in(db, world, 3, who=CLIENT2_TG)
    _patch(world, ADMIN_ID, cancelled, action="CANCEL")
    past = _confirmed_in(db, world, -3, who=CLIENT_TG)  # ya empezó
    assert far and pending and past
    assert notifications.enqueue_due_reminders(db, now_utc()) == 0
    assert _notes(db, event_type="REMINDER") == []


async def test_118_reminder_is_skipped_if_appointment_changed_after_enqueue(world, db):
    appt_id = _confirmed_in(db, world, 5)
    _start_bot(db, CLIENT_TG)
    now = now_utc()
    notifications.enqueue_due_reminders(db, now)
    assert _patch(world, ADMIN_ID, appt_id, action="CANCEL").status_code == 200
    sender = FakeSender()
    await dispatcher.deliver_pending(db, sender, now=now + dt.timedelta(minutes=1))
    reminder = _notes(db, event_type="REMINDER")[0]
    assert (reminder.status, reminder.last_error) == ("SKIPPED", "appointment_changed")
    assert all("Recordatorio" not in t for _, t in sender.sent)


def test_119_completed_and_no_show_never_get_reminders(world, db):
    appt_id = _confirmed_in(db, world, 5)
    appt = db.get(Appointment, appt_id)
    appt.status = "NO_SHOW"
    db.commit()
    assert notifications.enqueue_due_reminders(db, now_utc()) == 0


# ---- Bot y sesión -----------------------------------------------------------

def test_120_login_with_write_permission_marks_bot_started(world, db):
    init = sign_init_data(777, extra={})
    assert world.http.post("/api/auth/telegram", json={"init_data": init}).status_code == 200
    assert db.scalar(select(User).where(User.telegram_user_id == 777)).bot_started_at is None

    import json
    import time
    from urllib.parse import urlencode

    from app.auth.telegram import compute_hash
    from .conftest import BOT_TOKEN

    fields = {
        "auth_date": str(int(time.time())),
        "user": json.dumps({"id": 778, "first_name": "Eva", "allows_write_to_pm": True}),
    }
    fields["hash"] = compute_hash(fields, BOT_TOKEN)
    assert world.http.post("/api/auth/telegram", json={"init_data": urlencode(fields)}).status_code == 200
    db.expire_all()
    assert db.scalar(select(User).where(User.telegram_user_id == 778)).bot_started_at is not None


def _message():
    m = MagicMock(spec=Message)
    m.answer = AsyncMock()
    return m


async def test_121_reservar_and_mis_citas_without_https_do_not_invent_links():
    from app.bot import handlers

    for handler in (handlers.cmd_reservar, handlers.cmd_mis_citas):
        m = _message()
        await handler(m, mini_app_url="")
        markup = m.answer.await_args.kwargs["reply_markup"]
        assert not any(b.web_app for row in markup.inline_keyboard for b in row)
        assert "aún no está disponible" in m.answer.await_args.args[0]


async def test_122_reservar_offers_mini_app_button_with_https():
    from app.bot import handlers

    m = _message()
    await handlers.cmd_reservar(m, mini_app_url="https://example.test/app")
    buttons = [b for row in m.answer.await_args.kwargs["reply_markup"].inline_keyboard for b in row]
    assert any(b.web_app and b.web_app.url == "https://example.test/app" for b in buttons)


def test_123_spa_fallback_serves_html_navigations_but_not_api_errors(tmp_path):
    from fastapi.testclient import TestClient

    from app import main

    (tmp_path / "index.html").write_text("<html>app</html>")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "a.js").write_text("x")
    main.FRONTEND_DIST, original = tmp_path, main.FRONTEND_DIST
    try:
        c = TestClient(main.create_app())
    finally:
        main.FRONTEND_DIST = original
    assert "app" in c.get("/agenda", headers={"accept": "text/html"}).text
    assert c.get("/assets/a.js").text == "x"
    assert c.get("/api/nope", headers={"accept": "text/html"}).status_code == 404
    assert c.get("/../../etc/passwd", headers={"accept": "text/html"}).text.startswith("<html>")
    assert c.get("/health").status_code == 200
