from datetime import date, datetime, time, timedelta

from app.services import scheduling as sc
from app.timeutil import TZ

from .conftest import ADMIN_ID
from .support import CLIENT_TG, PRO_A_TG, at, day_plus, world  # noqa: F401

# TEST-045..: motor de franjas y endpoint de disponibilidad.

DAY = date(2030, 1, 7)
PAST = datetime(2020, 1, 1, tzinfo=TZ)


def _windows(*rows):
    return sc.working_windows(DAY, [(time(8), time(20))], rows)


def _slots(windows, busy, minutes, now=PAST):
    return sc.candidate_slots(windows, busy, timedelta(minutes=minutes), now)


def _local(hour, minute=0):
    return datetime.combine(DAY, time(hour, minute), tzinfo=TZ)


def test_045_engine_start_and_exact_end_of_window():
    slots = _slots(_windows((time(9), time(11))), [], 60)
    assert slots[0] == _local(9) and slots[-1] == _local(10)  # 10:00-11:00 cabe exacto
    assert _local(10, 30) not in slots  # terminaría 11:30


def test_046_engine_durations_keep_real_length():
    w = _windows((time(9), time(11)))
    assert [s.strftime("%H:%M") for s in _slots(w, [], 45)] == ["09:00", "09:30", "10:00"]
    assert [s.strftime("%H:%M") for s in _slots(w, [], 90)] == ["09:00", "09:30"]
    assert len(_slots(w, [], 30)) == 4


def test_047_engine_overlaps_and_back_to_back():
    w = _windows((time(9), time(13)))
    busy = [(_local(10), _local(11))]
    got = [s.strftime("%H:%M") for s in _slots(w, busy, 60)]
    assert got == ["09:00", "11:00", "11:30", "12:00"]  # 09:00-10:00 y 11:00 pegadas a la cita


def test_048_engine_break_splits_windows():
    w = _windows((time(9), time(12)), (time(14), time(17)))
    got = [s.strftime("%H:%M") for s in _slots(w, [], 60)]
    assert "12:00" not in got and "11:30" not in got and "14:00" in got


def test_049_engine_blocked_interval_must_fit_with_travel():
    w = _windows((time(9), time(11)))
    assert [s.strftime("%H:%M") for s in _slots(w, [], 90)] == ["09:00", "09:30"]
    assert _slots(w, [], 150) == []


def test_050_engine_ignores_past_slots():
    w = _windows((time(9), time(12)))
    got = _slots(w, [], 60, now=_local(10, 15))
    assert got[0] == _local(10, 30)


def test_051_engine_unaligned_window_start_uses_next_grid_point():
    w = sc.working_windows(DAY, [(time(8), time(20))], [(time(9, 10), time(11))])
    assert _slots(w, [], 30)[0] == _local(9, 30)


def _avail(world, who, day, service="S60", **params):
    q = {"service_id": world.service_ids[service], "date": str(day), "modality": "IN_PLACE", **params}
    return world.request("GET", "/api/availability", who, params=q)


def test_052_availability_basic_and_requires_session(world):
    r = _avail(world, CLIENT_TG, day_plus(2))
    assert r.status_code == 200
    data = r.json()
    assert {p["professional_id"] for p in data["professionals"]} == {world.pro_a, world.pro_b}
    assert data["professionals"][0]["slots"][0].startswith(f"{day_plus(2)}T08:00:00")
    assert world.http.get("/api/availability").status_code == 401


def test_053_availability_excludes_pending_and_confirmed_but_not_cancelled(world):
    r = world.book(CLIENT_TG, start=at(2, 10))
    assert r.status_code == 201
    appt_id = r.json()["id"]

    def a_slots():
        for p in _avail(world, CLIENT_TG, day_plus(2)).json()["professionals"]:
            if p["professional_id"] == world.pro_a:
                return [s[11:16] for s in p["slots"]]

    assert "10:00" not in a_slots() and "09:30" not in a_slots() and "09:00" in a_slots()
    world.request("PATCH", f"/api/appointments/{appt_id}", ADMIN_ID, json={"action": "CANCEL"})
    assert "10:00" in a_slots()


def test_054_availability_filters_and_empty_professionals_dropped(world):
    r = _avail(world, CLIENT_TG, day_plus(2), professional_id=world.pro_b)
    assert [p["professional_id"] for p in r.json()["professionals"]] == [world.pro_b]
    own = f"/api/professionals/{world.pro_a}/availability"
    world.request("PUT", own, ADMIN_ID, json={"intervals": []})
    r = _avail(world, CLIENT_TG, day_plus(2))
    assert [p["professional_id"] for p in r.json()["professionals"]] == [world.pro_b]


def test_055_availability_horizon_and_past_date(world):
    assert _avail(world, CLIENT_TG, day_plus(-1)).status_code == 400
    assert _avail(world, CLIENT_TG, day_plus(61)).status_code == 400
    assert _avail(world, CLIENT_TG, day_plus(60)).status_code == 200


def test_056_availability_respects_weekly_schedule_of_professional(world):
    day = day_plus(2)
    own = f"/api/professionals/{world.pro_a}/availability"
    payload = {"intervals": [{"weekday": day.weekday(), "start_time": "09:00:00", "end_time": "10:00:00"}]}
    world.request("PUT", own, PRO_A_TG, json=payload)
    r = _avail(world, CLIENT_TG, day, professional_id=world.pro_a)
    assert [s[11:16] for s in r.json()["professionals"][0]["slots"]] == ["09:00"]


def test_057_availability_home_rules(world):
    day = day_plus(2)
    ok = _avail(world, CLIENT_TG, day, modality="HOME", zone_id=world.zone_id)
    assert ok.status_code == 200
    first = ok.json()["professionals"][0]["slots"]
    inplace = _avail(world, CLIENT_TG, day).json()["professionals"][0]["slots"]
    assert first[-1] < inplace[-1] or len(first) < len(inplace)  # el desplazamiento acorta el último inicio
    assert _avail(world, CLIENT_TG, day, modality="HOME").json()["code"] == "zone_invalid"
    r = _avail(world, CLIENT_TG, day, service="S30", modality="HOME", zone_id=world.zone_id)
    assert r.json()["code"] == "service_home_not_enabled"


def test_058_availability_inactive_service_and_unknown_service(world):
    world.request("PATCH", f"/api/services/{world.service_ids['S60']}", ADMIN_ID, json={"active": False})
    assert _avail(world, CLIENT_TG, day_plus(2)).json()["code"] == "service_inactive"
    r = world.request("GET", "/api/availability", CLIENT_TG, params={"service_id": 999, "date": str(day_plus(2)), "modality": "IN_PLACE"})
    assert r.status_code == 404
