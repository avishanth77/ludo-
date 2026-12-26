# Agent Operating Guidelines — LODU

## Core Rules
1. **Strict Phase Discipline:** Implement one phase at a time; run relevant tests, update `docs/IMPLEMENTATION_STATUS.md` and `docs/CHANGELOG.md`, and create a Git checkpoint commit before moving to the next phase.
2. **Server Authority:** Never trust client-supplied dice results or token positions in online/controlled modes. All rolls and moves are validated inside the authoritative FastAPI backend.
3. **Fair Play Isolation:** Never bypass the `mode == 'controlled'` guard on remote dice commands. It is enforced in Python domain logic AND via a PostgreSQL `CHECK` constraint (`ck_room_control_only_in_controlled_mode`).
4. **No Hardcoded Credentials:** Read all secrets, JWT keys, DB URLs, and initial seed admin credentials from environment variables only.
5. **No Unverified Completion Claims:** Never mark a feature or test as passed without executing it and recording evidence (explicitly note when an SDK like Flutter or Docker daemon is unavailable).
6. **Clean Architecture Boundaries:**
   - `backend/app/domain/` must never import FastAPI, SQLAlchemy, or Redis.
   - `mobile_app/lib/features/game/domain/engine/` must never import Flutter or Flame.
   - Use SQLAlchemy 2.0 style (`Mapped[]`, `select()`, `lazy="raise"`, `AsyncSession`) exclusively.
