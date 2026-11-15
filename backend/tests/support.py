"""Utilidades y escenario base para las pruebas de la Fase 4 (datos ficticios)."""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import pytest

from app.timeutil import TZ, now_utc

from .conftest import ADMIN_ID, sign_init_data

RECEPTIONIST_TG = 222
PRO_A_TG = 333
PRO_B_TG = 444
CLIENT_TG = 555
CLIENT2_TG = 666


def day_plus(days: int) -> date:
    return datetime.now(TZ).date() + timedelta(days=days)


def at(days: int, hour: int, minute: int = 0) -> str:
    """ISO de una hora local de Bogotá, `days` días a partir de hoy."""
    moment = datetime.combine(day_plus(days), datetime.min.time(), tzinfo=TZ).replace(hour=hour, minute=minute)
    return moment.isoformat()


def week(start: str = "08:00:00", end: str = "20:00:00") -> list[dict]:
    return [{"weekday": d, "start_time": start, "end_time": end} for d in range(7)]


@dataclass
class World:
    http: object
    tokens: dict[int, str] = field(default_factory=dict)
    service_ids: dict[str, int] = field(default_factory=dict)
    pro_a: int = 0
    pro_b: int = 0
    zone_id: int = 0

    def h(self, telegram_id: int) -> dict:
        return {"Authorization": f"Bearer {self.tokens[telegram_id]}"}

    def login(self, telegram_id: int) -> None:
        r = self.http.post("/api/auth/telegram", json={"init_data": sign_init_data(telegram_id)})
        assert r.status_code == 200, r.text
        self.tokens[telegram_id] = r.json()["access_token"]

    def request(self, method: str, url: str, who: int, **kwargs):
        return self.http.request(method, url, headers=self.h(who), **kwargs)

    def book(self, who: int, service: str = "S60", start: str | None = None, pro: int | None = None, **extra):
        body = {
            "service_id": self.service_ids[service],
            "professional_id": pro if pro is not None else self.pro_a,
            "start_at": start or at(2, 10),
            "modality": "IN_PLACE",
            **extra,
        }
        return self.request("POST", "/api/appointments", who, json=body)


@pytest.fixture
def world(client) -> World:
    w = World(http=client)
    w.login(ADMIN_ID)
    a = ADMIN_ID
    r = w.request(
        "PUT",
        "/api/business",
        a,
        json={
            "name": "Salón Demo",
            "category": "Belleza",
            "operation_mode": "MULTI_PROFESSIONAL",
            "home_service_enabled": True,
            "hours": week(),
        },
    )
    assert r.status_code == 200, r.text
    for name, minutes, home in (("S30", 30, False), ("S45", 45, False), ("S60", 60, True), ("S90", 90, False)):
        r = w.request(
            "POST",
            "/api/services",
            a,
            json={"name": name, "price": "50000", "duration_minutes": minutes, "home_service_enabled": home},
        )
        assert r.status_code == 201, r.text
        w.service_ids[name] = r.json()["id"]
    for attr, name in (("pro_a", "Profesional A"), ("pro_b", "Profesional B")):
        r = w.request(
            "POST", "/api/professionals", a, json={"name": name, "service_ids": list(w.service_ids.values())}
        )
        assert r.status_code == 201, r.text
        setattr(w, attr, r.json()["id"])
        r = w.request(
            "PUT", f"/api/professionals/{r.json()['id']}/availability", a, json={"intervals": week()}
        )
        assert r.status_code == 200, r.text
    r = w.request("POST", "/api/zones", a, json={"name": "Centro", "travel_minutes": 30})
    assert r.status_code == 201, r.text
    w.zone_id = r.json()["id"]
    for tg, role, pro in (
        (RECEPTIONIST_TG, "RECEPTIONIST", None),
        (PRO_A_TG, "PROFESSIONAL", w.pro_a),
        (PRO_B_TG, "PROFESSIONAL", w.pro_b),
    ):
        r = w.request(
            "POST", "/api/staff/roles", a, json={"telegram_user_id": tg, "role": role, "professional_id": pro}
        )
        assert r.status_code == 201, r.text
    for tg in (RECEPTIONIST_TG, PRO_A_TG, PRO_B_TG, CLIENT_TG, CLIENT2_TG):
        w.login(tg)
    return w


__all__ = ["World", "world", "at", "day_plus", "week", "now_utc"]
