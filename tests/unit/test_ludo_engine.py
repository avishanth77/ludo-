import json
from pathlib import Path

import pytest

from app.domain.ludo_engine import (
    FINISH_POSITION,
    HOME_BASE_POSITION,
    GameRules,
    LudoEngine,
    LudoRuleError,
)
from app.domain.ludo_engine.constants import is_position_safe, position_to_state, to_global_square

VECTORS_PATH = Path(__file__).resolve().parents[1] / "shared_vectors" / "ludo_rules.json"


def _load_vectors() -> dict:
    return json.loads(VECTORS_PATH.read_text(encoding="utf-8"))


def test_domain_engine_has_no_framework_imports() -> None:
    engine_dir = Path(__file__).resolve().parents[2] / "backend" / "app" / "domain" / "ludo_engine"
    forbidden = ("fastapi", "sqlalchemy", "redis", "pydantic", "httpx")
    for py_file in engine_dir.glob("*.py"):
        content = py_file.read_text(encoding="utf-8").lower()
        for pkg in forbidden:
            assert f"import {pkg}" not in content, f"{py_file.name} must not import {pkg}"
            assert f"from {pkg}" not in content, f"{py_file.name} must not import {pkg}"


def test_shared_rule_vectors() -> None:
    data = _load_vectors()
    rules = GameRules()
    for vec in data["vectors"]:
        vid = vec["id"]
        if "from_position" in vec:
            target = LudoEngine.compute_target_position(vec["from_position"], vec["dice_value"], rules)
            if vec["expected_valid"]:
                assert target == vec["expected_to_position"], vid
                assert position_to_state(target) == vec["expected_state"], vid
            else:
                assert target is None, vid
        elif "attacker_color" in vec:
            state = LudoEngine.create_initial_state(
                [("p1", vec["attacker_color"], 0), ("p2", vec["defender_color"], 1)],
                rules=rules,
            )
            attacker_tok = state.players[0].tokens[0]
            attacker_tok.position = vec["attacker_from"]
            attacker_tok.state = position_to_state(attacker_tok.position)
            attacker_tok.is_safe = is_position_safe(vec["attacker_color"], attacker_tok.position)

            defender_tok = state.players[1].tokens[0]
            defender_tok.position = vec["defender_position"]
            defender_tok.state = position_to_state(defender_tok.position)
            defender_tok.is_safe = is_position_safe(vec["defender_color"], defender_tok.position)

            LudoEngine.apply_roll(state, "p1", vec["dice_value"])
            outcome = LudoEngine.apply_move(state, "p1", 0)
            assert bool(outcome.captured_tokens) is vec["expected_captured"], vid
            if vec["expected_captured"]:
                assert defender_tok.position == HOME_BASE_POSITION, vid
                assert outcome.extra_turn_awarded is vec["expected_extra_turn"], vid


def test_unlock_and_extra_turn_on_six() -> None:
    state = LudoEngine.create_initial_state([("p1", "red", 0), ("p2", "green", 1)])
    roll = LudoEngine.apply_roll(state, "p1", 6)
    assert roll.valid_token_indices == [0, 1, 2, 3]
    move = LudoEngine.apply_move(state, "p1", 0)
    assert move.to_position == 0
    assert move.extra_turn_awarded is True
    assert state.current_player.player_id == "p1"
    assert state.turn_phase == "awaiting_roll"


def test_no_moves_from_base_advances_turn() -> None:
    state = LudoEngine.create_initial_state([("p1", "red", 0), ("p2", "green", 1)])
    roll = LudoEngine.apply_roll(state, "p1", 4)
    assert roll.valid_token_indices == []
    assert roll.turn_advanced is True
    assert roll.next_player_id == "p2"
    assert state.current_player.player_id == "p2"


def test_three_consecutive_sixes_penalty_skips_turn() -> None:
    state = LudoEngine.create_initial_state([("p1", "red", 0), ("p2", "green", 1)])
    # First 6
    LudoEngine.apply_roll(state, "p1", 6)
    LudoEngine.apply_move(state, "p1", 0)
    # Second 6
    LudoEngine.apply_roll(state, "p1", 6)
    LudoEngine.apply_move(state, "p1", 1)
    # Third 6 -> penalty!
    roll3 = LudoEngine.apply_roll(state, "p1", 6)
    assert roll3.penalty_triggered is True
    assert roll3.turn_advanced is True
    assert state.current_player.player_id == "p2"
    assert state.consecutive_sixes == 0


def test_wrong_player_roll_rejected() -> None:
    state = LudoEngine.create_initial_state([("p1", "red", 0), ("p2", "green", 1)])
    with pytest.raises(LudoRuleError, match="not this player's turn"):
        LudoEngine.apply_roll(state, "p2", 6)


def test_player_count_validation() -> None:
    with pytest.raises(LudoRuleError):
        LudoEngine.create_initial_state([("p1", "red", 0)])
    with pytest.raises(LudoRuleError):
        LudoEngine.create_initial_state(
            [("p1", "red", 0), ("p2", "green", 1), ("p3", "yellow", 2), ("p4", "blue", 3), ("p5", "red", 4)]
        )


def test_full_win_and_ranking_detection() -> None:
    state = LudoEngine.create_initial_state([("p1", "red", 0), ("p2", "green", 1)])
    for i in range(4):
        tok = state.players[0].tokens[i]
        tok.position = 56 if i == 0 else FINISH_POSITION
        tok.state = "home_path" if i == 0 else "finished"
        tok.is_safe = True

    LudoEngine.apply_roll(state, "p1", 1)
    move = LudoEngine.apply_move(state, "p1", 0)
    assert move.reached_home is True
    assert move.player_finished_rank == 1
    assert move.game_finished is True
    assert state.rankings == ["p1", "p2"]
    assert state.turn_phase == "finished"
    assert to_global_square("red", 52) is None
