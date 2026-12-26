from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.security import hash_password
from app.infrastructure.db.base import Base
from app.infrastructure.db.models import (
    AdminUser,
    AdminUserRole,
    GameRoom,
    Permission,
    Role,
    RolePermission,
    User,
)
from app.infrastructure.db.session import get_db_session
from app.main import create_app


@pytest.fixture
def ws_client(tmp_path: Path):
    import asyncio

    db_file = tmp_path / "phase4_ws.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}")
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def _seed():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as db:
            perms = {}
            for code in ("dashboard:read", "rooms:read", "rooms:manage", "dice_control:read", "dice_control:write"):
                p = Permission(code=code, description=code)
                db.add(p)
                await db.flush()
                perms[code] = p
            role = Role(name="super_admin", description="Super")
            db.add(role)
            await db.flush()
            for p in perms.values():
                db.add(RolePermission(role_id=role.id, permission_id=p.id))
            adm = AdminUser(
                username="ws_admin",
                email="wsadmin@example.com",
                password_hash=hash_password("WsAdminPass123!"),
                is_active=True,
                is_superadmin=True,
            )
            db.add(adm)
            await db.flush()
            db.add(AdminUserRole(admin_user_id=adm.id, role_id=role.id))
            await db.commit()

    asyncio.run(_seed())

    app = create_app()

    async def override_get_db():
        async with session_factory() as s:
            yield s

    app.dependency_overrides[get_db_session] = override_get_db

    with TestClient(app) as client:
        yield client, session_factory

    app.dependency_overrides.clear()
    asyncio.run(engine.dispose())


def test_unauthenticated_ws_closed_with_4401(ws_client) -> None:
    client, _ = ws_client
    with client.websocket_connect("/ws/admin/dashboard") as sock:
        sock.send_json({"event": "auth", "token": "not-a-valid-jwt"})
        msg = sock.receive()
        assert msg["type"] == "websocket.close"
        assert msg["code"] == 4401


def test_realtime_controlled_dice_sync_and_reconnect(ws_client) -> None:
    import asyncio

    client, session_factory = ws_client

    # Register 2 players & login admin
    p1 = client.post(
        "/api/v1/auth/register",
        json={"username": "ws_p1", "email": "wsp1@example.com", "password": "Password123!"},
    ).json()
    p2 = client.post(
        "/api/v1/auth/register",
        json={"username": "ws_p2", "email": "wsp2@example.com", "password": "Password123!"},
    ).json()
    admin_tok = client.post(
        "/api/v1/admin/auth/login",
        json={"email": "wsadmin@example.com", "password": "WsAdminPass123!"},
    ).json()["access_token"]

    room = client.post(
        "/api/v1/admin/rooms",
        json={"name": "WS Controlled Room", "max_players": 2, "remote_control_enabled": True},
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()

    client.post(f"/api/v1/rooms/{room['room_code']}/join", json={}, headers={"Authorization": f"Bearer {p1['access_token']}"})
    client.post(f"/api/v1/rooms/{room['room_code']}/join", json={}, headers={"Authorization": f"Bearer {p2['access_token']}"})

    async def _assign_host():
        async with session_factory() as db:
            rm = await db.scalar(select(GameRoom).where(GameRoom.id == UUID(room["id"])))
            u1 = await db.scalar(select(User).where(User.email == "wsp1@example.com"))
            rm.host_user_id = u1.id
            await db.commit()

    asyncio.run(_assign_host())

    started = client.post(
        f"/api/v1/rooms/{room['room_code']}/start",
        headers={"Authorization": f"Bearer {p1['access_token']}"},
    ).json()
    p1_seat_id = started["players"][0]["id"]

    with client.websocket_connect(f"/ws/rooms/{room['room_code']}") as s_p1, \
         client.websocket_connect(f"/ws/admin/rooms/{room['id']}") as s_adm:
        # Authenticate both sockets
        s_p1.send_json({"event": "auth", "token": p1["access_token"]})
        ready_p1 = s_p1.receive_json()
        assert ready_p1["event"] == "connection.ready"
        assert ready_p1["payload"]["is_controlled"] is True
        # Consume own connection_changed event
        _ = s_p1.receive_json()

        s_adm.send_json({"event": "auth", "token": admin_tok})
        ready_adm = s_adm.receive_json()
        assert ready_adm["event"] == "connection.ready"

        # Admin queues forced 6 via WebSocket
        s_adm.send_json({
            "event": "dice.command.set",
            "payload": {
                "target_player_id": p1_seat_id,
                "value": 6,
                "idempotency_key": "ws-cmd-key-0001",
            },
        })
        cmd_ack = s_adm.receive_json()
        assert cmd_ack["event"] == "dice.command.updated"
        assert cmd_ack["payload"]["forced_value"] == 6

        # Player rolls via WebSocket -> gets forced 6 WITHOUT admin provenance leak
        s_p1.send_json({"event": "dice.roll", "payload": {"idempotency_key": "ws-roll-key-0001"}})
        p1_roll = s_p1.receive_json()
        adm_roll = s_adm.receive_json()

        assert p1_roll["event"] == "dice.rolled"
        assert p1_roll["payload"]["value"] == 6
        assert "source_admin_only" not in p1_roll["payload"]

        assert adm_roll["event"] == "dice.rolled"
        assert adm_roll["payload"]["value"] == 6
        assert adm_roll["payload"]["source_admin_only"] == "remote_control"

        # Reconnect sync request
        s_p1.send_json({"event": "state.sync_request", "payload": {"last_seen_seq": 0}})
        sync = s_p1.receive_json()
        assert sync["event"] == "connection.ready"
        assert sync["payload"]["last_dice_value"] == 6
