from app.models import Professional

from .conftest import ADMIN_ID
from .support import (  # noqa: F401
    CLIENT_TG,
    PRO_A_TG,
    RECEPTIONIST_TG,
    at,
    week,
    world,
)

# TEST-034..: negocio, catálogo, profesionales, zonas y modos de operación.


def test_034_business_get_for_any_role_and_put_admin_only(world):
    assert world.request("GET", "/api/business", CLIENT_TG).json()["name"] == "Salón Demo"
    body = world.request("GET", "/api/business", CLIENT_TG).json()
    body.pop("id")
    for who in (CLIENT_TG, RECEPTIONIST_TG, PRO_A_TG):
        assert world.request("PUT", "/api/business", who, json=body).status_code == 403
    assert world.request("PUT", "/api/business", ADMIN_ID, json=body).status_code == 200


def test_035_business_hours_validation(world):
    body = world.request("GET", "/api/business", ADMIN_ID).json()
    body.pop("id")
    body["hours"] = [{"weekday": 1, "start_time": "10:00:00", "end_time": "09:00:00"}]
    assert world.request("PUT", "/api/business", ADMIN_ID, json=body).status_code == 400
    body["hours"] = [
        {"weekday": 1, "start_time": "09:00:00", "end_time": "12:00:00"},
        {"weekday": 1, "start_time": "11:00:00", "end_time": "14:00:00"},
    ]
    r = world.request("PUT", "/api/business", ADMIN_ID, json=body)
    assert (r.status_code, r.json()["code"]) == (400, "overlapping_intervals")
    body["hours"] = [  # pausa de almuerzo: dos intervalos el mismo día
        {"weekday": 1, "start_time": "09:00:00", "end_time": "12:00:00"},
        {"weekday": 1, "start_time": "13:00:00", "end_time": "18:00:00"},
    ]
    assert world.request("PUT", "/api/business", ADMIN_ID, json=body).status_code == 200


def test_036_service_crud_and_visibility(world):
    sid = world.service_ids["S30"]
    r = world.request("PATCH", f"/api/services/{sid}", ADMIN_ID, json={"active": False})
    assert r.status_code == 200
    client_names = {s["name"] for s in world.request("GET", "/api/services", CLIENT_TG).json()}
    staff_names = {s["name"] for s in world.request("GET", "/api/services", RECEPTIONIST_TG).json()}
    assert "S30" not in client_names and "S30" in staff_names
    assert world.request("PATCH", f"/api/services/{sid}", RECEPTIONIST_TG, json={"active": True}).status_code == 403
    assert world.request("DELETE", f"/api/services/{sid}", ADMIN_ID).status_code == 405


def test_037_service_validation(world):
    base = {"name": "X", "price": "10", "duration_minutes": 30}
    for bad in ({"duration_minutes": 0}, {"price": "-1"}, {"name": "  "}):
        r = world.request("POST", "/api/services", ADMIN_ID, json={**base, **bad})
        assert r.status_code == 400, bad


def test_038_professionals_visibility_by_role(world):
    client_view = world.request("GET", "/api/professionals", CLIENT_TG).json()
    assert set(client_view[0]) == {"id", "name"}
    staff_view = world.request("GET", "/api/professionals", RECEPTIONIST_TG).json()
    assert "service_ids" in staff_view[0] and "telegram_user_id" not in staff_view[0]
    world.request("PATCH", f"/api/professionals/{world.pro_b}", ADMIN_ID, json={"active": False})
    assert [p["id"] for p in world.request("GET", "/api/professionals", CLIENT_TG).json()] == [world.pro_a]


def test_039_professional_requires_existing_services(world):
    r = world.request("POST", "/api/professionals", ADMIN_ID, json={"name": "Z", "service_ids": [9999]})
    assert (r.status_code, r.json()["code"]) == (400, "unknown_service")


