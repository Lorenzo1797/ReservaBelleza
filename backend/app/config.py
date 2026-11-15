from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    database_url: str
    jwt_secret_key: str = Field(min_length=32)
    telegram_bot_token: str = ""
    telegram_admin_ids: str = ""
    mini_app_url: str = ""
    app_timezone: str = "America/Bogota"
    cors_origins: str = "http://localhost:5173"

    session_ttl_hours: int = 8
    init_data_max_age_seconds: int = 600
    init_data_future_skew_seconds: int = 60

    notifications_enabled: bool = True
    notification_poll_seconds: int = 5
    reminder_scan_seconds: int = 300
    enable_api_docs: bool = True

    @field_validator("database_url")
    @classmethod
    def _postgres_only(cls, value: str) -> str:
        if not value.startswith("postgresql"):
            raise ValueError("DATABASE_URL debe apuntar a PostgreSQL")
        return value

    @property
    def admin_ids(self) -> frozenset[int]:
        ids = set()
        for raw in self.telegram_admin_ids.split(","):
            raw = raw.strip()
            if raw:
                if not raw.isdigit():
                    raise ValueError("TELEGRAM_ADMIN_IDS debe contener IDs numéricos")
                ids.add(int(raw))
        return frozenset(ids)

    @property
    def allowed_origins(self) -> list[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        if self.mini_app_url:
            parsed = urlparse(self.mini_app_url)
            if parsed.scheme and parsed.netloc:
                origins.append(f"{parsed.scheme}://{parsed.netloc}")
        return sorted(set(origins))


@lru_cache
def get_settings() -> Settings:
    return Settings()
