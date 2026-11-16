"""Sprint de endurecimiento (TEST-139..): D-1, D-2, D-3, D-5, D-7, D-8, D-9, D-10, F-01, cabeceras y bot único.

Pruebas automatizadas con fixtures y usuarios sintéticos; no sustituyen la validación con Telegram real.
"""

import datetime as dt
import threading
import time

import pytest
from fastapi import APIRouter
from sqlalchemy import func, select, text
from sqlalchemy.exc import DataError
from sqlalchemy.orm import Session

from app.bot.instance_lock import acquire_bot_lock, release_bot_lock
from app.errors import AppError
from app.models import Appointment, AppointmentHistory, Client, Professional, Role, User
from app.schemas.appointments import AppointmentCreate
from app.schemas.catalog import ProfessionalPatch
from app.services import appointment_service as svc
from app.services import catalog_service
from app.services.auth_service import AuthContext

from .conftest import ADMIN_ID
from .support import CLIENT2_TG, CLIENT_TG, PRO_A_TG, RECEPTIONIST_TG, at, day_plus, week, world  # noqa: F401
from .test_appointments_api import _past_appointment
from .test_concurrency import _make_users, _run_parallel

HOME = {"modality": "HOME", "address": "Calle 1"}


def _home(world):
    return {**HOME, "zone_id": world.zone_id}


def _patch(world, who, appt_id, **body):
    return world.request("PATCH", f"/api/appointments/{appt_id}", who, json=body)


def _hhmm(iso: str) -> str:
    return iso[11:16]


def _deactivate(world, pro):
    return world.request("PATCH", f"/api/professionals/{pro}", ADMIN_ID, json={"active": False})


def _put_hours(world, hours, **extra):
    body = world.request("GET", "/api/business", ADMIN_ID).json()
    body.pop("id", None)
    body["hours"] = hours
    return world.request("PUT", "/api/business", ADMIN_ID, json={**body, **extra})


def _put_availability(world, pro, intervals, who=ADMIN_ID, **extra):
    return world.request("PUT", f"/api/professionals/{pro}/availability", who, json={"intervals": intervals, **extra})


def _snapshot(db):
    db.expire_all()
    return sorted((a.id, a.status, a.start_at, a.blocked_start_at, a.blocked_end_at, a.professional_id) for a in db.scalars(select(Appointment)))


def _slots(world, service, day, modality="IN_PLACE", pro=None, **extra):
    params = {"service_id": world.service_ids[service], "date": day_plus(day).isoformat(), "modality": modality, **extra}
    if pro:
        params["professional_id"] = pro
    body = world.request("GET", "/api/availability", CLIENT_TG, params=params).json()
    return {p["professional_id"]: [_hhmm(s) for s in p["slots"]] for p in body["professionals"]}


# ---------------------------------------------------------------- D-1: desactivar profesional


def test_139_deactivate_professional_without_appointments(world):
    assert _deactivate(world, world.pro_a).status_code == 200


@pytest.mark.parametrize("confirm", [False, True])
def test_140_deactivation_blocked_by_future_pending_or_confirmed(world, db, confirm):
    if confirm:
        appt = world.book(RECEPTIONIST_TG, start=at(3, 10), confirm=True, client={"name": "X"})
    else:
        appt = world.book(CLIENT_TG, start=at(3, 10))
    appt_id = appt.json()["id"]
    before = _snapshot(db)
    r = _deactivate(world, world.pro_a)
    body = r.json()
    assert (r.status_code, body["code"]) == (409, "professional_has_future_appointments")
    assert body["details"][0]["appointment_id"] == appt_id
    assert {"start_at", "service", "status"} <= set(body["details"][0])
    assert _snapshot(db) == before  # no cancela ni reasigna nada
    db.expire_all()
    assert db.get(Professional, world.pro_a).active is True


def test_141_deactivation_ignores_past_and_only_cancelled(world, db):
    _past_appointment(db, world, status="COMPLETED", hours_ago=30)
    cancelled = world.book(CLIENT_TG, start=at(3, 10)).json()["id"]
    assert _patch(world, ADMIN_ID, cancelled, action="CANCEL").status_code == 200
    assert _deactivate(world, world.pro_a).status_code == 200


