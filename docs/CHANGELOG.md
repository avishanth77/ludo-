# Changelog

## [0.1.0] — 2026-12-26 (Phase 1)
### Added
- Initialized Git repository and mono-repo folder structure (`mobile_app/`, `admin_panel/`, `backend/`, `database/`, `tests/`, `docs/`).
- Added `docker-compose.yml` (PostgreSQL 16, Redis 7, FastAPI backend, Admin Panel), `.env.example`, `.gitignore`, and `backend/Dockerfile`.
- Implemented SQLAlchemy 2.0 async ORM models for all 17 normalized tables with constraints and composite indexes.
- Added Alembic async configuration (`database/alembic.ini`, `env.py`, `0001_initial_schema.py`) and idempotent RBAC/settings seed script (`database/seeds/seed.py`).
- Authored all 14 core project documentation files.
