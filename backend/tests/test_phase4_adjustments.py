from datetime import timedelta

from sqlalchemy import func, select

from app.models import Appointment, AppointmentHistory, Client, User
from app.timeutil import now_utc

from .conftest import ADMIN_ID, sign_init_data
from .support import CLIENT2_TG, CLIENT_TG, PRO_A_TG, PRO_B_TG, RECEPTIONIST_TG, at, world  # noqa: F401
from .test_appointments_api import _past_appointment, _patch, _status

# TEST-091..: snapshots históricos, administración de personal, confirmación tardía y atomicidad.


def _service(world, name="S60"):
    return f"/api/services/{world.service_ids[name]}"


def test_091_snapshot_freezes_name_price_duration(world, db):
    appt = world.book(CLIENT_TG, start=at(2, 10)).json()
    assert (appt["service"]["name"], appt["price"], appt["service"]["duration_minutes"]) == ("S60", "50000.00", 60)
    r = world.request("PATCH", _service(world), ADMIN_ID, json={"name": "Nuevo", "price": "99000", "duration_minutes": 30})
    assert r.status_code == 200
    got = world.request("GET", f"/api/appointments/{appt['id']}", CLIENT_TG).json()
    assert (got["service"]["name"], got["price"], got["service"]["duration_minutes"]) == ("S60", "50000.00", 60)
    assert got["service"]["id"] == world.service_ids["S60"]  # se conserva la relación
    listed = world.request("GET", "/api/appointments", RECEPTIONIST_TG).json()[0]
    assert listed["price"] == "50000.00" and listed["service_end_at"] == got["service_end_at"]
    row = db.get(Appointment, appt["id"])
    assert row.service_id == world.service_ids["S60"] and row.duration_minutes_snapshot == 60


def test_092_new_booking_uses_current_service_values_not_client_input(world):
    world.request("PATCH", _service(world), ADMIN_ID, json={"price": "70000", "duration_minutes": 90})
    r = world.book(CLIENT_TG, start=at(2, 10), price_snapshot="1", price="1", duration_minutes_snapshot=5, service_name_snapshot="x")
    body = r.json()
    assert r.status_code == 201
    assert body["price"] == "70000.00" and body["service"]["duration_minutes"] == 90
    assert body["service_end_at"][11:16] == "11:30" and body["service"]["name"] == "S60"


def test_093_reschedule_keeps_snapshot_duration(world):
    appt = world.book(CLIENT_TG, start=at(2, 10)).json()["id"]
    world.request("PATCH", _service(world), ADMIN_ID, json={"duration_minutes": 30, "price": "1"})
    r = _patch(world, ADMIN_ID, appt, action="RESCHEDULE", start_at=at(2, 14))
    assert r.json()["service_end_at"][11:16] == "15:00" and r.json()["price"] == "50000.00"


def test_094_snapshot_columns_are_not_null(engine):
    from sqlalchemy import inspect

    cols = {c["name"]: c["nullable"] for c in inspect(engine).get_columns("appointment")}
    assert not cols["service_name_snapshot"] and not cols["price_snapshot"] and not cols["duration_minutes_snapshot"]


def test_095_staff_list_and_patch_are_admin_only(world):
    rows = world.request("GET", "/api/staff/roles", ADMIN_ID).json()
    assert len(rows) == 3 and all(r["active"] for r in rows)
    uid = rows[0]["user_id"]
    for who in (CLIENT_TG, RECEPTIONIST_TG, PRO_A_TG):
        assert world.request("GET", "/api/staff/roles", who).status_code == 403
        assert world.request("PATCH", f"/api/staff/roles/{uid}", who, json={"active": False}).status_code == 403
    assert world.request("PATCH", "/api/staff/roles/9999", ADMIN_ID, json={"active": False}).status_code == 404


def _uid(world, tg):
    return next(r["user_id"] for r in world.request("GET", "/api/staff/roles", ADMIN_ID).json() if r["telegram_user_id"] == tg)


def test_096_deactivated_employee_is_rejected_everywhere(world):
    uid = _uid(world, RECEPTIONIST_TG)
    r = world.request("PATCH", f"/api/staff/roles/{uid}", ADMIN_ID, json={"active": False})
    assert r.status_code == 200 and r.json()["active"] is False
    for url in ("/api/me", "/api/appointments", "/api/clients"):  # el token ya emitido deja de servir
        r = world.request("GET", url, RECEPTIONIST_TG)
        assert (r.status_code, r.json()["code"]) == (403, "access_disabled"), url
    login = world.http.post("/api/auth/telegram", json={"init_data": sign_init_data(RECEPTIONIST_TG)})
    assert (login.status_code, login.json()["code"]) == (403, "access_disabled")
    world.request("PATCH", f"/api/staff/roles/{uid}", ADMIN_ID, json={"active": True})
    assert world.request("GET", "/api/clients", RECEPTIONIST_TG).status_code == 200


def test_097_deactivation_preserves_appointments_and_history(world, db):
    appt = world.book(RECEPTIONIST_TG, confirm=True, client={"name": "W"}).json()["id"]
    world.request("PATCH", f"/api/staff/roles/{_uid(world, RECEPTIONIST_TG)}", ADMIN_ID, json={"active": False})
    got = world.request("GET", f"/api/appointments/{appt}", ADMIN_ID).json()
    assert got["status"] == "CONFIRMED" and len(got["history"]) == 1
    assert db.scalar(select(func.count()).select_from(User)) >= 5


