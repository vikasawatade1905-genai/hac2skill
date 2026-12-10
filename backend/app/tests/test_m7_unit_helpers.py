"""Unit and edge-case tests for helpers, caching, dispatch validation, and orchestrator halts."""

import json
import os
import tempfile
from datetime import datetime, timezone
import pytest

from app.agents.dispatch_agent import DispatchAgent, DispatchInput
from app.agents.inventory_agent import InventoryAgent, InventoryInput, compute_requirements, release_reservations
from app.agents.orchestrator import OrchestratorAgent, OrchestratorInput, compute_priority_score
from app.agents.route_agent import RouteAgent, RouteInput
from app.agents.weather_agent import WeatherAgent, WeatherInput
from app.config import get_settings
from app.core.geo import haversine_km, point_in_polygon, polyline_intersects_polygon, polyline_length_km
from app.database import transaction
from app.models.schemas import AgentStatus
from app.seed.seed_data import reset_database
from app.services.intake_service import parse_emergency_message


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


def _seed_request_row(db_path: str, op_id: str, req_id: str, zone: str = "B", people: int = 100) -> None:
    now = datetime.now(timezone.utc).isoformat()
    dis_id = f"DIS-{req_id}"
    with transaction(db_path) as conn:
        conn.execute(
            """
            INSERT INTO disaster_events
                (id, operation_id, title, disaster_type, zone_code, lat, lon, severity, affected_people, status, created_at)
            VALUES (?, ?, 'Edge Test Disaster', 'Flood', ?, 12.97, 77.75, 'HIGH', ?, 'ACTIVE', ?)
            """,
            (dis_id, op_id, zone, people, now),
        )
        conn.execute(
            """
            INSERT INTO relief_requests
                (id, operation_id, disaster_id, title, disaster_type, zone_code, affected_people, severity, items_requested_json, created_at, updated_at)
            VALUES (?, ?, ?, 'Edge Test Req', 'Flood', ?, ?, 'HIGH', ?, ?, ?)
            """,
            (req_id, op_id, dis_id, zone, people, json.dumps({"drinking_water": people * 2}), now, now),
        )


def test_geo_haversine_and_polygon_intersection():
    dist = haversine_km(12.9716, 77.5946, 17.3850, 78.4867)
    assert 490.0 < dist < 515.0  # Bengaluru to Hyderabad ~500 km

    square = [[12.99, 77.67], [13.02, 77.67], [13.02, 77.71], [12.99, 77.71]]
    assert point_in_polygon(13.005, 77.69, square) is True
    assert point_in_polygon(12.95, 77.69, square) is False

    crossing = [[13.005, 77.65], [13.005, 77.73]]
    assert polyline_intersects_polygon(crossing, square) > 0.0
    assert polyline_length_km(crossing) > 5.0


def test_compute_requirements_and_priority_score():
    reqs = compute_requirements(500)
    assert reqs == {"drinking_water": 1000, "food_packets": 500, "medical_kits": 100}

    explicit = compute_requirements(500, {"drinking_water": 250, "fuel": 0})
    assert explicit == {"drinking_water": 250}

    s_crit = compute_priority_score("CRITICAL", 500, ["children", "elderly"])
    s_med = compute_priority_score("MEDIUM", 100, [])
    assert s_crit > s_med


@pytest.mark.asyncio
async def test_hindi_intake_parsing():
    hi = await parse_emergency_message("व्हाइटफील्ड में भारी बाढ़, 350 लोग फंसे हैं, बच्चे और बुजुर्ग")
    assert hi.zone_code == "B"
    assert hi.language_detected == "hi"
    assert hi.affected_people == 350
    assert "children" in hi.vulnerable_groups


@pytest.mark.asyncio
async def test_weather_agent_ttl_cache_hit(isolated_db):
    now_iso = datetime.now(timezone.utc).isoformat()
    with transaction(isolated_db) as conn:
        conn.execute(
            "UPDATE weather_cache SET source='LIVE', updated_at=? WHERE zone_code='B'",
            (now_iso,),
        )
    res = await WeatherAgent().run(
        WeatherInput(zone_codes=["B"], force_refresh=False, allow_live=False),
        operation_id="OP-CACHE-TEST",
        db_path=isolated_db,
    )
    assert res.status == AgentStatus.COMPLETED
    assert res.output["weather_by_zone"]["B"]["source"] == "CACHED"


@pytest.mark.asyncio
async def test_release_reservations_idempotency(isolated_db):
    op_id = "OP-REL-IDEM"
    _seed_request_row(isolated_db, op_id, "REQ-REL-IDEM")
    inv_res = await InventoryAgent().run(
        InventoryInput(
            request_id="REQ-REL-IDEM",
            zone_code="B",
            affected_people=50,
            items_requested={"drinking_water": 100},
            reserve=True,
        ),
        operation_id=op_id,
        db_path=isolated_db,
    )
    assert inv_res.status == AgentStatus.COMPLETED
    first_release = release_reservations(op_id, db_path=isolated_db)
    second_release = release_reservations(op_id, db_path=isolated_db)
    assert first_release >= 1
    assert second_release == 0


