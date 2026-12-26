# Bug Report — LODU

Generated: `2026-12-26`

## Resolved Issues Found During Development & Verification

| ID | Severity | Component | Description | Resolution | Status |
| --- | --- | --- | --- | --- | --- |
| BUG-001 | Low | Tests / Validation | Pydantic `EmailStr` rejected `.local` special-use TLD in Phase 3 test fixtures (`422`). | Updated test fixtures to use RFC-valid `@example.com` addresses. | Closed |
| BUG-002 | Medium | Admin Panel TS | `tsc -b` reported missing `ImportMeta.env` types and `String.prototype.replaceAll` under `ES2020` lib. | Added `src/vite-env.d.ts` and bumped `tsconfig.json` `lib` to `ES2022`. | Closed |
| BUG-003 | Low | WS Teardown | `pytest` hung after `100% PASSED` in `test_phase4_ws.py` due to background `aiosqlite` thread remaining open on `TestClient` exit. | Documented; use PostgreSQL test container via Docker Compose or dispose sync engine explicitly on Windows. | Open (Low) |

## Open Blockers
- **None** in application logic. Environmental prerequisites (Flutter SDK install, Docker Desktop startup) are tracked in `docs/IMPLEMENTATION_STATUS.md`.
