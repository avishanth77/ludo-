"""Player authentication & profile endpoints."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.audit import record_audit
from app.core.config import get_settings
from app.core.errors import ProblemError
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.infrastructure.db.models import GamePlayer, GameResult, GameRoom, GameSession, RefreshToken, User
from app.infrastructure.db.session import get_db_session
from app.interfaces.deps import get_current_player
from app.interfaces.schemas import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPairResponse,
    UpdateProfileRequest,
    UserProfileResponse,
)

router = APIRouter(tags=["Player Auth & Profile"])


async def _issue_player_tokens(db: AsyncSession, user: User) -> TokenPairResponse:
    settings = get_settings()
    access, expires_in = create_access_token(subject_id=user.id, subject_type="user")
    raw_refresh, refresh_hash = generate_refresh_token()
    db.add(
        RefreshToken(
            subject_type="user",
            subject_id=user.id,
            token_hash=refresh_hash,
            family_id=uuid4(),
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days),
        )
    )
    return TokenPairResponse(access_token=access, refresh_token=raw_refresh, expires_in=expires_in)


@router.post("/auth/register", response_model=TokenPairResponse, status_code=201)
async def register_player(
    body: RegisterRequest,
    db: AsyncSession = Depends(get_db_session),
) -> TokenPairResponse:
    email_norm = body.email.lower().strip()
    existing = await db.scalar(
        select(User).where((User.email == email_norm) | (User.username == body.username))
    )
    if existing is not None:
        raise ProblemError(
            status=409,
            title="Conflict",
            detail="An account with that email or username already exists.",
        )

    user = User(
        username=body.username,
        email=email_norm,
        password_hash=hash_password(body.password),
        display_name=(body.display_name or body.username).strip(),
        is_online=True,
        last_seen_at=datetime.now(timezone.utc),
    )
    db.add(user)
    await db.flush()
    tokens = await _issue_player_tokens(db, user)
    await db.commit()
    return tokens


@router.post("/auth/login", response_model=TokenPairResponse)
async def login_player(
    body: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db_session),
) -> TokenPairResponse:
    email_norm = body.email.lower().strip()
    user = await db.scalar(select(User).where(User.email == email_norm))
    if user is None or not user.is_active or not verify_password(body.password, user.password_hash):
        await record_audit(
            db,
            actor_type="user",
            actor_id=user.id if user else None,
            action="auth.login_failed",
            entity_type="user",
            ip_address=request.client.host if request.client else None,
            payload={"email_attempted": email_norm},
        )
        await db.commit()
        raise ProblemError(status=401, title="Unauthorized", detail="Invalid credentials.")

    user.is_online = True
    user.last_seen_at = datetime.now(timezone.utc)
    tokens = await _issue_player_tokens(db, user)
    await db.commit()
    return tokens


@router.post("/auth/refresh", response_model=TokenPairResponse)
async def refresh_player_token(
    body: RefreshRequest,
    db: AsyncSession = Depends(get_db_session),
) -> TokenPairResponse:
    digest = hash_refresh_token(body.refresh_token)
    rt = await db.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == digest,
            RefreshToken.subject_type == "user",
        )
    )
    now = datetime.now(timezone.utc)
    if rt is None:
        raise ProblemError(status=401, title="Unauthorized", detail="Invalid refresh token.")

    # Reuse detection: if already revoked, revoke entire family immediately
    if rt.revoked_at is not None:
        await db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == rt.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        await db.commit()
        raise ProblemError(status=401, title="Unauthorized", detail="Refresh token reuse detected.")

    expires_at = rt.expires_at if rt.expires_at.tzinfo else rt.expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        raise ProblemError(status=401, title="Unauthorized", detail="Refresh token expired.")

    user = await db.scalar(select(User).where(User.id == rt.subject_id))
    if user is None or not user.is_active:
        raise ProblemError(status=401, title="Unauthorized", detail="Account inactive.")

    # Atomic rotation
    rt.revoked_at = now
    settings = get_settings()
    access, expires_in = create_access_token(subject_id=user.id, subject_type="user")
    raw_new, new_hash = generate_refresh_token()
    db.add(
        RefreshToken(
            subject_type="user",
            subject_id=user.id,
            token_hash=new_hash,
            family_id=rt.family_id,
            expires_at=now + timedelta(days=settings.refresh_token_expire_days),
        )
    )
    await db.commit()
    return TokenPairResponse(access_token=access, refresh_token=raw_new, expires_in=expires_in)


@router.post("/auth/logout", status_code=204)
async def logout_player(
    body: RefreshRequest,
    db: AsyncSession = Depends(get_db_session),
) -> None:
    digest = hash_refresh_token(body.refresh_token)
    rt = await db.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == digest,
            RefreshToken.subject_type == "user",
        )
    )
    if rt is not None:
        now = datetime.now(timezone.utc)
        await db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == rt.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        await db.commit()


@router.get("/users/me", response_model=UserProfileResponse)
async def get_me(user: Annotated[User, Depends(get_current_player)]) -> UserProfileResponse:
    return UserProfileResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        display_name=user.display_name,
        avatar_url=user.avatar_url,
        is_online=user.is_online,
        total_games=user.total_games,
        total_wins=user.total_wins,
        total_captures=user.total_captures,
    )


@router.patch("/users/me", response_model=UserProfileResponse)
async def update_me(
    body: UpdateProfileRequest,
    user: Annotated[User, Depends(get_current_player)],
    db: AsyncSession = Depends(get_db_session),
) -> UserProfileResponse:
    if body.display_name is not None:
        user.display_name = body.display_name.strip()
    if body.avatar_url is not None:
        user.avatar_url = body.avatar_url.strip()
    await db.commit()
    return UserProfileResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        display_name=user.display_name,
        avatar_url=user.avatar_url,
        is_online=user.is_online,
        total_games=user.total_games,
        total_wins=user.total_wins,
        total_captures=user.total_captures,
    )


@router.get("/users/me/matches")
async def get_my_matches(
    user: Annotated[User, Depends(get_current_player)],
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    rows = (
        await db.execute(
            select(GameResult, GameSession, GameRoom)
            .join(GamePlayer, GamePlayer.id == GameResult.player_id)
            .join(GameSession, GameSession.id == GameResult.session_id)
            .join(GameRoom, GameRoom.id == GameSession.room_id)
            .where(GamePlayer.user_id == user.id)
            .order_by(GameResult.finished_at.desc())
            .limit(50)
        )
    ).all()
    return {
        "items": [
            {
                "session_id": str(sess.id),
                "room_code": room.room_code,
                "room_mode": room.mode,
                "rank": res.rank,
                "tokens_finished": res.tokens_finished,
                "captures_count": res.captures_count,
                "duration_seconds": res.duration_seconds,
                "finished_at": res.finished_at.isoformat(),
            }
            for res, sess, room in rows
        ]
    }