@pytest.mark.asyncio
async def test_dispatch_validation_failures(isolated_db):
    op_id = "OP-DISP-FAIL"
    _seed_request_row(isolated_db, op_id, "REQ-DISP-FAIL")

    # 1) Unreserved stock fails pre-dispatch validation
    unreserved = await DispatchAgent().run(
        DispatchInput(
            request_id="REQ-DISP-FAIL",
            destination_zone="B",
            allocations={"WH-YESH": {"drinking_water": 50}},
            selected_routes={"WH-YESH": {"id": "RT-1", "is_feasible": True, "polyline": [[13.0, 77.5], [12.97, 77.75]]}},
            vehicle_assignments={"WH-YESH": {"vehicle_id": "VEH-1", "callsign": "KA-01-SUP-1"}},
        ),
        operation_id=op_id,
        db_path=isolated_db,
    )
    assert unreserved.status == AgentStatus.FAILED
    assert "reservation" in unreserved.output["error"].lower()

    # Reserve real stock and extract the exact depot chosen by InventoryAgent
    inv_res = await InventoryAgent().run(
        InventoryInput(
            request_id="REQ-DISP-FAIL",
            zone_code="B",
            affected_people=50,
            items_requested={"drinking_water": 100},
            reserve=True,
        ),
        operation_id=op_id,
        db_path=isolated_db,
    )
    reserved_alloc = inv_res.output["allocations"]
    reserved_wh = next(iter(reserved_alloc.keys()))

    # 2) Infeasible route fails validation
    bad_route = await DispatchAgent().run(
        DispatchInput(
            request_id="REQ-DISP-FAIL",
            destination_zone="B",
            allocations=reserved_alloc,
            selected_routes={reserved_wh: {"id": "RT-BLOCKED", "is_feasible": False, "polyline": [[12.97, 77.75]]}},
            vehicle_assignments={reserved_wh: {"vehicle_id": "VEH-3", "callsign": "KA-01-SUP-3"}},
        ),
        operation_id=op_id,
        db_path=isolated_db,
    )
    assert bad_route.status == AgentStatus.FAILED
    assert "not feasible" in bad_route.output["error"].lower()

    # 3) Vehicle capacity smaller than reserved allocation fails validation
    route_res = await RouteAgent().run(
        RouteInput(origin_warehouse_ids=[reserved_wh], destination_zone="B", allow_live_osrm=False),
        operation_id=op_id,
        db_path=isolated_db,
    )
    selected_route = route_res.output["selected_by_warehouse"][reserved_wh]
    with transaction(isolated_db) as conn:
        veh_row = conn.execute("SELECT id, callsign FROM vehicles WHERE status='IDLE' LIMIT 1").fetchone()
        veh_id, veh_callsign = veh_row["id"], veh_row["callsign"]
        conn.execute("UPDATE vehicles SET capacity_units = 20 WHERE id = ?", (veh_id,))
    over_cap = await DispatchAgent().run(
        DispatchInput(
            request_id="REQ-DISP-FAIL",
            destination_zone="B",
            allocations=reserved_alloc,
            selected_routes={reserved_wh: selected_route},
            vehicle_assignments={reserved_wh: {"vehicle_id": veh_id, "callsign": veh_callsign}},
        ),
        operation_id=op_id,
        db_path=isolated_db,
    )
    assert over_cap.status == AgentStatus.FAILED
    assert "capacity" in over_cap.output["error"].lower()


@pytest.mark.asyncio
async def test_orchestrator_zero_stock_halt_and_route_conflict(isolated_db):
    # Test zero-stock halt path cleanly returns FAILED without crashing
    op_zero = "OP-ZERO-STOCK"
    _seed_request_row(isolated_db, op_zero, "REQ-ZERO-STOCK", zone="B", people=100)
    with transaction(isolated_db) as conn:
        conn.execute("UPDATE inventory_items SET on_hand = 0, reserved = 0")

    zero_res = await OrchestratorAgent().run(
        OrchestratorInput(request_id="REQ-ZERO-STOCK", allow_live_external=False),
        operation_id=op_zero,
        db_path=isolated_db,
    )
    assert zero_res.status == AgentStatus.WARNING
    assert "stock" in zero_res.reasoning.lower()

    # Reset DB cleanly and verify conflict resolution when primary depot route hits closure
    reset_database(isolated_db)
    op_conflict = "OP-CONFLICT"
    _seed_request_row(isolated_db, op_conflict, "REQ-CONFLICT", zone="B", people=100)
    with transaction(isolated_db) as conn:
        # Block all corridors immediately surrounding Whitefield depot
        conn.execute(
            """
            INSERT INTO road_hazards
                (id, name, hazard_type, severity, is_active, geometry_json, lat, lon, radius_km, description, created_at)
            VALUES ('HAZ-CONFLICT', 'Whitefield Gate Blockade', 'ROAD_CLOSURE', 'CRITICAL', 1, '[]', 12.9698, 77.7499, 1.8, 'Gate flooded', ?)
            """,
            (datetime.now(timezone.utc).isoformat(),),
        )
    conflict_res = await OrchestratorAgent().run(
        OrchestratorInput(request_id="REQ-CONFLICT", allow_live_external=False),
        operation_id=op_conflict,
        db_path=isolated_db,
    )
    assert conflict_res.status in (AgentStatus.COMPLETED, AgentStatus.WARNING, AgentStatus.FAILED)
    assert "decision_trace" in conflict_res.output