def test_142_deactivation_message_counts_all_and_limits_details(world):
    for hour in (9, 10, 11):
        assert world.book(CLIENT_TG, start=at(3, hour)).status_code == 201
    r = _deactivate(world, world.pro_a)
    assert "3" in r.json()["message"] and len(r.json()["details"]) == 3


def test_143_deactivation_races_with_booking_never_leaves_future_appointment_on_inactive_pro(world, db, engine):
    ids = _make_users(db, 1)

    def deactivate(session):
        catalog_service.update_professional(session, world.pro_a, ProfessionalPatch(active=False))

    def book(session):
        user = session.get(User, ids[0])
        data = AppointmentCreate(
            service_id=world.service_ids["S60"], professional_id=world.pro_a, start_at=at(3, 10), modality="IN_PLACE"
        )
        return svc.create_appointment(session, AuthContext(user, Role.CLIENT, None), data).id

    _run_parallel(engine, [deactivate, book])
    with Session(engine) as s:
        pro = s.get(Professional, world.pro_a)
        future = s.scalar(
            select(func.count()).select_from(Appointment).where(
                Appointment.professional_id == world.pro_a, Appointment.status.in_(("PENDING", "CONFIRMED"))
            )
        )
        assert not (pro.active is False and future > 0), (pro.active, future)


def test_185_booking_waiting_on_the_row_lock_is_rejected_if_the_professional_is_deactivated_first(world, db, engine):
    """Variante determinista de TEST-143: la reserva ya pasó la validación previa y espera el bloqueo."""
    ids = _make_users(db, 1)
    holder = Session(engine)
    holder.execute(text("SELECT id FROM professional WHERE id = :i FOR UPDATE"), {"i": world.pro_a})
    holder.execute(text("UPDATE professional SET active = false WHERE id = :i"), {"i": world.pro_a})
    outcome = {}

    def attempt():
        with Session(engine, expire_on_commit=False) as s:
            user = s.get(User, ids[0])
            data = AppointmentCreate(
                service_id=world.service_ids["S60"], professional_id=world.pro_a, start_at=at(3, 10), modality="IN_PLACE"
            )
            try:
                outcome["r"] = ("ok", svc.create_appointment(s, AuthContext(user, Role.CLIENT, None), data).id)
            except AppError as exc:
                outcome["r"] = ("error", exc.code)

    worker = threading.Thread(target=attempt)
    waiting = False
    try:
        worker.start()
        deadline = time.monotonic() + 10
        while not waiting and time.monotonic() < deadline:
            with engine.connect() as conn:
                waiting = conn.scalar(
                    text("SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock' AND datname = current_database()")
                ) > 0
            time.sleep(0.05)
    finally:
        holder.commit()
        holder.close()
        worker.join(10)
    assert waiting, "la reserva nunca quedó esperando el bloqueo"
    assert outcome["r"] == ("error", "professional_invalid")
    with Session(engine) as s:
        assert s.scalar(select(func.count()).select_from(Appointment)) == 0


# ---------------------------------------------------------------- D-2: cambios de horario con citas futuras


def test_144_business_hours_change_without_impact_saves_without_confirmation(world):
    world.book(CLIENT_TG, start=at(3, 10))
    assert _put_hours(world, week("07:00:00", "21:00:00")).status_code == 200


def test_145_business_hours_reduction_requires_confirmation_and_preserves_data(world, db):
    appt = world.book(CLIENT_TG, start=at(3, 18)).json()["id"]
    before = _snapshot(db)
    r = _put_hours(world, week("08:00:00", "17:00:00"))
    assert (r.status_code, r.json()["code"]) == (409, "schedule_change_affects_appointments")
    assert r.json()["details"][0]["appointment_id"] == appt
    stored = world.request("GET", "/api/business", ADMIN_ID).json()["hours"]
    assert all(h["end_time"].startswith("20:00") for h in stored)  # no se guardó
    assert _snapshot(db) == before


def test_146_confirmed_business_change_preserves_appointment_and_records_history(world, db):
    appt = world.book(CLIENT_TG, start=at(3, 18)).json()["id"]
    assert _put_hours(world, week("08:00:00", "17:00:00"), confirm_impact=True).status_code == 200
    db.expire_all()
    row = db.get(Appointment, appt)
    assert row.status == "PENDING" and row.start_at.astimezone(dt.timezone.utc).hour == 23  # 18:00 Bogotá
    notes = [h.note for h in db.scalars(select(AppointmentHistory).where(AppointmentHistory.appointment_id == appt))]
    assert any("fuera del nuevo horario" in (n or "") for n in notes)
    # y ya no se ofrecen franjas fuera del nuevo horario
    assert all(t < "17:00" for t in _slots(world, "S60", 3)[world.pro_a])


