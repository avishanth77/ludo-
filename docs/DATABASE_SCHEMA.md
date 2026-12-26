# Database Schema

Engine: **PostgreSQL 16** (ORM: SQLAlchemy 2.0 async, Migrations: Alembic).
All primary keys are `UUID`; all timestamps are `TIMESTAMPTZ` (UTC).

## Tables (17 Total)
1. `users` — Registered mobile players, Argon2id password hash, online flag, aggregate stats.
2. `admin_users` — Separate admin accounts with superadmin & MFA flags.
3. `roles` — `super_admin`, `game_operator`, `auditor`, `support`.
4. `permissions` — Fine-grained permission codes (`dice_control:write`, `rooms:manage`, etc.).
5. `role_permissions` — Many-to-many join between roles and permissions.
6. `admin_user_roles` — Many-to-many join between admin users and roles.
7. `refresh_tokens` — Hashed rotating refresh tokens with family revocation tracking.
8. `game_rooms` — Room metadata, 6-char `room_code`, `mode`, `status`, `remote_control_enabled`.
   - Constraint: `CHECK (NOT (remote_control_enabled AND mode != 'controlled'))`.
9. `game_settings` — Global default (`room_id IS NULL`) or per-room Ludo rule variations.
10. `game_players` — Seated players (2–4) per room with unique `(room_id, color)` and `(room_id, seat_index)`.
11. `game_sessions` — Active/finished match instance, current turn player, phase, consecutive sixes, `event_seq`, optimistic `version`.
12. `player_tokens` — Four tokens per player (`position`: `-1` base, `0..51` shared track, `52..57` home path/finish).
13. `dice_commands` — Admin-queued forced values (1–6), optional `sequence_group_id` + `sequence_order`, status lifecycle (`pending` → `consumed` | `cancelled` | `expired`), unique `idempotency_key`.
14. `dice_rolls` — Authoritative roll log (`random` vs `remote_control`), unique `dice_command_id`, unique `idempotency_key`.
15. `game_turns` — Complete turn-by-turn move, capture, skip, and penalty log.
16. `game_results` — Final player rankings (1–4) and match stats per session.
17. `audit_logs` — Append-only security & admin action trail (JSONB payload, IP, user agent, request ID).

Source of truth: [models.py](../backend/app/infrastructure/db/models.py) and [0001_initial_schema.py](../database/alembic/versions/0001_initial_schema.py).
