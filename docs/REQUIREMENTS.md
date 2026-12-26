# Functional & Non-Functional Requirements

## Game Modes
1. **Local Multiplayer** — 2–4 players pass-and-play on one device.
2. **Play Against Computer** — 1 human + 1–3 AI bots.
3. **Online Multiplayer (Fair Play)** — Matchmade/public room, CSPRNG dice only.
4. **Private Room (Fair Play)** — Code-protected room, CSPRNG dice only.
5. **Controlled Game Mode** — Explicitly labeled room allowing authorized admin dice overrides.

## Ludo Mechanics
- Four colors: Red, Green, Yellow, Blue; four tokens per player; 2–4 players.
- Unlock value configurable (default 6).
- Safe zones (starting squares & starred squares).
- Opponent token capture sends opponent token back to base (position `-1`).
- Extra turns on rolling 6, capturing opponent, or reaching home (configurable).
- Optional 3-consecutive-sixes penalty.
- Exact roll required to enter finish slot (position `57`).
- Winner detection & ranking (1st through 4th).
- Automatic reconnection with authoritative state snapshot.

## Remote Dice Control Requirements
- Admin can view active rooms, select room/player, set next dice (1–6), queue dice sequence, toggle remote control ON/OFF, cancel pending command, view turn/history/live positions.
- Each command is consumed **exactly once** atomically.
- If no pending command exists, backend falls back to fair CSPRNG dice.
- Every controlled roll and admin action is recorded in `audit_logs`.
- Never allowed in Fair Play Mode; controlled rooms are visibly flagged to all players.
