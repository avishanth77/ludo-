"""Authenticated WebSocket endpoints for multiplayer rooms and admin monitoring."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.audit import record_audit
from app.application.game_service import (
    execute_authoritative_move,
    execute_authoritative_roll,
    serialize_public_state,
)
from app.core.errors import ProblemError
from app.core.security import decode_access_token
from app.infrastructure.db.models import (
    AdminUser,
    DiceCommand,
    GamePlayer,
    GameRoom,
    GameSession,
    PlayerToken,
    User,
)
from app.infrastructure.db.session import get_db_session
from app.interfaces.deps import resolve_admin_roles_permissions
from app.interfaces.ws_manager import build_event_envelope, ws_manager

router = APIRouter(tags=["WebSocket Real-Time"])


async def _authenticate_ws(ws: WebSocket, *, expected_type: str) -> dict | None:
    """Authenticate via first JSON `auth` frame within 5s."""
    try:
        frame = await asyncio.wait_for(ws.receive_json(), timeout=5.0)
    except Exception:
        return None
    if not isinstance(frame, dict) or frame.get("event") != "auth":
        return None
    token = frame.get("token")
    if not isinstance(token, str) or not token.strip():
        return None
    try:
        return decode_access_token(token.strip(), expected_type=expected_type)
    except jwt.PyJWTError:
        return None


async def _send_error(ws: WebSocket, code: str, message: str) -> None:
    await ws.send_json(
        build_event_envelope(event="error", payload={"code": code, "message": message})
    )


async def _build_room_snapshot(
    db: AsyncSession,
    room: GameRoom,
    *,
    include_admin_info: bool = False,
) -> dict:
    room_id = room.id
    await db.rollback()
    db.expire_all()
    room = await db.scalar(select(GameRoom).where(GameRoom.id == room_id)) or room
    players = (
        await db.execute(select(GamePlayer).where(GamePlayer.room_id == room.id))
    ).scalars().all()
    session_obj = await db.scalar(
        select(GameSession)
        .where(GameSession.room_id == room.id)
        .order_by(GameSession.session_number.desc())
        .limit(1)
    )
    if session_obj is None:
        return {
            "room_id": str(room.id),
            "room_code": room.room_code,
            "room_mode": room.mode,
            "is_controlled": room.mode == "controlled",
            "remote_control_enabled": room.remote_control_enabled,
            "status": room.status,
            "players": [
                {
                    "id": str(p.id),
                    "user_id": str(p.user_id) if p.user_id else None,
                    "display_name": p.display_name,
                    "color": p.color,
                    "seat_index": p.seat_index,
                    "is_connected": p.is_connected,
                    "is_ready": p.is_ready,
                    "tokens": [],
                }
                for p in sorted(players, key=lambda x: x.seat_index)
            ],
        }
    tokens = (
        await db.execute(select(PlayerToken).where(PlayerToken.session_id == session_obj.id))
    ).scalars().all()
    return serialize_public_state(
        room,
        session_obj,
        players,
        tokens,
        include_admin_info=include_admin_info,
    )


@router.websocket("/ws/rooms/{room_code}")
async def ws_player_room(
    websocket: WebSocket,
    room_code: str,
    db: AsyncSession = Depends(get_db_session),
) -> None:
    await websocket.accept()
    claims = await _authenticate_ws(websocket, expected_type="user")
    if claims is None:
        await websocket.close(code=4401)
        return

    user_id = UUID(claims["sub"])
    user = await db.scalar(select(User).where(User.id == user_id))
    room = await db.scalar(select(GameRoom).where(GameRoom.room_code == room_code.upper()))
    if user is None or not user.is_active or room is None:
        await websocket.close(code=4404)
        return

    player = await db.scalar(
        select(GamePlayer).where(GamePlayer.room_id == room.id, GamePlayer.user_id == user.id)
    )
    if player is None:
        await websocket.close(code=4403)
        return

    player.is_connected = True
    player.last_heartbeat_at = datetime.now(timezone.utc)
    await db.commit()

    room_id = room.id
    room_code_upper = room.room_code
    player_id = player.id

    ws_manager.connect_player(room_code_upper, user_id, websocket)
    snapshot = await _build_room_snapshot(db, room)
    await websocket.send_json(
        build_event_envelope(
            event="connection.ready",
            payload=snapshot,
            room_id=str(room_id),
            session_id=snapshot.get("session_id"),
            seq=snapshot.get("event_seq", 0),
        )
    )
    await ws_manager.broadcast_to_room_players(
        room_code_upper,
        build_event_envelope(
            event="player.connection_changed",
            payload={"player_id": str(player_id), "is_connected": True},
            room_id=str(room_id),
        ),
    )

    try:
        while True:
            msg = await websocket.receive_json()
            event = msg.get("event")
            payload = msg.get("payload") or {}

            if event == "ping":
                await websocket.send_json(build_event_envelope(event="pong", payload={}))
            elif event == "state.sync_request":
                await db.rollback()
                fresh_room = await db.scalar(select(GameRoom).where(GameRoom.id == room_id))
                snap = await _build_room_snapshot(db, fresh_room)
                await websocket.send_json(
                    build_event_envelope(
                        event="connection.ready",
                        payload=snap,
                        room_id=str(room_id),
                        session_id=snap.get("session_id"),
                        seq=snap.get("event_seq", 0),
                    )
                )
            elif event == "dice.roll":
                await db.rollback()
                db.expire_all()
                idemp = str(payload.get("idempotency_key") or "").strip()
                session_obj = await db.scalar(
                    select(GameSession)
                    .where(GameSession.room_id == room_id, GameSession.status == "active")
                    .order_by(GameSession.session_number.desc())
                    .limit(1)
                )
                if session_obj is None or len(idemp) < 8:
                    await _send_error(websocket, "INVALID_ROLL", "Active session and idempotency_key required.")
                    continue
                try:
                    res = await execute_authoritative_roll(
                        db,
                        session_id=session_obj.id,
                        actor_user_id=user_id,
                        idempotency_key=idemp,
                    )
                    await ws_manager.broadcast_dice_roll(
                        room_code=room_code_upper,
                        room_id=str(room_id),
                        session_id=str(session_obj.id),
                        seq=res.get("event_seq", 0),
                        roll_result=res,
                    )
                except ProblemError as exc:
                    await _send_error(websocket, exc.code, exc.detail)
            elif event == "token.move":
                await db.rollback()
                db.expire_all()
                token_index = payload.get("token_index")
                session_obj = await db.scalar(
                    select(GameSession)
                    .where(GameSession.room_id == room_id, GameSession.status == "active")
                    .order_by(GameSession.session_number.desc())
                    .limit(1)
                )
                if session_obj is None or not isinstance(token_index, int):
                    await _send_error(websocket, "INVALID_MOVE", "Active session and token_index required.")
                    continue
                try:
                    move_res = await execute_authoritative_move(
                        db,
                        session_id=session_obj.id,
                        actor_user_id=user_id,
                        token_index=token_index,
                    )
                    env = build_event_envelope(
                        event="token.moved",
                        payload=move_res,
                        room_id=str(room_id),
                        session_id=str(session_obj.id),
                        seq=move_res.get("event_seq", 0),
                    )
                    await ws_manager.broadcast_to_room_players(room_code_upper, env)
                    await ws_manager.broadcast_to_room_admins(str(room_id), env)
                except ProblemError as exc:
                    await _send_error(websocket, exc.code, exc.detail)
            else:
                await _send_error(websocket, "UNKNOWN_EVENT", f"Unsupported event: {event}")
    except WebSocketDisconnect:
        pass
    finally:
        ws_manager.disconnect_player(room_code_upper, user_id)
        try:
            await db.rollback()
            pl_row = await db.scalar(select(GamePlayer).where(GamePlayer.id == player_id))
            if pl_row is not None:
                pl_row.is_connected = False
                await db.commit()
            await ws_manager.broadcast_to_room_players(
                room_code_upper,
                build_event_envelope(
                    event="player.connection_changed",
                    payload={"player_id": str(player_id), "is_connected": False},
                    room_id=str(room_id),
                ),
            )
        except Exception:
            pass


@router.websocket("/ws/admin/rooms/{room_id}")
async def ws_admin_room(
    websocket: WebSocket,
    room_id: UUID,
    db: AsyncSession = Depends(get_db_session),
) -> None:
    await websocket.accept()
    claims = await _authenticate_ws(websocket, expected_type="admin")
    if claims is None:
        await websocket.close(code=4401)
        return

    admin_id = UUID(claims["sub"])
    admin = await db.scalar(select(AdminUser).where(AdminUser.id == admin_id))
    room = await db.scalar(select(GameRoom).where(GameRoom.id == room_id))
    if admin is None or not admin.is_active or room is None:
        await websocket.close(code=4404)
        return

    _, perms = await resolve_admin_roles_permissions(db, admin)
    if "rooms:read" not in perms:
        await websocket.close(code=4403)
        return

    admin_id = admin.id
    room_code_upper = room.room_code
    ws_manager.connect_admin_room(str(room_id), websocket)
    snapshot = await _build_room_snapshot(db, room, include_admin_info=True)
    await websocket.send_json(
        build_event_envelope(
            event="connection.ready",
            payload=snapshot,
            room_id=str(room_id),
            session_id=snapshot.get("session_id"),
            seq=snapshot.get("event_seq", 0),
        )
    )

    try:
        while True:
            msg = await websocket.receive_json()
            event = msg.get("event")
            payload = msg.get("payload") or {}

            if event == "ping":
                await websocket.send_json(build_event_envelope(event="pong", payload={}))
            elif event == "dice.command.set":
                await db.rollback()
                db.expire_all()
                if "dice_control:write" not in perms:
                    await _send_error(websocket, "FORBIDDEN", "Missing dice_control:write permission.")
                    continue
                fresh_room = await db.scalar(select(GameRoom).where(GameRoom.id == room_id))
                if fresh_room is None or fresh_room.mode != "controlled" or not fresh_room.remote_control_enabled:
                    await _send_error(websocket, "FAIR_PLAY_LOCKED", "Remote control unavailable for this room.")
                    continue
                session_obj = await db.scalar(
                    select(GameSession)
                    .where(GameSession.room_id == room_id, GameSession.status.in_(["active", "paused"]))
                    .order_by(GameSession.session_number.desc())
                    .limit(1)
                )
                target_id = payload.get("target_player_id")
                value = payload.get("value")
                idemp = str(payload.get("idempotency_key") or "").strip()
                if session_obj is None or not target_id or not isinstance(value, int) or not (1 <= value <= 6) or len(idemp) < 8:
                    await _send_error(websocket, "INVALID_COMMAND", "Provide target_player_id, value (1-6), idempotency_key.")
                    continue
                max_order = (
                    await db.scalar(
                        select(func.max(DiceCommand.sequence_order)).where(
                            DiceCommand.session_id == session_obj.id,
                            DiceCommand.target_player_id == UUID(target_id),
                            DiceCommand.status == "pending",
                        )
                    )
                    or -1
                )
                cmd = DiceCommand(
                    room_id=room_id,
                    session_id=session_obj.id,
                    target_player_id=UUID(target_id),
                    admin_user_id=admin_id,
                    forced_value=value,
                    sequence_order=max_order + 1,
                    status="pending",
                    idempotency_key=idemp,
                )
                db.add(cmd)
                await db.flush()
                await record_audit(
                    db,
                    actor_type="admin",
                    actor_id=admin_id,
                    action="dice_command.created",
                    entity_type="dice_command",
                    entity_id=str(cmd.id),
                    room_id=room_id,
                    payload={"target_player_id": target_id, "forced_value": value, "via": "websocket"},
                )
                await db.commit()
                await ws_manager.broadcast_to_room_admins(
                    str(room_id),
                    build_event_envelope(
                        event="dice.command.updated",
                        payload={
                            "id": str(cmd.id),
                            "target_player_id": target_id,
                            "forced_value": value,
                            "status": "pending",
                        },
                        room_id=str(room_id),
                        session_id=str(session_obj.id),
                    ),
                )
            elif event == "room.control.toggle":
                await db.rollback()
                db.expire_all()
                if "dice_control:write" not in perms:
                    await _send_error(websocket, "FORBIDDEN", "Missing dice_control:write permission.")
                    continue
                fresh_room = await db.scalar(select(GameRoom).where(GameRoom.id == room_id))
                if fresh_room is None or fresh_room.mode != "controlled":
                    await _send_error(websocket, "FAIR_PLAY_LOCKED", "Cannot toggle control in Fair Play rooms.")
                    continue
                enabled = bool(payload.get("enabled"))
                fresh_room.remote_control_enabled = enabled
                await record_audit(
                    db,
                    actor_type="admin",
                    actor_id=admin_id,
                    action="room.control_toggled",
                    entity_type="game_room",
                    entity_id=str(room_id),
                    room_id=room_id,
                    payload={"enabled": enabled, "via": "websocket"},
                )
                await db.commit()
                env = build_event_envelope(
                    event="room.updated",
                    payload={"room_id": str(room_id), "remote_control_enabled": enabled},
                    room_id=str(room_id),
                )
                await ws_manager.broadcast_to_room_admins(str(room_id), env)
                await ws_manager.broadcast_to_room_players(room_code_upper, env)
    except WebSocketDisconnect:
        pass
    finally:
        ws_manager.disconnect_admin_room(str(room_id), websocket)


@router.websocket("/ws/admin/dashboard")
async def ws_admin_dashboard(
    websocket: WebSocket,
    db: AsyncSession = Depends(get_db_session),
) -> None:
    await websocket.accept()
    claims = await _authenticate_ws(websocket, expected_type="admin")
    if claims is None:
        await websocket.close(code=4401)
        return

    admin = await db.scalar(select(AdminUser).where(AdminUser.id == UUID(claims["sub"])))
    if admin is None or not admin.is_active:
        await websocket.close(code=4404)
        return

    ws_manager.connect_dashboard(websocket)
    try:
        while True:
            msg = await websocket.receive_json()
            if msg.get("event") == "ping":
                await websocket.send_json(build_event_envelope(event="pong", payload={}))
    except WebSocketDisconnect:
        pass
    finally:
        ws_manager.disconnect_dashboard(websocket)
