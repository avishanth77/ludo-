"""Password hashing (Argon2id), JWT tokens, and refresh token helpers."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.core.config import get_settings

_ph = PasswordHasher()


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def generate_refresh_token() -> tuple[str, str]:
    """Return (raw_token, sha256_hex_digest)."""
    raw = secrets.token_urlsafe(48)
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return raw, digest


def hash_refresh_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(
    *,
    subject_id: UUID,
    subject_type: str,  # "user" | "admin"
    roles: list[str] | None = None,
    permissions: list[str] | None = None,
) -> tuple[str, int]:
    """Issue a short-lived signed JWT. Returns (token, expires_in_seconds)."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_delta = timedelta(minutes=settings.access_token_expire_minutes)
    exp = now + expires_delta

    if subject_type == "admin":
        secret = settings.jwt_admin_secret_key
        issuer = settings.jwt_admin_issuer
        audience = settings.jwt_admin_audience
    else:
        secret = settings.jwt_player_secret_key
        issuer = settings.jwt_player_issuer
        audience = settings.jwt_player_audience

    payload: dict[str, Any] = {
        "sub": str(subject_id),
        "typ": subject_type,
        "iss": issuer,
        "aud": audience,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": str(uuid4()),
    }
    if roles is not None:
        payload["roles"] = roles
    if permissions is not None:
        payload["permissions"] = permissions

    token = jwt.encode(payload, secret, algorithm=settings.jwt_algorithm)
    return token, int(expires_delta.total_seconds())


def decode_access_token(token: str, *, expected_type: str) -> dict[str, Any]:
    """Verify signature, pinned algorithm, issuer, audience, and required claims."""
    settings = get_settings()
    if expected_type == "admin":
        secret = settings.jwt_admin_secret_key
        issuer = settings.jwt_admin_issuer
        audience = settings.jwt_admin_audience
    else:
        secret = settings.jwt_player_secret_key
        issuer = settings.jwt_player_issuer
        audience = settings.jwt_player_audience

    claims = jwt.decode(
        token,
        secret,
        algorithms=[settings.jwt_algorithm],
        issuer=issuer,
        audience=audience,
        options={"require": ["sub", "exp", "iat", "iss", "aud", "jti"]},
    )
    if claims.get("typ") != expected_type:
        raise jwt.InvalidTokenError("Token type mismatch")
    return claims


def generate_room_code() -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(6))


def roll_fair_dice() -> int:
    """Cryptographically secure random dice value (1-6)."""
    return secrets.randbelow(6) + 1
