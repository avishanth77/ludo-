from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utcnow

JSONType = JSON().with_variant(JSONB(), "postgresql")


class User(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "users"

    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(80), nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    is_online: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"), index=True)
    total_games: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    total_wins: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    total_captures: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    game_players: Mapped[list[GamePlayer]] = relationship(back_populates="user", lazy="raise")


class AdminUser(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "admin_users"

    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    is_superadmin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    role_links: Mapped[list[AdminUserRole]] = relationship(
        back_populates="admin_user",
        cascade="all, delete-orphan",
        lazy="raise",
    )


class Role(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "roles"

    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")

    permission_links: Mapped[list[RolePermission]] = relationship(
        back_populates="role",
        cascade="all, delete-orphan",
        lazy="raise",
    )
    admin_links: Mapped[list[AdminUserRole]] = relationship(
        back_populates="role",
        cascade="all, delete-orphan",
        lazy="raise",
    )


class Permission(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "permissions"

    code: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")

    role_links: Mapped[list[RolePermission]] = relationship(
        back_populates="permission",
        cascade="all, delete-orphan",
        lazy="raise",
    )


class RolePermission(Base):
    __tablename__ = "role_permissions"

    role_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True
    )
    permission_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True
    )

    role: Mapped[Role] = relationship(back_populates="permission_links", lazy="raise")
    permission: Mapped[Permission] = relationship(back_populates="role_links", lazy="raise")


class AdminUserRole(Base):
    __tablename__ = "admin_user_roles"

    admin_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("admin_users.id", ondelete="CASCADE"), primary_key=True
    )
    role_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True
    )

    admin_user: Mapped[AdminUser] = relationship(back_populates="role_links", lazy="raise")
    role: Mapped[Role] = relationship(back_populates="admin_links", lazy="raise")


class RefreshToken(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "refresh_tokens"
    __table_args__ = (
        CheckConstraint("subject_type IN ('user', 'admin')", name="ck_refresh_subject_type"),
        Index("idx_refresh_family", "family_id"),
        Index("idx_refresh_subject", "subject_type", "subject_id"),
    )

    subject_type: Mapped[str] = mapped_column(String(16), nullable=False)
    subject_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    family_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )


class GameRoom(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "game_rooms"
    __table_args__ = (
        CheckConstraint(
            "mode IN ('local', 'vs_computer', 'online_fair', 'private_fair', 'controlled')",
            name="ck_room_mode",
        ),
        CheckConstraint(
            "status IN ('waiting', 'in_progress', 'paused', 'completed', 'cancelled')",
            name="ck_room_status",
        ),
        CheckConstraint("max_players BETWEEN 2 AND 4", name="ck_room_max_players"),
        CheckConstraint(
            "NOT (remote_control_enabled AND mode != 'controlled')",
            name="ck_room_control_only_in_controlled_mode",
        ),
        Index("idx_rooms_status_mode", "status", "mode"),
    )

    room_code: Mapped[str] = mapped_column(String(10), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    host_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_by_admin_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True
    )
    mode: Mapped[str] = mapped_column(String(24), nullable=False, default="online_fair")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="waiting")
    max_players: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    is_private: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    remote_control_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    passcode_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)

    players: Mapped[list[GamePlayer]] = relationship(
        back_populates="room", cascade="all, delete-orphan", lazy="raise"
    )
    sessions: Mapped[list[GameSession]] = relationship(
        back_populates="room", cascade="all, delete-orphan", lazy="raise"
    )
    settings: Mapped[GameSettings | None] = relationship(
        back_populates="room", uselist=False, cascade="all, delete-orphan", lazy="raise"
    )


class GameSettings(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "game_settings"
    __table_args__ = (
        CheckConstraint("dice_unlock_value BETWEEN 1 AND 6", name="ck_settings_unlock_val"),
        CheckConstraint("turn_timeout_seconds BETWEEN 10 AND 300", name="ck_settings_turn_timeout"),
        CheckConstraint("reconnect_grace_seconds BETWEEN 15 AND 300", name="ck_settings_reconnect_grace"),
    )

    room_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("game_rooms.id", ondelete="CASCADE"),
        unique=True,
        nullable=True,
    )
    dice_unlock_value: Mapped[int] = mapped_column(Integer, nullable=False, default=6, server_default=text("6"))
    extra_turn_on_six: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    extra_turn_on_capture: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    extra_turn_on_home: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    three_sixes_penalty: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    allow_safe_zone_stacking: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    turn_timeout_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=30, server_default=text("30"))
    reconnect_grace_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=60, server_default=text("60"))

    room: Mapped[GameRoom | None] = relationship(back_populates="settings", lazy="raise")


