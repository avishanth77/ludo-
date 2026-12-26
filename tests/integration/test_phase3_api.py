from pathlib import Path
from uuid import UUID

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.security import hash_password
from app.infrastructure.db.base import Base
from app.infrastructure.db.models import (
    AdminUser,
    AdminUserRole,
    AuditLog,
    Permission,
    Role,
    RolePermission,
)
from app.infrastructure.db.session import get_db_session
from app.main import create_app


@pytest_asyncio.fixture
async def api_env(tmp_path: Path):
    db_file = tmp_path / "phase3_test.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    # Seed permissions, roles, super_admin, and read-only auditor
    async with session_factory() as db:
        perms = {}
        for code in (
            "dashboard:read",
            "players:read",
            "players:manage",
            "rooms:read",
            "rooms:manage",
            "dice_control:read",
            "dice_control:write",
            "logs:dice:read",
            "logs:audit:read",
            "settings:manage",
        ):
            p = Permission(code=code, description=code)
            db.add(p)
            await db.flush()
            perms[code] = p

        super_role = Role(name="super_admin", description="Super")
        auditor_role = Role(name="auditor", description="Auditor")
        db.add_all([super_role, auditor_role])
        await db.flush()

        for p in perms.values():
            db.add(RolePermission(role_id=super_role.id, permission_id=p.id))
        for code in ("dashboard:read", "rooms:read", "dice_control:read", "logs:dice:read", "logs:audit:read"):
            db.add(RolePermission(role_id=auditor_role.id, permission_id=perms[code].id))

        super_admin = AdminUser(
            username="admin_op",
            email="admin@example.com",
            password_hash=hash_password("StrongAdminPass123!"),
            full_name="Test Admin",
            is_active=True,
            is_superadmin=True,
        )
        auditor = AdminUser(
            username="auditor_ro",
            email="auditor@example.com",
            password_hash=hash_password("AuditorPass123!"),
            full_name="Test Auditor",
            is_active=True,
            is_superadmin=False,
        )
        db.add_all([super_admin, auditor])
        await db.flush()
        db.add(AdminUserRole(admin_user_id=super_admin.id, role_id=super_role.id))
        db.add(AdminUserRole(admin_user_id=auditor.id, role_id=auditor_role.id))
        await db.commit()

    app = create_app()

    async def override_get_db():
        async with session_factory() as s:
            yield s

    app.dependency_overrides[get_db_session] = override_get_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client, session_factory

    app.dependency_overrides.clear()
    await engine.dispose()


