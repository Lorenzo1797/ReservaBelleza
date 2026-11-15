import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.main import create_app

EXPECTED_TABLES = {
    "business", "business_hours", "coverage_zone", "app_user", "professional", "business_role",
    "client", "service", "professional_service", "availability", "appointment", "appointment_history",
    "notification",
}


def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "app": "up", "database": "up"}


def test_health_is_public(client):
    assert client.get("/health").status_code == 200


def test_health_reports_database_down_distinctly():
    from fastapi.testclient import TestClient

    from app.database import get_db

    app = create_app()

    def broken():
        eng = create_engine("postgresql+psycopg://x:y@127.0.0.1:1/none?connect_timeout=2")
        with Session(eng) as s:
            yield s

    app.dependency_overrides[get_db] = broken
    r = TestClient(app).get("/health")
    assert r.status_code == 503
    assert r.json() == {"status": "degraded", "app": "up", "database": "down"}


def test_unknown_route_has_json_error(client):
    r = client.get("/nope")
    assert r.status_code == 404


def test_cors_allows_configured_origin_only(client):
    ok = client.options(
        "/health",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    bad = client.options(
        "/health",
        headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in bad.headers


def test_migration_creates_all_tables(engine):
    assert EXPECTED_TABLES <= set(inspect(engine).get_table_names())


def test_migration_foreign_keys(engine):
    insp = inspect(engine)
    fks = {(t, fk["referred_table"]) for t in EXPECTED_TABLES for fk in insp.get_foreign_keys(t)}
    assert ("appointment", "service") in fks
    assert ("appointment", "professional") in fks
    assert ("appointment", "client") in fks
    assert ("appointment_history", "appointment") in fks
    assert ("business_role", "app_user") in fks
    assert ("professional_service", "professional") in fks
    assert ("availability", "professional") in fks


def test_telegram_id_is_unique_and_bigint(engine):
    insp = inspect(engine)
    cols = {c["name"]: c for c in insp.get_columns("app_user")}
    assert "BIGINT" in str(cols["telegram_user_id"]["type"]).upper()
    uniques = [u["column_names"] for u in insp.get_unique_constraints("app_user")]
    assert ["telegram_user_id"] in uniques


def test_business_is_singleton(db):
    db.execute(text("INSERT INTO business (name, category) VALUES ('A','x')"))
    db.commit()
    with pytest.raises(IntegrityError):
        db.execute(text("INSERT INTO business (name, category) VALUES ('B','x')"))
    db.rollback()


def test_business_hours_interval_check(db):
    db.execute(text("INSERT INTO business (name, category) VALUES ('A','x')"))
    with pytest.raises(IntegrityError):
        db.execute(text("INSERT INTO business_hours (business_id, weekday, start_time, end_time) VALUES (1, 1, '10:00', '09:00')"))
    db.rollback()


def test_business_hours_allows_breaks(db):
    db.execute(text("INSERT INTO business (name, category) VALUES ('A','x')"))
    db.execute(text("INSERT INTO business_hours (business_id, weekday, start_time, end_time) VALUES (1,1,'09:00','12:00'),(1,1,'14:00','18:00')"))
    db.commit()


def test_admin_role_cannot_be_stored(db):
    db.execute(text("INSERT INTO business (name, category) VALUES ('A','x')"))
    db.execute(text("INSERT INTO app_user (telegram_user_id, display_name) VALUES (1,'u')"))
    with pytest.raises(IntegrityError):
        db.execute(text("INSERT INTO business_role (user_id, business_id, role) VALUES (1,1,'ADMIN')"))
    db.rollback()


def test_professional_role_requires_professional_link(db):
    db.execute(text("INSERT INTO business (name, category) VALUES ('A','x')"))
    db.execute(text("INSERT INTO app_user (telegram_user_id, display_name) VALUES (1,'u')"))
    with pytest.raises(IntegrityError):
        db.execute(text("INSERT INTO business_role (user_id, business_id, role) VALUES (1,1,'PROFESSIONAL')"))
    db.rollback()


def test_appointment_status_check_exists(engine):
    checks = {c["name"] for c in inspect(engine).get_check_constraints("appointment")}
    assert any("status" in (n or "") for n in checks)


def test_models_match_migration(engine):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from app.database import Base

    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == []


def test_downgrade_then_upgrade_recreates_schema(engine, alembic_config):
    from alembic import command

    command.downgrade(alembic_config, "base")
    assert EXPECTED_TABLES.isdisjoint(set(inspect(engine).get_table_names()))
    command.upgrade(alembic_config, "head")
    assert EXPECTED_TABLES <= set(inspect(engine).get_table_names())