class GamePlayer(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "game_players"
    __table_args__ = (
        CheckConstraint("color IN ('red', 'green', 'yellow', 'blue')", name="ck_player_color"),
        CheckConstraint("seat_index BETWEEN 0 AND 3", name="ck_player_seat"),
        UniqueConstraint("room_id", "color", name="uq_player_room_color"),
        UniqueConstraint("room_id", "seat_index", name="uq_player_room_seat"),
        Index("idx_players_room", "room_id"),
        Index("idx_players_user", "user_id"),
    )

    room_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("game_rooms.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    display_name: Mapped[str] = mapped_column(String(80), nullable=False)
    color: Mapped[str] = mapped_column(String(16), nullable=False)
    seat_index: Mapped[int] = mapped_column(Integer, nullable=False)
    is_bot: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    is_connected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    is_ready: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    room: Mapped[GameRoom] = relationship(back_populates="players", lazy="raise")
    user: Mapped[User | None] = relationship(back_populates="game_players", lazy="raise")
    tokens: Mapped[list[PlayerToken]] = relationship(back_populates="player", lazy="raise")


class GameSession(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "game_sessions"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'paused', 'finished', 'aborted')", name="ck_session_status"),
        CheckConstraint(
            "turn_phase IN ('awaiting_roll', 'awaiting_move', 'finished')",
            name="ck_session_turn_phase",
        ),
        CheckConstraint(
            "last_dice_value IS NULL OR (last_dice_value BETWEEN 1 AND 6)",
            name="ck_session_last_dice",
        ),
        UniqueConstraint("room_id", "session_number", name="uq_session_room_number"),
        Index("idx_sessions_room_status", "room_id", "status"),
    )

    room_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("game_rooms.id", ondelete="CASCADE"), nullable=False
    )
    session_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    current_turn_player_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("game_players.id", ondelete="SET NULL"), nullable=True
    )
    current_turn_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    turn_phase: Mapped[str] = mapped_column(String(24), nullable=False, default="awaiting_roll")
    consecutive_sixes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_dice_value: Mapped[int | None] = mapped_column(Integer, nullable=True)
    event_seq: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    room: Mapped[GameRoom] = relationship(back_populates="sessions", lazy="raise")
    tokens: Mapped[list[PlayerToken]] = relationship(
        back_populates="session", cascade="all, delete-orphan", lazy="raise"
    )
    dice_rolls: Mapped[list[DiceRoll]] = relationship(
        back_populates="session", cascade="all, delete-orphan", lazy="raise"
    )
    dice_commands: Mapped[list[DiceCommand]] = relationship(
        back_populates="session", cascade="all, delete-orphan", lazy="raise"
    )
    results: Mapped[list[GameResult]] = relationship(
        back_populates="session", cascade="all, delete-orphan", lazy="raise"
    )


class PlayerToken(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "player_tokens"
    __table_args__ = (
        CheckConstraint("token_index BETWEEN 0 AND 3", name="ck_token_index"),
        CheckConstraint(
            "state IN ('home_base', 'active', 'home_path', 'finished')",
            name="ck_token_state",
        ),
        CheckConstraint("position BETWEEN -1 AND 57", name="ck_token_position"),
        UniqueConstraint("session_id", "player_id", "token_index", name="uq_token_session_player_idx"),
        Index("idx_tokens_session_player", "session_id", "player_id"),
    )

    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("game_sessions.id", ondelete="CASCADE"), nullable=False
    )
    player_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("game_players.id", ondelete="CASCADE"), nullable=False
    )
    token_index: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False, default="home_base")
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=-1)
    is_safe: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))

    session: Mapped[GameSession] = relationship(back_populates="tokens", lazy="raise")
    player: Mapped[GamePlayer] = relationship(back_populates="tokens", lazy="raise")


