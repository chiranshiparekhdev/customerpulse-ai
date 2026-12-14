import uuid
from datetime import UTC, datetime, timedelta

import jwt

from app.core import security
from app.core.config import get_settings


def test_password_is_hashed_with_argon2_and_verifies() -> None:
    hashed = security.hash_password("s3cret-password")
    assert hashed != "s3cret-password"
    assert hashed.startswith("$argon2id$")
    assert security.verify_password("s3cret-password", hashed)
    assert not security.verify_password("wrong", hashed)


def test_hashes_are_salted() -> None:
    assert security.hash_password("same") != security.hash_password("same")


def test_verify_rejects_garbage_hash() -> None:
    assert security.verify_password("x", "not-a-hash") is False


def test_token_round_trip() -> None:
    user_id = uuid.uuid4()
    token, expires_in = security.create_access_token(user_id)
    assert expires_in == get_settings().access_token_expire_minutes * 60
    assert security.decode_access_token(token) == user_id


def test_expired_token_rejected() -> None:
    settings = get_settings()
    past = datetime.now(UTC) - timedelta(minutes=5)
    token = jwt.encode(
        {"sub": str(uuid.uuid4()), "iat": past, "exp": past + timedelta(minutes=1)},
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    assert security.decode_access_token(token) is None


def test_wrong_signature_rejected() -> None:
    token = jwt.encode(
        {"sub": str(uuid.uuid4()), "exp": datetime.now(UTC) + timedelta(minutes=5)},
        "a-different-secret-that-is-also-long-enough-123456",
        algorithm="HS256",
    )
    assert security.decode_access_token(token) is None


def test_unsigned_alg_none_token_rejected() -> None:
    token = jwt.encode(
        {"sub": str(uuid.uuid4()), "exp": datetime.now(UTC) + timedelta(minutes=5)},
        key=None,
        algorithm="none",
    )
    assert security.decode_access_token(token) is None


def test_token_without_exp_or_with_bad_sub_rejected() -> None:
    settings = get_settings()
    no_exp = jwt.encode({"sub": str(uuid.uuid4())}, settings.jwt_secret_key, algorithm="HS256")
    bad_sub = jwt.encode(
        {"sub": "not-a-uuid", "exp": datetime.now(UTC) + timedelta(minutes=5)},
        settings.jwt_secret_key,
        algorithm="HS256",
    )
    assert security.decode_access_token(no_exp) is None
    assert security.decode_access_token(bad_sub) is None
    assert security.decode_access_token("garbage") is None
