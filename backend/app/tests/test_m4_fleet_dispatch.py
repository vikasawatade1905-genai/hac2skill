"""M4 tests: FleetAgent movement, breakdown recovery, and DispatchAgent atomic validations."""

import json
import os
import tempfile
import uuid
from datetime import datetime, timezone
import pytest

from app.agents.dispatch_agent import (
    DispatchAgent,
    DispatchInput,
    DispatchValidationError,
    DuplicateDispatchError,
    approve_order,
    complete_leg_if_arrived,
    reject_order,
)
from app.agents.fleet_agent import FleetAgent, FleetInput, simulate_vehicle_breakdown, step_vehicles_tick
from app.agents.inventory_agent import InventoryAgent, InventoryInput
from app.agents.route_agent import RouteAgent, RouteInput
from app.config import get_settings
from app.database import get_connection, transaction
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


def _seed_dummy_request(db_path: str, op_id: str, req_id: str, zone: str = "B") -> None:
    now = datetime.now(timezone.utc).isoformat()
    dis_id = f"DIS-{req_id}"
    with transaction(db_path) as conn:
        conn.execute(
            """
            INSERT INTO disaster_events
                (id, operation_id, title, disaster_type, zone_code, lat, lon, severity, affected_people, status, created_at)
            VALUES (?, ?, 'Test Flood', 'Flood', ?, 12.97, 77.75, 'HIGH', 500, 'ACTIVE', ?)
            """,
            (dis_id, op_id, zone, now),
        )
        conn.execute(
            """
            INSERT INTO relief_requests
                (id, operation_id, disaster_id, title, disaster_type, zone_code, affected_people, severity, items_requested_json, created_at, updated_at)
            VALUES (?, ?, ?, 'Test Req', 'Flood', ?, 500, 'HIGH', '{}', ?, ?)
            """,
            (req_id, op_id, dis_id, zone, now, now),
        )


@pytest.mark.asyncio
async def test_dispatch_and_server_movement_to_completion(isolated_db):
    op_id = "op-m4-1"
    req_id = "req-m4-1"
    _seed_dummy_request(isolated_db, op_id, req_id)

    inv = await InventoryAgent().run(
        InventoryInput(request_id=req_id, zone_code="B", affected_people=500),
        operation_id=op_id,
        db_path=isolated_db,
    )
    allocs = inv.output["allocations"]

    rte = await RouteAgent().run(
        RouteInput(origin_warehouse_ids=list(allocs.keys()), destination_zone="B", allow_live_osrm=False),
        operation_id=op_id,
        db_path=isolated_db,
    )
    flt = await FleetAgent().run(FleetInput(allocations=allocs), operation_id=op_id, db_path=isolated_db)
    assert flt.output["all_assigned"] is True

    disp = await DispatchAgent().run(
        DispatchInput(
            request_id=req_id,
            destination_zone="B",
            allocations=allocs,
            selected_routes=rte.output["selected_by_warehouse"],
            vehicle_assignments=flt.output["assignments"],
            auto_dispatch=True,
        ),
        operation_id=op_id,
        db_path=isolated_db,
    )
    order_id = disp.output["order_id"]

    # Duplicate dispatch must fail
    dup_res = await DispatchAgent().run(
        DispatchInput(
            request_id=req_id,
            destination_zone="B",
            allocations=allocs,
            selected_routes=rte.output["selected_by_warehouse"],
            vehicle_assignments=flt.output["assignments"],
            auto_dispatch=True,
        ),
        operation_id=op_id,
        db_path=isolated_db,
    )
    assert dup_res.status.value == "FAILED"
    assert "already exists" in dup_res.reasoning

    # Never mark delivered before reaching final waypoint
    with get_connection(isolated_db) as conn:
        legs = conn.execute("SELECT id FROM shipment_legs WHERE order_id = ?", (order_id,)).fetchall()
    assert await complete_leg_if_arrived(legs[0]["id"], db_path=isolated_db) is False

    # Step movement until order completes
    for _ in range(80):
        await step_vehicles_tick(sim_speed=4.0, db_path=isolated_db)
        with get_connection(isolated_db) as conn:
            st = conn.execute("SELECT status FROM delivery_orders WHERE id = ?", (order_id,)).fetchone()["status"]
        if st == "COMPLETED":
            break

    with get_connection(isolated_db) as conn:
        order = conn.execute("SELECT status FROM delivery_orders WHERE id = ?", (order_id,)).fetchone()
        busy_veh = conn.execute("SELECT COUNT(*) FROM vehicles WHERE assigned_order_id IS NOT NULL").fetchone()[0]
        reserved_left = conn.execute("SELECT SUM(reserved) FROM inventory_items").fetchone()[0]
    assert order["status"] == "COMPLETED"
    assert busy_veh == 0
    assert reserved_left == 0


