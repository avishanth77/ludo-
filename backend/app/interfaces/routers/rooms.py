"""Room lifecycle and player gameplay REST endpoints."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.game_service import (
    execute_authoritative_move,
    execute_authoritative_roll,
    serialize_public_state,
)
from app.core.errors import ProblemError
from app.core.security import generate_room_code, hash_password, verify_password
from app.domain.ludo_engine.constants import COLORS, HOME_BASE_POSITION, TOKENS_PER_PLAYER
from app.infrastructure.db.models import (
    GamePlayer,
    GameResult,
    GameRoom,
    GameSession,
    PlayerToken,
    User,
)
from app.infrastructure.db.session import get_db_session
from app.interfaces.deps import get_current_player
from app.interfaces.schemas import (
    CreateRoomRequest,
    JoinRoomRequest,
    MoveTokenRequest,
    PlayerPublicDTO,
    ReadyToggleRequest,
    RoomResponse,
)

router = APIRouter(tags=["Rooms & Gameplay"])


def _to_room_response(room: GameRoom, players: list[GamePlayer]) -> RoomResponse:
    return RoomResponse(
        id=room.id,
        room_code=room.room_code,
        name=room.name,
        mode=room.mode,
        status=room.status,
        max_players=room.max_players,
        is_private=room.is_private,
        is_controlled=room.mode == "controlled",
        remote_control_enabled=room.remote_control_enabled,
        players=[
            PlayerPublicDTO(
                id=p.id,
                user_id=p.user_id,
                display_name=p.display_name,
                color=p.color,
                seat_index=p.seat_index,
                is_bot=p.is_bot,
                is_connected=p.is_connected,
                is_ready=p.is_ready,
            )
            for p in sorted(players, key=lambda x: x.seat_index)
        ],
        created_at=room.created_at,
    )


async def _allocate_unique_room_code(db: AsyncSession) -> str:
    for _ in range(10):
        code = generate_room_code()
        exists = await db.scalar(select(GameRoom.id).where(GameRoom.room_code == code))
        if exists is None:
            return code
    raise ProblemError(status=500, title="Internal Error", detail="Could not generate unique room code.")


@router.get("/rooms", response_model=list[RoomResponse])
async def list_public_rooms(
    mode: str | None = Query(default=None),
    status: str | None = Query(default="waiting"),
    db: AsyncSession = Depends(get_db_session),
) -> list[RoomResponse]:
    stmt = select(GameRoom).where(GameRoom.is_private.is_(False))
    if mode:
        stmt = stmt.where(GameRoom.mode == mode)
    if status:
        stmt = stmt.where(GameRoom.status == status)
    rooms = (await db.execute(stmt.order_by(GameRoom.created_at.desc()).limit(50))).scalars().all()
    if not rooms:
        return []
    room_ids = [r.id for r in rooms]
    all_players = (
        await db.execute(select(GamePlayer).where(GamePlayer.room_id.in_(room_ids)))
    ).scalars().all()
    by_room: dict[UUID, list[GamePlayer]] = {}
    for p in all_players:
        by_room.setdefault(p.room_id, []).append(p)
    return [_to_room_response(r, by_room.get(r.id, [])) for r in rooms]


@router.post("/rooms/local-controlled", status_code=201)
async def create_and_start_local_controlled_room(
    body: CreateRoomRequest,
    user: Annotated[User, Depends(get_current_player)],
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Create a controlled room with 2-4 local pass-and-play seats hosted on one device."""
    room_code = await _allocate_unique_room_code(db)
    room = GameRoom(
        room_code=room_code,
        name=body.name.strip() or "Local Pass & Play",
        host_user_id=user.id,
        mode="controlled",
        status="in_progress",
        max_players=body.max_players,
        is_private=False,
        remote_control_enabled=True,
    )
    db.add(room)
    await db.flush()

    seat_colors = ("red", "yellow") if body.max_players == 2 else COLORS
    players: list[GamePlayer] = []
    for idx in range(body.max_players):
        color = seat_colors[idx]
        pl = GamePlayer(
            room_id=room.id,
            user_id=user.id if idx == 0 else None,
            display_name=f"{color.title()} (Local)" if idx > 0 else user.display_name,
            color=color,
            seat_index=idx,
            is_ready=True,
        )
        players.append(pl)
        db.add(pl)
    await db.flush()

    session_obj = GameSession(
        room_id=room.id,
        session_number=1,
        status="active",
        current_turn_player_id=players[0].id,
        current_turn_number=1,
        turn_phase="awaiting_roll",
    )
    db.add(session_obj)
    await db.flush()

    tokens: list[PlayerToken] = []
    for pl in players:
        for t_idx in range(TOKENS_PER_PLAYER):
            tok = PlayerToken(
                session_id=session_obj.id,
                player_id=pl.id,
                token_index=t_idx,
                state="home_base",
                position=HOME_BASE_POSITION,
                is_safe=True,
            )
            tokens.append(tok)
            db.add(tok)

    await db.commit()
    return serialize_public_state(room, session_obj, players, tokens)


