import json
import time
from urllib.parse import urlencode

import pytest

from app.auth.telegram import InitDataError, compute_hash, validate_init_data

from .conftest import BOT_TOKEN, sign_init_data

KW = dict(max_age_seconds=600, future_skew_seconds=60)


def validate(raw, token=BOT_TOKEN):
    return validate_init_data(raw, token, **KW)


def test_valid_init_data_returns_identity():
    ident = validate(sign_init_data(42, first_name="Ana"))
    assert ident.telegram_user_id == 42
    assert ident.display_name == "Ana"


def test_known_vector_matches_telegram_algorithm():
    # Cálculo independiente del algoritmo documentado por Telegram.
    import hashlib
    import hmac

    fields = {"auth_date": str(int(time.time())), "user": json.dumps({"id": 7, "first_name": "Z"})}
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    check = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
    fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    assert validate(urlencode(fields)).telegram_user_id == 7


def test_tampered_payload_rejected():
    raw = sign_init_data(42).replace("Ana", "Eva")
    with pytest.raises(InitDataError):
        validate(raw)


def test_wrong_token_rejected():
    with pytest.raises(InitDataError):
        validate(sign_init_data(42, token="999:OTHER"))


def test_missing_hash_rejected():
    raw = sign_init_data(42)
    raw = "&".join(p for p in raw.split("&") if not p.startswith("hash="))
    with pytest.raises(InitDataError):
        validate(raw)


def test_expired_after_10_minutes_rejected():
    with pytest.raises(InitDataError, match="caducado"):
        validate(sign_init_data(42, auth_date=int(time.time()) - 601))


def test_within_10_minutes_accepted():
    validate(sign_init_data(42, auth_date=int(time.time()) - 590))


def test_future_auth_date_rejected():
    with pytest.raises(InitDataError, match="futuro"):
        validate(sign_init_data(42, auth_date=int(time.time()) + 3600))


def test_duplicate_keys_rejected():
    raw = sign_init_data(42) + "&auth_date=1"
    with pytest.raises(InitDataError):
        validate(raw)


@pytest.mark.parametrize("raw", ["", "no-es-querystring", "a" * 5000])
def test_garbage_rejected(raw):
    with pytest.raises(InitDataError):
        validate(raw)


@pytest.mark.parametrize("bad_user", ['{"id": -1}', '{"id": "5"}', '{"id": true}', "no-json", "[]"])
def test_invalid_user_rejected(bad_user):
    fields = {"auth_date": str(int(time.time())), "user": bad_user}
    fields["hash"] = compute_hash(fields, BOT_TOKEN)
    with pytest.raises(InitDataError):
        validate(urlencode(fields))
