"""WebSocket endpoint with initial full state snapshot and live event streaming."""

import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.event_bus import event_bus
from app.services.state_service import build_dashboard_state

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/events")
async def websocket_events(websocket: WebSocket) -> None:
    await websocket.accept()
    await event_bus.register_ws(websocket)
    try:
        snapshot = build_dashboard_state()
        await websocket.send_text(json.dumps({"type": "STATE_SNAPSHOT", "data": snapshot}, default=str))
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_text(json.dumps({"type": "PONG"}))
            elif msg == "sync":
                snapshot = build_dashboard_state()
                await websocket.send_text(json.dumps({"type": "STATE_SNAPSHOT", "data": snapshot}, default=str))
    except WebSocketDisconnect:
        pass
    finally:
        await event_bus.unregister_ws(websocket)
