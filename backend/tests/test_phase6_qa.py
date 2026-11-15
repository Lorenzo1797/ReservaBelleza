"""Fase 6 (QA): casos del plan sin prueba directa previa (TEST-124 en adelante).

Correspondencia con el plan SDD 6.3: ver docs/funcional/06_matriz_cobertura_qa.md.
"""

import pytest
from sqlalchemy import func, select

from app.models import Appointment, AppointmentHistory, Business, CoverageZone, Professional, Service, User

from .conftest import ADMIN_ID
from .support import CLIENT2_TG, CLIENT_TG, PRO_A_TG, PRO_B_TG, RECEPTIONIST_TG, at, day_plus, week, world  # noqa: F401
from .test_appointments_api import _patch


def _minutes(iso: str) -> int:
    return int(iso[11:13]) * 60 + int(iso[14:16])


def test_124_service_lookup_returns_exact_name_price_and_duration(world):  # plan TEST-001
    r = world.request("GET", "/api/services", CLIENT_TG)
    by_name = {s["name"]: s for s in r.json()}
    assert by_name["S45"]["price"] == "50000.00" and by_name["S45"]["duration_minutes"] == 45
    world.request("PATCH", f"/api/services/{world.service_ids['S45']}", ADMIN_ID, json={"price": "72500", "duration_minutes": 50})
    updated = {s["name"]: s for s in world.request("GET", "/api/services", CLIENT_TG).json()}["S45"]
    assert (updated["price"], updated["duration_minutes"]) == ("72500.00", 50)


def test_125_non_enabled_professional_is_not_offered_and_direct_booking_is_rejected(world):  # plan TEST-002
    world.request("PATCH", f"/api/professionals/{world.pro_b}", ADMIN_ID, json={"service_ids": [world.service_ids["S30"]]})
    r = world.request(
        "GET", "/api/availability", CLIENT_TG,
        params={"service_id": world.service_ids["S60"], "date": day_plus(2).isoformat(), "modality": "IN_PLACE"},
    )
    assert [p["professional_id"] for p in r.json()["professionals"]] == [world.pro_a]
    direct = world.book(CLIENT_TG, "S60", at(2, 10), pro=world.pro_b)
    assert (direct.status_code, direct.json()["code"]) == (400, "professional_not_enabled")


def test_126_endpoint_slots_cover_full_duration_and_respect_closing_and_break(world):  # plan TEST-003, 004, 005
    body = world.request("GET", "/api/business", ADMIN_ID).json()
    body.pop("id")
    body["hours"] = [
        {"weekday": d, "start_time": s, "end_time": e}
        for d in range(7)
        for s, e in (("09:00:00", "12:00:00"), ("13:00:00", "18:00:00"))
    ]
    assert world.request("PUT", "/api/business", ADMIN_ID, json=body).status_code == 200
    r = world.request(
        "GET", "/api/availability", CLIENT_TG,
        params={"service_id": world.service_ids["S90"], "date": day_plus(2).isoformat(),
                "modality": "IN_PLACE", "professional_id": world.pro_a},
    )
    starts = [_minutes(s) for s in r.json()["professionals"][0]["slots"]]
    assert starts, "debe haber franjas"
    windows = [(9 * 60, 12 * 60), (13 * 60, 18 * 60)]
    for start in starts:
        # el servicio completo (90 min) cabe en una sola ventana: nunca cruza la pausa ni el cierre
        assert any(w0 <= start and start + 90 <= w1 for w0, w1 in windows), start
    assert 16 * 60 + 30 in starts and 17 * 60 not in starts  # exactamente hasta el cierre
    assert 11 * 60 not in starts and 12 * 60 + 30 not in starts  # invadirían la pausa


def test_127_confirmation_and_cancellation_record_the_actor(world, db):  # plan TEST-013, 014
    appt = world.book(CLIENT_TG).json()["id"]
    assert _patch(world, RECEPTIONIST_TG, appt, action="CONFIRM").status_code == 200
    assert _patch(world, ADMIN_ID, appt, action="CANCEL").status_code == 200
    receptionist = db.scalar(select(User).where(User.telegram_user_id == RECEPTIONIST_TG))
    admin = db.scalar(select(User).where(User.telegram_user_id == ADMIN_ID))
    rows = db.scalars(
        select(AppointmentHistory).where(AppointmentHistory.appointment_id == appt).order_by(AppointmentHistory.id)
    ).all()
    assert [(h.new_status, h.actor_user_id) for h in rows][1:] == [("CONFIRMED", receptionist.id), ("CANCELLED", admin.id)]


