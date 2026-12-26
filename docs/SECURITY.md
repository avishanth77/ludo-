# Security Architecture

- **Password Hashing:** Argon2id (`argon2-cffi`), never plaintext or silent truncation.
- **JWT Isolation:** Separate signing keys and audiences for players (`ludo-mobile`) and admins (`ludo-admin`). Access tokens expire in 15 minutes.
- **Refresh Token Rotation:** Only SHA-256 hashes are stored in `refresh_tokens`; reuse of a rotated token revokes the entire token family.
- **RBAC:** Fine-grained permissions enforced via FastAPI dependencies on every admin route.
- **Fair Play Mode Lock:** Enforced in domain logic AND PostgreSQL `CHECK (NOT (remote_control_enabled AND mode != 'controlled'))`.
- **Single-Use Command Integrity:** Row-level locking (`SELECT ... FOR UPDATE`), unique `dice_command_id` FK on `dice_rolls`, and unique `idempotency_key` constraints.
- **WebSocket Security:** Mandatory JWT authentication handshake + room membership check before subscription.
- **Audit Logging:** Append-only `audit_logs` records all admin actions, dice command creations/consumptions/cancellations, control toggles, and failed logins without logging raw tokens or passwords.
- **Secrets Hygiene:** No hardcoded credentials; all secrets come from environment variables documented in `.env.example`.