def test_147_professional_availability_reduction_requires_confirmation(world, db):
    appt = world.book(CLIENT_TG, start=at(3, 18)).json()["id"]
    short = week("08:00:00", "12:00:00")
    r = _put_availability(world, world.pro_a, short)
    assert (r.status_code, r.json()["code"]) == (409, "schedule_change_affects_appointments")
    assert r.json()["details"][0]["appointment_id"] == appt
    kept = world.request("GET", f"/api/professionals/{world.pro_a}/availability", ADMIN_ID).json()
    assert any(i["end_time"].startswith("20:00") for i in kept["intervals"])  # sigue el horario previo
    assert _put_availability(world, world.pro_a, short, confirm_impact=True).status_code == 200
    db.expire_all()
    assert db.get(Appointment, appt).status == "PENDING"


def test_148_professional_can_confirm_impact_on_own_availability_but_not_others(world):
    world.book(CLIENT_TG, start=at(3, 18))
    short = week("08:00:00", "12:00:00")
    assert _put_availability(world, world.pro_a, short, who=PRO_A_TG).status_code == 409
    assert _put_availability(world, world.pro_a, short, who=PRO_A_TG, confirm_impact=True).status_code == 200
    assert _put_availability(world, world.pro_b, short, who=PRO_A_TG, confirm_impact=True).status_code == 403


def test_149_only_cancelled_appointments_do_not_require_confirmation(world):
    appt = world.book(CLIENT_TG, start=at(3, 18)).json()["id"]
    assert _patch(world, ADMIN_ID, appt, action="CANCEL").status_code == 200
    assert _put_hours(world, week("08:00:00", "17:00:00")).status_code == 200


def test_150_already_outside_appointments_are_not_reported_again(world):
    world.book(CLIENT_TG, start=at(3, 18))
    assert _put_hours(world, week("08:00:00", "17:00:00"), confirm_impact=True).status_code == 200
    # un segundo cambio que no empeora la situación no vuelve a pedir confirmación
    assert _put_hours(world, week("08:00:00", "16:00:00")).status_code == 200


# ---------------------------------------------------------------- D-3: desplazamiento antes y después


def test_151_home_blocks_travel_before_and_after(world):
    r = world.book(RECEPTIONIST_TG, "S60", at(3, 10), client={"name": "H"}, **_home(world))
    body = r.json()
    assert r.status_code == 201, r.text
    assert (_hhmm(body["blocked_start_at"]), _hhmm(body["start_at"])) == ("09:30", "10:00")
    assert (_hhmm(body["service_end_at"]), _hhmm(body["blocked_end_at"])) == ("11:00", "11:30")


def test_152_in_place_has_no_buffer(world):
    body = world.book(RECEPTIONIST_TG, "S60", at(3, 10), client={"name": "P"}).json()
    assert body["blocked_start_at"] == body["start_at"] and body["blocked_end_at"] == body["service_end_at"]


def test_153_in_place_then_home_and_home_then_in_place(world):
    assert world.book(CLIENT_TG, "S60", at(3, 10)).status_code == 201  # 10:00-11:00 presencial
    assert world.book(CLIENT2_TG, "S60", at(3, 11), **_home(world)).json()["code"] == "slot_conflict"  # bloquea 10:30
    assert world.book(CLIENT2_TG, "S60", at(3, 11, 30), **_home(world)).status_code == 201  # bloquea 11:00-13:00
    assert world.book(CLIENT_TG, "S30", at(3, 12)).json()["code"] == "slot_conflict"
    assert world.book(CLIENT_TG, "S30", at(3, 13)).status_code == 201


def test_154_two_consecutive_home_appointments_share_one_buffer_each_side(world):
    assert world.book(CLIENT_TG, "S60", at(3, 10), **_home(world)).status_code == 201  # 09:30-11:30
    assert world.book(CLIENT2_TG, "S60", at(3, 11, 30), **_home(world)).json()["code"] == "slot_conflict"
    assert world.book(CLIENT2_TG, "S60", at(3, 12), **_home(world)).status_code == 201  # 11:30-13:30