@router.post("/rooms", response_model=RoomResponse, status_code=201)
async def create_room(
    body: CreateRoomRequest,
    user: Annotated[User, Depends(get_current_player)],
    db: AsyncSession = Depends(get_db_session),
) -> RoomResponse:
    room_code = await _allocate_unique_room_code(db)
    room = GameRoom(
        room_code=room_code,
        name=body.name.strip(),
        host_user_id=user.id,
        mode=body.mode,
        status="waiting",
        max_players=body.max_players,
        is_private=body.is_private or body.mode == "private_fair",
        remote_control_enabled=False,
        passcode_hash=hash_password(body.passcode) if body.passcode else None,
    )
    db.add(room)
    await db.flush()

    host_player = GamePlayer(
        room_id=room.id,
        user_id=user.id,
        display_name=user.display_name,
        color=COLORS[0],
        seat_index=0,
        is_ready=True,
    )
    db.add(host_player)
    await db.commit()
    await db.refresh(room)
    return _to_room_response(room, [host_player])


@router.get("/rooms/{room_code}", response_model=RoomResponse)
async def get_room(
    room_code: str,
    db: AsyncSession = Depends(get_db_session),
) -> RoomResponse:
    room = await db.scalar(select(GameRoom).where(GameRoom.room_code == room_code.upper()))
    if room is None:
        raise ProblemError(status=404, title="Not Found", detail="Room not found.")
    players = (
        await db.execute(select(GamePlayer).where(GamePlayer.room_id == room.id))
    ).scalars().all()
    return _to_room_response(room, players)


@router.post("/rooms/{room_code}/join", response_model=RoomResponse)
async def join_room(
    room_code: str,
    body: JoinRoomRequest,
    user: Annotated[User, Depends(get_current_player)],
    db: AsyncSession = Depends(get_db_session),
) -> RoomResponse:
    room = await db.scalar(select(GameRoom).where(GameRoom.room_code == room_code.upper()))
    if room is None:
        raise ProblemError(status=404, title="Not Found", detail="Room not found.")
    if room.status != "waiting":
        raise ProblemError(status=409, title="Conflict", detail="Game has already started or closed.")

    if room.passcode_hash:
        if not body.passcode or not verify_password(body.passcode, room.passcode_hash):
            raise ProblemError(status=403, title="Forbidden", detail="Invalid room passcode.")

    players = (
        await db.execute(
            select(GamePlayer).where(GamePlayer.room_id == room.id).order_by(GamePlayer.seat_index)
        )
    ).scalars().all()
    if any(p.user_id == user.id for p in players):
        return _to_room_response(room, players)

    if len(players) >= room.max_players:
        raise ProblemError(status=409, title="Room Full", detail="This room is already full.")

    used_seats = {p.seat_index for p in players}
    next_seat = next(i for i in range(4) if i not in used_seats)
    used_colors = {p.color for p in players}
    preferred_colors = ("red", "yellow") if room.max_players == 2 else COLORS
    next_color = next(c for c in preferred_colors if c not in used_colors)

    new_player = GamePlayer(
        room_id=room.id,
        user_id=user.id,
        display_name=(body.display_name or user.display_name).strip(),
        color=next_color,
        seat_index=next_seat,
        is_ready=False,
    )
    db.add(new_player)
    await db.commit()
    players.append(new_player)
    return _to_room_response(room, players)


@router.post("/rooms/{room_code}/leave", status_code=204)
async def leave_room(
    room_code: str,
    user: Annotated[User, Depends(get_current_player)],
    db: AsyncSession = Depends(get_db_session),
) -> None:
    room = await db.scalar(select(GameRoom).where(GameRoom.room_code == room_code.upper()))
    if room is None:
        raise ProblemError(status=404, title="Not Found", detail="Room not found.")
    player = await db.scalar(
        select(GamePlayer).where(GamePlayer.room_id == room.id, GamePlayer.user_id == user.id)
    )
    if player is not None and room.status == "waiting":
        await db.delete(player)
        await db.commit()


@router.post("/rooms/{room_code}/ready", response_model=RoomResponse)
async def toggle_ready(
    room_code: str,
    body: ReadyToggleRequest,
    user: Annotated[User, Depends(get_current_player)],
    db: AsyncSession = Depends(get_db_session),
) -> RoomResponse:
    room = await db.scalar(select(GameRoom).where(GameRoom.room_code == room_code.upper()))
    if room is None:
        raise ProblemError(status=404, title="Not Found", detail="Room not found.")
    players = (
        await db.execute(select(GamePlayer).where(GamePlayer.room_id == room.id))
    ).scalars().all()
    me = next((p for p in players if p.user_id == user.id), None)
    if me is None:
        raise ProblemError(status=403, title="Forbidden", detail="You are not in this room.")
    me.is_ready = body.is_ready
    await db.commit()
    return _to_room_response(room, players)


