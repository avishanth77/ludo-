"""FastAPI dependencies for player/admin JWT authentication and RBAC."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, Header
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ProblemError
from app.core.security import decode_access_token
from app.infrastructure.db.models import (
    AdminUser,
    AdminUserRole,
    Permission,
    Role,
    RolePermission,
    User,
)
from app.infrastructure.db.session import get_db_session


@dataclass(frozen=True)
class AdminPrincipal:
    admin: AdminUser
    roles: set[str]
    permissions: set[str]


def _extract_bearer(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise ProblemError(
            status=401,
            title="Unauthorized",
            detail="Missing or invalid Authorization header.",
            code="missing_token",
        )
    token = authorization[7:].strip()
    if not token:
        raise ProblemError(
            status=401,
            title="Unauthorized",
            detail="Empty bearer token.",
            code="empty_token",
        )
    return token


async def get_current_player(
    authorization: Annotated[str | None, Header()] = None,
    db: AsyncSession = Depends(get_db_session),
) -> User:
    raw = _extract_bearer(authorization)
    try:
        claims = decode_access_token(raw, expected_type="user")
        user_id = UUID(claims["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise ProblemError(
            status=401,
            title="Unauthorized",
            detail="Invalid or expired access token.",
            code="invalid_token",
        )

    user = await db.scalar(select(User).where(User.id == user_id))
    if user is None or not user.is_active:
        raise ProblemError(
            status=401,
            title="Unauthorized",
            detail="Account is inactive or does not exist.",
            code="inactive_user",
        )
    return user


async def resolve_admin_roles_permissions(
    db: AsyncSession,
    admin: AdminUser,
) -> tuple[set[str], set[str]]:
    role_rows = (
        await db.execute(
            select(Role.name, Role.id)
            .join(AdminUserRole, AdminUserRole.role_id == Role.id)
            .where(AdminUserRole.admin_user_id == admin.id)
        )
    ).all()
    role_names = {r[0] for r in role_rows}
    role_ids = [r[1] for r in role_rows]

    perms: set[str] = set()
    if role_ids:
        perm_rows = (
            await db.execute(
                select(Permission.code)
                .join(RolePermission, RolePermission.permission_id == Permission.id)
                .where(RolePermission.role_id.in_(role_ids))
            )
        ).scalars().all()
        perms = set(perm_rows)

    if admin.is_superadmin:
        all_perms = (await db.execute(select(Permission.code))).scalars().all()
        perms.update(all_perms)
    return role_names, perms


async def get_current_admin(
    authorization: Annotated[str | None, Header()] = None,
    db: AsyncSession = Depends(get_db_session),
) -> AdminPrincipal:
    raw = _extract_bearer(authorization)
    try:
        claims = decode_access_token(raw, expected_type="admin")
        admin_id = UUID(claims["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise ProblemError(
            status=401,
            title="Unauthorized",
            detail="Invalid or expired admin access token.",
            code="invalid_admin_token",
        )

    admin = await db.scalar(select(AdminUser).where(AdminUser.id == admin_id))
    if admin is None or not admin.is_active:
        raise ProblemError(
            status=401,
            title="Unauthorized",
            detail="Admin account is inactive or does not exist.",
            code="inactive_admin",
        )
    roles, permissions = await resolve_admin_roles_permissions(db, admin)
    return AdminPrincipal(admin=admin, roles=roles, permissions=permissions)


def require_admin_permissions(*required: str):
    async def _dependency(
        principal: Annotated[AdminPrincipal, Depends(get_current_admin)],
    ) -> AdminPrincipal:
        if not set(required).issubset(principal.permissions):
            raise ProblemError(
                status=403,
                title="Forbidden",
                detail="Insufficient permissions for this action.",
                code="insufficient_permissions",
            )
        return principal

    return _dependency
