# REST API Documentation (`/api/v1`)

Errors follow **RFC 9457 Problem Details** (`application/problem+json`).
Write endpoints that mutate dice or gameplay state require an `Idempotency-Key` header.

## Player Auth & Profile
- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/refresh`
- `POST /api/v1/auth/logout`
- `GET /api/v1/users/me`
- `PATCH /api/v1/users/me`
- `GET /api/v1/users/me/matches`

## Rooms & Gameplay
- `GET /api/v1/rooms`
- `POST /api/v1/rooms`
- `GET /api/v1/rooms/{room_code}`
- `POST /api/v1/rooms/{room_code}/join`
- `POST /api/v1/rooms/{room_code}/leave`
- `POST /api/v1/rooms/{room_code}/ready`
- `POST /api/v1/rooms/{room_code}/start`
- `GET /api/v1/games/{session_id}/state`
- `POST /api/v1/games/{session_id}/roll`
- `POST /api/v1/games/{session_id}/move`
- `GET /api/v1/games/{session_id}/results`

## Admin Auth & RBAC
- `POST /api/v1/admin/auth/login`
- `POST /api/v1/admin/auth/refresh`
- `POST /api/v1/admin/auth/logout`
- `GET /api/v1/admin/me`

## Admin Dashboard, Rooms & Remote Dice Control
- `GET /api/v1/admin/dashboard/stats`
- `GET /api/v1/admin/players`
- `PATCH /api/v1/admin/players/{user_id}/status`
- `GET /api/v1/admin/rooms`
- `POST /api/v1/admin/rooms`
- `GET /api/v1/admin/rooms/{room_id}/live`
- `POST /api/v1/admin/rooms/{room_id}/control`
- `POST /api/v1/admin/rooms/{room_id}/pause`
- `POST /api/v1/admin/rooms/{room_id}/resume`
- `POST /api/v1/admin/rooms/{room_id}/restart`
- `POST /api/v1/admin/rooms/{room_id}/dice-commands`
- `POST /api/v1/admin/rooms/{room_id}/dice-commands/sequence`
- `GET /api/v1/admin/rooms/{room_id}/dice-commands`
- `DELETE /api/v1/admin/dice-commands/{command_id}`
- `GET /api/v1/admin/logs/dice`
- `GET /api/v1/admin/logs/audit`
- `GET /api/v1/admin/history`
- `GET /api/v1/admin/settings`
- `PATCH /api/v1/admin/settings`
