"""Fase 9: reproducibilidad de migraciones con datos existentes (TEST-186).

Solo usa la base de pruebas; el esquema queda siempre en `head` al terminar.
"""

import datetime as dt
import threading
import time

import pytest
from alembic import command
from sqlalchemy import func, inspect, select, text
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models import Appointment, Business, Role, User
from app.schemas.appointments import AppointmentCreate, AppointmentAction
from app.schemas.catalog import BusinessIn
from app.services import appointment_service as svc
from app.services import business_service
from app.services.auth_service import AuthContext

from .support import CLIENT_TG, at, world  # noqa: F401
from .test_concurrency import _make_users


def _seed_0003(conn):
    conn.execute(text("INSERT INTO app_user (id, telegram_user_id, display_name) VALUES (1, 9001, 'Admin')"))
    conn.execute(text("INSERT INTO client (id, name) VALUES (1, 'Cliente previo')"))
    conn.execute(text("INSERT INTO professional (id, name) VALUES (1, 'Pro previo')"))
    conn.execute(
        text("INSERT INTO service (id, name, price, duration_minutes) VALUES (1, 'Corte', 20000, 60)")
    )
    conn.execute(text("INSERT INTO coverage_zone (id, name, travel_minutes) VALUES (1, 'Centro', 30)"))
    base = (
        "INSERT INTO appointment (client_id, professional_id, service_id, service_name_snapshot, price_snapshot, "
        "duration_minutes_snapshot, start_at, service_end_at, blocked_end_at, modality, zone_id, address, status, created_by) "
        "VALUES (1, 1, 1, 'Corte', 20000, 60, :s, :e, :b, :m, :z, :a, 'CONFIRMED', 1)"
    )
    utc = dt.timezone.utc
    in_place = dt.datetime(2030, 1, 7, 15, 0, tzinfo=utc)
    home = dt.datetime(2030, 1, 8, 15, 0, tzinfo=utc)
    conn.execute(
        text(base),
        {"s": in_place, "e": in_place + dt.timedelta(hours=1), "b": in_place + dt.timedelta(hours=1), "m": "IN_PLACE", "z": None, "a": None},
    )
    conn.execute(
        text(base),
        {
            "s": home,
            "e": home + dt.timedelta(hours=1),
            "b": home + dt.timedelta(hours=1, minutes=30),
            "m": "HOME",
            "z": 1,
            "a": "Calle 1",
        },
    )
    return in_place, home


def test_186_migration_0004_backfills_existing_appointments_and_enforces_constraints(engine, alembic_config):
    try:
        command.downgrade(alembic_config, "0003")
        with engine.begin() as conn:
            conn.execute(text("TRUNCATE appointment, client, professional, service, coverage_zone, app_user RESTART IDENTITY CASCADE"))
            in_place, home = _seed_0003(conn)
        assert "blocked_start_at" not in {c["name"] for c in inspect(engine).get_columns("appointment")}

        command.upgrade(alembic_config, "head")

        columns = {c["name"]: c for c in inspect(engine).get_columns("appointment")}
        assert columns["blocked_start_at"]["nullable"] is False
        with engine.connect() as conn:
            rows = conn.execute(text("SELECT modality, start_at, blocked_start_at FROM appointment ORDER BY start_at")).all()
            assert rows[0].blocked_start_at == in_place  # presencial: sin margen previo
            assert rows[1].blocked_start_at == home - dt.timedelta(minutes=30)  # domicilio: margen = traslado
            checks = {c["name"] for c in inspect(engine).get_check_constraints("appointment")}
            assert "ck_appointment_blocked_start" in checks
    finally:
        command.upgrade(alembic_config, "head")
        with engine.begin() as conn:
            conn.execute(text("TRUNCATE appointment, client, professional, service, coverage_zone, app_user RESTART IDENTITY CASCADE"))


