from datetime import datetime, timedelta, timezone

import jwt
import pytest
from sqlalchemy import text

from app.auth.security import SessionTokenError, create_access_token, decode_access_token
from app.config import Settings, get_settings
from app.models import Business, Professional, Role, User
from app.models.people import BusinessRole

from .conftest import ADMIN_ID, sign_init_data


def _login(client, user_id=42, **kw):
    return client.post("/api/auth/telegram", json={"init_data": sign_init_data(user_id, **kw)})


def test_login_creates_client_session(client):
    r = _login(client, 42)
    assert r.status_code == 200
    body = r.json()
    assert body["user"]["role"] == "CLIENT"
    assert body["expires_in"] == 8 * 3600
    me = client.get("/api/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200 and me.json()["id"] == body["user"]["id"]


def test_login_is_idempotent(client, db):
    _login(client, 42)
    _login(client, 42)
    assert db.query(User).count() == 1


def test_admin_role_from_env_only(client):
    assert _login(client, ADMIN_ID).json()["user"]["role"] == "ADMIN"


def test_role_comes_from_db(client, db):
    biz = Business(name="Salón", category="belleza")
    db.add(biz)
    prof = Professional(name="Pro")
    user = User(telegram_user_id=500, display_name="Pro")
    db.add_all([prof, user])
    db.flush()
    db.add(BusinessRole(user_id=user.id, business_id=biz.id, role="PROFESSIONAL", professional_id=prof.id))
    db.commit()
    body = _login(client, 500).json()["user"]
    assert body["role"] == "PROFESSIONAL" and body["professional_id"] == prof.id


def test_client_cannot_self_assign_role(client):
    r = client.post(
        "/api/auth/telegram",
        json={"init_data": sign_init_data(42), "role": "ADMIN"},
    )
    assert r.json()["user"]["role"] == "CLIENT"


def test_invalid_signature_401(client):
    r = client.post("/api/auth/telegram", json={"init_data": sign_init_data(42).replace("Ana", "X")})
    assert r.status_code == 401 and r.json()["code"] == "invalid_init_data"


def test_expired_init_data_401(client):
    import time

    r = _login(client, 42, auth_date=int(time.time()) - 700)
    assert r.status_code == 401


def test_future_init_data_401(client):
    import time

    assert _login(client, 42, auth_date=int(time.time()) + 3600).status_code == 401


def test_missing_body_field_400(client):
    r = client.post("/api/auth/telegram", json={})
    assert r.status_code == 400 and r.json()["code"] == "invalid_input"


def test_no_bot_token_503(client, monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "")
    get_settings.cache_clear()
    r = _login(client, 42)
    assert r.status_code == 503 and r.json()["code"] == "telegram_not_configured"
    get_settings.cache_clear()


def test_me_requires_session(client):
    r = client.get("/api/me")
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "Bearer"
    assert r.json()["code"] == "not_authenticated"


def test_me_rejects_garbage_token(client):
    r = client.get("/api/me", headers={"Authorization": "Bearer abc"})
    assert r.status_code == 401 and r.json()["code"] == "invalid_session"


def test_me_rejects_expired_session(client):
    settings = get_settings()
    old = datetime.now(timezone.utc) - timedelta(hours=9)
    token, _ = create_access_token(1, settings, now=old)
    assert client.get("/api/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_me_rejects_token_for_deleted_user(client):
    token, _ = create_access_token(9999, get_settings())
    assert client.get("/api/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_me_rejects_token_signed_with_other_key(client):
    token = jwt.encode({"sub": "1", "exp": datetime.now(timezone.utc) + timedelta(hours=1)}, "x" * 40, "HS256")
    assert client.get("/api/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_token_rejects_alg_none_and_missing_claims():
    settings = get_settings()
    none_token = jwt.encode({"sub": "1"}, None, algorithm="none")
    no_exp = jwt.encode({"sub": "1"}, settings.jwt_secret_key, algorithm="HS256")
    for t in (none_token, no_exp):
        with pytest.raises(SessionTokenError):
            decode_access_token(t, settings)


def test_token_lifetime_is_8_hours():
    settings = get_settings()
    now = datetime.now(timezone.utc)
    token, ttl = create_access_token(5, settings, now=now)
    assert ttl == 28800
    claims = jwt.decode(token, settings.jwt_secret_key, algorithms=["HS256"], options={"verify_exp": False})
    assert claims["exp"] - claims["iat"] == 28800


def test_role_dependency_forbids(client):
    from fastapi import Depends

    from app.auth.dependencies import require_roles
    from app.main import create_app  # noqa: F401

    app = client.app

    @app.get("/_test/admin-only")
    def admin_only(ctx=Depends(require_roles(Role.ADMIN))):
        return {"role": ctx.role}

    client_token = _login(client, 42).json()["access_token"]
    admin_token = _login(client, ADMIN_ID).json()["access_token"]
    assert client.get("/_test/admin-only", headers={"Authorization": f"Bearer {client_token}"}).status_code == 403
    assert client.get("/_test/admin-only", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 200
    assert client.get("/_test/admin-only").status_code == 401


def test_settings_reject_short_jwt_secret_and_sqlite(monkeypatch):
    with pytest.raises(Exception):
        Settings(_env_file=None, database_url="postgresql+psycopg://u:p@h/db", jwt_secret_key="short")
    with pytest.raises(Exception):
        Settings(_env_file=None, database_url="sqlite:///x.db", jwt_secret_key="k" * 40)


def test_admin_ids_parsing():
    s = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://u:p@h/db",
        jwt_secret_key="k" * 40,
        telegram_admin_ids="1, 2,,3",
    )
    assert s.admin_ids == {1, 2, 3} or set(s.admin_ids) == {1, 2, 3}
    assert text  # noqa
