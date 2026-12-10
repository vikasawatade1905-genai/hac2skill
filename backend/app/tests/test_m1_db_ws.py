"""M1 tests: idempotent seed, reset, event bus persistence, and WebSocket snapshot."""

import json
import os
import tempfile
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.core.event_bus import event_bus
from app.main import create_app
from app.models.schemas import EventType
from app.seed.seed_data import reset_database, seed_database
from app.services.state_service import build_dashboard_state


@pytest.fixture
def isolated_db(monkeypatch):
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    get_settings.cache_clear()
    reset_database(path)
    yield path
    get_settings.cache_clear()
    for ext in ("", "-wal", "-shm"):
        p = path + ext
        if os.path.exists(p):
            try:
                os.remove(p)
            except OSError:
                pass


def test_idempotent_seed_and_reset(isolated_db):
    seed_database(isolated_db)
    seed_database(isolated_db)
    state = build_dashboard_state(isolated_db)
    assert len(state["zones"]) == 10
    assert len(state["warehouses"]) == 6
    assert len(state["vehicles"]) == 12
    assert len(state["hazards"]) == 5
    assert len(state["agents"]) == 7
    assert state["kpis"]["available_vehicles"] == 12


@pytest.mark.asyncio
async def test_event_bus_persists(isolated_db):
    ev = await event_bus.publish(
        event_type=EventType.DISASTER_CREATED,
        source_agent="TestSuite",
        operation_id="op-test-1",
        payload={"zone": "B"},
        reasoning="Testing event persistence",
        db_path=isolated_db,
    )
    assert ev["event_type"] == "DISASTER_CREATED"
    state = build_dashboard_state(isolated_db)
    assert len(state["events"]) == 1
    assert state["events"][0]["operation_id"] == "op-test-1"


def test_ws_snapshot_and_reset_endpoint(isolated_db):
    app = create_app()
    with TestClient(app) as client:
        resp = client.get("/api/dashboard")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["warehouses"]) == 6

        with client.websocket_connect("/ws/events") as ws:
            msg = json.loads(ws.receive_text())
            assert msg["type"] == "STATE_SNAPSHOT"
            assert len(msg["data"]["vehicles"]) == 12

            ws.send_text("ping")
            pong = json.loads(ws.receive_text())
            assert pong["type"] == "PONG"

        reset_resp = client.post("/api/demo/reset")
        assert reset_resp.status_code == 200
        assert reset_resp.json()["status"] == "reset"
