import threading
import time
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models import Appointment, Client, Role, User
from app.schemas.appointments import AppointmentAction, AppointmentCreate
from app.services import appointment_service as svc
from app.services import booking_rules
from app.services.auth_service import AuthContext

from .conftest import ADMIN_ID
from .support import at, world  # noqa: F401

# TEST-008 (concurrencia real contra PostgreSQL) y TEST-087..: reprogramaciones concurrentes.


def _make_users(db, n):
    users = [User(telegram_user_id=7000 + i, display_name=f"Cliente {i}") for i in range(n)]
    db.add_all(users)
    db.commit()
    return [u.id for u in users]


def _run_parallel(engine, jobs):
    """Cada trabajo usa su propia Session/conexión; todos arrancan a la vez."""
    barrier = threading.Barrier(len(jobs))

    def runner(job):
        with Session(engine, expire_on_commit=False) as session:
            barrier.wait()
            try:
                return ("ok", job(session))
            except AppError as exc:
                return ("error", exc.code)

    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        return list(pool.map(runner, jobs))


def _booking_job(user_id, world, start):
    def job(session):
        user = session.get(User, user_id)
        data = AppointmentCreate(
            service_id=world.service_ids["S60"],
            professional_id=world.pro_a,
            start_at=start,
            modality="IN_PLACE",
        )
        return svc.create_appointment(session, AuthContext(user, Role.CLIENT, None), data).id

    return job


def _count(engine):
    with Session(engine) as s:
        return s.scalar(select(func.count()).select_from(Appointment))


def test_008_parallel_bookings_same_slot_only_one_wins(world, db, engine):
    ids = _make_users(db, 8)
    start = at(3, 10)
    results = _run_parallel(engine, [_booking_job(i, world, start) for i in ids])
    assert [r[0] for r in results].count("ok") == 1, results
    assert all(r == ("error", "slot_conflict") for r in results if r[0] == "error")
    assert _count(engine) == 1  # persistido y visible desde una sesión nueva


def test_087_lock_is_what_serializes_the_check(world, db, engine, monkeypatch):
    """Si la verificación tardara tras comprobar, solo el bloqueo del profesional evita la doble reserva."""
    original = booking_rules.ensure_slot_free

    def slow(*args, **kwargs):
        original(*args, **kwargs)
        time.sleep(0.6)

    monkeypatch.setattr(booking_rules, "ensure_slot_free", slow)
    ids = _make_users(db, 3)
    results = _run_parallel(engine, [_booking_job(i, world, at(3, 14)) for i in ids])
    assert [r[0] for r in results].count("ok") == 1, results
    assert _count(engine) == 1


def test_088_parallel_bookings_distinct_slots_all_succeed(world, db, engine):
    ids = _make_users(db, 4)
    jobs = [_booking_job(uid, world, at(3, 9 + i)) for i, uid in enumerate(ids)]
    results = _run_parallel(engine, jobs)
    assert [r[0] for r in results] == ["ok"] * 4
    assert _count(engine) == 4


def test_089_concurrent_reschedules_into_same_slot(world, db, engine):
    first = world.book(ADMIN_ID, start=at(3, 9), client={"name": "A"}).json()["id"]
    second = world.book(ADMIN_ID, start=at(3, 11), client={"name": "B"}).json()["id"]

    def reschedule(appt_id):
        def job(session):
            admin = session.scalar(select(User).where(User.telegram_user_id == ADMIN_ID))
            action = AppointmentAction(action="RESCHEDULE", start_at=at(3, 15))
            return svc.update_appointment(session, AuthContext(admin, Role.ADMIN, None), appt_id, action).id

        return job

    results = _run_parallel(engine, [reschedule(first), reschedule(second)])
    assert sorted(r[0] for r in results) == ["error", "ok"], results
    with Session(engine) as s:
        at_three = s.scalar(
            select(func.count()).select_from(Appointment).where(Appointment.start_at == s.get(Appointment, first).start_at)
        )
        starts = [a.start_at for a in s.scalars(select(Appointment))]
    assert len(starts) == 2 and len(set(starts)) == 2 and at_three == 1


def test_104_crossed_professional_changes_do_not_deadlock(world, db, engine):
    a1 = world.book(ADMIN_ID, start=at(3, 9), pro=world.pro_a, client={"name": "A"}).json()["id"]
    b1 = world.book(ADMIN_ID, start=at(3, 11), pro=world.pro_b, client={"name": "B"}).json()["id"]

    def move(appt_id, target, start):
        def job(session):
            admin = session.scalar(select(User).where(User.telegram_user_id == ADMIN_ID))
            action = AppointmentAction(action="RESCHEDULE", professional_id=target, start_at=start)
            return svc.update_appointment(session, AuthContext(admin, Role.ADMIN, None), appt_id, action).id

        return job

    for _ in range(3):  # varias rondas para aumentar la probabilidad de intercalado
        with Session(engine) as s:
            cur_a, cur_b = s.get(Appointment, a1).professional_id, s.get(Appointment, b1).professional_id
        results = _run_parallel(engine, [move(a1, cur_b, at(3, 9)), move(b1, cur_a, at(3, 9))])
        assert all(r[0] in ("ok", "error") for r in results)  # ninguna quedó colgada ni lanzó excepción inesperada
        # un error es legítimo solo si hay conflicto de franja o la cita ya está en el destino pedido
        assert all(r[1] in ("slot_conflict", "no_change") for r in results if r[0] == "error"), results
    with Session(engine) as s:
        rows = list(s.scalars(select(Appointment).order_by(Appointment.professional_id, Appointment.start_at)))
    for x, y in zip(rows, rows[1:]):
        if x.professional_id == y.professional_id:
            assert x.blocked_end_at <= y.start_at  # sin solapes en el estado final


def test_105_professional_locks_are_taken_in_sorted_order(world, db, monkeypatch):
    from app.repositories import appointments as repo

    taken = []
    original = repo.lock_professional
    monkeypatch.setattr(repo, "lock_professional", lambda s, pid: (taken.append(pid), original(s, pid))[1])
    appt = world.book(ADMIN_ID, start=at(3, 9), pro=world.pro_b, client={"name": "A"}).json()["id"]
    taken.clear()
    r = world.request(
        "PATCH", f"/api/appointments/{appt}", ADMIN_ID,
        json={"action": "RESCHEDULE", "professional_id": world.pro_a},
    )
    assert r.status_code == 200
    assert taken[:2] == sorted([world.pro_a, world.pro_b])


def test_090_concurrent_cancel_and_confirm_leave_a_consistent_state(world, db, engine):
    appt = world.book(ADMIN_ID, start=at(3, 9), client={"name": "A"}).json()["id"]

    def act(action):
        def job(session):
            admin = session.scalar(select(User).where(User.telegram_user_id == ADMIN_ID))
            return svc.update_appointment(
                session, AuthContext(admin, Role.ADMIN, None), appt, AppointmentAction(action=action)
            ).status

        return job

    results = _run_parallel(engine, [act("CONFIRM"), act("CANCEL")])
    with Session(engine) as s:
        final = s.get(Appointment, appt).status
    assert final in ("CONFIRMED", "CANCELLED")
    oks = [r for r in results if r[0] == "ok"]
    assert len(oks) >= 1
    if len(oks) == 2:  # CONFIRM → CANCEL es una secuencia válida
        assert final == "CANCELLED"
