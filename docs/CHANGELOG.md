# Changelog

## [1.0.0] — 2026-12-26 (Phase 7)
### Added
- Authored Playwright E2E test configuration and admin panel workflow spec (`tests/e2e/playwright.config.ts`, `tests/e2e/admin_panel.spec.ts`).
- Generated all 5 required QA and security reports in `tests/reports/`: `TEST_CASE_REPORT.md`, `BUG_REPORT.md`, `UAT_REPORT.md`, `API_TESTING_REPORT.md`, and `SECURITY_TESTING_REPORT.md`.
- Updated `IMPLEMENTATION_STATUS.md`, `CHANGELOG.md`, and `NEXT_STEPS.md` to reflect full Phase 1–7 completion.

## [0.6.0] — 2026-12-26 (Phase 6)
### Added
- Implemented sliding-window rate limiting middleware (`backend/app/core/rate_limit.py`) with per-route limits and RFC-compliant `RateLimit-*` / `Retry-After` headers.
- Wired rate limiting into `backend/app/main.py` respecting `RATE_LIMIT_ENABLED`.
- Added OWASP security test suite (`tests/integration/test_phase6_security.py`) verifying headers, mass-assignment rejection, `alg=none` & expired JWT rejection, login rate limiting, secret-free audit logs, and cross-room access denial (`19/19` pytest passing).

## [0.5.0] — 2026-12-26 (Phase 5)
### Added
- Built complete React + Vite + Tailwind CSS + TypeScript SaaS admin panel (`admin_panel/`) with 3-layer CSS tokens, auth context, REST API client, live SVG Ludo board preview, and all 11 required pages.
- Implemented the full **Remote Dice Control Center** (`RemoteDiceControlPage.tsx`) with room selector, WS live connection pill, Fair Play locked toggle, 4 color-coded player cards with turn badge, 6 clickable dice buttons, sequence queue builder, pending command cancel list, real-time activity feed, and pause/resume/restart controls.
- Verified production build (`tsc -b && vite build`) passes cleanly in 2.23s.

## [0.4.0] — 2026-12-26 (Phase 4)
### Added
- Built `ConnectionManager` (`backend/app/interfaces/ws_manager.py`) with isolated player/admin event projections (admin-only provenance stripped from player events).
- Built authenticated WebSocket endpoints (`/ws/rooms/{room_code}`, `/ws/admin/rooms/{room_id}`, `/ws/admin/dashboard`) in `backend/app/interfaces/routers/ws.py` with `4401` close on invalid auth, live dice/move broadcasting, admin dice command/toggle events, and `state.sync_request` reconnection recovery.
- Added `tests/integration/test_phase4_ws.py` (`16/16` total pytest tests passing).

## [0.3.0] — 2026-12-26 (Phase 3)
### Added
- Implemented Argon2id password hashing, isolated player/admin JWTs, refresh token rotation with reuse revocation, and RBAC dependencies (`backend/app/core/security.py`, `backend/app/interfaces/deps.py`).
- Added RFC 9457 Problem Details error handling (`backend/app/core/errors.py`) and security headers middleware (`backend/app/main.py`).
- Implemented authoritative game service (`backend/app/application/game_service.py`) with atomic single-use remote dice command consumption, hard Fair Play Mode guard, CSPRNG fallback, and audit logging.
- Implemented all REST routers (`auth.py`, `rooms.py`, `admin.py`) and verified with `tests/integration/test_phase3_api.py` (`14/14` total pytest tests passing).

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
