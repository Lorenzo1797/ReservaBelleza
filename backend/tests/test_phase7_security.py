"""Fase 7 (seguridad): pruebas de regresión y verificación de controles SEC-001..007 (TEST-133 en adelante)."""

import json

import pytest
from fastapi.testclient import TestClient

from .conftest import ADMIN_ID
from .support import CLIENT2_TG, CLIENT_TG, PRO_A_TG, PRO_B_TG, RECEPTIONIST_TG, at, world  # noqa: F401
from .test_appointments_api import _patch

BIG = 10**30  # fuera del rango de enteros de PostgreSQL

OVERFLOW_CASES = [
    ("GET", f"/api/appointments/{BIG}", None),
    ("PATCH", f"/api/appointments/{BIG}", {"action": "CONFIRM"}),
    ("GET", f"/api/clients/{BIG}", None),
    ("PATCH", f"/api/clients/{BIG}", {"name": "X"}),
    ("PATCH", f"/api/staff/roles/{BIG}", {"active": False}),
    ("GET", f"/api/professionals/{BIG}/availability", None),
    ("GET", f"/api/appointments?client_id={BIG}", None),
    ("GET", f"/api/appointments?professional_id={BIG}", None),
    ("GET", f"/api/professionals?service_id={BIG}", None),
    ("POST", "/api/staff/roles", {"telegram_user_id": BIG, "role": "RECEPTIONIST"}),
    ("POST", "/api/professionals", {"name": "Z", "telegram_user_id": BIG}),
    ("POST", "/api/appointments", {"service_id": BIG, "professional_id": 1, "start_at": "2030-01-01T10:00:00-05:00", "modality": "IN_PLACE"}),
]


@pytest.mark.parametrize("method,url,payload", OVERFLOW_CASES)
def test_133_out_of_range_integers_are_rejected_without_server_error(world, method, url, payload):  # SEC-007
    probe = TestClient(world.http.app, raise_server_exceptions=False)
    r = probe.request(method, url, headers=world.h(ADMIN_ID), json=payload)
    assert r.status_code in (400, 404, 422), (method, url, r.status_code, r.text[:200])
    assert "code" in r.json()


def test_134_unexpected_errors_return_a_generic_body_without_internal_details(world, monkeypatch):  # SEC-007
    from app.api import catalog

    def boom(*_a, **_k):
        raise RuntimeError("C:\\secret\\path token=abc123 password=hunter2")

    monkeypatch.setattr(catalog.business_service, "require_business", boom)
    probe = TestClient(world.http.app, raise_server_exceptions=False)
    r = probe.get("/api/business", headers=world.h(CLIENT_TG))
    assert r.status_code == 500
    assert r.json() == {"code": "internal_error", "message": "Error interno del servidor"}
    for leaked in ("secret", "abc123", "hunter2", "Traceback", "RuntimeError"):
        assert leaked not in r.text


def test_135_cors_never_uses_wildcard_or_credentials(client):  # SEC-004 / transporte
    expected = {"http://localhost:5173": "http://localhost:5173", "http://evil.example": None}
    for origin, allowed in expected.items():
        r = client.options("/api/me", headers={"Origin": origin, "Access-Control-Request-Method": "GET"})
        assert r.headers.get("access-control-allow-origin") == allowed
        assert r.headers.get("access-control-allow-origin") != "*"
        assert "access-control-allow-credentials" not in r.headers


def test_136_internal_notes_are_not_visible_to_clients_or_professionals(world):  # SEC-006
    appt = world.book(CLIENT_TG, pro=world.pro_a).json()["id"]
    client_id = world.request("GET", f"/api/appointments/{appt}", ADMIN_ID).json()["client"]["id"]
    assert world.request("PATCH", f"/api/clients/{client_id}", RECEPTIONIST_TG, json={"notes": "NOTA-INTERNA-CLIENTE"}).status_code == 200
    assert _patch(world, RECEPTIONIST_TG, appt, action="CONFIRM", note="NOTA-INTERNA-HISTORIAL").status_code == 200
    urls = ["/api/me", "/api/appointments", f"/api/appointments/{appt}", "/api/professionals", "/api/services", "/api/business"]
    # El profesional asignado ve el historial de su cita (diseño), pero nunca las notas del cliente.
    for who in (CLIENT_TG, PRO_B_TG, PRO_A_TG):
        for url in urls:
            r = world.request("GET", url, who)
            assert r.status_code in (200, 403), (who, url, r.status_code)
            assert "NOTA-INTERNA-CLIENTE" not in r.text, (who, url)
            if who != PRO_A_TG:
                assert "NOTA-INTERNA-HISTORIAL" not in r.text, (who, url)
        assert world.request("GET", f"/api/clients/{client_id}", who).status_code == 403
    staff = world.request("GET", f"/api/clients/{client_id}", RECEPTIONIST_TG).json()
    assert staff["notes"] == "NOTA-INTERNA-CLIENTE"


def test_137_other_clients_cannot_reach_private_data_by_guessing_ids(world):  # SEC-003 / SEC-006
    appt = world.book(CLIENT_TG).json()["id"]
    client_id = world.request("GET", f"/api/appointments/{appt}", ADMIN_ID).json()["client"]["id"]
    assert world.request("GET", f"/api/appointments/{appt}", CLIENT2_TG).status_code == 403
    assert _patch(world, CLIENT2_TG, appt, action="CANCEL").status_code == 403
    assert world.request("GET", "/api/appointments", CLIENT2_TG, params={"client_id": client_id}).json() == []
    assert world.request("GET", f"/api/clients/{client_id}", CLIENT2_TG).status_code == 403
    assert world.request("GET", f"/api/appointments/{appt}", ADMIN_ID).json()["status"] == "PENDING"


def test_138_responses_never_contain_telegram_token_or_jwt_secret(world):  # SEC-004
    from app.config import get_settings

    s = get_settings()
    for who in (ADMIN_ID, CLIENT_TG):
        for url in ("/api/me", "/api/business", "/api/services", "/health"):
            text = world.http.get(url, headers=world.h(who)).text
            assert s.telegram_bot_token not in text and s.jwt_secret_key not in text
    assert json.dumps(world.http.get("/openapi.json").json()).find(s.jwt_secret_key) == -1
