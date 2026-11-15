import os
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_ENV = dotenv_values(BACKEND_DIR.parent / ".env")

BOT_TOKEN = "123456:TEST-ONLY-NOT-A-REAL-TOKEN"
ADMIN_ID = 111
TEST_DB = "reservabelleza_test"


def _test_database_url() -> str:
    base = os.environ.get("DATABASE_URL") or ROOT_ENV.get("DATABASE_URL")
    if not base:
        pytest.exit("DATABASE_URL no configurado (.env); levante Postgres con docker compose", 2)
    return make_url(base).set(database=TEST_DB).render_as_string(hide_password=False)


TEST_DATABASE_URL = _test_database_url()
os.environ.update(
    DATABASE_URL=TEST_DATABASE_URL,
    JWT_SECRET_KEY="test-secret-key-with-more-than-32-characters",
    TELEGRAM_BOT_TOKEN=BOT_TOKEN,
    TELEGRAM_ADMIN_IDS=str(ADMIN_ID),
    MINI_APP_URL="",
)

from app.auth.telegram import compute_hash  # noqa: E402
from app.main import create_app  # noqa: E402


def _ensure_test_database() -> None:
    url = make_url(TEST_DATABASE_URL)
    admin = url.set(database="postgres", drivername="postgresql").render_as_string(
        hide_password=False
    )
    with psycopg.connect(admin, autocommit=True, connect_timeout=10) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (TEST_DB,)).fetchone()
        if not exists:
            conn.execute(f'CREATE DATABASE "{TEST_DB}"')


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    return cfg


@pytest.fixture(scope="session")
def engine(alembic_config):
    _ensure_test_database()
    eng = create_engine(TEST_DATABASE_URL)
    with eng.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    command.upgrade(alembic_config, "head")
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine):
    """Sesión limpia: vacía todas las tablas antes de cada prueba."""
    with engine.begin() as conn:
        names = conn.execute(
            text("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename <> 'alembic_version'")
        ).scalars().all()
        if names:
            conn.execute(text("TRUNCATE " + ", ".join(f'"{n}"' for n in names) + " RESTART IDENTITY CASCADE"))
    from sqlalchemy.orm import Session

    with Session(engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture
def client(db):
    from fastapi.testclient import TestClient

    from app.config import get_settings
    from app.database import get_db

    get_settings.cache_clear()
    app = create_app()

    def override():
        yield db

    app.dependency_overrides[get_db] = override
    with TestClient(app) as c:
        yield c


def sign_init_data(
    user_id: int = 42,
    *,
    auth_date: int | None = None,
    token: str = BOT_TOKEN,
    first_name: str = "Ana",
    extra: dict[str, str] | None = None,
) -> str:
    """Genera `initData` firmado como Telegram; solo para pruebas."""
    import json

    fields = {
        "auth_date": str(auth_date if auth_date is not None else int(time.time())),
        "query_id": "AAH-test",
        "user": json.dumps({"id": user_id, "first_name": first_name}, separators=(",", ":")),
    }
    fields.update(extra or {})
    fields["hash"] = compute_hash(fields, token)
    return urlencode(fields)


def now_ts() -> int:
    return int(datetime.now(timezone.utc).timestamp())
