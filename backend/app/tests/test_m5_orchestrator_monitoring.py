"""M5 tests: Orchestrator full flow, conflict resolution, Monitoring reroute, all-blocked safe pause, intake, triage & failure-injection."""

import json
import os
import tempfile
import httpx
import pytest
from fastapi.testclient import TestClient

from app.agents.fleet_agent import step_vehicles_tick
from app.agents.monitoring_agent import scan_and_replan_active_legs
from app.agents.orchestrator import create_and_orchestrate_request
from app.config import get_settings
from app.core import gemini_client
from app.database import get_connection
from app.main import create_app
from app.services.intake_service import parse_emergency_message
from app.services.triage_service import run_triage_scenario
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
async def test_full_orchestrator_to_reroute_to_complete_via_api(isolated_db):
    app = create_app()
    with TestClient(app) as client:
        # 1) Create emergency request -> runs 7-agent orchestrator
        resp = client.post(
            "/api/requests",
            json={
                "title": "Whitefield Flash Flood",
                "disaster_type": "Flood",
                "zone_code": "B",
                "affected_people": 500,
                "severity": "CRITICAL",
                "description": "500 people stranded",
                "auto_plan": True,
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        op_id = data["operation_id"]
        orch = data["orchestration"]
        assert orch["status"] == "COMPLETED"
        order_id = orch["output"]["order_id"]
        assert len(orch["output"]["plan"]["allocations"]) >= 2  # Multi-depot split!

        # Verify trace endpoint
        trace_resp = client.get(f"/api/operations/{op_id}/trace")
        assert trace_resp.status_code == 200
        trace = trace_resp.json()
        assert len(trace["executions"]) >= 5
        assert len(trace["request"]["decision_trace"]) >= 4

        # 2) Move vehicles a few steps so WH-HBL is mid-route
        for _ in range(5):
            await step_vehicles_tick(sim_speed=2.0)

        # 3) Inject road closure at Hoodi [13.022, 77.752] via /api/hazards
        haz_resp = client.post(
            "/api/hazards",
            json={
                "name": "Hoodi Flyover Collapse",
                "hazard_type": "CLOSURE",
                "severity": "CRITICAL",
                "geometry": [[13.020, 77.748], [13.024, 77.756]],
                "lat": 13.022,
                "lon": 77.752,
                "radius_km": 0.55,
            },
        )
        assert haz_resp.status_code == 201
        reroutes = haz_resp.json()["reroutes_triggered"]
        assert len(reroutes) >= 1
        assert reroutes[0]["rerouted"] is True

        # 4) Advance vehicles until order completes
        for _ in range(80):
            await step_vehicles_tick(sim_speed=4.0)
            deliv = client.get(f"/api/deliveries/{order_id}").json()
            if deliv["status"] == "COMPLETED":
                break
        assert deliv["status"] == "COMPLETED"


@pytest.mark.asyncio
async def test_all_routes_blocked_pauses_vehicle_and_alerts(isolated_db):
    res = await create_and_orchestrate_request(
        title="Whitefield Flood",
        disaster_type="Flood",
        zone_code="B",
        affected_people=500,
        severity="HIGH",
        auto_plan=True,
        db_path=isolated_db,
    )
    op_id = res["operation_id"]
    order_id = res["orchestration"]["output"]["order_id"]

    # Block entire Zone B perimeter
    from app.database import transaction
    from datetime import datetime, timezone

    with transaction(isolated_db) as conn:
        conn.execute(
            """
            INSERT INTO road_hazards
                (id, name, hazard_type, severity, is_active, geometry_json, lat, lon, radius_km, description, created_at)
            VALUES ('HAZ-BLOCK-ALL', 'Total Zone B Collapse', 'CLOSURE', 'CRITICAL', 1, ?, 12.9698, 77.7499, 8.0, 'All roads cut', ?)
            """,
            (json.dumps([[12.965, 77.745], [12.975, 77.755]]), datetime.now(timezone.utc).isoformat()),
        )

    reroutes = await scan_and_replan_active_legs(db_path=isolated_db)
    assert any(r.get("all_blocked") for r in reroutes)

    with get_connection(isolated_db) as conn:
        order = conn.execute("SELECT status FROM delivery_orders WHERE id = ?", (order_id,)).fetchone()
        crit_alerts = conn.execute(
            "SELECT COUNT(*) FROM emergency_alerts WHERE operation_id = ? AND severity = 'CRITICAL'",
            (op_id,),
        ).fetchone()[0]
    assert order["status"] == "PAUSED"
    assert crit_alerts >= 1


@pytest.mark.asyncio
async def test_gemini_invalid_json_and_intake_multilingual_and_triage(isolated_db, monkeypatch):
    # Failure injection: Gemini returns invalid JSON / fails -> must fall back cleanly
    async def broken_propose(*args, **kwargs):
        return None

    monkeypatch.setattr(gemini_client, "propose_json", broken_propose)

    # English, Hindi, and Kannada SOS parsing
    en = await parse_emergency_message(
        "Water entered houses near Whitefield main road, around 500 people stuck, kids and elderly, no drinking water"
    )
    assert en.zone_code == "B"
    assert en.affected_people == 500
    assert "children" in en.vulnerable_groups
    assert "elderly" in en.vulnerable_groups

    kn = await parse_emergency_message("ವೈಟ್‌ಫೀಲ್ಡ್ ಪ್ರವಾಹ 300 ಜನರು ಸಿಲುಕಿದ್ದಾರೆ ಮಕ್ಕಳು ಮತ್ತು ವೃದ್ಧರು")
    assert kn.zone_code == "B"
    assert kn.language_detected == "kn"
    assert kn.affected_people == 300

    # Triage under scarcity ranks CRITICAL Whitefield above MEDIUM Electronic City
    triage = await run_triage_scenario(db_path=isolated_db)
    outcomes = triage["ranked_outcomes"]
    assert len(outcomes) == 2
    assert outcomes[0]["zone_code"] == "B"
    assert outcomes[0]["priority_score"] > outcomes[1]["priority_score"]


def test_api_human_approval_mode_and_settings(isolated_db):
    app = create_app()
    with TestClient(app) as client:
        # Toggle auto_dispatch=False via /api/settings
        s_resp = client.post("/api/settings", json={"auto_dispatch": False, "sim_speed": 2.0})
        assert s_resp.status_code == 200
        assert s_resp.json()["auto_dispatch"] is False

        req_resp = client.post(
            "/api/requests",
            json={
                "title": "Hebbal Approval Test",
                "disaster_type": "Flood",
                "zone_code": "D",
                "affected_people": 120,
                "severity": "HIGH",
                "auto_plan": True,
            },
        )
        assert req_resp.status_code == 201
        req_id = req_resp.json()["request_id"]
        assert req_resp.json()["orchestration"]["output"]["order_status"] == "PENDING_APPROVAL"

        app_resp = client.post(f"/api/requests/{req_id}/approve")
        assert app_resp.status_code == 200
        assert app_resp.json()["status"] == "IN_TRANSIT"

        # Health endpoint reports dependencies
        health = client.get("/api/health").json()
        assert health["status"] == "ok"
        assert health["ai_mode"] in ("AI", "FALLBACK")


@pytest.mark.asyncio
async def test_hyderabad_telugu_intake_and_orchestration(isolated_db):
    parsed = await parse_emergency_message(
        "గచ్చిబౌలి హైదరాబాద్ వరద 400 మంది చిక్కుకున్నారు పిల్లలు ఉన్నారు"
    )
    assert parsed.zone_code == "G"
    assert parsed.language_detected == "te"
    assert parsed.affected_people == 400

    res = await create_and_orchestrate_request(
        title="LB Nagar Musi Flood Relief",
        disaster_type="Flood",
        zone_code="I",
        affected_people=450,
        severity="CRITICAL",
        auto_plan=True,
        db_path=isolated_db,
    )
    orch = res["orchestration"]
    assert orch["status"] == "COMPLETED"
    allocs = orch["output"]["plan"]["allocations"]
    # Uses Hyderabad regional depots, never Bengaluru depots
    assert all(wh.startswith("WH-HYD-") for wh in allocs.keys())
