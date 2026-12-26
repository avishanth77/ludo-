# Testing Strategy & Verification

## Test Layers
1. **Shared Rule Vectors (`tests/shared_vectors/`):** Canonical JSON scenarios executed against both the Python backend engine and the Dart mobile engine.
2. **Unit Tests (`tests/unit/`):** Pure Ludo engine mechanics, safe zones, captures, extra turns, 3-sixes penalty, win ranking, dice command policy.
3. **Integration Tests (`tests/integration/`):** FastAPI endpoints, auth/JWT/RBAC, Fair Play Mode lock, single-use dice command consumption, sequences, cancellation, random fallback, duplicate request idempotency, WebSocket sync & reconnection.
4. **End-to-End Tests (`tests/e2e/`):** Playwright tests driving the React admin panel and simulated multiplayer rooms.
5. **Mobile Tests (`mobile_app/test/`):** Flutter unit & widget tests (requires Flutter SDK).

## Required Reports (`tests/reports/`)
- `TEST_CASE_REPORT.md`
- `BUG_REPORT.md`
- `UAT_REPORT.md`
- `API_TESTING_REPORT.md`
- `SECURITY_TESTING_REPORT.md`
