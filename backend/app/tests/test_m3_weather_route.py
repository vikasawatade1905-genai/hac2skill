"""M3 tests: WeatherAgent (live/cache/timeout fallback) & RouteAgent (flood penalty, closure rejection, reroute)."""

import json
import os
import tempfile
from datetime import datetime, timezone
import httpx
import pytest

from app.agents.route_agent import RouteAgent, RouteInput, score_route_candidate
from app.agents.weather_agent import WeatherAgent, WeatherInput, classify_weather_hazard
from app.config import get_settings
from app.database import transaction
from app.models.schemas import HazardLevel, SafetyLevel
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


def test_weather_thresholds():
    assert classify_weather_hazard(1.0, 10.0) == HazardLevel.LOW
    assert classify_weather_hazard(7.0, 12.0) == HazardLevel.MODERATE
    assert classify_weather_hazard(18.0, 20.0) == HazardLevel.HIGH
    assert classify_weather_hazard(35.0, 20.0) == HazardLevel.CRITICAL
    assert classify_weather_hazard(2.0, 60.0) == HazardLevel.CRITICAL


@pytest.mark.asyncio
async def test_weather_timeout_falls_back_to_mock(isolated_db, monkeypatch):
    async def mock_fail(*args, **kwargs):
        raise httpx.ReadTimeout("Simulated Open-Meteo timeout")

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_fail)
    agent = WeatherAgent()
    res = await agent.run(
        WeatherInput(zone_codes=["B", "D"], force_refresh=True, allow_live=True),
        operation_id="op-wx-timeout",
        db_path=isolated_db,
    )
    out = res.output
    assert out["mock_count"] == 2
    assert out["weather_by_zone"]["B"]["source"] == "MOCK"
    assert out["weather_by_zone"]["B"]["hazard_level"] == "HIGH"


@pytest.mark.asyncio
async def test_route_flood_penalized_and_safe_corridor_chosen(isolated_db):
    agent = RouteAgent()
    res = await agent.run(
        RouteInput(
            origin_warehouse_ids=["WH-HBL"],
            destination_zone="B",
            weather_hazard="MODERATE",
            allow_live_osrm=False,
        ),
        operation_id="op-route-1",
        db_path=isolated_db,
    )
    out = res.output
    assert out["all_feasible"] is True
    selected = out["selected_by_warehouse"]["WH-HBL"]
    assert selected["safety_level"] == SafetyLevel.GREEN.value
    assert selected["penalties"]["flood_penalty"] == 0.0
    assert "Safe Corridor" in selected["name"] or "East Detour" in selected["name"]

    # Confirm the flood-intersecting candidate was penalized
    flood_cands = [c for c in out["all_candidates"] if "Flood Zone" in c["name"]]
    assert len(flood_cands) == 1
    assert flood_cands[0]["penalties"]["flood_penalty"] >= 40.0
    assert flood_cands[0]["safety_score"] < selected["safety_score"]


def test_confirmed_closure_never_feasible():
    coords = [[13.038, 77.595], [13.022, 77.752], [12.9698, 77.7499]]
    closures = [
        {
            "name": "Hoodi Flyover Collapse",
            "geometry": [[13.020, 77.748], [13.024, 77.756]],
            "lat": 13.022,
            "lon": 77.752,
            "radius_km": 0.45,
        }
    ]
    res = score_route_candidate(coords, "LOW", [], closures, min_dist_km=20.0)
    assert res["is_feasible"] is False
    assert res["safety_level"] == SafetyLevel.RED.value
    assert res["safety_score"] == 0.0


@pytest.mark.asyncio
async def test_route_re_evaluate_detour_and_all_blocked(isolated_db):
    agent = RouteAgent()
    now = datetime.now(timezone.utc).isoformat()
    # Inject closure on North ORR-Hoodi Safe Corridor midpoint [13.022, 77.752]
    with transaction(isolated_db) as conn:
        conn.execute(
            """
            INSERT INTO road_hazards
                (id, name, hazard_type, severity, is_active, geometry_json, lat, lon, radius_km, description, created_at)
            VALUES ('HAZ-HOODI', 'Hoodi Flyover Closure', 'CLOSURE', 'CRITICAL', 1, ?, 13.022, 77.752, 0.5, 'Blocked', ?)
            """,
            (json.dumps([[13.020, 77.748], [13.024, 77.756]]), now),
        )

    reroute = await agent.re_evaluate(
        origin_lat=13.048,
        origin_lon=77.695,
        origin_warehouse_id="WH-HBL",
        destination_zone="B",
        weather_hazard="MODERATE",
        operation_id="op-reroute-1",
        allow_live_osrm=False,
        db_path=isolated_db,
    )
    assert reroute["all_blocked"] is False
    assert reroute["selected_route"]["is_feasible"] is True
    assert "Hoodi" not in str(reroute["selected_route"]["penalties"]["hit_closures"])

    # Now block destination Zone B completely with huge closure radius
    with transaction(isolated_db) as conn:
        conn.execute(
            """
            INSERT INTO road_hazards
                (id, name, hazard_type, severity, is_active, geometry_json, lat, lon, radius_km, description, created_at)
            VALUES ('HAZ-ALL', 'Zone B Perimeter Collapse', 'CLOSURE', 'CRITICAL', 1, ?, 12.9698, 77.7499, 5.0, 'All blocked', ?)
            """,
            (json.dumps([[12.965, 77.745], [12.975, 77.755]]), now),
        )

    blocked = await agent.re_evaluate(
        origin_lat=13.048,
        origin_lon=77.695,
        origin_warehouse_id="WH-HBL",
        destination_zone="B",
        weather_hazard="MODERATE",
        operation_id="op-reroute-blocked",
        allow_live_osrm=False,
        db_path=isolated_db,
    )
    assert blocked["all_blocked"] is True
    assert blocked["selected_route"] is None
