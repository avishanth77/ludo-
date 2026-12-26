# Project Context

## Overview
**Ludo Game with Remote Dice Control** is a full-stack real-time multiplayer board game platform with:
- A cross-platform **Flutter + Flame + Riverpod** mobile app for Android and iOS.
- A **React + Vite + Tailwind CSS** SaaS-style web admin dashboard.
- An authoritative **FastAPI + PostgreSQL 16 + Redis 7 + WebSocket** backend.

## Why It Exists
The platform supports standard Fair Play Ludo matches (local, vs AI, online, private) alongside explicitly designated **Controlled Game Rooms** where an authorized administrator can remotely queue deterministic dice values for QA, live demos, tournaments/broadcast testing, or supervised controlled sessions—with full player disclosure and immutable audit logging.

## Environment Constraints
- Local Windows dev environment has Git `2.52`, Python `3.14.3`, `uv` `0.14.0`, Node `25.2.1`, npm `11.6.2`, Docker CLI `29.8.2`, and Android SDK.
- Flutter/Dart SDKs must be installed locally to run `flutter analyze`/`flutter test`/APK builds.
- iOS `.ipa` compilation requires macOS/Xcode or a cloud macOS CI runner.
- All dependencies are free and open-source.
