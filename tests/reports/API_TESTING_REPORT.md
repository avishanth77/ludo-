# API Testing Report — LODU

Generated: `2026-12-26`

## Verified Endpoints & Contracts
- **Error Format:** RFC 9457 Problem Details (`application/problem+json`) with `type`, `title`, `status`, `detail`, `instance`, `request_id`.
- **Player Auth (`/api/v1/auth/*`):** Register (`201`), Login (`200` / `401`), Refresh Rotation (`200`), Reuse Theft Detection (`401` family revocation).
- **Rooms & Gameplay (`/api/v1/rooms/*`, `/api/v1/games/*`):** Create, join, start, state snapshot (`403` for non-participants), authoritative roll with required `Idempotency-Key` (`200`, duplicate cached, admin provenance stripped), move validation.
- **Admin & Dice Control (`/api/v1/admin/*`):** Login, RBAC enforcement (`403` for read-only auditor), Fair Play Mode lock (`403`), single command (`201`), sequence (`201`), cancel pending (`200`) / consumed (`409`).
- **Rate Limiting:** Auth brute-force returns `429` with `RateLimit-Limit`, `RateLimit-Remaining`, `RateLimit-Reset`, and `Retry-After`.
- **WebSocket (`/ws/*`):** Invalid JWT closes `4401`; live dice & move broadcasting verified with separate player vs admin projections.

## Test Evidence
- `tests/integration/test_phase3_api.py` → **3/3 passed**
- `tests/integration/test_phase4_ws.py` → **2/2 passed**
- `tests/integration/test_phase6_security.py` → **5/5 passed**
