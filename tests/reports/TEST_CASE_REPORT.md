# Test Case Report — LODU

Generated: `2026-12-26`

## Executed Automated Tests Summary

| Suite | File | Executed | Passed | Failed | Notes |
| --- | --- | ---: | ---: | ---: | --- |
| Unit — Schema & Constraints | `tests/unit/test_phase1_schema.py` | 3 | 3 | 0 | Registered tables, PostgreSQL DDL compile, Fair Play `CHECK` constraint |
| Unit — Pure Ludo Engine | `tests/unit/test_ludo_engine.py` | 8 | 8 | 0 | Shared rule vectors, unlocking, safe zones, captures, 3-sixes penalty, win ranking, zero framework imports |
| Integration — Auth, RBAC & Dice Control | `tests/integration/test_phase3_api.py` | 3 | 3 | 0 | Refresh reuse revocation, Fair Play 403, RBAC 403, single-use override, idempotency, sequence, cancel/409, random fallback, audit logs |
| Integration — WebSocket Real-Time | `tests/integration/test_phase4_ws.py` | 2 | 2 | 0 | `4401` unauth close, WS controlled dice sync, provenance stripping, reconnect `state.sync_request` |
| Integration — OWASP Security | `tests/integration/test_phase6_security.py` | 5 | 5 | 0 | Headers, mass-assignment 422, `alg=none`/expired JWT 401, `429` rate limiting, secret-free audit logs, cross-room 403 |
| Build — Admin Panel (TS + Vite) | `admin_panel/` | 1 | 1 | 0 | `tsc -b && vite build` passed in 2.23s |
| **Total Executed** | | **22** | **22** | **0** | |

## Not Yet Executed (Environment Prerequisites)
- **Flutter Tests (`mobile_app/test/ludo_engine_test.dart`):** Blocked until Flutter/Dart SDK is installed locally.
- **PostgreSQL 16 + Redis 7 Live Migration & Locking Tests:** Blocked until Docker Desktop engine is started locally (SQLite was used for integration runs).
- **Playwright Live E2E (`tests/e2e/admin_panel.spec.ts`):** Requires running backend + admin dev server + `SEED_ADMIN_EMAIL`/`SEED_ADMIN_PASSWORD`.
