"""Password hashing (Argon2id) and JWT helpers."""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import settings

# Argon2id is the default variant; parameters match OWASP's 2024 guidance.
password_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4)

ALGORITHM = "HS256"


def hash_password(raw: str) -> str:
    return password_hasher.hash(raw)


def verify_password(raw: str, hashed: str) -> tuple[bool, bool]:
    """Return ``(is_valid, needs_rehash)``."""
    try:
        password_hasher.verify(hashed, raw)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, False
    return True, password_hasher.check_needs_rehash(hashed)


def _encode(payload: dict[str, Any], expires: timedelta) -> str:
    now = datetime.now(timezone.utc)
    body = {
        **payload,
        "iat": int(now.timestamp()),
        "exp": int((now + expires).timestamp()),
    }
    return jwt.encode(body, settings.secret_key, algorithm=ALGORITHM)


def create_access_token(user_id: int, username: str) -> tuple[str, int]:
    ttl = timedelta(minutes=settings.access_token_minutes)
    token = _encode(
        {"sub": str(user_id), "username": username, "type": "access"},
        ttl,
    )
    return token, int(ttl.total_seconds())


def create_refresh_token(user_id: int) -> tuple[str, str, datetime]:
    """Return ``(token, jti, expires_at)``."""
    jti = uuid.uuid4().hex
    ttl = timedelta(days=settings.refresh_token_days)
    token = _encode({"sub": str(user_id), "type": "refresh", "jti": jti}, ttl)
    return token, jti, datetime.now(timezone.utc) + ttl


def decode_token(token: str, expected_type: str) -> dict[str, Any] | None:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None
    if payload.get("type") != expected_type:
        return None
    return payload


def new_csrf_token() -> str:
    return secrets.token_urlsafe(24)
