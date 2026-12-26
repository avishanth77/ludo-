"""Append-only audit logging helper (never logs passwords or raw JWTs)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.db.models import AuditLog


async def record_audit(
    db: AsyncSession,
    *,
    actor_type: str,
    actor_id: UUID | None,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    room_id: UUID | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
    payload: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_type=actor_type,
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        room_id=room_id,
        ip_address=ip_address,
        user_agent=user_agent,
        request_id=request_id,
        payload=payload or {},
    )
    db.add(entry)
    return entry
