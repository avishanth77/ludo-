# System Architecture

## Architectural Style
Clean / Hexagonal Architecture with strict separation between pure game rules, application use cases, infrastructure adapters, and HTTP/WebSocket interfaces.

```mermaid
flowchart TB
    Mobile["Flutter + Flame Mobile App"] <-->|HTTPS + WSS| Edge["FastAPI REST & WS Gateway"]
    Admin["React + Vite + Tailwind Admin"] <-->|HTTPS + WSS| Edge
    Edge --> UseCases["Application Use Cases"]
    UseCases --> Domain["Pure Ludo Engine & Policies"]
    UseCases --> PG[("PostgreSQL 16")]
    UseCases --> Redis[("Redis 7")]
```

## Key Layers
- `backend/app/domain/` — Framework-free Ludo engine, board coordinates, safe zones, capture/win logic.
- `backend/app/application/` — Auth, room management, authoritative dice control, turn orchestration, admin services.
- `backend/app/infrastructure/` — SQLAlchemy 2.0 async ORM, Alembic migrations, Argon2id hashing, JWT signer/verifier, CSPRNG, Redis rate limiter & WS pub/sub.
- `backend/app/interfaces/` — FastAPI routers (`/api/v1/*`), WebSocket handlers (`/ws/*`), Pydantic v2 DTOs, RFC 9457 error handlers.

## Concurrency & Authority Guarantees
1. Dice rolls execute inside a PostgreSQL transaction with `SELECT ... FOR UPDATE` on `game_sessions` and the oldest pending `dice_commands` row matching `(session_id, target_player_id)`.
2. Duplicate roll and command requests are blocked via unique `idempotency_key` columns.
3. `dice_rolls.dice_command_id` is `UNIQUE`, guaranteeing single-use consumption at the database layer.
4. Admin-only dice provenance (`source`, `dice_command_id`) is projected only to `/ws/admin/*` sockets; players always see the room-level Controlled badge when `mode == 'controlled'`.
