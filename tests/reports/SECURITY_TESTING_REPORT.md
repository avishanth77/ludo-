# Security Testing Report — LODU

Generated: `2026-12-26`

## Controls Verified by Automated Tests
| Control | Result | Evidence |
| --- | --- | --- |
| Password hashing (Argon2id) | Pass | `backend/app/core/security.py`, auth integration tests |
| JWT algorithm pinning & `alg=none` rejection | Pass | `test_alg_none_and_expired_jwt_rejected` (`401`) |
| Expired JWT rejection | Pass | `test_alg_none_and_expired_jwt_rejected` (`401`) |
| Isolated player vs admin JWT audiences | Pass | Player token rejected on admin route (`401`) |
| Refresh token rotation & reuse revocation | Pass | `test_player_auth_and_refresh_reuse_detection` |
| RBAC least privilege | Pass | Read-only auditor blocked from write routes (`403`) |
| Fair Play Mode hard lock (DB + API + WS) | Pass | `ck_room_control_only_in_controlled_mode` + `403` |
| Mass-assignment protection (`extra="forbid"`) | Pass | `test_mass_assignment_extra_fields_rejected` (`422`) |
| Cross-room / IDOR isolation | Pass | `test_cross_room_access_denied` (`403`) |
| Login brute-force rate limiting (`429`) | Pass | `test_login_rate_limiting_and_no_secret_in_audit_logs` |
| Security headers (`nosniff`, `DENY`, `Referrer-Policy`) | Pass | `test_security_headers_present` |
| Secret-free append-only audit logs | Pass | Verified password plaintext absent from `audit_logs.payload` |
| Zero hardcoded credentials in source | Pass | All secrets/admin seeds read from environment variables |

## Production Recommendations Before Public Launch
1. Replace `InMemoryRateLimiter` and in-process `ConnectionManager` with Redis-backed implementations when deploying >1 backend replica.
2. Enforce TLS (`HTTPS` / `WSS`), HTTP-only secure refresh cookies for web admin, and strong random secrets from a vault/secret manager.
3. Run PostgreSQL 16 container tests with `docker compose up -d` to verify live `SELECT ... FOR UPDATE` concurrency under load.
