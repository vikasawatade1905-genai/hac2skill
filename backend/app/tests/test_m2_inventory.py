"""M2 tests: InventoryAgent multi-depot split, reserve/release, idempotency, and concurrent race safety."""

import asyncio
import os
import tempfile
import pytest

from app.agents.inventory_agent import InventoryAgent, InventoryInput, release_reservations
from app.config import get_settings
from app.database import get_connection
from app.models.schemas import AgentStatus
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


@pytest.mark.asyncio
async def test_multi_depot_split_zone_b(isolated_db):
    agent = InventoryAgent()
    res = await agent.run(
        InventoryInput(request_id="req-1", zone_code="B", affected_people=500),
        operation_id="op-split-1",
        db_path=isolated_db,
    )
    assert res.status in (AgentStatus.COMPLETED, AgentStatus.WARNING)
    out = res.output
    assert out["needed"]["drinking_water"] == 1000
    assert out["needed"]["food_packets"] == 500
    assert out["needed"]["medical_kits"] == 100
    assert out["split_count"] >= 2
    assert "WH-WFD" in out["allocations"]
    assert out["coverage_pct"] == 100.0
    assert out["shortages"] == {}


@pytest.mark.asyncio
async def test_idempotency_and_release(isolated_db):
    agent = InventoryAgent()
    inp = InventoryInput(request_id="req-2", zone_code="B", affected_people=200)
    res1 = await agent.run(inp, operation_id="op-idem-1", db_path=isolated_db)
    res2 = await agent.run(inp, operation_id="op-idem-1", db_path=isolated_db)
    assert res1.output["allocations"] == res2.output["allocations"]

    with get_connection(isolated_db) as conn:
        reserved_sum = conn.execute("SELECT SUM(reserved) FROM inventory_items").fetchone()[0]
    assert reserved_sum == sum(res1.output["needed"].values())

    released = release_reservations("op-idem-1", db_path=isolated_db)
    assert released > 0

    with get_connection(isolated_db) as conn:
        reserved_after = conn.execute("SELECT SUM(reserved) FROM inventory_items").fetchone()[0]
    assert reserved_after == 0


@pytest.mark.asyncio
async def test_concurrent_reservation_race_never_overallocates(isolated_db):
    # Regional Bengaluru drinking_water across 4 BLR depots: 700 + 350 + 550 + 800 = 2400
    with get_connection(isolated_db) as conn:
        total_water = conn.execute(
            "SELECT SUM(on_hand) FROM inventory_items WHERE category = 'drinking_water' AND warehouse_id IN ('WH-YPR','WH-WFD','WH-EC','WH-HBL')"
        ).fetchone()[0]
    assert total_water == 2400

    agent = InventoryAgent()
    # Launch 6 concurrent requests each asking for 1000 drinking_water (total demand 6000 > 3550)
    tasks = [
        agent.run(
            InventoryInput(
                request_id=f"req-race-{i}",
                zone_code="B",
                affected_people=500,
                items_requested={"drinking_water": 1000},
            ),
            operation_id=f"op-race-{i}",
            db_path=isolated_db,
        )
        for i in range(6)
    ]
    results = await asyncio.gather(*tasks)

    with get_connection(isolated_db) as conn:
        rows = conn.execute(
            "SELECT on_hand, reserved FROM inventory_items WHERE category = 'drinking_water'"
        ).fetchall()
        for r in rows:
            assert r["reserved"] <= r["on_hand"], "Invariant violated: reserved > on_hand"
        total_reserved = sum(r["reserved"] for r in rows)
        assert total_reserved == total_water

    allocated_by_results = sum(
        wh_alloc.get("drinking_water", 0)
        for res in results
        for wh_alloc in res.output["allocations"].values()
    )
    assert allocated_by_results == total_water


@pytest.mark.asyncio
async def test_partial_fulfilment_flags_shortage(isolated_db):
    agent = InventoryAgent()
    res = await agent.run(
        InventoryInput(
            request_id="req-huge",
            zone_code="E",
            affected_people=3000,
            items_requested={"drinking_water": 10000},
        ),
        operation_id="op-partial-1",
        db_path=isolated_db,
    )
    assert res.status == AgentStatus.WARNING
    assert res.output["is_partial"] is True
    assert res.output["shortages"]["drinking_water"] == 10000 - 2400
    assert res.output["coverage_pct"] == 24.0