def test_098_change_role_and_validations(world):
    uid = _uid(world, RECEPTIONIST_TG)
    url = f"/api/staff/roles/{uid}"
    r = world.request("PATCH", url, ADMIN_ID, json={"role": "PROFESSIONAL"})
    assert (r.status_code, r.json()["code"]) == (400, "professional_required")
    r = world.request("PATCH", url, ADMIN_ID, json={"role": "PROFESSIONAL", "professional_id": world.pro_a})
    assert r.status_code == 409  # ya vinculado a otro usuario
    world.request("PATCH", f"/api/staff/roles/{_uid(world, PRO_A_TG)}", ADMIN_ID, json={"role": "RECEPTIONIST"})
    r = world.request("PATCH", url, ADMIN_ID, json={"role": "PROFESSIONAL", "professional_id": world.pro_a})
    assert r.status_code == 200 and r.json()["professional_id"] == world.pro_a
    assert world.request("GET", "/api/me", RECEPTIONIST_TG).json()["role"] == "PROFESSIONAL"
    assert world.request("PATCH", url, ADMIN_ID, json={"role": "ADMIN"}).status_code == 400
    r = world.request("PATCH", url, ADMIN_ID, json={"role": "RECEPTIONIST", "professional_id": world.pro_b})
    assert r.status_code == 400


def test_099_initial_admin_cannot_be_revoked_or_assigned(world, db):
    admin = db.scalar(select(User).where(User.telegram_user_id == ADMIN_ID))
    r = world.request("PATCH", f"/api/staff/roles/{admin.id}", ADMIN_ID, json={"active": False})
    assert r.status_code == 404  # no tiene BusinessRole
    r = world.request("POST", "/api/staff/roles", ADMIN_ID, json={"telegram_user_id": ADMIN_ID, "role": "RECEPTIONIST"})
    assert r.status_code == 400
    assert world.request("GET", "/api/me", ADMIN_ID).json()["role"] == "ADMIN"


def test_100_admin_in_env_stays_protected_even_with_a_stale_role_row(world, db):
    from app.models import Business, BusinessRole

    admin = db.scalar(select(User).where(User.telegram_user_id == ADMIN_ID))
    db.add(BusinessRole(user_id=admin.id, business_id=db.scalar(select(Business.id)), role="RECEPTIONIST", active=False))
    db.commit()
    r = world.request("PATCH", f"/api/staff/roles/{admin.id}", ADMIN_ID, json={"active": False})
    assert (r.status_code, r.json()["code"]) == (409, "admin_protected")
    assert world.request("GET", "/api/me", ADMIN_ID).json()["role"] == "ADMIN"  # ADMIN no depende de la fila


def test_101_late_confirmation_is_409_but_create_and_confirm_still_works(world, db):
    late = _past_appointment(db, world, status="PENDING")
    r = _patch(world, RECEPTIONIST_TG, late, action="CONFIRM")
    assert (r.status_code, r.json()["code"]) == (409, "appointment_started")
    assert db.get(Appointment, late).status == "PENDING"
    assert world.book(RECEPTIONIST_TG, confirm=True, client={"name": "Directa"}).json()["status"] == "CONFIRMED"
    assert world.book(ADMIN_ID, start=at(3, 10), confirm=True, client={"name": "D2"}).json()["status"] == "CONFIRMED"
    # los demás cierres siguen intactos
    done = _past_appointment(db, world)
    assert _status(world, ADMIN_ID, done, "COMPLETED").status_code == 200


def test_102_conflict_leaves_no_partial_records(world, db):
    assert world.book(CLIENT_TG, start=at(2, 10)).status_code == 201
    clients = db.scalar(select(func.count()).select_from(Client))
    appts = db.scalar(select(func.count()).select_from(Appointment))
    hist = db.scalar(select(func.count()).select_from(AppointmentHistory))
    r = world.book(RECEPTIONIST_TG, start=at(2, 10), confirm=True, client={"name": "Fantasma"})
    assert r.status_code == 409
    for model, before in ((Client, clients), (Appointment, appts), (AppointmentHistory, hist)):
        assert db.scalar(select(func.count()).select_from(model)) == before
    # una reprogramación conflictiva tampoco deja historial ni cambia la cita
    other = world.book(CLIENT2_TG, start=at(2, 12)).json()["id"]
    assert _patch(world, ADMIN_ID, other, action="RESCHEDULE", start_at=at(2, 10)).status_code == 409
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(AppointmentHistory)) == hist + 1


def test_103_all_writes_go_through_the_transactional_service():
    import pathlib

    root = pathlib.Path(__file__).resolve().parents[1] / "app"
    writers = [
        p.name
        for p in root.rglob("*.py")
        if "Appointment(" in p.read_text(encoding="utf-8").replace("class Appointment(", "")
        and p.name not in ("appointment_service.py",)
    ]
    assert writers == []  # solo appointment_service construye citas
    assert (root / "services" / "appointment_service.py").read_text(encoding="utf-8").count("lock_professional") >= 2