class DiceCommand(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "dice_commands"
    __table_args__ = (
        CheckConstraint("forced_value BETWEEN 1 AND 6", name="ck_dice_cmd_value"),
        CheckConstraint("sequence_order >= 0", name="ck_dice_cmd_seq_order"),
        CheckConstraint(
            "status IN ('pending', 'consumed', 'cancelled', 'expired')",
            name="ck_dice_cmd_status",
        ),
        Index(
            "idx_dice_cmd_lookup",
            "session_id",
            "target_player_id",
            "status",
            "sequence_order",
            "created_at",
        ),
    )

    room_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("game_rooms.id", ondelete="CASCADE"), nullable=False
    )
    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("game_sessions.id", ondelete="CASCADE"), nullable=False
    )
    target_player_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("game_players.id", ondelete="CASCADE"), nullable=False
    )
    admin_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("admin_users.id", ondelete="RESTRICT"), nullable=False
    )
    forced_value: Mapped[int] = mapped_column(Integer, nullable=False)
    sequence_group_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    sequence_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_by_admin_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    session: Mapped[GameSession] = relationship(back_populates="dice_commands", lazy="raise")


class DiceRoll(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "dice_rolls"
    __table_args__ = (
        CheckConstraint("value BETWEEN 1 AND 6", name="ck_dice_roll_value"),
        CheckConstraint("source IN ('random', 'remote_control')", name="ck_dice_roll_source"),
        Index("idx_rolls_session_time", "session_id", "rolled_at"),
    )

    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("game_sessions.id", ondelete="CASCADE"), nullable=False
    )
    player_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("game_players.id", ondelete="CASCADE"), nullable=False
    )
    turn_number: Mapped[int] = mapped_column(Integer, nullable=False)
    value: Mapped[int] = mapped_column(Integer, nullable=False)
    source: Mapped[str] = mapped_column(String(24), nullable=False, default="random")
    dice_command_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("dice_commands.id", ondelete="SET NULL"),
        unique=True,
        nullable=True,
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    rolled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )

    session: Mapped[GameSession] = relationship(back_populates="dice_rolls", lazy="raise")


class GameTurn(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "game_turns"
    __table_args__ = (
        CheckConstraint(
            "action IN ('rolled', 'moved', 'auto_skipped', 'penalty_reset', 'timeout_skipped')",
            name="ck_turn_action",
        ),
        Index("idx_turns_session_num", "session_id", "turn_number"),
    )

    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("game_sessions.id", ondelete="CASCADE"), nullable=False
    )
    player_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("game_players.id", ondelete="CASCADE"), nullable=False
    )
    turn_number: Mapped[int] = mapped_column(Integer, nullable=False)
    dice_roll_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("dice_rolls.id", ondelete="SET NULL"), nullable=True
    )
    selected_token_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("player_tokens.id", ondelete="SET NULL"), nullable=True
    )
    from_position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    to_position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    captured_token_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("player_tokens.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    extra_turn_awarded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class GameResult(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "game_results"
    __table_args__ = (
        CheckConstraint("rank BETWEEN 1 AND 4", name="ck_result_rank"),
        CheckConstraint("tokens_finished BETWEEN 0 AND 4", name="ck_result_tokens_finished"),
        UniqueConstraint("session_id", "player_id", name="uq_result_session_player"),
        UniqueConstraint("session_id", "rank", name="uq_result_session_rank"),
        Index("idx_results_player_finished", "player_id", "finished_at"),
    )

    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("game_sessions.id", ondelete="CASCADE"), nullable=False
    )
    player_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("game_players.id", ondelete="CASCADE"), nullable=False
    )
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    tokens_finished: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    captures_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sixes_rolled: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    finished_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )

    session: Mapped[GameSession] = relationship(back_populates="results", lazy="raise")


class AuditLog(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "audit_logs"
    __table_args__ = (
        CheckConstraint("actor_type IN ('admin', 'user', 'system')", name="ck_audit_actor_type"),
        Index("idx_audit_room_time", "room_id", "created_at"),
        Index("idx_audit_action_time", "action", "created_at"),
        Index("idx_audit_actor_time", "actor_id", "created_at"),
    )

    actor_type: Mapped[str] = mapped_column(String(16), nullable=False)
    actor_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    room_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("game_rooms.id", ondelete="SET NULL"), nullable=True
    )
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )
