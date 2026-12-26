# Next Steps

1. Complete Phase 1 schema verification and commit Git checkpoint (`phase-1: setup, database schema, and docs`).
2. Proceed to **Phase 2**:
   - Create shared Ludo rule test vectors (`tests/shared_vectors/ludo_rules.json`).
   - Implement the pure Python Ludo engine (`backend/app/domain/ludo_engine/`) and pass unit tests.
   - Implement the mirrored pure Dart Ludo engine, Flame board, and all 12 mobile screen scaffolds (`mobile_app/`).
3. When convenient locally:
   - Start Docker Desktop to run live PostgreSQL 16 / Redis 7 migrations and integration tests.
   - Install Flutter SDK to run `flutter analyze` and `flutter test` on `mobile_app/`.
