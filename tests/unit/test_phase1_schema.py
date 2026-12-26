from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.schema import CreateTable

from app.infrastructure.db.base import Base
from app.infrastructure.db.models import (  # noqa: F401
    AdminUser,
    AdminUserRole,
    AuditLog,
    DiceCommand,
    DiceRoll,
    GamePlayer,
    GameResult,
    GameRoom,
    GameSession,
    GameSettings,
    GameTurn,
    Permission,
    PlayerToken,
    RefreshToken,
    Role,
    RolePermission,
    User,
)

EXPECTED_TABLES = {
    "users",
    "admin_users",
    "roles",
    "permissions",
    "role_permissions",
    "admin_user_roles",
    "refresh_tokens",
    "game_rooms",
    "game_settings",
    "game_players",
    "game_sessions",
    "player_tokens",
    "dice_commands",
    "dice_rolls",
    "game_turns",
    "game_results",
    "audit_logs",
}


def test_all_expected_tables_registered() -> None:
    assert EXPECTED_TABLES.issubset(set(Base.metadata.tables.keys()))


def test_postgresql_ddl_compiles_for_all_tables() -> None:
    pg_dialect = postgresql.dialect()
    for table_name in EXPECTED_TABLES:
        table = Base.metadata.tables[table_name]
        ddl = str(CreateTable(table).compile(dialect=pg_dialect))
        assert f"CREATE TABLE {table_name}" in ddl


def test_fair_play_check_constraint_blocks_remote_control_in_fair_mode(tmp_path: Path) -> None:
    db_file = tmp_path / "test_constraints.db"
    engine = create_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(engine)

    with engine.begin() as conn:
        inspector = inspect(conn)
        assert EXPECTED_TABLES.issubset(set(inspector.get_table_names()))

    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO game_rooms (id, room_code, name, mode, status, max_players, is_private, remote_control_enabled) "
                    "VALUES (:id, 'FAIR01', 'Fair Room', 'online_fair', 'waiting', 4, 0, 1)"
                ),
                {"id": uuid4().hex},
            )

    # Allowed in controlled mode
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO game_rooms (id, room_code, name, mode, status, max_players, is_private, remote_control_enabled) "
                "VALUES (:id, 'CTRL01', 'Controlled Room', 'controlled', 'waiting', 4, 0, 1)"
            ),
            {"id": uuid4().hex},
        )
        row = conn.execute(select(GameRoom.room_code, GameRoom.remote_control_enabled)).first()
        assert row == ("CTRL01", True)

    engine.dispose()
