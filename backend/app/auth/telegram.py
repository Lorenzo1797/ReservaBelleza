import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import parse_qsl

MAX_INIT_DATA_LENGTH = 4096


class InitDataError(Exception):
    """`initData` inválido, incompleto, alterado o caducado."""


@dataclass(frozen=True)
class TelegramIdentity:
    telegram_user_id: int
    display_name: str
    auth_date: datetime
    allows_write_to_pm: bool = False

def _secret_key(bot_token: str) -> bytes:
    return hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()


def compute_hash(fields: dict[str, str], bot_token: str) -> str:
    check_string = "\n".join(f"{k}={fields[k]}" for k in sorted(fields) if k != "hash")
    return hmac.new(_secret_key(bot_token), check_string.encode(), hashlib.sha256).hexdigest()


def validate_init_data(
    raw: str,
    bot_token: str,
    *,
    max_age_seconds: int,
    future_skew_seconds: int,
    now: datetime | None = None,
) -> TelegramIdentity:
    """Verifica la firma y la antigüedad de `initData` y devuelve la identidad verificada."""
    if not raw or len(raw) > MAX_INIT_DATA_LENGTH:
        raise InitDataError("initData ausente o demasiado largo")
    try:
        pairs = parse_qsl(raw, keep_blank_values=True, strict_parsing=True)
    except ValueError as exc:
        raise InitDataError("initData malformado") from exc
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise InitDataError("initData con campos duplicados")

    received_hash = fields.get("hash")
    if not received_hash or "auth_date" not in fields or "user" not in fields:
        raise InitDataError("initData incompleto")
    if not hmac.compare_digest(received_hash, compute_hash(fields, bot_token)):
        raise InitDataError("Firma inválida")

    try:
        auth_date = datetime.fromtimestamp(int(fields["auth_date"]), tz=timezone.utc)
    except (ValueError, OverflowError, OSError) as exc:
        raise InitDataError("auth_date inválido") from exc
    current = now or datetime.now(timezone.utc)
    age = (current - auth_date).total_seconds()
    if age > max_age_seconds:
        raise InitDataError("initData caducado")
    if age < -future_skew_seconds:
        raise InitDataError("auth_date en el futuro")

    try:
        user = json.loads(fields["user"])
        user_id = user["id"]
    except (ValueError, KeyError, TypeError) as exc:
        raise InitDataError("Usuario inválido") from exc
    if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
        raise InitDataError("Usuario inválido")

    names = [str(user.get("first_name") or "").strip(), str(user.get("last_name") or "").strip()]
    display_name = " ".join(n for n in names if n) or str(user.get("username") or user_id)
    return TelegramIdentity(
        user_id, display_name[:160], auth_date, user.get("allows_write_to_pm") is True
    )
