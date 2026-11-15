from datetime import datetime, timedelta, timezone

import jwt

from app.config import Settings

ALGORITHM = "HS256"


class SessionTokenError(Exception):
    """Token de sesión ausente, inválido o caducado."""


def create_access_token(
    user_id: int, settings: Settings, now: datetime | None = None
) -> tuple[str, int]:
    issued = now or datetime.now(timezone.utc)
    ttl = timedelta(hours=settings.session_ttl_hours)
    payload = {"sub": str(user_id), "iat": issued, "exp": issued + ttl}
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=ALGORITHM)
    return token, int(ttl.total_seconds())


def decode_access_token(token: str, settings: Settings) -> int:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
        return int(payload["sub"])
    except (jwt.PyJWTError, ValueError) as exc:
        raise SessionTokenError("Sesión inválida o caducada") from exc