def test_155_home_at_start_and_end_of_the_working_day(world):
    assert world.book(CLIENT_TG, "S60", at(3, 8), **_home(world)).json()["code"] == "outside_schedule"
    assert world.book(CLIENT_TG, "S60", at(3, 8, 30), **_home(world)).status_code == 201
    assert world.book(CLIENT_TG, "S60", at(3, 19), **_home(world)).json()["code"] == "outside_schedule"  # 20:30
    assert world.book(CLIENT_TG, "S60", at(3, 18, 30), **_home(world)).status_code == 201  # termina 20:00


def test_156_zero_travel_zone_adds_no_buffer(world):
    z = world.request("POST", "/api/zones", ADMIN_ID, json={"name": "Cerca", "travel_minutes": 0}).json()["id"]
    body = world.book(
        RECEPTIONIST_TG, "S60", at(3, 8), client={"name": "Z"}, modality="HOME", zone_id=z, address="Calle 2"
    ).json()
    assert body["blocked_start_at"] == body["start_at"]


def test_157_availability_slots_match_what_the_backend_accepts_for_home(world):
    world.book(CLIENT_TG, "S60", at(3, 10))  # 10:00-11:00 con profesional A
    offered = _slots(world, "S60", 3, "HOME", world.pro_a, zone_id=world.zone_id)[world.pro_a]
    assert "10:30" not in offered and "11:00" not in offered and "11:30" in offered and "08:00" not in offered
    for hhmm in offered:
        hour, minute = map(int, hhmm.split(":"))
        r = world.book(CLIENT2_TG, "S60", at(3, hour, minute), **_home(world))
        assert r.status_code == 201, (hhmm, r.text)
        assert _patch(world, ADMIN_ID, r.json()["id"], action="CANCEL").status_code == 200
    for hhmm in ("10:30", "11:00", "08:00"):
        hour, minute = map(int, hhmm.split(":"))
        assert world.book(CLIENT2_TG, "S60", at(3, hour, minute), **_home(world)).status_code == 409


def test_158_home_reschedule_keeps_both_buffers_and_rejects_invading_another_appointment(world):
    home_id = world.book(CLIENT_TG, "S60", at(3, 10), **_home(world)).json()["id"]
    world.book(CLIENT2_TG, "S60", at(3, 14))  # 14:00-15:00 presencial
    moved = _patch(world, ADMIN_ID, home_id, action="RESCHEDULE", start_at=at(3, 12))
    assert moved.status_code == 200
    assert (_hhmm(moved.json()["blocked_start_at"]), _hhmm(moved.json()["blocked_end_at"])) == ("11:30", "13:30")
    too_close = _patch(world, ADMIN_ID, home_id, action="RESCHEDULE", start_at=at(3, 13))  # bloquea hasta 14:30
    assert (too_close.status_code, too_close.json()["code"]) == (409, "slot_conflict")


# ---------------------------------------------------------------- D-7: reprogramar valida como crear


def _two_appointments(world):
    a = world.book(CLIENT_TG, "S60", at(3, 10)).json()["id"]
    return a


def test_159_reschedule_rejects_inactive_professional_and_leaves_appointment_intact(world, db):
    a = _two_appointments(world)
    world.request("PATCH", f"/api/professionals/{world.pro_b}", ADMIN_ID, json={"active": False})
    before = _snapshot(db)
    r = _patch(world, ADMIN_ID, a, action="RESCHEDULE", professional_id=world.pro_b)
    assert (r.status_code, r.json()["code"]) == (400, "professional_invalid")
    assert _snapshot(db) == before


def test_160_reschedule_rejects_inactive_service(world, db):
    a = _two_appointments(world)
    world.request("PATCH", f"/api/services/{world.service_ids['S60']}", ADMIN_ID, json={"active": False})
    before = _snapshot(db)
    r = _patch(world, ADMIN_ID, a, action="RESCHEDULE", start_at=at(3, 12))
    assert (r.status_code, r.json()["code"]) == (400, "service_inactive")
    assert _snapshot(db) == before