@pytest.mark.asyncio
async def test_player_auth_and_refresh_reuse_detection(api_env) -> None:
    client, _ = api_env

    # Register
    reg = await client.post(
        "/api/v1/auth/register",
        json={"username": "alice_1", "email": "alice@example.com", "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    tokens1 = reg.json()

    # Wrong password returns 401
    bad = await client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword!"},
    )
    assert bad.status_code == 401

    # Refresh rotation succeeds
    ref = await client.post("/api/v1/auth/refresh", json={"refresh_token": tokens1["refresh_token"]})
    assert ref.status_code == 200
    tokens2 = ref.json()
    assert tokens2["refresh_token"] != tokens1["refresh_token"]

    # Replaying old refresh token revokes family
    replay = await client.post("/api/v1/auth/refresh", json={"refresh_token": tokens1["refresh_token"]})
    assert replay.status_code == 401

    revoked_new = await client.post("/api/v1/auth/refresh", json={"refresh_token": tokens2["refresh_token"]})
    assert revoked_new.status_code == 401


@pytest.mark.asyncio
async def test_fair_play_protection_and_rbac(api_env) -> None:
    client, _ = api_env

    p1 = (
        await client.post(
            "/api/v1/auth/register",
            json={"username": "fair_p1", "email": "p1@example.com", "password": "Password123!"},
        )
    ).json()
    p2 = (
        await client.post(
            "/api/v1/auth/register",
            json={"username": "fair_p2", "email": "p2@example.com", "password": "Password123!"},
        )
    ).json()
    admin_tok = (
        await client.post(
            "/api/v1/admin/auth/login",
            json={"email": "admin@example.com", "password": "StrongAdminPass123!"},
        )
    ).json()["access_token"]
    auditor_tok = (
        await client.post(
            "/api/v1/admin/auth/login",
            json={"email": "auditor@example.com", "password": "AuditorPass123!"},
        )
    ).json()["access_token"]

    # Player token must be rejected on admin endpoint
    player_on_admin = await client.get(
        "/api/v1/admin/dashboard/stats",
        headers={"Authorization": f"Bearer {p1['access_token']}"},
    )
    assert player_on_admin.status_code == 401

    # Create Fair Play room
    room = (
        await client.post(
            "/api/v1/rooms",
            json={"name": "Fair Arena", "mode": "online_fair", "max_players": 2},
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
    p1_seat_id = started["players"][0]["id"]

    # Admin CANNOT enable control in Fair Play room
    toggle_fair = await client.post(
        f"/api/v1/admin/rooms/{room['id']}/control",
        json={"enabled": True},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert toggle_fair.status_code == 403

    # Admin CANNOT queue dice command in Fair Play room
    cmd_fair = await client.post(
        f"/api/v1/admin/rooms/{room['id']}/dice-commands",
        json={"target_player_id": p1_seat_id, "value": 6},
        headers={"Authorization": f"Bearer {admin_tok}", "Idempotency-Key": "fair-cmd-1234"},
    )
    assert cmd_fair.status_code == 403

    # Auditor CANNOT create controlled rooms (RBAC 403)
    auditor_create = await client.post(
        "/api/v1/admin/rooms",
        json={"name": "Blocked Room", "max_players": 2},
        headers={"Authorization": f"Bearer {auditor_tok}"},
    )
    assert auditor_create.status_code == 403


@pytest.mark.asyncio
async def test_remote_dice_control_single_use_sequence_cancel_and_fallback(api_env) -> None:
    client, session_factory = api_env

    p1 = (
        await client.post(
            "/api/v1/auth/register",
            json={"username": "ctrl_p1", "email": "cp1@example.com", "password": "Password123!"},
        )
    ).json()
    p2 = (
        await client.post(
            "/api/v1/auth/register",
            json={"username": "ctrl_p2", "email": "cp2@example.com", "password": "Password123!"},
        )
    ).json()
    admin_tok = (
        await client.post(
            "/api/v1/admin/auth/login",
            json={"email": "admin@example.com", "password": "StrongAdminPass123!"},
        )
    ).json()["access_token"]
    admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

    # Create controlled room via admin
    room = (
        await client.post(
            "/api/v1/admin/rooms",
            json={"name": "QA Controlled Room", "max_players": 2, "remote_control_enabled": True},
            headers=admin_hdr,
        )
    ).json()

    # Players join & start
    await client.post(
        f"/api/v1/rooms/{room['room_code']}/join",
        json={},
        headers={"Authorization": f"Bearer {p1['access_token']}"},
    )
    await client.post(
        f"/api/v1/rooms/{room['room_code']}/join",
        json={},
        headers={"Authorization": f"Bearer {p2['access_token']}"},
    )
    # Assign p1 as host so p1 can start (admin-created rooms have no host_user_id by default)
    async with session_factory() as db:
        from app.infrastructure.db.models import GameRoom, User

        rm = await db.scalar(select(GameRoom).where(GameRoom.id == UUID(room["id"])))
        u1 = await db.scalar(select(User).where(User.email == "cp1@example.com"))
        rm.host_user_id = u1.id
        await db.commit()

    started = (
        await client.post(
            f"/api/v1/rooms/{room['room_code']}/start",
            headers={"Authorization": f"Bearer {p1['access_token']}"},
        )
    ).json()
    assert started["is_controlled"] is True
    session_id = started["session_id"]
    p1_seat_id = started["players"][0]["id"]

    # Queue single dice command (6) + sequence [4, 2] for p1
    cmd_six = await client.post(
        f"/api/v1/admin/rooms/{room['id']}/dice-commands",
        json={"target_player_id": p1_seat_id, "value": 6, "reason": "Unlock token"},
        headers={**admin_hdr, "Idempotency-Key": "cmd-unlock-001"},
    )
    assert cmd_six.status_code == 201

    seq = await client.post(
        f"/api/v1/admin/rooms/{room['id']}/dice-commands/sequence",
        json={"target_player_id": p1_seat_id, "values": [4, 2]},
        headers={**admin_hdr, "Idempotency-Key": "cmd-seq-001"},
    )
    assert seq.status_code == 201
    seq_cmds = seq.json()
    assert len(seq_cmds) == 2

    # Roll 1 with idempotency key -> forced 6
    roll1 = (
        await client.post(
            f"/api/v1/games/{session_id}/roll",
            headers={"Authorization": f"Bearer {p1['access_token']}", "Idempotency-Key": "roll-key-0001"},
        )
    ).json()
    assert roll1["value"] == 6
    assert "source_admin_only" not in roll1  # never leaked to player

    # Duplicate roll retry -> identical cached result, does NOT consume sequence command
    roll1_dup = (
        await client.post(
            f"/api/v1/games/{session_id}/roll",
            headers={"Authorization": f"Bearer {p1['access_token']}", "Idempotency-Key": "roll-key-0001"},
        )
    ).json()
    assert roll1_dup["duplicate"] is True
    assert roll1_dup["value"] == 6

    # Cancelling consumed command returns 409
    cancel_consumed = await client.delete(
        f"/api/v1/admin/dice-commands/{cmd_six.json()['id']}",
        headers=admin_hdr,
    )
    assert cancel_consumed.status_code == 409

    # Move token 0 out of base (extra turn awarded because roll was 6)
    move1 = (
        await client.post(
            f"/api/v1/games/{session_id}/move",
            json={"token_index": 0},
            headers={"Authorization": f"Bearer {p1['access_token']}"},
        )
    ).json()
    assert move1["to_position"] == 0
    assert move1["extra_turn_awarded"] is True

    # Cancel the second queued command (value 2) before it's consumed
    cancel_ok = await client.delete(
        f"/api/v1/admin/dice-commands/{seq_cmds[1]['id']}",
        headers=admin_hdr,
    )
    assert cancel_ok.status_code == 200
    assert cancel_ok.json()["status"] == "cancelled"

    # Roll 2 -> consumes value 4 from sequence
    roll2 = (
        await client.post(
            f"/api/v1/games/{session_id}/roll",
            headers={"Authorization": f"Bearer {p1['access_token']}", "Idempotency-Key": "roll-key-0002"},
        )
    ).json()
    assert roll2["value"] == 4

    # Move token 0 forward 4 -> now p2's turn (no command for p2 -> fair random fallback 1..6)
    move2 = (
        await client.post(
            f"/api/v1/games/{session_id}/move",
            json={"token_index": 0},
            headers={"Authorization": f"Bearer {p1['access_token']}"},
        )
    ).json()
    assert move2["to_position"] == 4

    roll_p2 = (
        await client.post(
            f"/api/v1/games/{session_id}/roll",
            headers={"Authorization": f"Bearer {p2['access_token']}", "Idempotency-Key": "roll-key-p2-001"},
        )
    ).json()
    assert 1 <= roll_p2["value"] <= 6

    # Verify audit logs recorded command lifecycle
    async with session_factory() as db:
        actions = (await db.execute(select(AuditLog.action))).scalars().all()
        assert "dice_command.created" in actions
        assert "dice_command.sequence_created" in actions
        assert "dice_command.consumed" in actions
        assert "dice_command.cancelled" in actions