@pytest.mark.asyncio
async def test_approval_reject_and_breakdown_recovery(isolated_db):
    op_id = "op-m4-approve"
    req_id = "req-m4-approve"
    _seed_dummy_request(isolated_db, op_id, req_id)

    inv = await InventoryAgent().run(
        InventoryInput(request_id=req_id, zone_code="B", affected_people=100),
        operation_id=op_id,
        db_path=isolated_db,
    )
    allocs = inv.output["allocations"]
    rte = await RouteAgent().run(
        RouteInput(origin_warehouse_ids=list(allocs.keys()), destination_zone="B", allow_live_osrm=False),
        operation_id=op_id,
        db_path=isolated_db,
    )
    flt = await FleetAgent().run(FleetInput(allocations=allocs), operation_id=op_id, db_path=isolated_db)
    disp = await DispatchAgent().run(
        DispatchInput(
            request_id=req_id,
            destination_zone="B",
            allocations=allocs,
            selected_routes=rte.output["selected_by_warehouse"],
            vehicle_assignments=flt.output["assignments"],
            auto_dispatch=False,
        ),
        operation_id=op_id,
        db_path=isolated_db,
    )
    order_id = disp.output["order_id"]
    assert disp.output["order_status"] == "PENDING_APPROVAL"

    # Reject releases stock and frees vehicle
    rej = await reject_order(order_id, db_path=isolated_db)
    assert rej["status"] == "REJECTED"
    with get_connection(isolated_db) as conn:
        assert conn.execute("SELECT SUM(reserved) FROM inventory_items").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM vehicles WHERE status != 'IDLE'").fetchone()[0] == 0

    # Now test approve + vehicle breakdown recovery
    op2 = "op-m4-brk"
    req2 = "req-m4-brk"
    _seed_dummy_request(isolated_db, op2, req2)
    inv2 = await InventoryAgent().run(
        InventoryInput(request_id=req2, zone_code="B", affected_people=100),
        operation_id=op2,
        db_path=isolated_db,
    )
    allocs2 = inv2.output["allocations"]
    rte2 = await RouteAgent().run(
        RouteInput(origin_warehouse_ids=list(allocs2.keys()), destination_zone="B", allow_live_osrm=False),
        operation_id=op2,
        db_path=isolated_db,
    )
    flt2 = await FleetAgent().run(FleetInput(allocations=allocs2), operation_id=op2, db_path=isolated_db)
    disp2 = await DispatchAgent().run(
        DispatchInput(
            request_id=req2,
            destination_zone="B",
            allocations=allocs2,
            selected_routes=rte2.output["selected_by_warehouse"],
            vehicle_assignments=flt2.output["assignments"],
            auto_dispatch=False,
        ),
        operation_id=op2,
        db_path=isolated_db,
    )
    await approve_order(disp2.output["order_id"], db_path=isolated_db)
    assigned_vid = list(flt2.output["assignments"].values())[0]["vehicle_id"]
    brk = await simulate_vehicle_breakdown(assigned_vid, db_path=isolated_db)
    assert brk["status"] == "UNAVAILABLE"
    assert brk["reassigned_to"] is not None
    assert brk["reassigned_to"] != assigned_vid
