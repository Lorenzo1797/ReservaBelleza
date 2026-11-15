from datetime import timedelta

import pytest
from sqlalchemy import select

from app.models import Appointment, AppointmentHistory, Client, User
from app.timeutil import now_utc

from .conftest import ADMIN_ID
from .support import CLIENT2_TG, CLIENT_TG, PRO_A_TG, PRO_B_TG, RECEPTIONIST_TG, at, day_plus, world  # noqa: F401

# TEST-059..: citas (solicitud, estados, reprogramación, propiedad, 401).


def _past_appointment(db, world, status="CONFIRMED", pro=None, hours_ago=3):
    admin = db.scalar(select(User).where(User.telegram_user_id == ADMIN_ID))
    client = Client(name="Cliente Pasado")
    db.add(client)
    db.flush()
    start = (now_utc() - timedelta(hours=hours_ago)).replace(minute=0, second=0, microsecond=0)
    appt = Appointment(
        client_id=client.id,
        professional_id=pro or world.pro_a,
        service_id=world.service_ids["S60"],
        service_name_snapshot="S60",
        price_snapshot=50000,
        duration_minutes_snapshot=60,
        blocked_start_at=start,
        start_at=start,
        service_end_at=start + timedelta(hours=1),
        blocked_end_at=start + timedelta(hours=1),
        modality="IN_PLACE",
        status=status,
        created_by=admin.id,
    )
    db.add(appt)
    db.commit()
    return appt.id


def _patch(world, who, appt_id, **body):
    return world.request("PATCH", f"/api/appointments/{appt_id}", who, json=body)


def _status(world, who, appt_id, status):
    return world.request("PATCH", f"/api/appointments/{appt_id}/status", who, json={"status": status})


