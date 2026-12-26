"""In-process WebSocket connection manager with separate player/admin projections.

Note: For multi-replica horizontal scaling, pair this manager with Redis pub/sub
using the REDIS_URL environment variable.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from fastapi import WebSocket


def build_event_envelope(
    *,
    event: str,
    payload: dict[str, Any],
    room_id: str | None = None,
    session_id: str | None = None,
    seq: int = 0,
) -> dict[str, Any]:
    return {
        "event": event,
        "event_id": str(uuid4()),
        "version": 1,
        "room_id": room_id,
        "session_id": session_id,
        "seq": seq,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "payload": payload,
    }


class ConnectionManager:
    def __init__(self) -> None:
        self._room_players: dict[str, dict[UUID, WebSocket]] = {}
        self._room_admins: dict[str, set[WebSocket]] = {}
        self._dashboard_admins: set[WebSocket] = set()

    def connect_player(self, room_code: str, user_id: UUID, ws: WebSocket) -> None:
        self._room_players.setdefault(room_code.upper(), {})[user_id] = ws

    def disconnect_player(self, room_code: str, user_id: UUID) -> None:
        room = self._room_players.get(room_code.upper())
        if room is not None:
            room.pop(user_id, None)
            if not room:
                self._room_players.pop(room_code.upper(), None)

    def connect_admin_room(self, room_id: str, ws: WebSocket) -> None:
        self._room_admins.setdefault(room_id, set()).add(ws)

    def disconnect_admin_room(self, room_id: str, ws: WebSocket) -> None:
        admins = self._room_admins.get(room_id)
        if admins is not None:
            admins.discard(ws)
            if not admins:
                self._room_admins.pop(room_id, None)

    def connect_dashboard(self, ws: WebSocket) -> None:
        self._dashboard_admins.add(ws)

    def disconnect_dashboard(self, ws: WebSocket) -> None:
        self._dashboard_admins.discard(ws)

    async def broadcast_to_room_players(
        self,
        room_code: str,
        message: dict[str, Any],
    ) -> None:
        targets = list(self._room_players.get(room_code.upper(), {}).items())
        for uid, ws in targets:
            try:
                await ws.send_json(message)
            except Exception:
                self.disconnect_player(room_code, uid)

    async def broadcast_to_room_admins(
        self,
        room_id: str,
        message: dict[str, Any],
    ) -> None:
        targets = list(self._room_admins.get(room_id, set()))
        for ws in targets:
            try:
                await ws.send_json(message)
            except Exception:
                self.disconnect_admin_room(room_id, ws)

    async def broadcast_dashboard(self, message: dict[str, Any]) -> None:
        targets = list(self._dashboard_admins)
        for ws in targets:
            try:
                await ws.send_json(message)
            except Exception:
                self.disconnect_dashboard(ws)

    async def broadcast_dice_roll(
        self,
        *,
        room_code: str,
        room_id: str,
        session_id: str,
        seq: int,
        roll_result: dict[str, Any],
    ) -> None:
        """Broadcast dice result with admin-only provenance stripped from player payload."""
        player_payload = {
            k: v
            for k, v in roll_result.items()
            if not k.endswith("_admin_only")
        }
        await self.broadcast_to_room_players(
            room_code,
            build_event_envelope(
                event="dice.rolled",
                payload=player_payload,
                room_id=room_id,
                session_id=session_id,
                seq=seq,
            ),
        )
        await self.broadcast_to_room_admins(
            room_id,
            build_event_envelope(
                event="dice.rolled",
                payload=roll_result,
                room_id=room_id,
                session_id=session_id,
                seq=seq,
            ),
        )


ws_manager = ConnectionManager()