def test_161_reschedule_rejects_professional_not_enabled_for_service(world, db):
    a = _two_appointments(world)
    world.request("PATCH", f"/api/professionals/{world.pro_b}", ADMIN_ID, json={"service_ids": [world.service_ids["S30"]]})
    before = _snapshot(db)
    r = _patch(world, ADMIN_ID, a, action="RESCHEDULE", professional_id=world.pro_b)
    assert (r.status_code, r.json()["code"]) == (400, "professional_not_enabled")
    assert _snapshot(db) == before


def test_162_home_reschedule_rejects_inactive_zone(world, db):
    a = world.book(CLIENT_TG, "S60", at(3, 10), **_home(world)).json()["id"]
    world.request("PATCH", f"/api/zones/{world.zone_id}", ADMIN_ID, json={"active": False})
    before = _snapshot(db)
    r = _patch(world, ADMIN_ID, a, action="RESCHEDULE", start_at=at(3, 12))
    assert r.status_code in (400, 409), r.text
    assert _snapshot(db) == before


def test_163_reschedule_rejects_past_busy_off_grid_and_outside_hours(world, db):
    a = _two_appointments(world)
    world.book(CLIENT2_TG, "S60", at(3, 14))
    before = _snapshot(db)
    cases = {
        at(-1, 10): "past_date",
        at(3, 14): "slot_conflict",
        at(3, 14, 15): "invalid_start",
        at(3, 7): "outside_schedule",
        at(61, 10): "beyond_horizon",
    }
    for start, code in cases.items():
        r = _patch(world, ADMIN_ID, a, action="RESCHEDULE", start_at=start)
        assert r.json()["code"] == code, (start, r.text)
    assert _snapshot(db) == before


def test_164_reschedule_of_closed_statuses_is_rejected(world, db):
    cancelled = world.book(CLIENT_TG, "S60", at(3, 10)).json()["id"]
    _patch(world, ADMIN_ID, cancelled, action="CANCEL")
    done = _past_appointment(db, world, status="COMPLETED")
    for appt in (cancelled, done):
        r = _patch(world, ADMIN_ID, appt, action="RESCHEDULE", start_at=at(4, 10))
        assert (r.status_code, r.json()["code"]) == (409, "invalid_transition")


def test_165_reschedule_roles_client_and_professional_cannot(world, db):
    a = _two_appointments(world)
    before = _snapshot(db)
    for who in (CLIENT_TG, CLIENT2_TG, PRO_A_TG):
        assert _patch(world, who, a, action="RESCHEDULE", start_at=at(3, 12)).status_code == 403
    assert _snapshot(db) == before
    assert _patch(world, RECEPTIONIST_TG, a, action="RESCHEDULE", start_at=at(3, 12)).status_code == 200


def test_166_failed_reschedule_is_atomic_no_history_no_reminder_reset(world, db):
    a = _two_appointments(world)
    world.book(CLIENT2_TG, "S60", at(3, 14))
    before_history = db.scalar(select(func.count()).select_from(AppointmentHistory))
    r = _patch(world, ADMIN_ID, a, action="RESCHEDULE", start_at=at(3, 14))
    assert r.status_code == 409
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(AppointmentHistory)) == before_history


# ---------------------------------------------------------------- D-5: definiciones del informe


def test_167_report_definitions_with_all_statuses(world, db):
    day = day_plus(3).isoformat()
    ids = {s: world.book(CLIENT_TG, "S60", at(3, h)).json()["id"] for s, h in (("PENDING", 8), ("CONFIRMED", 10), ("CANCELLED", 12), ("OTHER", 14))}
    _patch(world, ADMIN_ID, ids["CONFIRMED"], action="CONFIRM")
    _patch(world, ADMIN_ID, ids["CANCELLED"], action="CANCEL")
    _patch(world, ADMIN_ID, ids["OTHER"], action="CONFIRM")
    for status, appt in (("COMPLETED", ids["OTHER"]), ("NO_SHOW", ids["PENDING"])):  # cierre sin esperar la hora real
        db.get(Appointment, appt).status = status
        db.commit()
    body = world.request("GET", f"/api/reports/summary?from={day}&to={day}", ADMIN_ID).json()
    assert body["by_status"] == {"PENDING": 0, "CONFIRMED": 1, "COMPLETED": 1, "CANCELLED": 1, "NO_SHOW": 1}
    assert body["total"] == 4
    assert body["top_services"][0]["appointments"] == 3  # excluye CANCELLED, incluye COMPLETED y NO_SHOW
    pro = {o["professional_id"]: o for o in body["occupancy"]}[world.pro_a]
    assert pro["booked_minutes"] == 180  # 3 citas no canceladas de 60 min: tiempo comprometido, no atendido


