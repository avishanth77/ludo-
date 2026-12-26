"""Pure, deterministic Ludo rules engine.

Zero dependencies on FastAPI, SQLAlchemy, Redis, or any I/O layer.
"""

from __future__ import annotations

from app.domain.ludo_engine.constants import (
    FINISH_POSITION,
    HOME_BASE_POSITION,
    TOKENS_PER_PLAYER,
    is_position_safe,
    position_to_state,
    to_global_square,
)
from app.domain.ludo_engine.models import (
    CapturedTokenRef,
    GameRules,
    GameStateSnapshot,
    MoveOutcome,
    PlayerState,
    RollOutcome,
    TokenState,
)


class LudoRuleError(ValueError):
    """Raised when an illegal game action is attempted."""


class LudoEngine:
    """Authoritative rules engine operating on a GameStateSnapshot."""

    @staticmethod
    def create_initial_state(
        players: list[tuple[str, str, int]],
        rules: GameRules | None = None,
    ) -> GameStateSnapshot:
        """Create a fresh game state for 2-4 players: (player_id, color, seat_index)."""
        if not (2 <= len(players) <= 4):
            raise LudoRuleError("Ludo requires between 2 and 4 players.")
        sorted_players = sorted(players, key=lambda p: p[2])
        player_states: list[PlayerState] = []
        for player_id, color, seat_index in sorted_players:
            tokens = [
                TokenState(
                    player_id=player_id,
                    token_index=idx,
                    position=HOME_BASE_POSITION,
                    state="home_base",
                    is_safe=True,
                )
                for idx in range(TOKENS_PER_PLAYER)
            ]
            player_states.append(
                PlayerState(player_id=player_id, color=color, seat_index=seat_index, tokens=tokens)
            )
        return GameStateSnapshot(
            players=player_states,
            current_player_index=0,
            turn_number=1,
            turn_phase="awaiting_roll",
            rules=rules or GameRules(),
        )

    @staticmethod
    def compute_target_position(current_position: int, dice_value: int, rules: GameRules) -> int | None:
        """Return target relative position or None if move is illegal."""
        if not (1 <= dice_value <= 6):
            raise LudoRuleError("Dice value must be between 1 and 6.")
        if current_position == FINISH_POSITION:
            return None
        if current_position == HOME_BASE_POSITION:
            return 0 if dice_value == rules.dice_unlock_value else None
        target = current_position + dice_value
        if target > FINISH_POSITION:
            return None
        return target

    @classmethod
    def get_valid_moves(
        cls,
        state: GameStateSnapshot,
        player: PlayerState,
        dice_value: int,
    ) -> list[int]:
        valid: list[int] = []
        for token in player.tokens:
            if cls.compute_target_position(token.position, dice_value, state.rules) is not None:
                valid.append(token.token_index)
        return valid

    @classmethod
    def apply_roll(cls, state: GameStateSnapshot, player_id: str, dice_value: int) -> RollOutcome:
        if state.turn_phase == "finished":
            raise LudoRuleError("Game is already finished.")
        if state.turn_phase != "awaiting_roll":
            raise LudoRuleError("Cannot roll dice while awaiting a token move.")
        current = state.current_player
        if current.player_id != player_id:
            raise LudoRuleError("It is not this player's turn.")
        if not (1 <= dice_value <= 6):
            raise LudoRuleError("Dice value must be between 1 and 6.")

        state.last_dice_value = dice_value
        if dice_value == 6:
            current.sixes_rolled += 1
            state.consecutive_sixes += 1
        else:
            state.consecutive_sixes = 0

        # 3 consecutive sixes penalty: forfeit turn
        if state.rules.three_sixes_penalty and state.consecutive_sixes >= 3:
            state.consecutive_sixes = 0
            state.last_dice_value = None
            cls._advance_turn(state)
            return RollOutcome(
                dice_value=dice_value,
                valid_token_indices=[],
                penalty_triggered=True,
                turn_advanced=True,
                next_player_id=state.current_player.player_id,
                turn_phase=state.turn_phase,
            )

        valid_moves = cls.get_valid_moves(state, current, dice_value)
        if not valid_moves:
            # No legal moves -> advance turn immediately
            state.consecutive_sixes = 0
            cls._advance_turn(state)
            return RollOutcome(
                dice_value=dice_value,
                valid_token_indices=[],
                penalty_triggered=False,
                turn_advanced=True,
                next_player_id=state.current_player.player_id,
                turn_phase=state.turn_phase,
            )

        state.turn_phase = "awaiting_move"
        return RollOutcome(
            dice_value=dice_value,
            valid_token_indices=valid_moves,
            penalty_triggered=False,
            turn_advanced=False,
            next_player_id=current.player_id,
            turn_phase=state.turn_phase,
        )

    @classmethod
    def apply_move(cls, state: GameStateSnapshot, player_id: str, token_index: int) -> MoveOutcome:
        if state.turn_phase != "awaiting_move":
            raise LudoRuleError("Cannot move token before rolling the dice.")
        current = state.current_player
        if current.player_id != player_id:
            raise LudoRuleError("It is not this player's turn.")
        if not (0 <= token_index < TOKENS_PER_PLAYER):
            raise LudoRuleError("Token index must be between 0 and 3.")
        dice_value = state.last_dice_value
        if dice_value is None:
            raise LudoRuleError("No active dice value for this turn.")

        token = current.tokens[token_index]
        from_pos = token.position
        target_pos = cls.compute_target_position(from_pos, dice_value, state.rules)
        if target_pos is None:
            raise LudoRuleError("Selected token cannot move with the current dice roll.")

        token.position = target_pos
        token.state = position_to_state(target_pos)
        token.is_safe = is_position_safe(current.color, target_pos)
        reached_home = token.state == "finished"

        # Check opponent captures on non-safe shared outer ring squares
        captured: list[CapturedTokenRef] = []
        dest_global = to_global_square(current.color, target_pos)
        if dest_global is not None and not token.is_safe:
            for other in state.players:
                if other.player_id == current.player_id:
                    continue
                for other_tok in other.tokens:
                    if other_tok.state != "active" or other_tok.is_safe:
                        continue
                    if to_global_square(other.color, other_tok.position) == dest_global:
                        captured.append(
                            CapturedTokenRef(
                                player_id=other.player_id,
                                token_index=other_tok.token_index,
                                from_position=other_tok.position,
                            )
                        )
                        other_tok.position = HOME_BASE_POSITION
                        other_tok.state = "home_base"
                        other_tok.is_safe = True
                        current.captures_count += 1

        # Check player finishing rank
        player_rank: int | None = None
        if current.has_finished and current.rank is None:
            player_rank = len(state.rankings) + 1
            current.rank = player_rank
            state.rankings.append(current.player_id)

        # Check if game finished (only 0 or 1 active unfinished players left)
        unfinished = [p for p in state.players if p.rank is None]
        game_finished = len(unfinished) <= 1
        if game_finished:
            if len(unfinished) == 1:
                last_player = unfinished[0]
                last_player.rank = len(state.rankings) + 1
                state.rankings.append(last_player.player_id)
            state.turn_phase = "finished"
            return MoveOutcome(
                player_id=current.player_id,
                token_index=token_index,
                from_position=from_pos,
                to_position=target_pos,
                new_state=token.state,
                captured_tokens=captured,
                reached_home=reached_home,
                extra_turn_awarded=False,
                player_finished_rank=player_rank,
                game_finished=True,
                next_player_id=current.player_id,
                turn_phase="finished",
            )

        # Determine extra turn
        extra_turn = False
        if not current.has_finished:
            if dice_value == 6 and state.rules.extra_turn_on_six:
                extra_turn = True
            if captured and state.rules.extra_turn_on_capture:
                extra_turn = True
            if reached_home and state.rules.extra_turn_on_home:
                extra_turn = True

        state.last_dice_value = None
        if extra_turn:
            state.turn_phase = "awaiting_roll"
            state.turn_number += 1
        else:
            state.consecutive_sixes = 0
            cls._advance_turn(state)

        return MoveOutcome(
            player_id=current.player_id,
            token_index=token_index,
            from_position=from_pos,
            to_position=target_pos,
            new_state=token.state,
            captured_tokens=captured,
            reached_home=reached_home,
            extra_turn_awarded=extra_turn,
            player_finished_rank=player_rank,
            game_finished=False,
            next_player_id=state.current_player.player_id,
            turn_phase=state.turn_phase,
        )

    @staticmethod
    def _advance_turn(state: GameStateSnapshot) -> None:
        total = len(state.players)
        for offset in range(1, total + 1):
            candidate_idx = (state.current_player_index + offset) % total
            if state.players[candidate_idx].rank is None:
                state.current_player_index = candidate_idx
                state.turn_number += 1
                state.turn_phase = "awaiting_roll"
                return
        state.turn_phase = "finished"
