# WebSocket Events Protocol

## Channels
- `wss://<host>/ws/rooms/{room_code}` — Player room & live match sync.
- `wss://<host>/ws/admin/rooms/{room_id}` — Admin live board & remote dice control channel.
- `wss://<host>/ws/admin/dashboard` — Admin dashboard KPI delta stream.

## Authentication Handshake
JWT is supplied via `Sec-WebSocket-Protocol` bearer subprotocol or an initial `{ "event": "auth", "token": "..." }` frame. Unauthenticated sockets close with code `4401` within 5 seconds.

## Standard Event Envelope
```json
{
  "event": "dice.rolled",
  "event_id": "uuid",
  "version": 1,
  "room_id": "uuid",
  "session_id": "uuid",
  "seq": 42,
  "timestamp": "2026-12-26T09:10:00Z",
  "payload": {}
}
```

## Client → Server Events
- `ping`
- `player.ready` (`{ "is_ready": true }`)
- `dice.roll` (`{ "idempotency_key": "uuid" }`)
- `token.move` (`{ "token_index": 0, "idempotency_key": "uuid" }`)
- `state.sync_request` (`{ "last_seen_seq": 38 }`)
- Admin only: `dice.command.set`, `dice.command.cancel`, `room.control.toggle`

## Server → Client Events
- `connection.ready` (authoritative full snapshot + `seq` + `is_controlled`)
- `room.updated`
- `game.started`
- `turn.changed`
- `dice.rolled` (`source` & `command_id` included **only** on admin socket)
- `token.moved`
- `game.paused`, `game.resumed`, `game.restarted`, `game.finished`
- `player.connection_changed`
- Admin only: `dice.command.updated`, `dashboard.stats.updated`
- `error` (`{ "code": "...", "message": "...", "request_id": "..." }`)