ADMIN_ONLY = [
    ("PUT", "/api/business", "business"),
    ("POST", "/api/services", {"name": "Intruso", "price": "1", "duration_minutes": 30}),
    ("POST", "/api/professionals", {"name": "Intruso", "service_ids": []}),
    ("POST", "/api/zones", {"name": "Intrusa", "travel_minutes": 5}),
    ("POST", "/api/staff/roles", {"telegram_user_id": 999001, "role": "RECEPTIONIST"}),
    ("GET", "/api/staff/roles", None),
    ("GET", "/api/reports/summary", None),
]


def test_131_professional_own_break_is_not_offered_and_slot_limits_are_exact(world):  # plan TEST-005
    day = day_plus(2)
    intervals = [
        {"weekday": day.weekday(), "start_time": s, "end_time": e}
        for s, e in (("09:00:00", "12:00:00"), ("13:00:00", "15:00:00"))
    ]
    own = f"/api/professionals/{world.pro_a}/availability"
    assert world.request("PUT", own, PRO_A_TG, json={"intervals": intervals}).status_code == 200
    params = {"service_id": world.service_ids["S60"], "date": day.isoformat(), "modality": "IN_PLACE"}
    body = world.request("GET", "/api/availability", CLIENT_TG, params=params).json()
    by_pro = {p["professional_id"]: [s[11:16] for s in p["slots"]] for p in body["professionals"]}
    a = by_pro[world.pro_a]
    for slot in a:
        start = int(slot[:2]) * 60 + int(slot[3:])
        assert any(w0 <= start and start + 60 <= w1 for w0, w1 in ((540, 720), (780, 900))), slot
    assert a[0] == "09:00" and "08:45" not in a
    assert "11:00" in a and "11:15" not in a and "11:30" not in a  # el servicio de 60 min no entra en la pausa
    assert "12:00" not in a and "12:45" not in a and "13:00" in a
    assert "14:00" in a and "14:15" not in a  # termina exactamente a las 15:00
    assert "12:00" in by_pro[world.pro_b]  # la pausa es solo del profesional A


def test_132_multi_professional_offers_only_enabled_professionals_and_rejects_invalid_selection(world, db):  # plan TEST-010
    s30, s60 = world.service_ids["S30"], world.service_ids["S60"]
    assert world.request("GET", "/api/business", ADMIN_ID).json()["operation_mode"] == "MULTI_PROFESSIONAL"
    world.request("PATCH", f"/api/professionals/{world.pro_a}", ADMIN_ID, json={"service_ids": [s30, s60]})
    world.request("PATCH", f"/api/professionals/{world.pro_b}", ADMIN_ID, json={"service_ids": [s60]})
    pro_c = world.request("POST", "/api/professionals", ADMIN_ID, json={"name": "Profesional C", "service_ids": [s30]}).json()["id"]
    pro_d = world.request("POST", "/api/professionals", ADMIN_ID, json={"name": "Profesional D", "service_ids": [s60]}).json()["id"]
    assert world.request("PATCH", f"/api/professionals/{pro_d}", ADMIN_ID, json={"active": False}).status_code == 200
    for p in (pro_c, pro_d):
        world.request("PUT", f"/api/professionals/{p}/availability", ADMIN_ID, json={"intervals": week()})

    def offered(service_id):
        params = {"service_id": service_id, "date": day_plus(2).isoformat(), "modality": "IN_PLACE"}
        r = world.request("GET", "/api/availability", CLIENT_TG, params=params)
        return sorted(p["professional_id"] for p in r.json()["professionals"])

    assert offered(s60) == sorted([world.pro_a, world.pro_b])
    assert offered(s30) == sorted([world.pro_a, pro_c])
    listed = world.request("GET", "/api/professionals", CLIENT_TG, params={"service_id": s60}).json()
    assert sorted(p["id"] for p in listed) == sorted([world.pro_a, world.pro_b])

    count = lambda: db.scalar(select(func.count()).select_from(Appointment))  # noqa: E731
    before = count()
    assert world.book(CLIENT_TG, "S60", at(2, 10), pro=world.pro_b).status_code == 201
    rejected = [
        world.book(CLIENT_TG, "S60", at(2, 14), pro=pro_c),  # activo pero no habilitado para S60
        world.book(CLIENT_TG, "S30", at(2, 14), pro=world.pro_b),  # existente pero no habilitado para S30
        world.book(CLIENT_TG, "S60", at(2, 14), pro=pro_d),  # habilitado pero inactivo
        world.book(CLIENT_TG, "S60", at(2, 14), pro=9999),  # inexistente
    ]
    assert [r.status_code for r in rejected] == [400, 400, 400, 400], [r.json() for r in rejected]
    assert rejected[0].json()["code"] == rejected[1].json()["code"] == "professional_not_enabled"
    assert rejected[3].json()["code"] == "professional_invalid"
    db.expire_all()
    assert count() == before + 1  # solo la reserva válida dejó registro


