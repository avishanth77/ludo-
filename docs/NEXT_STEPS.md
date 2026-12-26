# Next Steps (Post Phase 7)

All 7 development phases are implemented and committed. To run the complete live stack end-to-end on this workstation:

1. **Start Docker Desktop** and launch PostgreSQL 16, Redis 7, FastAPI, and Admin Panel:
   ```bash
   cp .env.example .env
   # Set strong JWT keys and SEED_ADMIN_* values in .env
   docker compose up -d --build
   docker compose exec backend alembic -c /database/alembic.ini upgrade head
   docker compose exec backend python /database/seeds/seed.py
   ```
2. **Install Flutter SDK** to run mobile tests and build Android APKs:
   ```bash
   cd mobile_app
   flutter pub get
   flutter analyze
   flutter test
   flutter build apk --debug
   ```
3. **Run Playwright E2E** against the live admin panel:
   ```bash
   npx playwright test tests/e2e/admin_panel.spec.ts
   ```
4. **Before public production launch:** Enable TLS (`HTTPS`/`WSS`), configure Redis-backed rate limiting & WS pub/sub for multi-replica deployments, and complete a macOS/Xcode build for iOS `.ipa`.