def test_040_independent_mode_allows_single_active_professional(world):
    body = world.request("GET", "/api/business", ADMIN_ID).json()
    body.pop("id")
    body["operation_mode"] = "INDEPENDENT"
    r = world.request("PUT", "/api/business", ADMIN_ID, json=body)
    assert (r.status_code, r.json()["code"]) == (409, "invalid_mode_change")
    world.request("PATCH", f"/api/professionals/{world.pro_b}", ADMIN_ID, json={"active": False})
    assert world.request("PUT", "/api/business", ADMIN_ID, json=body).status_code == 200
    r = world.request("POST", "/api/professionals", ADMIN_ID, json={"name": "C", "service_ids": []})
    assert (r.status_code, r.json()["code"]) == (409, "independent_single_professional")
    r = world.request("PATCH", f"/api/professionals/{world.pro_b}", ADMIN_ID, json={"active": True})
    assert r.status_code == 409


def test_041_availability_write_permissions(world):
    own = f"/api/professionals/{world.pro_a}/availability"
    other = f"/api/professionals/{world.pro_b}/availability"
    payload = {"intervals": [{"weekday": 0, "start_time": "09:00:00", "end_time": "12:00:00"}]}
    assert world.request("PUT", own, PRO_A_TG, json=payload).status_code == 200
    assert world.request("PUT", other, PRO_A_TG, json=payload).status_code == 403
    assert world.request("PUT", own, RECEPTIONIST_TG, json=payload).status_code == 403
    assert world.request("GET", own, RECEPTIONIST_TG).status_code == 200
    assert world.request("GET", own, CLIENT_TG).status_code == 403
    assert world.request("GET", other, PRO_A_TG).status_code == 403
    bad = {"intervals": [{"weekday": 7, "start_time": "09:00:00", "end_time": "12:00:00"}]}
    assert world.request("PUT", own, ADMIN_ID, json=bad).status_code == 400


def test_042_zones_visibility_and_uniqueness(world):
    r = world.request("POST", "/api/zones", ADMIN_ID, json={"name": "centro", "travel_minutes": 10})
    assert (r.status_code, r.json()["code"]) == (409, "zone_name_taken")
    r = world.request("POST", "/api/zones", ADMIN_ID, json={"name": "Norte", "travel_minutes": 15, "active": False})
    assert r.status_code == 201
    assert len(world.request("GET", "/api/zones", ADMIN_ID).json()) == 2
    assert len(world.request("GET", "/api/zones", CLIENT_TG).json()) == 1
    assert world.request("POST", "/api/zones", RECEPTIONIST_TG, json={"name": "Q", "travel_minutes": 1}).status_code == 403
    assert world.request("POST", "/api/zones", ADMIN_ID, json={"name": "Neg", "travel_minutes": -1}).status_code == 400


def test_043_staff_roles_rules(world, db):
    url = "/api/staff/roles"
    assert world.request("POST", url, ADMIN_ID, json={"telegram_user_id": 900, "role": "ADMIN"}).status_code == 400
    r = world.request("POST", url, ADMIN_ID, json={"telegram_user_id": 900, "role": "PROFESSIONAL"})
    assert (r.status_code, r.json()["code"]) == (400, "professional_required")
    r = world.request(
        "POST", url, ADMIN_ID, json={"telegram_user_id": 900, "role": "PROFESSIONAL", "professional_id": world.pro_a}
    )
    assert (r.status_code, r.json()["code"]) == (409, "professional_already_linked")
    assert world.request("POST", url, RECEPTIONIST_TG, json={"telegram_user_id": 901, "role": "RECEPTIONIST"}).status_code == 403
    assert world.request("POST", url, ADMIN_ID, json={"telegram_user_id": 901, "role": "RECEPTIONIST"}).status_code == 201
    assert len(world.request("GET", url, ADMIN_ID).json()) == 4


def test_044_clients_endpoints_scope_and_notes(world):
    world.book(CLIENT_TG)
    clients = world.request("GET", "/api/clients", RECEPTIONIST_TG).json()
    assert len(clients) == 1
    cid = clients[0]["id"]
    assert world.request("GET", "/api/clients", CLIENT_TG).status_code == 403
    assert world.request("GET", f"/api/clients/{cid}", PRO_A_TG).status_code == 403
    r = world.request("PATCH", f"/api/clients/{cid}", RECEPTIONIST_TG, json={"notes": "alergia"})
    assert r.status_code == 200 and r.json()["notes"] == "alergia"
    assert world.request("PATCH", f"/api/clients/{cid}", RECEPTIONIST_TG, json={"notes": "x" * 501}).status_code == 400
    assert world.request("GET", "/api/clients/9999", RECEPTIONIST_TG).status_code == 404