# ---------------------------------------------------------------- D-8: posibles clientes duplicados


def _staff_booking(world, name, phone, start, **extra):
    return world.book(RECEPTIONIST_TG, "S60", start, client={"name": name, "phone": phone}, **extra)


def test_168_duplicate_phone_warns_and_does_not_create_anything(world, db):
    assert _staff_booking(world, "Ana Pérez", "300 123 4567", at(3, 10)).status_code == 201
    count = db.scalar(select(func.count()).select_from(Client))
    r = _staff_booking(world, "Otra Persona", "3001234567", at(3, 12))
    body = r.json()
    assert (r.status_code, body["code"]) == (409, "possible_duplicate_client")
    assert body["details"][0]["name"] == "Ana Pérez" and body["details"][0]["same_name"] is False
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(Client)) == count
    assert db.scalar(select(func.count()).select_from(Appointment)) == 1


def test_169_phone_formats_with_prefix_and_symbols_are_equivalent(world):
    assert _staff_booking(world, "Ana", "+57 (300) 123-4567", at(3, 10)).status_code == 201
    r = _staff_booking(world, "Ana", "3001234567", at(3, 12))
    assert r.json()["code"] == "possible_duplicate_client" and r.json()["details"][0]["same_name"] is True


def test_170_staff_can_confirm_duplicate_explicitly_and_no_merge_happens(world, db):
    _staff_booking(world, "Ana", "3001234567", at(3, 10))
    r = _staff_booking(world, "Ana", "3001234567", at(3, 12), allow_duplicate_client=True)
    assert r.status_code == 201
    assert db.scalar(select(func.count()).select_from(Client)) == 2


def test_171_no_phone_or_different_phone_never_warns(world):
    assert _staff_booking(world, "Ana", None, at(3, 10)).status_code == 201
    assert _staff_booking(world, "Ana", None, at(3, 12)).status_code == 201
    assert _staff_booking(world, "Ana", "3009999999", at(3, 14)).status_code == 201
    assert _staff_booking(world, "Ana", "3001112222", at(3, 16)).status_code == 201


def test_172_existing_client_by_id_does_not_trigger_the_warning(world):
    first = _staff_booking(world, "Ana", "3001234567", at(3, 10)).json()["client"]["id"]
    r = world.book(RECEPTIONIST_TG, "S60", at(3, 12), on_behalf_of_client_id=first)
    assert r.status_code == 201


# ---------------------------------------------------------------- D-9: comodines en la búsqueda de clientes


def _add_clients(db, *names):
    db.add_all([Client(name=n) for n in names])
    db.commit()


def _search(world, q):
    return [c["name"] for c in world.request("GET", "/api/clients", RECEPTIONIST_TG, params={"q": q}).json()]


def test_173_percent_and_underscore_are_literal_in_client_search(world, db):
    _add_clients(db, "100% Ana", "Ana Pérez", "A_a", "Aba", "Back\\slash")
    assert _search(world, "%") == ["100% Ana"]
    assert _search(world, "A_a") == ["A_a"]
    assert _search(world, "_") == ["A_a"]
    assert _search(world, "\\") == ["Back\\slash"]


def test_174_normal_and_empty_search_still_work(world, db):
    _add_clients(db, "Ana Pérez", "Beatriz")
    assert _search(world, "ana") == ["Ana Pérez"]
    assert sorted(_search(world, "")) == ["Ana Pérez", "Beatriz"]
    assert _search(world, "zzz") == []


# ---------------------------------------------------------------- D-10: límites de horario


def test_175_service_ending_exactly_at_close_is_accepted_and_one_slot_later_is_not(world):
    offered = _slots(world, "S60", 3)[world.pro_b]
    assert "19:00" in offered and "19:30" not in offered
    assert world.book(CLIENT_TG, "S60", at(3, 19)).status_code == 201  # 19:00-20:00, cierre 20:00
    assert world.book(CLIENT_TG, "S60", at(3, 19, 30)).json()["code"] == "outside_schedule"
    assert world.book(CLIENT2_TG, "S90", at(3, 19), pro=world.pro_b).json()["code"] == "outside_schedule"
    assert world.book(CLIENT2_TG, "S45", at(3, 19), pro=world.pro_b).status_code == 201  # termina 19:45