@pytest.mark.parametrize("who", [CLIENT_TG, RECEPTIONIST_TG, PRO_A_TG])
def test_128_admin_functions_are_forbidden_without_role_and_change_nothing(world, db, who):  # plan TEST-017
    def snapshot():
        db.expire_all()
        return tuple(db.scalar(select(func.count()).select_from(m)) for m in (Service, Professional, CoverageZone, User))

    before = snapshot()
    business = world.request("GET", "/api/business", who).json()
    business.pop("id")
    business["name"] = "Hackeado"
    for method, url, payload in ADMIN_ONLY:
        kwargs = {"json": business} if payload == "business" else ({"json": payload} if payload else {})
        r = world.request(method, url, who, **kwargs)
        assert r.status_code == 403, (method, url, r.status_code)
    assert snapshot() == before
    db.expire_all()
    assert db.scalar(select(Business.name)) == "Salón Demo"


@pytest.mark.parametrize("who", [CLIENT_TG, CLIENT2_TG, PRO_A_TG])
def test_130_unauthorized_appointment_mutations_leave_status_and_history_untouched(world, db, who):  # plan TEST-014, 017
    appt = world.book(CLIENT_TG).json()["id"]

    def state():
        db.expire_all()
        row = db.get(Appointment, appt)
        count = db.scalar(select(func.count()).select_from(AppointmentHistory).where(AppointmentHistory.appointment_id == appt))
        return row.status, row.start_at, row.professional_id, count

    before = state()
    for action in ({"action": "CONFIRM"}, {"action": "CANCEL"}, {"action": "RESCHEDULE", "start_at": at(3, 10)}):
        assert _patch(world, who, appt, **action).status_code == 403
    assert state() == before
    assert _patch(world, RECEPTIONIST_TG, appt, action="CONFIRM").status_code == 200  # control positivo: sí es modificable
    assert state()[0] == "CONFIRMED"


def test_129_client_history_matches_bookings_and_report(world):  # plan TEST-019
    world.book(CLIENT_TG, "S60", at(2, 9))
    second = world.book(CLIENT_TG, "S30", at(3, 9)).json()["id"]
    world.book(CLIENT2_TG, "S60", at(2, 11))
    _patch(world, ADMIN_ID, second, action="CANCEL")
    client_id = world.request("GET", f"/api/appointments/{second}", ADMIN_ID).json()["client"]["id"]
    listing = world.request("GET", "/api/appointments", RECEPTIONIST_TG, params={"client_id": client_id}).json()
    assert sorted(a["status"] for a in listing) == ["CANCELLED", "PENDING"]
    start, end = day_plus(2).isoformat(), day_plus(3).isoformat()
    report = world.request("GET", f"/api/reports/summary?from={start}&to={end}", ADMIN_ID).json()
    assert report["total"] == 3 and report["by_status"]["CANCELLED"] == 1 and report["by_status"]["PENDING"] == 2
