# User Acceptance Testing (UAT) Report — LODU

Generated: `2026-12-26`

| UAT Scenario | Acceptance Criteria | Verification | Status |
| --- | --- | --- | --- |
| Fair Play Ludo Rules | 2–4 players, unlock on 6, safe stars, capture, extra turns, 3-sixes penalty, exact finish, ranking | `test_ludo_engine.py` (8/8 passed) | Pass (Backend) |
| Remote Dice Override (Single) | Admin forces 1–6 in controlled room; consumed exactly once | `test_phase3_api.py` & `test_phase4_ws.py` | Pass |
| Remote Dice Sequence | Ordered sequence executes FIFO for target player | `test_phase3_api.py` | Pass |
| Cancel Pending Command | Pending command cancelled cleanly; consumed command returns `409` | `test_phase3_api.py` | Pass |
| Random Fallback | When no pending command exists, fair CSPRNG returns 1–6 | `test_phase3_api.py` | Pass |
| Fair Play Protection | Admin cannot toggle control or queue commands in Fair Play rooms | DB `CHECK` constraint + API `403` | Pass |
| Player Transparency | Controlled rooms visibly labeled; command provenance hidden from players | REST/WS payloads & Flutter/Admin UI | Pass |
| Reconnection Sync | Reconnecting socket recovers authoritative snapshot via `state.sync_request` | `test_phase4_ws.py` | Pass |
| Admin Dashboard Build | All 11 pages & Remote Dice Control Center compile cleanly | `tsc -b && vite build` (2.23s) | Pass |
| Mobile App Runtime UAT | Interactive touch test on Android/iOS emulator | Pending local Flutter SDK install | Pending |