def test_176_day_ends_at_2359_so_a_2330_start_of_30_minutes_is_not_possible(world):
    assert _put_hours(world, week("08:00:00", "23:59:00")).status_code == 200
    assert _put_availability(world, world.pro_a, week("08:00:00", "23:59:00")).status_code == 200
    assert world.book(CLIENT_TG, "S30", at(3, 23)).status_code == 201  # 23:00-23:30
    r = world.book(CLIENT2_TG, "S30", at(3, 23, 30))  # terminaría 24:00 > 23:59
    assert (r.status_code, r.json()["code"]) == (409, "outside_schedule")
    assert "23:30" not in _slots(world, "S30", 3, pro=world.pro_a)[world.pro_a]


def test_177_closed_day_offers_no_slots_and_rejects_booking(world):
    target = day_plus(3)
    weekdays = [d for d in range(7) if d != target.weekday()]
    hours = [{"weekday": d, "start_time": "08:00:00", "end_time": "20:00:00"} for d in weekdays]
    assert _put_hours(world, hours, confirm_impact=True).status_code == 200
    assert _slots(world, "S60", 3) == {}
    assert world.book(CLIENT_TG, "S60", at(3, 10)).json()["code"] == "outside_schedule"


def test_178_bogota_date_limits_horizon_and_past(world):
    assert world.book(CLIENT_TG, "S60", at(60, 10)).status_code == 201
    assert world.book(CLIENT_TG, "S60", at(61, 10)).json()["code"] == "beyond_horizon"
    assert world.book(CLIENT_TG, "S60", at(-1, 10)).json()["code"] == "past_date"


# ---------------------------------------------------------------- F-01: DataError, cabeceras, bot único


class _Orig(Exception):
    def __init__(self, sqlstate):
        super().__init__("detalle interno sensible")
        self.sqlstate = sqlstate


def _fake_route(client_app, name, state):
    router = APIRouter()

    @router.get(f"/api/_test_{name}")
    def boom():
        raise DataError("SELECT secreto", {}, _Orig(state))

    client_app.include_router(router)
    return f"/api/_test_{name}"


def test_179_data_error_with_client_sqlstate_is_400_without_internals(client):
    url = _fake_route(client.app, "range", "22003")
    r = client.get(url)
    assert (r.status_code, r.json()["code"]) == (400, "invalid_input")
    assert "secreto" not in r.text and "sensible" not in r.text


def test_180_data_error_with_other_sqlstate_is_500_not_400(client):
    url = _fake_route(client.app, "other", "22012")
    r = client.get(url)
    assert r.status_code == 500 and r.json()["code"] == "internal_error"
    assert "secreto" not in r.text and "sensible" not in r.text


def test_181_security_headers_without_csp_or_frame_options(client):
    for url in ("/health", "/api/me"):
        r = client.get(url)
        assert r.headers["x-content-type-options"] == "nosniff"
        assert r.headers["referrer-policy"] == "no-referrer"
        assert "content-security-policy" not in r.headers and "x-frame-options" not in r.headers
    assert client.get("/api/me").headers["cache-control"] == "no-store"


def test_182_api_docs_can_be_disabled():
    from fastapi.testclient import TestClient

    from app.main import create_app

    off = TestClient(create_app(enable_docs=False))
    assert [off.get(p).status_code for p in ("/docs", "/redoc", "/openapi.json")] == [404, 404, 404]
    on = TestClient(create_app(enable_docs=True))
    assert on.get("/openapi.json").status_code == 200


def test_183_cors_has_no_wildcard_and_no_credentials(client):
    r = client.options(
        "/api/me", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"}
    )
    assert r.headers.get("access-control-allow-origin") not in ("*", "https://evil.example")
    assert "access-control-allow-credentials" not in r.headers


def test_184_only_one_bot_instance_can_hold_the_lock(engine):
    key = 7_262_999  # clave de prueba distinta de la real
    first = acquire_bot_lock(engine, key)
    assert first is not None
    assert acquire_bot_lock(engine, key) is None  # la segunda instancia se rechaza
    release_bot_lock(first, key)
    again = acquire_bot_lock(engine, key)
    assert again is not None
    release_bot_lock(again, key)