def test_059_client_request_starts_pending_with_history(world, db):
    r = world.book(CLIENT_TG, client={"name": "Ana", "phone": "3001234567"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "PENDING" and body["price"] == "50000.00"
    assert "blocked_end_at" not in body and "history" not in body  # el cliente no ve datos internos
    rows = db.scalars(select(AppointmentHistory)).all()
    assert [(h.old_status, h.new_status) for h in rows] == [(None, "PENDING")]
    assert db.scalar(select(Client)).phone == "3001234567"


def test_060_client_cannot_inject_server_fields(world):
    r = world.book(
        CLIENT_TG,
        status="CONFIRMED",
        duration_minutes=5,
        end_at=at(2, 23),
        service_end_at=at(2, 10, 5),
        created_by=1,
        role="ADMIN",
    )
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "PENDING"
    assert body["service_end_at"][11:16] == "11:00"


def test_061_client_cannot_confirm_or_book_for_others(world):
    assert world.book(CLIENT_TG, confirm=True).status_code == 403
    assert world.book(CLIENT_TG, on_behalf_of_client_id=1).status_code == 403


def test_062_staff_create_and_confirm(world, db):
    r = world.book(RECEPTIONIST_TG, confirm=True, client={"name": "Walk-in", "phone": "3009998877"})
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "CONFIRMED" and r.json()["client"]["name"] == "Walk-in"
    rows = db.scalars(select(AppointmentHistory)).all()
    assert [(h.old_status, h.new_status) for h in rows] == [(None, "CONFIRMED")]
    r = world.book(ADMIN_ID, start=at(2, 12), client={"name": "Otra"})
    assert r.json()["status"] == "PENDING"
    both = world.book(ADMIN_ID, start=at(2, 14), client={"name": "X"}, on_behalf_of_client_id=1)
    assert both.status_code == 400
    ok = world.book(ADMIN_ID, start=at(2, 15), on_behalf_of_client_id=r.json()["client"]["id"])
    assert ok.status_code == 201 and ok.json()["client"]["name"] == "Otra"
    assert world.book(ADMIN_ID, start=at(2, 16), on_behalf_of_client_id=999).status_code == 404


def test_063_professional_cannot_create(world):
    assert world.book(PRO_A_TG).status_code == 403


@pytest.mark.parametrize(
    "overrides,code",
    [
        ({"start_at": at(-1, 10)}, "past_date"),
        ({"start_at": at(61, 10)}, "beyond_horizon"),
        ({"start_at": at(2, 10, 15)}, "invalid_start"),
        ({"professional_id": None, "pro_missing": True}, "professional_required"),
        ({"professional_id": 9999}, "professional_invalid"),
    ],
)
def test_064_booking_validation(world, overrides, code):
    body = {
        "service_id": world.service_ids["S60"],
        "professional_id": world.pro_a,
        "start_at": at(2, 10),
        "modality": "IN_PLACE",
    }
    if overrides.pop("pro_missing", False):
        body.pop("professional_id")
        overrides.pop("professional_id")
    body.update(overrides)
    r = world.request("POST", "/api/appointments", CLIENT_TG, json=body)
    assert r.status_code == 400 and r.json()["code"] == code


def test_065_naive_datetime_and_unknown_service_rejected(world):
    body = {"service_id": world.service_ids["S60"], "professional_id": world.pro_a, "modality": "IN_PLACE"}
    r = world.request("POST", "/api/appointments", CLIENT_TG, json={**body, "start_at": "2030-01-01T10:00:00"})
    assert r.status_code == 400
    r = world.request("POST", "/api/appointments", CLIENT_TG, json={**body, "service_id": 999, "start_at": at(2, 10)})
    assert r.status_code == 404
    world.request("PATCH", f"/api/services/{world.service_ids['S60']}", ADMIN_ID, json={"active": False})
    assert world.book(CLIENT_TG).json()["code"] == "service_inactive"


def test_066_professional_must_be_enabled_for_service(world):
    world.request("PATCH", f"/api/professionals/{world.pro_a}", ADMIN_ID, json={"service_ids": [world.service_ids["S30"]]})
    assert world.book(CLIENT_TG).json()["code"] == "professional_not_enabled"
    assert world.book(CLIENT_TG, service="S30").status_code == 201


def test_067_overlap_conflicts_and_back_to_back(world):
    assert world.book(CLIENT_TG, start=at(2, 10)).status_code == 201
    for start in (at(2, 10), at(2, 10, 30), at(2, 9, 30)):
        r = world.book(CLIENT2_TG, start=start)
        assert (r.status_code, r.json()["code"]) == (409, "slot_conflict"), start
    assert world.book(CLIENT2_TG, start=at(2, 11)).status_code == 201
    assert world.book(CLIENT2_TG, start=at(2, 9)).status_code == 201
    assert world.book(CLIENT2_TG, start=at(2, 10), pro=world.pro_b).status_code == 201


def test_068_cancelled_frees_the_slot_and_outside_schedule(world):
    first = world.book(CLIENT_TG, start=at(2, 10)).json()["id"]
    _patch(world, RECEPTIONIST_TG, first, action="CANCEL")
    assert world.book(CLIENT2_TG, start=at(2, 10)).status_code == 201
    r = world.book(CLIENT2_TG, start=at(2, 19, 30))
    assert (r.status_code, r.json()["code"]) == (409, "outside_schedule")
    assert world.book(CLIENT2_TG, start=at(2, 19)).status_code == 201


def test_069_home_booking_rules(world):
    home = dict(modality="HOME", zone_id=world.zone_id, address="Calle 1 # 2-3")
    r = world.book(RECEPTIONIST_TG, start=at(2, 10), **home)
    assert r.status_code == 201, r.text
    assert r.json()["service_end_at"][11:16] == "11:00" and r.json()["blocked_end_at"][11:16] == "11:30"
    assert r.json()["blocked_start_at"][11:16] == "09:30"  # D-3: el viaje también se reserva antes
    assert world.book(CLIENT_TG, start=at(2, 11), **home).json()["code"] == "slot_conflict"  # viaje bloquea 11:00-11:30
    assert world.book(CLIENT_TG, start=at(2, 11, 30), **home).json()["code"] == "slot_conflict"  # su viaje previo invade
    assert world.book(CLIENT_TG, start=at(2, 12), **home).status_code == 201
    base = dict(modality="HOME", start=at(3, 10))
    assert world.book(CLIENT_TG, **base, address="x").json()["code"] == "zone_invalid"
    assert world.book(CLIENT_TG, **base, zone_id=world.zone_id).json()["code"] == "address_required"
    assert world.book(CLIENT_TG, **base, zone_id=999, address="x").json()["code"] == "zone_invalid"
    assert world.book(CLIENT_TG, service="S30", **base, zone_id=world.zone_id, address="x").json()["code"] == (
        "service_home_not_enabled"
    )


def test_070_home_blocked_interval_must_fit_schedule(world):
    home = dict(modality="HOME", zone_id=world.zone_id, address="Calle 1")
    r = world.book(CLIENT_TG, start=at(2, 19), **home)  # servicio hasta 20:00 + 30 min de viaje
    assert (r.status_code, r.json()["code"]) == (409, "outside_schedule")
    assert world.book(CLIENT_TG, start=at(2, 18, 30), **home).status_code == 201


def test_071_home_disabled_by_business_or_inactive_zone(world):
    home = dict(modality="HOME", zone_id=world.zone_id, address="Calle 1", start=at(2, 10))
    world.request("PATCH", f"/api/zones/{world.zone_id}", ADMIN_ID, json={"active": False})
    assert world.book(CLIENT_TG, **home).json()["code"] == "zone_invalid"
    world.request("PATCH", f"/api/zones/{world.zone_id}", ADMIN_ID, json={"active": True})
    body = world.request("GET", "/api/business", ADMIN_ID).json()
    body.pop("id")
    body["home_service_enabled"] = False
    world.request("PUT", "/api/business", ADMIN_ID, json=body)
    assert world.book(CLIENT_TG, **home).json()["code"] == "home_not_enabled"


def test_072_in_place_ignores_zone_and_address(world):
    r = world.book(CLIENT_TG, zone_id=world.zone_id, address="No aplica")
    assert r.status_code == 201
    assert "zone_id" not in r.json() and "address" not in r.json()


def test_073_valid_transitions_and_history(world, db):
    appt = world.book(CLIENT_TG).json()["id"]
    r = _patch(world, RECEPTIONIST_TG, appt, action="CONFIRM")
    assert r.status_code == 200 and r.json()["status"] == "CONFIRMED"
    assert _patch(world, ADMIN_ID, appt, action="CONFIRM").status_code == 409
    r = _patch(world, ADMIN_ID, appt, action="CANCEL", note="cliente avisó")
    assert r.json()["status"] == "CANCELLED"
    hist = [(h["old_status"] if "old_status" in h else None, h["new_status"]) for h in r.json()["history"]]
    assert hist == [(None, "PENDING"), ("PENDING", "CONFIRMED"), ("CONFIRMED", "CANCELLED")]


def test_074_invalid_transitions_change_nothing(world, db):
    appt = world.book(CLIENT_TG).json()["id"]
    _patch(world, ADMIN_ID, appt, action="CANCEL")
    before = db.scalars(select(AppointmentHistory)).all()
    for action in ("CONFIRM", "CANCEL"):
        assert _patch(world, ADMIN_ID, appt, action=action).status_code == 409
    assert _patch(world, ADMIN_ID, appt, action="RESCHEDULE", start_at=at(3, 10)).status_code == 409
    assert _status(world, ADMIN_ID, appt, "COMPLETED").status_code == 409
    assert len(db.scalars(select(AppointmentHistory)).all()) == len(before)
    pending = world.book(CLIENT_TG, start=at(4, 10)).json()["id"]
    assert _status(world, ADMIN_ID, pending, "COMPLETED").status_code == 409  # PENDING no se completa


def test_075_complete_and_no_show_only_after_start(world, db):
    future = world.book(RECEPTIONIST_TG, confirm=True, client={"name": "F"}).json()["id"]
    r = _status(world, ADMIN_ID, future, "COMPLETED")
    assert (r.status_code, r.json()["code"]) == (409, "too_early")
    assert _status(world, ADMIN_ID, future, "NO_SHOW").status_code == 409
    done = _past_appointment(db, world)
    assert _status(world, ADMIN_ID, done, "COMPLETED").json()["status"] == "COMPLETED"
    assert _status(world, ADMIN_ID, done, "NO_SHOW").status_code == 409  # terminal
    missed = _past_appointment(db, world)
    assert _status(world, RECEPTIONIST_TG, missed, "NO_SHOW").json()["status"] == "NO_SHOW"


def test_076_professional_completes_only_own_and_cannot_modify(world, db):
    mine = _past_appointment(db, world, pro=world.pro_a)
    theirs = _past_appointment(db, world, pro=world.pro_b)
    assert _status(world, PRO_A_TG, theirs, "COMPLETED").status_code == 403
    assert _status(world, PRO_A_TG, mine, "COMPLETED").status_code == 200
    assert _status(world, CLIENT_TG, theirs, "COMPLETED").status_code == 403
    pending = world.book(CLIENT_TG).json()["id"]
    for action in ({"action": "CONFIRM"}, {"action": "CANCEL"}, {"action": "RESCHEDULE", "start_at": at(3, 10)}):
        assert _patch(world, PRO_A_TG, pending, **action).status_code == 403
        assert _patch(world, CLIENT_TG, pending, **action).status_code == 403
    assert _status(world, PRO_A_TG, pending, "CANCELLED").status_code == 400  # estado no permitido por el contrato


def test_077_confirm_rejected_after_start(world, db):
    old = _past_appointment(db, world, status="PENDING")
    assert _patch(world, ADMIN_ID, old, action="CONFIRM").json()["code"] == "appointment_started"


def test_078_reschedule_date_keeps_status_and_resets_reminder(world, db):
    appt = world.book(RECEPTIONIST_TG, confirm=True, client={"name": "R"}).json()["id"]
    row = db.get(Appointment, appt)
    row.reminder_sent_at = now_utc()
    db.commit()
    r = _patch(world, RECEPTIONIST_TG, appt, action="RESCHEDULE", start_at=at(3, 15), note="a petición")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "CONFIRMED" and body["start_at"][:16] == at(3, 15)[:16]
    assert body["service_end_at"][11:16] == "16:00"
    last = body["history"][-1]
    assert (last["old_status"], last["new_status"], last["note"]) == ("CONFIRMED", "CONFIRMED", "a petición")
    db.expire_all()
    assert db.get(Appointment, appt).reminder_sent_at is None


def test_079_reschedule_conflicts_and_professional_change(world):
    a = world.book(CLIENT_TG, start=at(2, 10)).json()["id"]
    world.book(CLIENT2_TG, start=at(2, 12))
    r = _patch(world, ADMIN_ID, a, action="RESCHEDULE", start_at=at(2, 12))
    assert (r.status_code, r.json()["code"]) == (409, "slot_conflict")
    assert _patch(world, ADMIN_ID, a, action="RESCHEDULE", start_at=at(2, 11)).status_code == 200  # mismo profesional, pegada
    r = _patch(world, ADMIN_ID, a, action="RESCHEDULE", professional_id=world.pro_b)
    assert r.status_code == 200 and r.json()["professional"]["id"] == world.pro_b
    assert _patch(world, ADMIN_ID, a, action="RESCHEDULE", professional_id=world.pro_b).status_code == 400
    assert _patch(world, ADMIN_ID, a, action="RESCHEDULE", start_at=at(-1, 10)).status_code == 400
    assert _patch(world, ADMIN_ID, 9999, action="CANCEL").status_code == 404


def test_080_reschedule_keeps_home_travel_buffer(world):
    home = dict(modality="HOME", zone_id=world.zone_id, address="Calle 1")
    a = world.book(CLIENT_TG, start=at(2, 10), **home).json()["id"]
    r = _patch(world, ADMIN_ID, a, action="RESCHEDULE", start_at=at(2, 13))
    assert r.json()["blocked_end_at"][11:16] == "14:30"
    r = _patch(world, ADMIN_ID, a, action="RESCHEDULE", start_at=at(2, 19))
    assert r.status_code == 409


def test_081_ownership_and_scoped_listing(world):
    mine = world.book(CLIENT_TG, start=at(2, 10)).json()["id"]
    other = world.book(CLIENT2_TG, start=at(2, 12)).json()["id"]
    assert world.request("GET", f"/api/appointments/{mine}", CLIENT_TG).status_code == 200
    assert world.request("GET", f"/api/appointments/{other}", CLIENT_TG).status_code == 403
    assert world.request("GET", "/api/appointments/9999", CLIENT_TG).status_code == 404
    listing = world.request("GET", "/api/appointments", CLIENT_TG).json()
    assert [a["id"] for a in listing] == [mine]
    other_client = world.request("GET", f"/api/appointments/{other}", ADMIN_ID).json()["client"]["id"]
    widened = world.request("GET", "/api/appointments", CLIENT_TG, params={"client_id": other_client})
    assert widened.json() == []
    assert len(world.request("GET", "/api/appointments", RECEPTIONIST_TG).json()) == 2


def test_082_professional_scope_and_client_data(world):
    world.book(CLIENT_TG, start=at(2, 10), pro=world.pro_a, client={"name": "Ana", "phone": "3001112233"})
    b = world.book(CLIENT2_TG, start=at(2, 10), pro=world.pro_b).json()["id"]
    listing = world.request("GET", "/api/appointments", PRO_A_TG).json()
    assert len(listing) == 1 and listing[0]["client"]["phone"] == "3001112233"
    assert "notes" not in listing[0]["client"]
    assert world.request("GET", f"/api/appointments/{b}", PRO_A_TG).status_code == 403
    r = world.request("GET", "/api/appointments", PRO_A_TG, params={"professional_id": world.pro_b})
    assert r.json() == []


def test_083_listing_filters_and_pagination(world):
    for day in (2, 3, 4):
        world.book(RECEPTIONIST_TG, start=at(day, 10), client={"name": f"C{day}"}, confirm=day == 3)
    admin = lambda **p: world.request("GET", "/api/appointments", ADMIN_ID, params=p).json()  # noqa: E731
    assert len(admin()) == 3
    assert len(admin(status="CONFIRMED")) == 1
    assert len(admin(limit=2)) == 2 and len(admin(limit=2, offset=2)) == 1
    assert len(admin(**{"from": at(3, 0), "to": at(4, 0)})) == 1
    assert world.request("GET", "/api/appointments", ADMIN_ID, params={"status": "BOGUS"}).status_code == 400


def test_084_history_visibility(world):
    appt = world.book(CLIENT_TG).json()["id"]
    assert "history" not in world.request("GET", f"/api/appointments/{appt}", CLIENT_TG).json()
    assert len(world.request("GET", f"/api/appointments/{appt}", PRO_A_TG).json()["history"]) == 1
    assert len(world.request("GET", f"/api/appointments/{appt}", ADMIN_ID).json()["history"]) == 1


def test_085_independent_mode_assigns_single_professional(world):
    world.request("PATCH", f"/api/professionals/{world.pro_b}", ADMIN_ID, json={"active": False})
    body = world.request("GET", "/api/business", ADMIN_ID).json()
    body.pop("id")
    body["operation_mode"] = "INDEPENDENT"
    assert world.request("PUT", "/api/business", ADMIN_ID, json=body).status_code == 200
    payload = {"service_id": world.service_ids["S60"], "start_at": at(2, 10), "modality": "IN_PLACE"}
    r = world.request("POST", "/api/appointments", CLIENT_TG, json=payload)
    assert r.status_code == 201 and r.json()["professional"]["id"] == world.pro_a
    r = world.request("POST", "/api/appointments", CLIENT2_TG, json={**payload, "professional_id": world.pro_b, "start_at": at(2, 12)})
    assert (r.status_code, r.json()["code"]) == (400, "professional_not_allowed")
    av = world.request(
        "GET", "/api/availability", CLIENT_TG,
        params={"service_id": world.service_ids["S60"], "date": str(day_plus(2)), "modality": "IN_PLACE"},
    ).json()
    assert [p["professional_id"] for p in av["professionals"]] == [world.pro_a]


def test_086_every_functional_endpoint_requires_session(world):
    # TEST-030: solo POST /api/auth/telegram y GET /health son públicos.
    http = world.http
    routes = [
        ("GET", "/api/me"), ("GET", "/api/business"), ("PUT", "/api/business"),
        ("GET", "/api/services"), ("POST", "/api/services"), ("PATCH", "/api/services/1"),
        ("GET", "/api/professionals"), ("POST", "/api/professionals"), ("PATCH", "/api/professionals/1"),
        ("GET", "/api/professionals/1/availability"), ("PUT", "/api/professionals/1/availability"),
        ("GET", "/api/zones"), ("POST", "/api/zones"), ("PATCH", "/api/zones/1"),
        ("GET", "/api/availability"), ("GET", "/api/appointments"), ("POST", "/api/appointments"),
        ("GET", "/api/appointments/1"), ("PATCH", "/api/appointments/1"), ("PATCH", "/api/appointments/1/status"),
        ("GET", "/api/clients"), ("GET", "/api/clients/1"), ("PATCH", "/api/clients/1"),
        ("GET", "/api/staff/roles"), ("POST", "/api/staff/roles"), ("PATCH", "/api/staff/roles/1"),
    ]
    for method, url in routes:
        assert http.request(method, url).status_code == 401, (method, url)
    bad = {"Authorization": "Bearer basura"}
    assert http.get("/api/appointments", headers=bad).status_code == 401
    assert http.get("/health").status_code == 200
