"""Canonical Ludo board geometry constants (shared with Flutter pure-Dart engine)."""

COLORS: tuple[str, ...] = ("red", "green", "yellow", "blue")

TRACK_LENGTH: int = 52
HOME_BASE_POSITION: int = -1
HOME_PATH_START: int = 52
FINISH_POSITION: int = 57
TOKENS_PER_PLAYER: int = 4

# Starting global track index for each color on the 52-square shared outer ring
START_OFFSETS: dict[str, int] = {
    "red": 0,
    "green": 13,
    "yellow": 26,
    "blue": 39,
}

# 4 start squares + 4 star safe zones
SAFE_GLOBAL_SQUARES: frozenset[int] = frozenset({0, 8, 13, 21, 26, 34, 39, 47})


def to_global_square(color: str, relative_position: int) -> int | None:
    """Map a color's relative position (0..51) to the shared 52-square ring, or None."""
    if not (0 <= relative_position < HOME_PATH_START):
        return None
    return (START_OFFSETS[color] + relative_position) % TRACK_LENGTH


def position_to_state(position: int) -> str:
    if position == HOME_BASE_POSITION:
        return "home_base"
    if 0 <= position < HOME_PATH_START:
        return "active"
    if HOME_PATH_START <= position < FINISH_POSITION:
        return "home_path"
    if position == FINISH_POSITION:
        return "finished"
    raise ValueError(f"Invalid token position: {position}")


def is_position_safe(color: str, position: int) -> bool:
    if position == HOME_BASE_POSITION or position >= HOME_PATH_START:
        return True
    global_sq = to_global_square(color, position)
    return global_sq in SAFE_GLOBAL_SQUARES
