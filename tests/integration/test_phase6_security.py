"""Phase 6 security verification suite (OWASP API controls, JWT hardening, rate limiting)."""

from __future__ import annotations

import base64
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.rate_limit import rate_limiter
from app.infrastructure.db.base import Base
from app.infrastructure.db.models import AuditLog
from app.infrastructure.db.session import get_db_session
from app.main import create_app


@pytest_asyncio.fixture
async def sec_env(tmp_path: Path):
    rate_limiter.reset()
    db_file = tmp_path / "phase6_sec.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    app = create_app()

    async def override_get_db():
        async with session_factory() as s:
            yield s

    app.dependency_overrides[get_db_session] = override_get_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client, session_factory

    app.dependency_overrides.clear()
    await engine.dispose()
    rate_limiter.reset()


@pytest.mark.asyncio
async def test_security_headers_present(sec_env) -> None:
    client, _ = sec_env
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert resp.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert resp.headers.get("X-Request-ID")


@pytest.mark.asyncio
async def test_mass_assignment_extra_fields_rejected(sec_env) -> None:
    client, _ = sec_env
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "username": "evil_user",
            "email": "evil@example.com",
            "password": "StrongPassword123!",
            "is_superadmin": True,
        },
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_alg_none_and_expired_jwt_rejected(sec_env) -> None:
    client, _ = sec_env
    settings = get_settings()

    # Unsigned alg=none JWT forgery attempt
    header = base64.urlsafe_b64encode(json.dumps({"alg": "none", "typ": "JWT"}).encode()).rstrip(b"=").decode()
    payload = base64.urlsafe_b64encode(
        json.dumps({"sub": "00000000-0000-0000-0000-000000000001", "typ": "user"}).encode()
    ).rstrip(b"=").decode()
    forged = f"{header}.{payload}."
    r_none = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {forged}"})
    assert r_none.status_code == 401

    # Expired JWT
    now = datetime.now(timezone.utc)
    expired_tok = jwt.encode(
        {
            "sub": "00000000-0000-0000-0000-000000000001",
            "typ": "user",
            "iss": settings.jwt_player_issuer,
            "aud": settings.jwt_player_audience,
            "iat": int((now - timedelta(hours=2)).timestamp()),
            "exp": int((now - timedelta(hours=1)).timestamp()),
            "jti": "expired-jti",
        },
        settings.jwt_player_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    r_exp = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {expired_tok}"})
    assert r_exp.status_code == 401


@pytest.mark.asyncio
async def test_login_rate_limiting_and_no_secret_in_audit_logs(sec_env) -> None:
    client, session_factory = sec_env
    secret_pw = "NeverLogThisPassword999!"
    got_429 = False
    for _ in range(12):
        resp = await client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": secret_pw},
        )
        if resp.status_code == 429:
            got_429 = True
            assert "Retry-After" in resp.headers
            assert resp.headers["RateLimit-Remaining"] == "0"
            break
    assert got_429 is True

    # Ensure audit logs never leaked password plaintext
    async with session_factory() as db:
        logs = (await db.execute(select(AuditLog))).scalars().all()
        assert len(logs) >= 1
        for log in logs:
            assert secret_pw not in json.dumps(log.payload)


@pytest.mark.asyncio
async def test_cross_room_access_denied(sec_env) -> None:
    client, _ = sec_env
    p1 = (
        await client.post(
            "/api/v1/auth/register",
            json={"username": "room_a_p1", "email": "ra1@example.com", "password": "Password123!"},
        )
    ).json()
    p2 = (
        await client.post(
            "/api/v1/auth/register",
            json={"username": "room_a_p2", "email": "ra2@example.com", "password": "Password123!"},
        )
    ).json()
    outsider = (
        await client.post(
            "/api/v1/auth/register",
            json={"username": "outsider_x", "email": "out@example.com", "password": "Password123!"},
        )
    ).json()

    room = (
        await client.post(
            "/api/v1/rooms",
            json={"name": "Private Match", "mode": "private_fair", "max_players": 2},
            headers={"Authorization": f"Bearer {p1['access_token']}"},
        )
    ).json()
    await client.post(
        f"/api/v1/rooms/{room['room_code']}/join",
        json={},
        headers={"Authorization": f"Bearer {p2['access_token']}"},
    )
    started = (
        await client.post(
            f"/api/v1/rooms/{room['room_code']}/start",
            headers={"Authorization": f"Bearer {p1['access_token']}"},
        )
    ).json()

    # Outsider cannot read game state of a room they are not in
    intrude = await client.get(
        f"/api/v1/games/{started['session_id']}/state",
        headers={"Authorization": f"Bearer {outsider['access_token']}"},
    )
    assert intrude.status_code == 403
