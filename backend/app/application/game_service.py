"""Authoritative game orchestration & atomic remote dice control service."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.audit import record_audit
from app.core.errors import ProblemError
from app.core.security import roll_fair_dice
from app.domain.ludo_engine import (
    GameRules,
    GameStateSnapshot,
    LudoEngine,
    LudoRuleError,
    PlayerState,
    TokenState,
)
from app.infrastructure.db.models import (
    DiceCommand,
    DiceRoll,
    GamePlayer,
    GameResult,
    GameRoom,
    GameSession,
    GameSettings,
    GameTurn,
    PlayerToken,
    User,
)


def _use_row_lock(db: AsyncSession) -> bool:
    return db.bind is not None and db.bind.dialect.name == "postgresql"


async def load_effective_rules(db: AsyncSession, room_id: UUID) -> GameRules:
    room_settings = await db.scalar(select(GameSettings).where(GameSettings.room_id == room_id))
    cfg = room_settings or await db.scalar(select(GameSettings).where(GameSettings.room_id.is_(None)))
    if cfg is None:
        return GameRules()
    return GameRules(
        dice_unlock_value=cfg.dice_unlock_value,
        extra_turn_on_six=cfg.extra_turn_on_six,
        extra_turn_on_capture=cfg.extra_turn_on_capture,
        extra_turn_on_home=cfg.extra_turn_on_home,
        three_sixes_penalty=cfg.three_sixes_penalty,
        allow_safe_zone_stacking=cfg.allow_safe_zone_stacking,
    )


async def load_session_snapshot(
    db: AsyncSession,
    session_obj: GameSession,
    players: list[GamePlayer],
    tokens: list[PlayerToken],
    rules: GameRules,
) -> GameStateSnapshot:
    sorted_players = sorted(players, key=lambda p: p.seat_index)
    tokens_by_player: dict[UUID, list[PlayerToken]] = {}
    for tok in tokens:
        tokens_by_player.setdefault(tok.player_id, []).append(tok)

    existing_results = (
        await db.execute(
            select(GameResult).where(GameResult.session_id == session_obj.id).order_by(GameResult.rank)
        )
    ).scalars().all()
    rank_by_player = {r.player_id: r.rank for r in existing_results}

    p_states: list[PlayerState] = []
    current_idx = 0
    for idx, pl in enumerate(sorted_players):
        if pl.id == session_obj.current_turn_player_id:
            current_idx = idx
        pl_toks = sorted(tokens_by_player.get(pl.id, []), key=lambda t: t.token_index)
        p_states.append(
            PlayerState(
                player_id=str(pl.id),
                color=pl.color,
                seat_index=pl.seat_index,
                tokens=[
                    TokenState(
                        player_id=str(pl.id),
                        token_index=t.token_index,
                        position=t.position,
                        state=t.state,
                        is_safe=t.is_safe,
                    )
                    for t in pl_toks
                ],
                rank=rank_by_player.get(pl.id),
            )
        )

    return GameStateSnapshot(
        players=p_states,
        current_player_index=current_idx,
        turn_number=session_obj.current_turn_number,
        turn_phase=session_obj.turn_phase,
        consecutive_sixes=session_obj.consecutive_sixes,
        last_dice_value=session_obj.last_dice_value,
        rankings=[str(r.player_id) for r in existing_results],
        rules=rules,
    )


def serialize_public_state(
    room: GameRoom,
    session_obj: GameSession,
    players: list[GamePlayer],
    tokens: list[PlayerToken],
    *,
    include_admin_info: bool = False,
) -> dict[str, Any]:
    sorted_players = sorted(players, key=lambda p: p.seat_index)
    tokens_by_player: dict[UUID, list[PlayerToken]] = {}
    for tok in tokens:
        tokens_by_player.setdefault(tok.player_id, []).append(tok)

    data: dict[str, Any] = {
        "room_id": str(room.id),
        "room_code": room.room_code,
        "room_mode": room.mode,
        "is_controlled": room.mode == "controlled",
        "remote_control_enabled": room.remote_control_enabled,
        "session_id": str(session_obj.id),
        "status": session_obj.status,
        "current_turn_player_id": str(session_obj.current_turn_player_id)
        if session_obj.current_turn_player_id
        else None,
        "current_turn_number": session_obj.current_turn_number,
        "turn_phase": session_obj.turn_phase,
        "last_dice_value": session_obj.last_dice_value,
        "consecutive_sixes": session_obj.consecutive_sixes,
        "event_seq": session_obj.event_seq,
        "players": [
            {
                "id": str(p.id),
                "user_id": str(p.user_id) if p.user_id else None,
                "display_name": p.display_name,
                "color": p.color,
                "seat_index": p.seat_index,
                "is_bot": p.is_bot,
                "is_connected": p.is_connected,
                "tokens": [
                    {
                        "token_index": t.token_index,
                        "position": t.position,
                        "state": t.state,
                        "is_safe": t.is_safe,
                    }
                    for t in sorted(tokens_by_player.get(p.id, []), key=lambda x: x.token_index)
                ],
            }
            for p in sorted_players
        ],
    }
    if include_admin_info:
        data["room_status"] = room.status
    return data


async def execute_authoritative_roll(
    db: AsyncSession,
    *,
    session_id: UUID,
    actor_user_id: UUID,
    idempotency_key: str,
    request_id: str | None = None,
) -> dict[str, Any]:
    """Roll dice authoritatively with atomic single-use remote command consumption."""
    # Check duplicate roll by idempotency key first
    existing_roll = await db.scalar(
        select(DiceRoll).where(DiceRoll.idempotency_key == idempotency_key)
    )
    if existing_roll is not None:
        session_obj = await db.scalar(select(GameSession).where(GameSession.id == session_id))
        return {
            "duplicate": True,
            "roll_id": str(existing_roll.id),
            "player_id": str(existing_roll.player_id),
            "value": existing_roll.value,
            "turn_number": existing_roll.turn_number,
            "turn_phase": session_obj.turn_phase if session_obj else "awaiting_move",
            "source_admin_only": existing_roll.source,
            "command_id_admin_only": str(existing_roll.dice_command_id)
            if existing_roll.dice_command_id
            else None,
            "valid_token_indices": [],
            "penalty_triggered": False,
            "turn_advanced": False,
            "next_player_id": str(session_obj.current_turn_player_id) if session_obj else None,
            "event_seq": session_obj.event_seq if session_obj else 0,
        }

    # Lock session row on PostgreSQL
    sess_stmt = select(GameSession).where(GameSession.id == session_id)
    if _use_row_lock(db):
        sess_stmt = sess_stmt.with_for_update()
    session_obj = await db.scalar(sess_stmt)
    if session_obj is None:
        raise ProblemError(status=404, title="Not Found", detail="Game session not found.")
    if session_obj.status != "active":
        raise ProblemError(status=409, title="Conflict", detail=f"Session is {session_obj.status}.")

    room = await db.scalar(select(GameRoom).where(GameRoom.id == session_obj.room_id))
    if room is None:
        raise ProblemError(status=404, title="Not Found", detail="Room not found.")

    players = (
        await db.execute(
            select(GamePlayer).where(GamePlayer.room_id == room.id).order_by(GamePlayer.seat_index)
        )
    ).scalars().all()
    acting_player = next((p for p in players if p.user_id == actor_user_id), None)
    if acting_player is None:
        raise ProblemError(status=403, title="Forbidden", detail="You are not a player in this room.")
    current_turn_player = next(
        (p for p in players if p.id == session_obj.current_turn_player_id),
        None,
    )
    # Allow the room host to roll on behalf of unlinked local pass-and-play seats in controlled mode
    if (
        current_turn_player is not None
        and room.mode == "controlled"
        and room.host_user_id == actor_user_id
        and current_turn_player.user_id is None
    ):
        acting_player = current_turn_player
    elif session_obj.current_turn_player_id != acting_player.id:
        raise ProblemError(status=409, title="Not Your Turn", detail="Wait for your turn to roll.")

    tokens = (
        await db.execute(select(PlayerToken).where(PlayerToken.session_id == session_obj.id))
    ).scalars().all()
    rules = await load_effective_rules(db, room.id)
    snapshot = await load_session_snapshot(db, session_obj, players, tokens, rules)

    # HARD FAIR PLAY GUARD: remote command lookup ONLY when mode == 'controlled' AND enabled
    dice_value: int
    source = "random"
    consumed_cmd: DiceCommand | None = None

    if room.mode == "controlled" and room.remote_control_enabled:
        cmd_stmt = (
            select(DiceCommand)
            .where(
                DiceCommand.session_id == session_obj.id,
                DiceCommand.target_player_id == acting_player.id,
                DiceCommand.status == "pending",
            )
            .order_by(DiceCommand.sequence_order.asc(), DiceCommand.created_at.asc())
            .limit(1)
        )
        if _use_row_lock(db):
            cmd_stmt = cmd_stmt.with_for_update()
        consumed_cmd = await db.scalar(cmd_stmt)

    if consumed_cmd is not None:
        dice_value = consumed_cmd.forced_value
        source = "remote_control"
        consumed_cmd.status = "consumed"
        consumed_cmd.consumed_at = datetime.now(timezone.utc)
    else:
        dice_value = roll_fair_dice()

    try:
        outcome = LudoEngine.apply_roll(snapshot, str(acting_player.id), dice_value)
    except LudoRuleError as exc:
        raise ProblemError(status=409, title="Illegal Action", detail=str(exc))

    roll = DiceRoll(
        session_id=session_obj.id,
        player_id=acting_player.id,
        turn_number=session_obj.current_turn_number,
        value=dice_value,
        source=source,
        dice_command_id=consumed_cmd.id if consumed_cmd else None,
        idempotency_key=idempotency_key,
    )
    db.add(roll)
    await db.flush()

    action = "penalty_reset" if outcome.penalty_triggered else ("auto_skipped" if outcome.turn_advanced else "rolled")
    db.add(
        GameTurn(
            session_id=session_obj.id,
            player_id=acting_player.id,
            turn_number=session_obj.current_turn_number,
            dice_roll_id=roll.id,
            action=action,
        )
    )

    session_obj.last_dice_value = snapshot.last_dice_value
    session_obj.consecutive_sixes = snapshot.consecutive_sixes
    session_obj.turn_phase = outcome.turn_phase
    session_obj.current_turn_number = snapshot.turn_number
    session_obj.current_turn_player_id = UUID(outcome.next_player_id)
    session_obj.event_seq += 1
    session_obj.version += 1

    if consumed_cmd is not None:
        await record_audit(
            db,
            actor_type="system",
            actor_id=consumed_cmd.admin_user_id,
            action="dice_command.consumed",
            entity_type="dice_command",
            entity_id=str(consumed_cmd.id),
            room_id=room.id,
            request_id=request_id,
            payload={
                "roll_id": str(roll.id),
                "target_player_id": str(acting_player.id),
                "forced_value": dice_value,
                "sequence_order": consumed_cmd.sequence_order,
            },
        )

    await db.commit()
    return {
        "duplicate": False,
        "room_id": str(room.id),
        "room_code": room.room_code,
        "session_id": str(session_obj.id),
        "roll_id": str(roll.id),
        "player_id": str(acting_player.id),
        "value": dice_value,
        "turn_number": roll.turn_number,
        "valid_token_indices": outcome.valid_token_indices,
        "penalty_triggered": outcome.penalty_triggered,
        "turn_advanced": outcome.turn_advanced,
        "next_player_id": outcome.next_player_id,
        "turn_phase": outcome.turn_phase,
        "event_seq": session_obj.event_seq,
        "source_admin_only": source,
        "command_id_admin_only": str(consumed_cmd.id) if consumed_cmd else None,
    }


async def execute_authoritative_move(
    db: AsyncSession,
    *,
    session_id: UUID,
    actor_user_id: UUID,
    token_index: int,
    request_id: str | None = None,
) -> dict[str, Any]:
    """Validate and persist a token move using the pure Ludo engine."""
    sess_stmt = select(GameSession).where(GameSession.id == session_id)
    if _use_row_lock(db):
        sess_stmt = sess_stmt.with_for_update()
    session_obj = await db.scalar(sess_stmt)
    if session_obj is None:
        raise ProblemError(status=404, title="Not Found", detail="Game session not found.")
    if session_obj.status != "active":
        raise ProblemError(status=409, title="Conflict", detail=f"Session is {session_obj.status}.")

    room = await db.scalar(select(GameRoom).where(GameRoom.id == session_obj.room_id))
    if room is None:
        raise ProblemError(status=404, title="Not Found", detail="Room not found.")

    players = (
        await db.execute(
            select(GamePlayer).where(GamePlayer.room_id == room.id).order_by(GamePlayer.seat_index)
        )
    ).scalars().all()
    acting_player = next((p for p in players if p.user_id == actor_user_id), None)
    if acting_player is None:
        raise ProblemError(status=403, title="Forbidden", detail="You are not a player in this room.")
    current_turn_player = next(
        (p for p in players if p.id == session_obj.current_turn_player_id),
        None,
    )
    if (
        current_turn_player is not None
        and room.mode == "controlled"
        and room.host_user_id == actor_user_id
        and current_turn_player.user_id is None
    ):
        acting_player = current_turn_player

    tokens = (
        await db.execute(select(PlayerToken).where(PlayerToken.session_id == session_obj.id))
    ).scalars().all()
    rules = await load_effective_rules(db, room.id)
    snapshot = await load_session_snapshot(db, session_obj, players, tokens, rules)

    try:
        outcome = LudoEngine.apply_move(snapshot, str(acting_player.id), token_index)
    except LudoRuleError as exc:
        raise ProblemError(status=409, title="Illegal Move", detail=str(exc))

    # Persist updated token positions
    tok_lookup = {(str(t.player_id), t.token_index): t for t in tokens}
    for p_state in snapshot.players:
        for t_state in p_state.tokens:
            orm_tok = tok_lookup.get((p_state.player_id, t_state.token_index))
            if orm_tok is not None:
                orm_tok.position = t_state.position
                orm_tok.state = t_state.state
                orm_tok.is_safe = t_state.is_safe

    moved_tok = tok_lookup[(str(acting_player.id), token_index)]
    captured_tok_id = None
    if outcome.captured_tokens:
        first_cap = outcome.captured_tokens[0]
        captured_tok_id = tok_lookup[(first_cap.player_id, first_cap.token_index)].id

    db.add(
        GameTurn(
            session_id=session_obj.id,
            player_id=acting_player.id,
            turn_number=session_obj.current_turn_number,
            selected_token_id=moved_tok.id,
            from_position=outcome.from_position,
            to_position=outcome.to_position,
            captured_token_id=captured_tok_id,
            action="moved",
            extra_turn_awarded=outcome.extra_turn_awarded,
            completed_at=datetime.now(timezone.utc),
        )
    )

    session_obj.last_dice_value = snapshot.last_dice_value
    session_obj.consecutive_sixes = snapshot.consecutive_sixes
    session_obj.turn_phase = outcome.turn_phase
    session_obj.current_turn_number = snapshot.turn_number
    session_obj.current_turn_player_id = UUID(outcome.next_player_id)
    session_obj.event_seq += 1
    session_obj.version += 1

    if outcome.game_finished:
        now = datetime.now(timezone.utc)
        duration = int((now - session_obj.started_at.replace(tzinfo=timezone.utc)).total_seconds())
        session_obj.status = "finished"
        session_obj.ended_at = now
        room.status = "completed"
        for rank_idx, pid_str in enumerate(snapshot.rankings, start=1):
            p_obj = next(p for p in players if str(p.id) == pid_str)
            p_state = next(ps for ps in snapshot.players if ps.player_id == pid_str)
            existing_res = await db.scalar(
                select(GameResult).where(
                    GameResult.session_id == session_obj.id,
                    GameResult.player_id == p_obj.id,
                )
            )
            if existing_res is None:
                db.add(
                    GameResult(
                        session_id=session_obj.id,
                        player_id=p_obj.id,
                        rank=rank_idx,
                        tokens_finished=p_state.finished_count,
                        captures_count=p_state.captures_count,
                        sixes_rolled=p_state.sixes_rolled,
                        duration_seconds=max(duration, 0),
                    )
                )
            if p_obj.user_id is not None:
                user_row = await db.scalar(select(User).where(User.id == p_obj.user_id))
                if user_row is not None:
                    user_row.total_games += 1
                    if rank_idx == 1:
                        user_row.total_wins += 1

    await db.commit()
    return {
        "room_id": str(room.id),
        "room_code": room.room_code,
        "session_id": str(session_obj.id),
        "player_id": str(acting_player.id),
        "token_index": token_index,
        "from_position": outcome.from_position,
        "to_position": outcome.to_position,
        "new_state": outcome.new_state,
        "captured_tokens": [
            {"player_id": c.player_id, "token_index": c.token_index, "from_position": c.from_position}
            for c in outcome.captured_tokens
        ],
        "reached_home": outcome.reached_home,
        "extra_turn_awarded": outcome.extra_turn_awarded,
        "player_finished_rank": outcome.player_finished_rank,
        "game_finished": outcome.game_finished,
        "rankings": snapshot.rankings,
        "next_player_id": outcome.next_player_id,
        "turn_phase": outcome.turn_phase,
        "event_seq": session_obj.event_seq,
    }
