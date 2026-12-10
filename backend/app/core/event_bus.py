"""In-process asyncio EventBus with SQLite persistence and WebSocket broadcast."""

import asyncio
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional, Set
from fastapi import WebSocket

from app.core.logging import get_logger
from app.database import transaction
from app.models.schemas import EventType

logger = get_logger(__name__)

EventHandler = Callable[[Dict[str, Any]], Awaitable[None]]


class EventBus:
    """Persists events to SQLite and broadcasts them to all connected WebSocket clients."""

    def __init__(self) -> None:
        """Initialize subscriber registries and active WebSocket client set."""
        self._subscribers: Dict[str, List[EventHandler]] = {}
        self._wildcard_subscribers: List[EventHandler] = []
        self._websockets: Set[WebSocket] = set()
        self._ws_lock = asyncio.Lock()

    def subscribe(self, event_type: Optional[str], handler: EventHandler) -> None:
        """Register an async callback for a specific event type or wildcard (None)."""
        if event_type is None:
            self._wildcard_subscribers.append(handler)
        else:
            self._subscribers.setdefault(event_type, []).append(handler)

    async def register_ws(self, ws: WebSocket) -> None:
        """Add an accepted WebSocket connection to the broadcast set."""
        async with self._ws_lock:
            self._websockets.add(ws)

    async def unregister_ws(self, ws: WebSocket) -> None:
        """Remove a closed WebSocket connection from the broadcast set."""
        async with self._ws_lock:
            self._websockets.discard(ws)

    async def broadcast_raw(self, message: Dict[str, Any]) -> None:
        """Broadcast a JSON-serializable envelope to all live WebSocket clients."""
        async with self._ws_lock:
            clients = list(self._websockets)
        if not clients:
            return
        payload = json.dumps(message, default=str)
        dead: List[WebSocket] = []
        for ws in clients:
            try:
                await ws.send_text(payload)
            except Exception as exc:
                logger.debug("Removing disconnected WebSocket client: %s", exc)
                dead.append(ws)
        if dead:
            async with self._ws_lock:
                for ws in dead:
                    self._websockets.discard(ws)

    async def publish(
        self,
        event_type: EventType | str,
        source_agent: str,
        operation_id: str,
        payload: Optional[Dict[str, Any]] = None,
        reasoning: str = "",
        target_agent: Optional[str] = None,
        db_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Persist an event to SQLite, broadcast over WebSocket, and notify subscribers."""
        etype = event_type.value if isinstance(event_type, EventType) else str(event_type)
        event = {
            "event_id": str(uuid.uuid4()),
            "operation_id": operation_id,
            "event_type": etype,
            "source_agent": source_agent,
            "target_agent": target_agent,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": payload or {},
            "reasoning": reasoning,
        }

        with transaction(db_path) as conn:
            conn.execute(
                """
                INSERT INTO event_logs
                    (event_id, operation_id, event_type, source_agent, target_agent, timestamp, payload_json, reasoning)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event["event_id"],
                    event["operation_id"],
                    event["event_type"],
                    event["source_agent"],
                    event["target_agent"],
                    event["timestamp"],
                    json.dumps(event["payload"], default=str),
                    event["reasoning"],
                ),
            )

        await self.broadcast_raw({"type": "EVENT", "data": event})

        handlers = list(self._wildcard_subscribers) + list(self._subscribers.get(etype, []))
        for h in handlers:
            try:
                await h(event)
            except Exception as exc:
                logger.error("Event handler error for %s: %s", etype, exc)

        return event


event_bus = EventBus()
