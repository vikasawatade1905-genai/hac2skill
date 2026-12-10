"""Operations trace, hazard injection, vehicle breakdown, triage, and simulation endpoints."""

import json
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException

from app.agents.fleet_agent import simulate_vehicle_breakdown
from app.agents.monitoring_agent import scan_and_replan_active_legs
from app.core.event_bus import event_bus
from app.database import get_connection, transaction
from app.models.schemas import EventType, RoadHazardCreate
from app.services.simulation_service import simulation_controller
from app.services.state_service import build_dashboard_state
from app.services.triage_service import run_triage_scenario

router = APIRouter(prefix="/api", tags=["operations"])


@router.get("/operations/{operation_id}/trace")
async def get_operation_trace(operation_id: str) -> dict:
    """Return full Decision Trace, agent executions, events, and candidate routes for an operation."""
    with get_connection() as conn:
        req = conn.execute("SELECT * FROM relief_requests WHERE operation_id = ?", (operation_id,)).fetchone()
        execs = conn.execute(
            "SELECT * FROM agent_executions WHERE operation_id = ? ORDER BY started_at ASC",
            (operation_id,),
        ).fetchall()
        events = conn.execute(
            "SELECT * FROM event_logs WHERE operation_id = ? ORDER BY timestamp ASC",
            (operation_id,),
        ).fetchall()
        routes = conn.execute(
            "SELECT * FROM routes WHERE operation_id = ? ORDER BY safety_score DESC",
            (operation_id,),
        ).fetchall()

    if not req and not execs and not events:
        raise HTTPException(status_code=404, detail=f"Operation {operation_id} not found")

    return {
        "operation_id": operation_id,
        "request": {
            "id": req["id"],
            "title": req["title"],
            "zone_code": req["zone_code"],
            "severity": req["severity"],
            "status": req["status"],
            "priority_score": req["priority_score"],
            "mode": req["mode"],
            "decision_trace": json.loads(req["decision_trace_json"]),
            "plan": json.loads(req["plan_json"]),
        }
        if req
        else None,
        "executions": [
            {
                "id": e["id"],
                "agent_name": e["agent_name"],
                "status": e["status"],
                "mode": e["mode"],
                "confidence": e["confidence"],
                "input": json.loads(e["input_json"]),
                "output": json.loads(e["output_json"]),
                "reasoning": e["reasoning"],
                "duration_ms": e["duration_ms"],
                "started_at": e["started_at"],
                "completed_at": e["completed_at"],
            }
            for e in execs
        ],
        "events": [
            {
                "event_id": ev["event_id"],
                "event_type": ev["event_type"],
                "source_agent": ev["source_agent"],
                "target_agent": ev["target_agent"],
                "timestamp": ev["timestamp"],
                "payload": json.loads(ev["payload_json"]),
                "reasoning": ev["reasoning"],
            }
            for ev in events
        ],
        "routes": [
            {
                "id": r["id"],
                "origin_warehouse_id": r["origin_warehouse_id"],
                "destination_zone": r["destination_zone"],
                "safety_score": r["safety_score"],
                "safety_level": r["safety_level"],
                "is_feasible": bool(r["is_feasible"]),
                "is_selected": bool(r["is_selected"]),
                "distance_km": r["distance_km"],
                "eta_minutes": r["eta_minutes"],
                "reasoning": r["reasoning"],
            }
            for r in routes
        ],
    }


@router.post("/hazards", status_code=201)
async def create_hazard(payload: RoadHazardCreate) -> dict:
    """Register a live flood or road closure hazard and immediately evaluate active routes."""
    haz_id = f"HAZ-{str(uuid.uuid4())[:8].upper()}"
    now = datetime.now(timezone.utc).isoformat()
    lat = payload.lat if payload.lat is not None else payload.geometry[0][0]
    lon = payload.lon if payload.lon is not None else payload.geometry[0][1]

    with transaction() as conn:
        conn.execute(
            """
            INSERT INTO road_hazards
                (id, name, hazard_type, severity, is_active, geometry_json, lat, lon, radius_km, description, created_at)
            VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?)
            """,
            (
                haz_id,
                payload.name,
                payload.hazard_type,
                payload.severity.value,
                json.dumps(payload.geometry),
                lat,
                lon,
                payload.radius_km,
                payload.description,
                now,
            ),
        )

    await event_bus.publish(
        event_type=EventType.ALERT_CREATED,
        source_agent="HazardAPI",
        target_agent="MonitoringAgent",
        operation_id="HAZARD",
        payload={"hazard_id": haz_id, "name": payload.name, "hazard_type": payload.hazard_type, "lat": lat, "lon": lon},
        reasoning=f"New {payload.hazard_type} hazard registered: {payload.name}",
    )

    reroutes = await scan_and_replan_active_legs(allow_live_osrm=False)
    await event_bus.broadcast_raw({"type": "STATE_SNAPSHOT", "data": build_dashboard_state()})
    return {"id": haz_id, "name": payload.name, "reroutes_triggered": reroutes}


@router.post("/vehicles/{vehicle_id}/breakdown")
async def trigger_vehicle_breakdown(vehicle_id: str) -> dict:
    """Simulate a mechanical failure on an active vehicle and auto-assign a replacement."""
    try:
        res = await simulate_vehicle_breakdown(vehicle_id)
        await event_bus.broadcast_raw({"type": "STATE_SNAPSHOT", "data": build_dashboard_state()})
        return res
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/demo/status")
async def demo_status() -> dict:
    """Return current scripted simulation phase and caption."""
    return simulation_controller.get_state()


@router.post("/demo/simulate")
async def demo_simulate() -> dict:
    """Start the deterministic 6-beat disaster relief simulation."""
    return await simulation_controller.start()


@router.post("/demo/pause")
async def demo_pause() -> dict:
    """Pause the active disaster simulation and background vehicle movement."""
    return await simulation_controller.pause()


@router.post("/demo/resume")
async def demo_resume() -> dict:
    """Resume a paused disaster simulation."""
    return await simulation_controller.resume()


@router.post("/demo/reset")
async def demo_reset() -> dict:
    """Stop any active simulation and restore the exact clean seed database."""
    return await simulation_controller.reset()


@router.post("/demo/triage")
async def demo_triage() -> dict:
    """Execute the two-incident scarcity triage scenario and return ranked outcomes."""
    res = await run_triage_scenario(allow_live_external=False)
    await event_bus.broadcast_raw({"type": "STATE_SNAPSHOT", "data": build_dashboard_state()})
    return res
