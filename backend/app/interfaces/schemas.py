"""Strict Pydantic v2 request/response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ── Auth ─────────────────────────────────────────────────────────────────────
class RegisterRequest(StrictModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_]+$")
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str | None = Field(default=None, min_length=1, max_length=80)


class LoginRequest(StrictModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(StrictModel):
    refresh_token: str = Field(min_length=16, max_length=256)


class TokenPairResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class UserProfileResponse(BaseModel):
    id: UUID
    username: str
    email: str
    display_name: str
    avatar_url: str | None
    is_online: bool
    total_games: int
    total_wins: int
    total_captures: int


class UpdateProfileRequest(StrictModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=80)
    avatar_url: str | None = Field(default=None, max_length=500)


# ── Rooms & Gameplay ─────────────────────────────────────────────────────────
RoomMode = Literal["local", "vs_computer", "online_fair", "private_fair", "controlled"]


class CreateRoomRequest(StrictModel):
    name: str = Field(min_length=2, max_length=120)
    mode: RoomMode = "online_fair"
    max_players: int = Field(default=4, ge=2, le=4)
    is_private: bool = False
    passcode: str | None = Field(default=None, min_length=4, max_length=16)


class JoinRoomRequest(StrictModel):
    passcode: str | None = Field(default=None, max_length=16)
    display_name: str | None = Field(default=None, max_length=80)


class ReadyToggleRequest(StrictModel):
    is_ready: bool


class MoveTokenRequest(StrictModel):
    token_index: int = Field(ge=0, le=3)


class PlayerPublicDTO(BaseModel):
    id: UUID
    user_id: UUID | None
    display_name: str
    color: str
    seat_index: int
    is_bot: bool
    is_connected: bool
    is_ready: bool


class RoomResponse(BaseModel):
    id: UUID
    room_code: str
    name: str
    mode: str
    status: str
    max_players: int
    is_private: bool
    is_controlled: bool
    remote_control_enabled: bool
    players: list[PlayerPublicDTO] = []
    created_at: datetime


# ── Admin & Remote Dice Control ──────────────────────────────────────────────
class AdminMeResponse(BaseModel):
    id: UUID
    username: str
    email: str
    full_name: str
    is_superadmin: bool
    roles: list[str]
    permissions: list[str]


class AdminCreateRoomRequest(StrictModel):
    name: str = Field(min_length=2, max_length=120)
    max_players: int = Field(default=4, ge=2, le=4)
    remote_control_enabled: bool = True


class ToggleControlRequest(StrictModel):
    enabled: bool


class PlayerStatusUpdateRequest(StrictModel):
    is_active: bool


class SetDiceCommandRequest(StrictModel):
    target_player_id: UUID
    value: int = Field(ge=1, le=6)
    reason: str | None = Field(default=None, max_length=300)


class SetDiceSequenceRequest(StrictModel):
    target_player_id: UUID
    values: list[int] = Field(min_length=1, max_length=20)
    reason: str | None = Field(default=None, max_length=300)


class DiceCommandResponse(BaseModel):
    id: UUID
    room_id: UUID
    session_id: UUID
    target_player_id: UUID
    forced_value: int
    sequence_group_id: UUID | None
    sequence_order: int
    status: str
    reason: str | None
    created_at: datetime
    consumed_at: datetime | None


class UpdateGlobalSettingsRequest(StrictModel):
    dice_unlock_value: int | None = Field(default=None, ge=1, le=6)
    extra_turn_on_six: bool | None = None
    extra_turn_on_capture: bool | None = None
    extra_turn_on_home: bool | None = None
    three_sixes_penalty: bool | None = None
    allow_safe_zone_stacking: bool | None = None
    turn_timeout_seconds: int | None = Field(default=None, ge=10, le=300)
    reconnect_grace_seconds: int | None = Field(default=None, ge=15, le=300)
