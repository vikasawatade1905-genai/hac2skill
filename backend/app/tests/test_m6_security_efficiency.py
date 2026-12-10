"""Security headers, input validation, database index, and caching efficiency tests."""

import os
import tempfile
import pytest
from fastapi.testclient import TestClient

from app.agents.route_agent import _load_cached_routes
from app.config import get_settings
from app.database import get_connection
from app.main import create_app
from app.seed.seed_data import reset_database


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


def test_security_headers_and_input_validation(isolated_db):
    app = create_app()
    with TestClient(app) as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        assert resp.headers.get("x-content-type-options") == "nosniff"
        assert resp.headers.get("x-frame-options") == "DENY"
        assert resp.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
        assert "permissions-policy" in resp.headers
        assert "strict-transport-security" in resp.headers
        assert "content-security-policy" in resp.headers

        # Invalid zone_code must be rejected cleanly with 422
        bad_req = client.post(
            "/api/requests",
            json={
                "title": "Bad Zone",
                "disaster_type": "Flood",
                "zone_code": "Z",
                "affected_people": 100,
                "severity": "HIGH",
            },
        )
        assert bad_req.status_code == 422

        # Invalid affected_people <= 0 rejected with 422
        bad_pop = client.post(
            "/api/requests",
            json={
                "title": "Zero Pop",
                "disaster_type": "Flood",
                "zone_code": "B",
                "affected_people": 0,
                "severity": "HIGH",
            },
        )
        assert bad_pop.status_code == 422


def test_sqlite_indexes_and_route_cache_efficiency(isolated_db):
    with get_connection(isolated_db) as conn:
        indexes = [
            r["name"]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'index'").fetchall()
        ]
    assert "idx_events_op_ts" in indexes
    assert "idx_res_op_status" in indexes
    assert "idx_routes_op_sel" in indexes

    _load_cached_routes.cache_clear()
    first = _load_cached_routes()
    second = _load_cached_routes()
    assert first is second
    assert _load_cached_routes.cache_info().hits >= 1
