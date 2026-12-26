"""Admin authentication, dashboard KPIs, room controls, logs, and remote dice control APIs."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, Query, Request
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.audit import record_audit
from app.application.game_service import serialize_public_state
from app.core.config import get_settings
from app.core.errors import ProblemError
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    generate_room_code,
    hash_refresh_token,
    verify_password,
)
from app.domain.ludo_engine.constants import HOME_BASE_POSITION, TOKENS_PER_PLAYER
from app.infrastructure.db.models import (
    AdminUser,
    AuditLog,
    DiceCommand,
    DiceRoll,
    GamePlayer,
    GameRoom,
    GameSession,
    GameSettings,
    PlayerToken,
    RefreshToken,
    User,
)
from app.infrastructure.db.session import get_db_session
from app.interfaces.deps import (
    AdminPrincipal,
    get_current_admin,
    require_admin_permissions,
    resolve_admin_roles_permissions,
)
from app.interfaces.schemas import (
    AdminCreateRoomRequest,
    AdminMeResponse,
    DiceCommandResponse,
    LoginRequest,
    PlayerStatusUpdateRequest,
    RefreshRequest,
    SetDiceCommandRequest,
    SetDiceSequenceRequest,
    ToggleControlRequest,
    TokenPairResponse,
    UpdateGlobalSettingsRequest,
)

router = APIRouter(prefix="/admin", tags=["Admin & Remote Dice Control"])


async def _issue_admin_tokens(
    db: AsyncSession,
    admin: AdminUser,
    roles: set[str],
    permissions: set[str],
) -> TokenPairResponse:
    settings = get_settings()
    access, expires_in = create_access_token(
        subject_id=admin.id,
        subject_type="admin",
        roles=sorted(roles),
        permissions=sorted(permissions),
    )
    raw_refresh, refresh_hash = generate_refresh_token()
    db.add(
        RefreshToken(
            subject_type="admin",
            subject_id=admin.id,
            token_hash=refresh_hash,
            family_id=uuid4(),
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days),
        )
    )
    return TokenPairResponse(access_token=access, refresh_token=raw_refresh, expires_in=expires_in)


# ── Admin Auth ───────────────────────────────────────────────────────────────
@router.post("/auth/login", response_model=TokenPairResponse)
async def admin_login(
    body: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db_session),
) -> TokenPairResponse:
    email_norm = body.email.lower().strip()
    admin = await db.scalar(select(AdminUser).where(AdminUser.email == email_norm))
    if admin is None or not admin.is_active or not verify_password(body.password, admin.password_hash):
        await record_audit(
            db,
            actor_type="admin",
            actor_id=admin.id if admin else None,
            action="admin.auth.login_failed",
            entity_type="admin_user",
            ip_address=request.client.host if request.client else None,
            payload={"email_attempted": email_norm},
        )
        await db.commit()
        raise ProblemError(status=401, title="Unauthorized", detail="Invalid credentials.")

    roles, perms = await resolve_admin_roles_permissions(db, admin)
    admin.last_login_at = datetime.now(timezone.utc)
    tokens = await _issue_admin_tokens(db, admin, roles, perms)
    await record_audit(
        db,
        actor_type="admin",
        actor_id=admin.id,
        action="admin.auth.login",
        entity_type="admin_user",
        entity_id=str(admin.id),
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return tokens


@router.post("/auth/refresh", response_model=TokenPairResponse)
async def admin_refresh(
    body: RefreshRequest,
    db: AsyncSession = Depends(get_db_session),
) -> TokenPairResponse:
    digest = hash_refresh_token(body.refresh_token)
    rt = await db.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == digest,
            RefreshToken.subject_type == "admin",
        )
    )
    now = datetime.now(timezone.utc)
    if rt is None:
        raise ProblemError(status=401, title="Unauthorized", detail="Invalid refresh token.")
    if rt.revoked_at is not None:
        await db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == rt.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        await db.commit()
        raise ProblemError(status=401, title="Unauthorized", detail="Refresh token reuse detected.")

    admin = await db.scalar(select(AdminUser).where(AdminUser.id == rt.subject_id))
    if admin is None or not admin.is_active:
        raise ProblemError(status=401, title="Unauthorized", detail="Admin inactive.")

    rt.revoked_at = now
    roles, perms = await resolve_admin_roles_permissions(db, admin)
    tokens = await _issue_admin_tokens(db, admin, roles, perms)
    await db.commit()
    return tokens


@router.post("/auth/logout", status_code=204)
async def admin_logout(
    body: RefreshRequest,
    db: AsyncSession = Depends(get_db_session),
) -> None:
    digest = hash_refresh_token(body.refresh_token)
    rt = await db.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == digest,
            RefreshToken.subject_type == "admin",
        )
    )
    if rt is not None:
        await db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == rt.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=datetime.now(timezone.utc))
        )
        await db.commit()


@router.get("/me", response_model=AdminMeResponse)
async def admin_me(
    principal: Annotated[AdminPrincipal, Depends(get_current_admin)],
) -> AdminMeResponse:
    return AdminMeResponse(
        id=principal.admin.id,
        username=principal.admin.username,
        email=principal.admin.email,
        full_name=principal.admin.full_name,
        is_superadmin=principal.admin.is_superadmin,
        roles=sorted(principal.roles),
        permissions=sorted(principal.permissions),
    )


# ── Dashboard KPIs ───────────────────────────────────────────────────────────
@router.get("/dashboard/stats")
async def get_dashboard_stats(
    _: Annotated[AdminPrincipal, Depends(require_admin_permissions("dashboard:read"))],
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    total_players = await db.scalar(select(func.count(User.id))) or 0
    online_players = await db.scalar(select(func.count(User.id)).where(User.is_online.is_(True))) or 0
    active_games = await db.scalar(select(func.count(GameRoom.id)).where(GameRoom.status == "in_progress")) or 0
    completed_games = await db.scalar(select(func.count(GameRoom.id)).where(GameRoom.status == "completed")) or 0
    controlled_rooms = await db.scalar(select(func.count(GameRoom.id)).where(GameRoom.mode == "controlled")) or 0
    total_dice_rolls = await db.scalar(select(func.count(DiceRoll.id))) or 0
    total_dice_commands = await db.scalar(select(func.count(DiceCommand.id))) or 0

    return {
        "total_players": total_players,
        "online_players": online_players,
        "active_games": active_games,
        "completed_games": completed_games,
        "controlled_rooms": controlled_rooms,
        "total_dice_rolls": total_dice_rolls,
        "remote_dice_commands": total_dice_commands,
    }


# ── Players ──────────────────────────────────────────────────────────────────
@router.get("/players")
async def list_players(
    _: Annotated[AdminPrincipal, Depends(require_admin_permissions("players:read"))],
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    stmt = select(User)
    if search:
        like = f"%{search.strip()}%"
        stmt = stmt.where((User.username.ilike(like)) | (User.email.ilike(like)))
    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = (
        await db.execute(
            stmt.order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        )
    ).scalars().all()
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": str(u.id),
                "username": u.username,
                "email": u.email,
                "display_name": u.display_name,
                "is_active": u.is_active,
                "is_online": u.is_online,
                "total_games": u.total_games,
                "total_wins": u.total_wins,
                "created_at": u.created_at.isoformat(),
            }
            for u in rows
        ],
    }


@router.patch("/players/{user_id}/status")
async def update_player_status(
    user_id: UUID,
    body: PlayerStatusUpdateRequest,
    request: Request,
    principal: Annotated[AdminPrincipal, Depends(require_admin_permissions("players:manage"))],
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    user = await db.scalar(select(User).where(User.id == user_id))
    if user is None:
        raise ProblemError(status=404, title="Not Found", detail="Player not found.")
    user.is_active = body.is_active
    await record_audit(
        db,
        actor_type="admin",
        actor_id=principal.admin.id,
        action="player.status_updated",
        entity_type="user",
        entity_id=str(user.id),
        ip_address=request.client.host if request.client else None,
        payload={"is_active": body.is_active},
    )
    await db.commit()
    return {"id": str(user.id), "is_active": user.is_active}


# ── Rooms & Game Control ─────────────────────────────────────────────────────
@router.get("/rooms")
async def admin_list_rooms(
    _: Annotated[AdminPrincipal, Depends(require_admin_permissions("rooms:read"))],
    mode: str | None = Query(default=None),
    status: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    stmt = select(GameRoom)
    if mode:
        stmt = stmt.where(GameRoom.mode == mode)
    if status:
        stmt = stmt.where(GameRoom.status == status)
    rooms = (await db.execute(stmt.order_by(GameRoom.created_at.desc()).limit(100))).scalars().all()
    return {
        "items": [
            {
                "id": str(r.id),
                "room_code": r.room_code,
                "name": r.name,
                "mode": r.mode,
                "status": r.status,
                "max_players": r.max_players,
                "remote_control_enabled": r.remote_control_enabled,
                "created_at": r.created_at.isoformat(),
            }
            for r in rooms
        ]
    }


@router.post("/rooms", status_code=201)
async def admin_create_controlled_room(
    body: AdminCreateRoomRequest,
    request: Request,
    principal: Annotated[AdminPrincipal, Depends(require_admin_permissions("rooms:manage"))],
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    code = generate_room_code()
    room = GameRoom(
        room_code=code,
        name=body.name.strip(),
        created_by_admin_id=principal.admin.id,
        mode="controlled",
        status="waiting",
        max_players=body.max_players,
        is_private=False,
        remote_control_enabled=body.remote_control_enabled,
    )
    db.add(room)
    await db.flush()
    await record_audit(
        db,
        actor_type="admin",
        actor_id=principal.admin.id,
        action="room.controlled_created",
        entity_type="game_room",
        entity_id=str(room.id),
        room_id=room.id,
        ip_address=request.client.host if request.client else None,
        payload={"room_code": room.room_code, "remote_control_enabled": room.remote_control_enabled},
    )
    await db.commit()
    return {
        "id": str(room.id),
        "room_code": room.room_code,
        "name": room.name,
        "mode": room.mode,
        "status": room.status,
        "remote_control_enabled": room.remote_control_enabled,
    }


@router.get("/rooms/{room_id}/live")
async def admin_live_room(
    room_id: UUID,
    _: Annotated[AdminPrincipal, Depends(require_admin_permissions("rooms:read"))],
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    room = await db.scalar(select(GameRoom).where(GameRoom.id == room_id))
    if room is None:
        raise ProblemError(status=404, title="Not Found", detail="Room not found.")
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
            "room_status": room.status,
            "is_controlled": room.mode == "controlled",
            "remote_control_enabled": room.remote_control_enabled,
            "session": None,
            "players": [
                {
                    "id": str(p.id),
                    "display_name": p.display_name,
                    "color": p.color,
                    "seat_index": p.seat_index,
                    "is_connected": p.is_connected,
                    "tokens": [],
                }
                for p in players
            ],
            "pending_commands": [],
            "recent_rolls": [],
        }

    tokens = (
        await db.execute(select(PlayerToken).where(PlayerToken.session_id == session_obj.id))
    ).scalars().all()
    pending_cmds = (
        await db.execute(
            select(DiceCommand)
            .where(DiceCommand.session_id == session_obj.id, DiceCommand.status == "pending")
            .order_by(DiceCommand.sequence_order.asc(), DiceCommand.created_at.asc())
        )
    ).scalars().all()
    recent_rolls = (
        await db.execute(
            select(DiceRoll)
            .where(DiceRoll.session_id == session_obj.id)
            .order_by(DiceRoll.rolled_at.desc())
            .limit(20)
        )
    ).scalars().all()

    state = serialize_public_state(room, session_obj, players, tokens, include_admin_info=True)
    state["pending_commands"] = [
        {
            "id": str(c.id),
            "target_player_id": str(c.target_player_id),
            "forced_value": c.forced_value,
            "sequence_order": c.sequence_order,
            "status": c.status,
            "created_at": c.created_at.isoformat(),
        }
        for c in pending_cmds
    ]
    state["recent_rolls"] = [
        {
            "id": str(r.id),
            "player_id": str(r.player_id),
            "value": r.value,
            "source": r.source,
            "turn_number": r.turn_number,
            "rolled_at": r.rolled_at.isoformat(),
        }
        for r in recent_rolls
    ]
    return state


@router.post("/rooms/{room_id}/control")
async def toggle_remote_control(
    room_id: UUID,
    body: ToggleControlRequest,
    request: Request,
    principal: Annotated[AdminPrincipal, Depends(require_admin_permissions("dice_control:write"))],
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    room = await db.scalar(select(GameRoom).where(GameRoom.id == room_id))
    if room is None:
        raise ProblemError(status=404, title="Not Found", detail="Room not found.")
    # HARD FAIR PLAY GUARD
    if room.mode != "controlled":
        raise ProblemError(
            status=403,
            title="Fair Play Protection",
            detail="Remote dice control is strictly prohibited in Fair Play rooms.",
        )
    room.remote_control_enabled = body.enabled
    await record_audit(
        db,
        actor_type="admin",
        actor_id=principal.admin.id,
        action="room.control_toggled",
        entity_type="game_room",
        entity_id=str(room.id),
        room_id=room.id,
        ip_address=request.client.host if request.client else None,
        payload={"enabled": body.enabled},
    )
    await db.commit()
    return {"room_id": str(room.id), "remote_control_enabled": room.remote_control_enabled}


@router.post("/rooms/{room_id}/start")
async def start_room_as_admin(
    room_id: UUID,
    request: Request,
    principal: Annotated[AdminPrincipal, Depends(require_admin_permissions("rooms:manage"))],
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    room = await db.scalar(select(GameRoom).where(GameRoom.id == room_id))
    if room is None:
        raise ProblemError(status=404, title="Not Found", detail="Room not found.")
    if room.status != "waiting":
        raise ProblemError(status=409, title="Conflict", detail=f"Room is already {room.status}.")
    players = (
        await db.execute(
            select(GamePlayer).where(GamePlayer.room_id == room.id).order_by(GamePlayer.seat_index)
        )
    ).scalars().all()
    if len(players) < 2:
        raise ProblemError(status=409, title="Conflict", detail="At least 2 players must join before starting.")

    prev_count = await db.scalar(
        select(func.count(GameSession.id)).where(GameSession.room_id == room.id)
    )
    new_sess = GameSession(
        room_id=room.id,
        session_number=(prev_count or 0) + 1,
        status="active",
        current_turn_player_id=players[0].id,
        current_turn_number=1,
        turn_phase="awaiting_roll",
    )
    db.add(new_sess)
    await db.flush()
    for p in players:
        for idx in range(TOKENS_PER_PLAYER):
            db.add(
                PlayerToken(
                    session_id=new_sess.id,
                    player_id=p.id,
                    token_index=idx,
                    state="home_base",
                    position=HOME_BASE_POSITION,
                    is_safe=True,
                )
            )
    room.status = "in_progress"
    await record_audit(
        db,
        actor_type="admin",
        actor_id=principal.admin.id,
        action="game.started_by_admin",
        entity_type="game_session",
        entity_id=str(new_sess.id),
        room_id=room.id,
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()

    from app.interfaces.ws_manager import build_event_envelope, ws_manager

    env = build_event_envelope(
        event="game.started",
        payload={"room_id": str(room.id), "session_id": str(new_sess.id)},
        room_id=str(room.id),
        session_id=str(new_sess.id),
    )
    await ws_manager.broadcast_to_room_players(room.room_code, env)
    await ws_manager.broadcast_to_room_admins(str(room.id), env)
    return {"room_id": str(room.id), "session_id": str(new_sess.id), "status": room.status}


@router.post("/rooms/{room_id}/pause")
async def pause_room(
    room_id: UUID,
    request: Request,
    principal: Annotated[AdminPrincipal, Depends(require_admin_permissions("rooms:manage"))],
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    room = await db.scalar(select(GameRoom).where(GameRoom.id == room_id))
    session_obj = await db.scalar(
        select(GameSession)
        .where(GameSession.room_id == room_id)
        .order_by(GameSession.session_number.desc())
        .limit(1)
    )
    if room is None or session_obj is None:
        raise ProblemError(status=404, title="Not Found", detail="Active session not found.")
    room.status = "paused"
    session_obj.status = "paused"
    await record_audit(
        db,
        actor_type="admin",
        actor_id=principal.admin.id,
        action="game.paused",
        entity_type="game_session",
        entity_id=str(session_obj.id),
        room_id=room.id,
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return {"room_id": str(room.id), "status": room.status}


@router.post("/rooms/{room_id}/resume")
async def resume_room(
    room_id: UUID,
    request: Request,
    principal: Annotated[AdminPrincipal, Depends(require_admin_permissions("rooms:manage"))],
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    room = await db.scalar(select(GameRoom).where(GameRoom.id == room_id))
    session_obj = await db.scalar(
        select(GameSession)
        .where(GameSession.room_id == room_id)
        .order_by(GameSession.session_number.desc())
        .limit(1)
    )
    if room is None or session_obj is None:
        raise ProblemError(status=404, title="Not Found", detail="Session not found.")
    room.status = "in_progress"
    session_obj.status = "active"
    await record_audit(
        db,
        actor_type="admin",
        actor_id=principal.admin.id,
        action="game.resumed",
        entity_type="game_session",
        entity_id=str(session_obj.id),
        room_id=room.id,
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return {"room_id": str(room.id), "status": room.status}


@router.post("/rooms/{room_id}/restart")
async def restart_room(
    room_id: UUID,
    request: Request,
    principal: Annotated[AdminPrincipal, Depends(require_admin_permissions("rooms:manage"))],
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    room = await db.scalar(select(GameRoom).where(GameRoom.id == room_id))
    if room is None:
        raise ProblemError(status=404, title="Not Found", detail="Room not found.")
    players = (
        await db.execute(
            select(GamePlayer).where(GamePlayer.room_id == room.id).order_by(GamePlayer.seat_index)
        )
    ).scalars().all()
    if len(players) < 2:
        raise ProblemError(status=409, title="Conflict", detail="Need at least 2 players to restart.")

    prev_sess = await db.scalar(
        select(GameSession)
        .where(GameSession.room_id == room_id)
        .order_by(GameSession.session_number.desc())
        .limit(1)
    )
    next_num = 1
    if prev_sess is not None:
        prev_sess.status = "aborted"
        next_num = prev_sess.session_number + 1

    new_sess = GameSession(
        room_id=room.id,
        session_number=next_num,
        status="active",
        current_turn_player_id=players[0].id,
        current_turn_number=1,
        turn_phase="awaiting_roll",
    )
    db.add(new_sess)
    await db.flush()
    for p in players:
        for idx in range(TOKENS_PER_PLAYER):
            db.add(
                PlayerToken(
                    session_id=new_sess.id,
                    player_id=p.id,
                    token_index=idx,
                    state="home_base",
                    position=HOME_BASE_POSITION,
                    is_safe=True,
                )
            )
    room.status = "in_progress"
    await record_audit(
        db,
        actor_type="admin",
        actor_id=principal.admin.id,
        action="game.restarted",
        entity_type="game_session",
        entity_id=str(new_sess.id),
        room_id=room.id,
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return {"room_id": str(room.id), "session_id": str(new_sess.id), "session_number": next_num}


# ── Remote Dice Commands ─────────────────────────────────────────────────────
async def _get_controlled_room_and_session(
    db: AsyncSession, room_id: UUID, target_player_id: UUID
) -> tuple[GameRoom, GameSession]:
    room = await db.scalar(select(GameRoom).where(GameRoom.id == room_id))
    if room is None:
        raise ProblemError(status=404, title="Not Found", detail="Room not found.")
    if room.mode != "controlled":
        raise ProblemError(
            status=403,
            title="Fair Play Protection",
            detail="Cannot issue remote dice commands in a Fair Play room.",
        )
    if not room.remote_control_enabled:
        raise ProblemError(
            status=409,
            title="Control Disabled",
            detail="Remote dice control is currently turned OFF for this room.",
        )
    session_obj = await db.scalar(
        select(GameSession)
        .where(GameSession.room_id == room.id, GameSession.status.in_(["active", "paused"]))
        .order_by(GameSession.session_number.desc())
        .limit(1)
    )
    if session_obj is None:
        raise ProblemError(status=409, title="Conflict", detail="No active game session in this room.")

    player = await db.scalar(
        select(GamePlayer).where(GamePlayer.id == target_player_id, GamePlayer.room_id == room.id)
    )
    if player is None:
        raise ProblemError(status=404, title="Not Found", detail="Target player not found in this room.")
    return room, session_obj


@router.post("/rooms/{room_id}/dice-commands", response_model=DiceCommandResponse, status_code=201)
async def create_dice_command(
    room_id: UUID,
    body: SetDiceCommandRequest,
    request: Request,
    principal: Annotated[AdminPrincipal, Depends(require_admin_permissions("dice_control:write"))],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    db: AsyncSession = Depends(get_db_session),
) -> DiceCommandResponse:
    if not idempotency_key or len(idempotency_key.strip()) < 8:
        raise ProblemError(
            status=400,
            title="Missing Idempotency Key",
            detail="Provide a unique Idempotency-Key header (min 8 chars).",
        )
    key = idempotency_key.strip()
    existing = await db.scalar(select(DiceCommand).where(DiceCommand.idempotency_key == key))
    if existing is not None:
        return DiceCommandResponse.model_validate(existing, from_attributes=True)

    room, session_obj = await _get_controlled_room_and_session(db, room_id, body.target_player_id)
    max_order = (
        await db.scalar(
            select(func.max(DiceCommand.sequence_order)).where(
                DiceCommand.session_id == session_obj.id,
                DiceCommand.target_player_id == body.target_player_id,
                DiceCommand.status == "pending",
            )
        )
        or -1
    )
    cmd = DiceCommand(
        room_id=room.id,
        session_id=session_obj.id,
        target_player_id=body.target_player_id,
        admin_user_id=principal.admin.id,
        forced_value=body.value,
        sequence_order=max_order + 1,
        status="pending",
        idempotency_key=key,
        reason=body.reason,
    )
    db.add(cmd)
    await db.flush()
    await record_audit(
        db,
        actor_type="admin",
        actor_id=principal.admin.id,
        action="dice_command.created",
        entity_type="dice_command",
        entity_id=str(cmd.id),
        room_id=room.id,
        ip_address=request.client.host if request.client else None,
        payload={
            "target_player_id": str(body.target_player_id),
            "forced_value": body.value,
            "reason": body.reason,
        },
    )
    await db.commit()
    await db.refresh(cmd)
    return DiceCommandResponse.model_validate(cmd, from_attributes=True)


@router.post("/rooms/{room_id}/dice-commands/sequence", response_model=list[DiceCommandResponse], status_code=201)
async def create_dice_sequence(
    room_id: UUID,
    body: SetDiceSequenceRequest,
    request: Request,
    principal: Annotated[AdminPrincipal, Depends(require_admin_permissions("dice_control:write"))],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    db: AsyncSession = Depends(get_db_session),
) -> list[DiceCommandResponse]:
    if not idempotency_key or len(idempotency_key.strip()) < 8:
        raise ProblemError(
            status=400,
            title="Missing Idempotency Key",
            detail="Provide a unique Idempotency-Key header (min 8 chars).",
        )
    for v in body.values:
        if not (1 <= v <= 6):
            raise ProblemError(status=422, title="Validation Failed", detail="Sequence values must be 1..6.")

    room, session_obj = await _get_controlled_room_and_session(db, room_id, body.target_player_id)
    seq_group = uuid4()
    start_order = (
        await db.scalar(
            select(func.max(DiceCommand.sequence_order)).where(
                DiceCommand.session_id == session_obj.id,
                DiceCommand.target_player_id == body.target_player_id,
                DiceCommand.status == "pending",
            )
        )
        or -1
    ) + 1

    created: list[DiceCommand] = []
    for offset, val in enumerate(body.values):
        cmd = DiceCommand(
            room_id=room.id,
            session_id=session_obj.id,
            target_player_id=body.target_player_id,
            admin_user_id=principal.admin.id,
            forced_value=val,
            sequence_group_id=seq_group,
            sequence_order=start_order + offset,
            status="pending",
            idempotency_key=f"{idempotency_key.strip()}:{offset}",
            reason=body.reason,
        )
        db.add(cmd)
        created.append(cmd)
    await db.flush()
    await record_audit(
        db,
        actor_type="admin",
        actor_id=principal.admin.id,
        action="dice_command.sequence_created",
        entity_type="dice_command_sequence",
        entity_id=str(seq_group),
        room_id=room.id,
        ip_address=request.client.host if request.client else None,
        payload={"target_player_id": str(body.target_player_id), "values": body.values},
    )
    await db.commit()
    return [DiceCommandResponse.model_validate(c, from_attributes=True) for c in created]


@router.get("/rooms/{room_id}/dice-commands", response_model=list[DiceCommandResponse])
async def list_dice_commands(
    room_id: UUID,
    status: str | None = Query(default=None),
    _: Annotated[AdminPrincipal, Depends(require_admin_permissions("dice_control:read"))] = None,
    db: AsyncSession = Depends(get_db_session),
) -> list[DiceCommandResponse]:
    stmt = select(DiceCommand).where(DiceCommand.room_id == room_id)
    if status:
        stmt = stmt.where(DiceCommand.status == status)
    rows = (
        await db.execute(stmt.order_by(DiceCommand.sequence_order.asc(), DiceCommand.created_at.desc()).limit(100))
    ).scalars().all()
    return [DiceCommandResponse.model_validate(c, from_attributes=True) for c in rows]


@router.delete("/dice-commands/{command_id}")
async def cancel_dice_command(
    command_id: UUID,
    request: Request,
    principal: Annotated[AdminPrincipal, Depends(require_admin_permissions("dice_control:write"))],
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    cmd = await db.scalar(select(DiceCommand).where(DiceCommand.id == command_id))
    if cmd is None:
        raise ProblemError(status=404, title="Not Found", detail="Dice command not found.")
    if cmd.status != "pending":
        raise ProblemError(
            status=409,
            title="Conflict",
            detail=f"Cannot cancel command with status '{cmd.status}'.",
        )
    cmd.status = "cancelled"
    cmd.cancelled_by_admin_id = principal.admin.id
    cmd.cancelled_at = datetime.now(timezone.utc)
    await record_audit(
        db,
        actor_type="admin",
        actor_id=principal.admin.id,
        action="dice_command.cancelled",
        entity_type="dice_command",
        entity_id=str(cmd.id),
        room_id=cmd.room_id,
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return {"id": str(cmd.id), "status": cmd.status}


# ── Logs, History & Settings ─────────────────────────────────────────────────
@router.get("/logs/dice")
async def get_dice_logs(
    _: Annotated[AdminPrincipal, Depends(require_admin_permissions("logs:dice:read"))],
    source: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    stmt = select(DiceRoll)
    if source:
        stmt = stmt.where(DiceRoll.source == source)
    rows = (await db.execute(stmt.order_by(DiceRoll.rolled_at.desc()).limit(limit))).scalars().all()
    return {
        "items": [
            {
                "id": str(r.id),
                "session_id": str(r.session_id),
                "player_id": str(r.player_id),
                "turn_number": r.turn_number,
                "value": r.value,
                "source": r.source,
                "dice_command_id": str(r.dice_command_id) if r.dice_command_id else None,
                "rolled_at": r.rolled_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.get("/logs/audit")
async def get_audit_logs(
    _: Annotated[AdminPrincipal, Depends(require_admin_permissions("logs:audit:read"))],
    action: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    stmt = select(AuditLog)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    rows = (await db.execute(stmt.order_by(AuditLog.created_at.desc()).limit(limit))).scalars().all()
    return {
        "items": [
            {
                "id": str(a.id),
                "actor_type": a.actor_type,
                "actor_id": str(a.actor_id) if a.actor_id else None,
                "action": a.action,
                "entity_type": a.entity_type,
                "entity_id": a.entity_id,
                "room_id": str(a.room_id) if a.room_id else None,
                "ip_address": a.ip_address,
                "payload": a.payload,
                "created_at": a.created_at.isoformat(),
            }
            for a in rows
        ]
    }


@router.get("/history")
async def get_admin_game_history(
    _: Annotated[AdminPrincipal, Depends(require_admin_permissions("rooms:read"))],
    limit: int = Query(default=50, ge=1, le=100),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    rows = (
        await db.execute(
            select(GameSession, GameRoom)
            .join(GameRoom, GameRoom.id == GameSession.room_id)
            .where(GameSession.status == "finished")
            .order_by(GameSession.ended_at.desc())
            .limit(limit)
        )
    ).all()
    return {
        "items": [
            {
                "session_id": str(s.id),
                "room_code": r.room_code,
                "room_name": r.name,
                "mode": r.mode,
                "started_at": s.started_at.isoformat(),
                "ended_at": s.ended_at.isoformat() if s.ended_at else None,
            }
            for s, r in rows
        ]
    }


@router.get("/settings")
async def get_global_settings(
    _: Annotated[AdminPrincipal, Depends(require_admin_permissions("dashboard:read"))],
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    cfg = await db.scalar(select(GameSettings).where(GameSettings.room_id.is_(None)))
    if cfg is None:
        cfg = GameSettings(room_id=None)
        db.add(cfg)
        await db.commit()
    return {
        "dice_unlock_value": cfg.dice_unlock_value,
        "extra_turn_on_six": cfg.extra_turn_on_six,
        "extra_turn_on_capture": cfg.extra_turn_on_capture,
        "extra_turn_on_home": cfg.extra_turn_on_home,
        "three_sixes_penalty": cfg.three_sixes_penalty,
        "allow_safe_zone_stacking": cfg.allow_safe_zone_stacking,
        "turn_timeout_seconds": cfg.turn_timeout_seconds,
        "reconnect_grace_seconds": cfg.reconnect_grace_seconds,
    }


@router.patch("/settings")
async def update_global_settings(
    body: UpdateGlobalSettingsRequest,
    principal: Annotated[AdminPrincipal, Depends(require_admin_permissions("settings:manage"))],
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    cfg = await db.scalar(select(GameSettings).where(GameSettings.room_id.is_(None)))
    if cfg is None:
        cfg = GameSettings(room_id=None)
        db.add(cfg)
        await db.flush()
    updates = body.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(cfg, k, v)
    await record_audit(
        db,
        actor_type="admin",
        actor_id=principal.admin.id,
        action="settings.global_updated",
        entity_type="game_settings",
        entity_id=str(cfg.id),
        payload=updates,
    )
    await db.commit()
    return {
        "dice_unlock_value": cfg.dice_unlock_value,
        "extra_turn_on_six": cfg.extra_turn_on_six,
        "extra_turn_on_capture": cfg.extra_turn_on_capture,
        "extra_turn_on_home": cfg.extra_turn_on_home,
        "three_sixes_penalty": cfg.three_sixes_penalty,
        "allow_safe_zone_stacking": cfg.allow_safe_zone_stacking,
        "turn_timeout_seconds": cfg.turn_timeout_seconds,
        "reconnect_grace_seconds": cfg.reconnect_grace_seconds,
    }