@router.post("/rooms/{room_code}/start", status_code=201)
async def start_game(
    room_code: str,
    user: Annotated[User, Depends(get_current_player)],
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    room = await db.scalar(select(GameRoom).where(GameRoom.room_code == room_code.upper()))
    if room is None:
        raise ProblemError(status=404, title="Not Found", detail="Room not found.")
    if room.host_user_id != user.id:
        raise ProblemError(status=403, title="Forbidden", detail="Only the room host can start the game.")
    if room.status != "waiting":
        raise ProblemError(status=409, title="Conflict", detail="Game already started.")

    players = (
        await db.execute(
            select(GamePlayer).where(GamePlayer.room_id == room.id).order_by(GamePlayer.seat_index)
        )
    ).scalars().all()
    if len(players) < 2:
        raise ProblemError(status=409, title="Conflict", detail="At least 2 players are required to start.")

    prev_count = await db.scalar(
        select(func.count(GameSession.id)).where(GameSession.room_id == room.id)
    )
    session_obj = GameSession(
        room_id=room.id,
        session_number=(prev_count or 0) + 1,
        status="active",
        current_turn_player_id=players[0].id,
        current_turn_number=1,
        turn_phase="awaiting_roll",
    )
    db.add(session_obj)
    await db.flush()

    tokens: list[PlayerToken] = []
    for p in players:
        for idx in range(TOKENS_PER_PLAYER):
            tok = PlayerToken(
                session_id=session_obj.id,
                player_id=p.id,
                token_index=idx,
                state="home_base",
                position=HOME_BASE_POSITION,
                is_safe=True,
            )
            tokens.append(tok)
            db.add(tok)

    room.status = "in_progress"
    await db.commit()
    return serialize_public_state(room, session_obj, players, tokens)


@router.get("/games/{session_id}/state")
async def get_game_state(
    session_id: UUID,
    user: Annotated[User, Depends(get_current_player)],
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    session_obj = await db.scalar(select(GameSession).where(GameSession.id == session_id))
    if session_obj is None:
        raise ProblemError(status=404, title="Not Found", detail="Game session not found.")
    room = await db.scalar(select(GameRoom).where(GameRoom.id == session_obj.room_id))
    players = (
        await db.execute(select(GamePlayer).where(GamePlayer.room_id == room.id))
    ).scalars().all()
    if not any(p.user_id == user.id for p in players):
        raise ProblemError(status=403, title="Forbidden", detail="Access denied to this match.")
    tokens = (
        await db.execute(select(PlayerToken).where(PlayerToken.session_id == session_obj.id))
    ).scalars().all()
    return serialize_public_state(room, session_obj, players, tokens)


@router.post("/games/{session_id}/roll")
async def roll_dice(
    session_id: UUID,
    request: Request,
    user: Annotated[User, Depends(get_current_player)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    if not idempotency_key or len(idempotency_key.strip()) < 8:
        raise ProblemError(
            status=400,
            title="Missing Idempotency Key",
            detail="Provide a unique Idempotency-Key header (min 8 chars) when rolling the dice.",
        )
    result = await execute_authoritative_roll(
        db,
        session_id=session_id,
        actor_user_id=user.id,
        idempotency_key=idempotency_key.strip(),
        request_id=getattr(request.state, "request_id", None),
    )
    # Strip admin-only provenance fields before returning to player!
    return {
        k: v
        for k, v in result.items()
        if not k.endswith("_admin_only")
    }


@router.post("/games/{session_id}/move")
async def move_token(
    session_id: UUID,
    body: MoveTokenRequest,
    request: Request,
    user: Annotated[User, Depends(get_current_player)],
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    return await execute_authoritative_move(
        db,
        session_id=session_id,
        actor_user_id=user.id,
        token_index=body.token_index,
        request_id=getattr(request.state, "request_id", None),
    )


@router.get("/games/{session_id}/results")
async def get_game_results(
    session_id: UUID,
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    rows = (
        await db.execute(
            select(GameResult, GamePlayer)
            .join(GamePlayer, GamePlayer.id == GameResult.player_id)
            .where(GameResult.session_id == session_id)
            .order_by(GameResult.rank)
        )
    ).all()
    return {
        "session_id": str(session_id),
        "rankings": [
            {
                "rank": res.rank,
                "player_id": str(pl.id),
                "display_name": pl.display_name,
                "color": pl.color,
                "tokens_finished": res.tokens_finished,
                "captures_count": res.captures_count,
                "sixes_rolled": res.sixes_rolled,
                "duration_seconds": res.duration_seconds,
            }
            for res, pl in rows
        ],
    }
