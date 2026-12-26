# Ludo Game with Remote Dice Control

A complete, open-source Ludo platform featuring a **Flutter + Flame** mobile application (Android & iOS), a **React + Vite + Tailwind CSS** web admin panel with real-time **Remote Dice Control** for designated controlled rooms, and an authoritative **Python FastAPI** backend backed by **PostgreSQL 16**, **Redis 7**, and **WebSockets**.

> **Fair Play Transparency:** Remote dice overrides are **strictly forbidden** in Fair Play Mode (`online_fair`, `private_fair`) and are enforced at both the API and database constraint levels. Controlled game rooms (`mode = 'controlled'`) display a permanent, un-hideable badge to all participating players and record every override in an append-only audit log.

## Repository Structure

```text
LODU/
├── mobile_app/     # Flutter + Flame + Riverpod (Android/iOS)
├── admin_panel/    # React + Vite + Tailwind CSS + TypeScript (SaaS dashboard)
├── backend/        # FastAPI (Clean / Hexagonal Architecture)
├── database/       # Alembic async migrations & idempotent RBAC/settings seeds
├── tests/          # Unit, integration, E2E (Playwright), shared vectors & reports
└── docs/           # Full architecture, API, WS, security, roadmap & status docs
```

## Quick Start (Local Docker)

1. Copy environment template and generate strong secrets:
   ```bash
   cp .env.example .env
   ```
2. Start PostgreSQL, Redis, FastAPI backend, and Admin Panel:
   ```bash
   docker compose up -d --build
   ```
3. Run database migrations and seed RBAC roles/permissions:
   ```bash
   docker compose exec backend alembic -c /database/alembic.ini upgrade head
   docker compose exec backend python /database/seeds/seed.py
   ```
4. Access:
   - Backend API docs: `http://localhost:8000/docs`
   - Admin Panel: `http://localhost:5173`

## Documentation Index

- [AGENTS.md](AGENTS.md)
- [Project Context](docs/PROJECT_CONTEXT.md)
- [Requirements](docs/REQUIREMENTS.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [API Documentation](docs/API_DOCUMENTATION.md)
- [WebSocket Events](docs/WEBSOCKET_EVENTS.md)
- [Roadmap](docs/ROADMAP.md)
- [Implementation Status](docs/IMPLEMENTATION_STATUS.md)
- [Testing Guide](docs/TESTING.md)
- [Security Architecture](docs/SECURITY.md)
- [Changelog](docs/CHANGELOG.md)
- [Next Steps](docs/NEXT_STEPS.md)
