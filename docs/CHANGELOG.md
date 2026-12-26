# Changelog

## [0.2.0] — 2026-12-26 (Phase 2)
### Added
- Added canonical shared Ludo rule vectors (`tests/shared_vectors/ludo_rules.json`).
- Implemented pure, framework-free Python Ludo engine (`backend/app/domain/ludo_engine/`) covering 2–4 players, unlocking, safe zones, captures, extra turns, 3-sixes penalty, exact finish, and rankings (`8/8` unit tests passing).
- Scaffolded Flutter + Flame + Riverpod mobile app (`mobile_app/`) with mirrored pure-Dart engine, Flame 15×15 board, `ludo_engine_test.dart`, and all 12 required screens with transparent Controlled Room badges.

## [0.1.0] — 2026-12-26 (Phase 1)
### Added
- Initialized Git repository and mono-repo folder structure (`mobile_app/`, `admin_panel/`, `backend/`, `database/`, `tests/`, `docs/`).
- Added `docker-compose.yml` (PostgreSQL 16, Redis 7, FastAPI backend, Admin Panel), `.env.example`, `.gitignore`, and `backend/Dockerfile`.
- Implemented SQLAlchemy 2.0 async ORM models for all 17 normalized tables with constraints and composite indexes.
- Added Alembic async configuration (`database/alembic.ini`, `env.py`, `0001_initial_schema.py`) and idempotent RBAC/settings seed script (`database/seeds/seed.py`).
- Authored all 14 core project documentation files.
