"""Idempotent seed script for RBAC roles, permissions, default game settings,
and an optional super admin read exclusively from environment variables.

Usage:
    python database/seeds/seed.py
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from argon2 import PasswordHasher
from sqlalchemy import select

from app.infrastructure.db.models import (
    AdminUser,
    AdminUserRole,
    GameSettings,
    Permission,
    Role,
    RolePermission,
)
from app.infrastructure.db.session import async_session_factory

ph = PasswordHasher()

PERMISSIONS: list[tuple[str, str]] = [
    ("dashboard:read", "View admin dashboard KPIs and live overview"),
    ("players:read", "View registered player accounts and stats"),
    ("players:manage", "Activate or suspend player accounts"),
    ("rooms:read", "View all game rooms and live game boards"),
    ("rooms:manage", "Create controlled rooms and pause/resume/restart games"),
    ("dice_control:read", "View dice commands and remote control status"),
    ("dice_control:write", "Toggle remote dice control and set/cancel dice commands"),
    ("logs:dice:read", "View dice roll activity logs"),
    ("logs:audit:read", "View admin audit logs"),
    ("settings:manage", "Update global default Ludo game rules"),
]

ROLES: dict[str, tuple[str, list[str]]] = {
    "super_admin": (
        "Full administrative access including RBAC, settings, and controlled rooms",
        [code for code, _ in PERMISSIONS],
    ),
    "game_operator": (
        "Can manage controlled rooms and issue/cancel remote dice commands",
        [
            "dashboard:read",
            "players:read",
            "rooms:read",
            "rooms:manage",
            "dice_control:read",
            "dice_control:write",
            "logs:dice:read",
        ],
    ),
    "auditor": (
        "Read-only access to live games, dice activity logs, and admin audit logs",
        [
            "dashboard:read",
            "players:read",
            "rooms:read",
            "dice_control:read",
            "logs:dice:read",
            "logs:audit:read",
        ],
    ),
    "support": (
        "Player support role with read access to players and rooms",
        ["dashboard:read", "players:read", "rooms:read", "logs:dice:read"],
    ),
}


async def run_seed() -> None:
    async with async_session_factory() as session:
        # 1. Permissions
        perm_map: dict[str, Permission] = {}
        for code, description in PERMISSIONS:
            perm = await session.scalar(select(Permission).where(Permission.code == code))
            if perm is None:
                perm = Permission(code=code, description=description)
                session.add(perm)
                await session.flush()
            perm_map[code] = perm

        # 2. Roles & mappings
        role_map: dict[str, Role] = {}
        for role_name, (description, perm_codes) in ROLES.items():
            role = await session.scalar(select(Role).where(Role.name == role_name))
            if role is None:
                role = Role(name=role_name, description=description)
                session.add(role)
                await session.flush()
            role_map[role_name] = role

            for code in perm_codes:
                perm = perm_map[code]
                existing = await session.scalar(
                    select(RolePermission).where(
                        RolePermission.role_id == role.id,
                        RolePermission.permission_id == perm.id,
                    )
                )
                if existing is None:
                    session.add(RolePermission(role_id=role.id, permission_id=perm.id))

        # 3. Global default game settings (room_id IS NULL)
        default_settings = await session.scalar(
            select(GameSettings).where(GameSettings.room_id.is_(None))
        )
        if default_settings is None:
            session.add(GameSettings(room_id=None))

        # 4. Optional initial super admin from environment (never hardcoded)
        admin_username = os.getenv("SEED_ADMIN_USERNAME", "").strip()
        admin_email = os.getenv("SEED_ADMIN_EMAIL", "").strip().lower()
        admin_password = os.getenv("SEED_ADMIN_PASSWORD", "")

        if admin_username and admin_email and admin_password and "change_me" not in admin_password:
            existing_admin = await session.scalar(
                select(AdminUser).where(AdminUser.email == admin_email)
            )
            if existing_admin is None:
                admin = AdminUser(
                    username=admin_username,
                    email=admin_email,
                    password_hash=ph.hash(admin_password),
                    full_name="Initial Super Admin",
                    is_active=True,
                    is_superadmin=True,
                )
                session.add(admin)
                await session.flush()
                session.add(
                    AdminUserRole(
                        admin_user_id=admin.id,
                        role_id=role_map["super_admin"].id,
                    )
                )

        await session.commit()
        print("Seed completed successfully.")


if __name__ == "__main__":
    asyncio.run(run_seed())
