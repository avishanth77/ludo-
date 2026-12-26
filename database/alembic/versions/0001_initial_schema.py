"""Initial normalized schema for Ludo Game with Remote Dice Control.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-26
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create all normalized tables from SQLAlchemy 2.0 metadata
    # (Users, AdminUsers, Roles, Permissions, RolePermissions, AdminUserRoles,
    # RefreshTokens, GameRooms, GameSettings, GamePlayers, GameSessions,
    # PlayerTokens, DiceCommands, DiceRolls, GameTurns, GameResults, AuditLogs).
    from app.infrastructure.db import models  # noqa: F401
    from app.infrastructure.db.base import Base

    bind = op.get_bind()
    Base.metadata.create_all(bind=bind, checkfirst=True)


def downgrade() -> None:
    from app.infrastructure.db import models  # noqa: F401
    from app.infrastructure.db.base import Base

    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind, checkfirst=True)