def _wait_until(predicate, timeout=10.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return False


@pytest.mark.parametrize("operation", ["create", "reschedule"])
def test_187_business_hours_change_never_coexists_with_an_in_flight_booking_outside_the_new_hours(
    world, db, engine, monkeypatch, operation
):
    """D-2: la reserva (o reprogramación) pausada justo antes de confirmar se ordena con el cambio de horario.

    Sincronización por eventos (sin sleep como mecanismo de orden): la transacción de la cita ya validó el horario
    vigente y queda detenida antes del COMMIT; entonces se lanza el cambio de horario del establecimiento.
    """
    actor = _make_users(db, 1)[0]
    existing = world.book(CLIENT_TG, start=at(3, 10)).json()["id"] if operation == "reschedule" else None
    reached, release = threading.Event(), threading.Event()
    real = svc.notifications.enqueue_for_change

    def paused(*args, **kwargs):
        result = real(*args, **kwargs)
        reached.set()
        assert release.wait(20)
        return result

    monkeypatch.setattr(svc.notifications, "enqueue_for_change", paused)
    outcome = {}

    def appointment_tx():
        with Session(engine, expire_on_commit=False) as s:
            user = s.get(User, actor)
            try:
                if operation == "create":
                    ctx = AuthContext(user, Role.CLIENT, None)
                    data = AppointmentCreate(
                        service_id=world.service_ids["S60"], professional_id=world.pro_a, start_at=at(3, 18), modality="IN_PLACE"
                    )
                    outcome["appt"] = ("ok", svc.create_appointment(s, ctx, data).id)
                else:
                    ctx = AuthContext(user, Role.ADMIN, None)
                    svc.update_appointment(s, ctx, existing, AppointmentAction(action="RESCHEDULE", start_at=at(3, 18)))
                    outcome["appt"] = ("ok", existing)
            except AppError as exc:
                outcome["appt"] = ("error", exc.code)

    def hours_tx():
        with Session(engine, expire_on_commit=False) as s:
            current = business_service.business_out(business_service.require_business(s))
            payload = current.model_dump(mode="json", exclude={"id"})
            payload["hours"] = [{**h, "end_time": "17:00:00"} for h in payload["hours"]]
            try:
                business_service.save_business(s, BusinessIn.model_validate(payload))
                outcome["hours"] = ("ok", None)
            except AppError as exc:
                outcome["hours"] = ("error", exc.code)

    def blocked_on_lock() -> bool:
        with engine.connect() as conn:
            return conn.scalar(
                text("SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock' AND datname = current_database()")
            ) > 0

    t_appt, t_hours = threading.Thread(target=appointment_tx), threading.Thread(target=hours_tx)
    try:
        t_appt.start()
        assert reached.wait(10), "la cita nunca llegó al punto previo al COMMIT"
        t_hours.start()
        # El cambio de horario debe terminar o quedar bloqueado esperando a la cita: ambos estados son estables.
        assert _wait_until(lambda: "hours" in outcome or blocked_on_lock()), "el cambio de horario no avanzó"
    finally:
        release.set()
        t_appt.join(20)
        t_hours.join(20)

    with Session(engine) as s:
        end = max(h.end_time for h in business_service.require_business(s).hours)
        outside = s.scalar(
            select(func.count()).select_from(Appointment).where(
                Appointment.status.in_(("PENDING", "CONFIRMED")), Appointment.service_end_at > dt.datetime.fromisoformat(at(3, 17))
            )
        )
    assert outcome["appt"][0] == "ok"
    # Sin confirmación explícita, el nuevo horario no puede guardarse con una cita fuera de él.
    assert outcome["hours"] == ("error", "schedule_change_affects_appointments"), (outcome, str(end), outside)
    assert outside == 1 and str(end).startswith("20")


@pytest.mark.parametrize("preloaded", [False, True], ids=["fresh-session", "business-in-identity-map"])
@pytest.mark.parametrize("operation", ["create", "reschedule"])
def test_188_booking_blocked_behind_a_hours_change_is_validated_against_the_new_hours(
    world, db, engine, monkeypatch, operation, preloaded
):
    """Orden inverso de TEST-187: `save_business` tiene FOR UPDATE; la cita espera FOR SHARE y debe ver 17:00."""
    actor = _make_users(db, 1)[0]
    existing = world.book(CLIENT_TG, start=at(3, 10)).json()["id"] if operation == "reschedule" else None
    reached, release = threading.Event(), threading.Event()
    real = business_service.impact.record_impact

    def paused(*args, **kwargs):  # ya con el bloqueo FOR UPDATE y el horario nuevo sin confirmar
        reached.set()
        assert release.wait(20)
        return real(*args, **kwargs)

    monkeypatch.setattr(business_service.impact, "record_impact", paused)
    outcome = {}

    def hours_tx():
        with Session(engine, expire_on_commit=False) as s:
            current = business_service.business_out(business_service.require_business(s))
            payload = current.model_dump(mode="json", exclude={"id"})
            payload["hours"] = [{**h, "end_time": "17:00:00"} for h in payload["hours"]]
            business_service.save_business(s, BusinessIn.model_validate(payload))
            outcome["hours"] = "ok"

    def appointment_tx():
        with Session(engine, expire_on_commit=False) as s:
            user = s.get(User, actor)
            if preloaded:  # la instancia y sus horarios (17:00 aún no confirmado => 20:00) ya están en el identity map
                stale = s.scalar(select(Business))
                assert max(h.end_time for h in stale.hours).hour == 20
            try:
                if operation == "create":
                    data = AppointmentCreate(
                        service_id=world.service_ids["S60"], professional_id=world.pro_a, start_at=at(3, 18), modality="IN_PLACE"
                    )
                    svc.create_appointment(s, AuthContext(user, Role.CLIENT, None), data)
                else:
                    svc.update_appointment(
                        s, AuthContext(user, Role.ADMIN, None), existing, AppointmentAction(action="RESCHEDULE", start_at=at(3, 18))
                    )
                outcome["appt"] = ("ok", None)
            except AppError as exc:
                outcome["appt"] = ("error", exc.code)

    def appointment_waits_on_business() -> bool:
        with engine.connect() as conn:
            return conn.scalar(
                text(
                    "SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock' "
                    "AND datname = current_database() AND query ILIKE '%FROM business%FOR SHARE%'"
                )
            ) > 0

    t_hours, t_appt = threading.Thread(target=hours_tx), threading.Thread(target=appointment_tx)
    try:
        t_hours.start()
        assert reached.wait(10), "el cambio de horario nunca llegó al punto previo al COMMIT"
        t_appt.start()
        assert _wait_until(appointment_waits_on_business), "la cita no quedó esperando FOR SHARE sobre el establecimiento"
        assert "appt" not in outcome
    finally:
        release.set()
        t_hours.join(20)
        t_appt.join(20)

    assert outcome["hours"] == "ok"
    assert outcome["appt"] == ("error", "outside_schedule")
    with Session(engine) as s:
        rows = s.scalars(select(Appointment)).all()
        assert [a.start_at for a in rows] == ([dt.datetime.fromisoformat(at(3, 10))] if existing else [])
