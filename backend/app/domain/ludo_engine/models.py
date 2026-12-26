"""Pure Python dataclasses representing Ludo game state (framework-free)."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class GameRules:
    dice_unlock_value: int = 6
    extra_turn_on_six: bool = True
    extra_turn_on_capture: bool = True
    extra_turn_on_home: bool = True
    three_sixes_penalty: bool = True
    allow_safe_zone_stacking: bool = True


@dataclass
class TokenState:
    player_id: str
    token_index: int
    position: int = -1
    state: str = "home_base"
    is_safe: bool = True


@dataclass
class PlayerState:
    player_id: str
    color: str
    seat_index: int
    tokens: list[TokenState] = field(default_factory=list)
    captures_count: int = 0
    sixes_rolled: int = 0
    rank: int | None = None

    @property
    def has_finished(self) -> bool:
        return all(t.state == "finished" for t in self.tokens)

    @property
    def finished_count(self) -> int:
        return sum(1 for t in self.tokens if t.state == "finished")


@dataclass
class GameStateSnapshot:
    players: list[PlayerState]
    current_player_index: int
    turn_number: int = 1
    turn_phase: str = "awaiting_roll"  # awaiting_roll | awaiting_move | finished
    consecutive_sixes: int = 0
    last_dice_value: int | None = None
    rankings: list[str] = field(default_factory=list)  # ordered player_ids
    rules: GameRules = field(default_factory=GameRules)

    @property
    def current_player(self) -> PlayerState:
        return self.players[self.current_player_index]


@dataclass(frozen=True)
class RollOutcome:
    dice_value: int
    valid_token_indices: list[int]
    penalty_triggered: bool
    turn_advanced: bool
    next_player_id: str
    turn_phase: str


@dataclass(frozen=True)
class CapturedTokenRef:
    player_id: str
    token_index: int
    from_position: int


@dataclass(frozen=True)
class MoveOutcome:
    player_id: str
    token_index: int
    from_position: int
    to_position: int
    new_state: str
    captured_tokens: list[CapturedTokenRef]
    reached_home: bool
    extra_turn_awarded: bool
    player_finished_rank: int | None
    game_finished: bool
    next_player_id: str
    turn_phase: str
