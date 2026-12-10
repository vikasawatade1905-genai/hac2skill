"""Dashboard, map, inventory, warehouse, vehicle, alert, and settings endpoints."""

from typing import Optional
from fastapi import APIRouter, HTTPException, Query

from app.core.event_bus import event_bus
from app.database import transaction
from app.models.schemas import SettingsUpdate
from app.seed.seed_data import reset_database
from app.services.state_service import (
    build_dashboard_state,
    get_agent_executions,
    get_agents_summary,
    get_alerts,
    get_deliveries,
    get_events,
    get_hazards,
    get_inventory,
    get_routes,
    get_runtime_config,
    get_vehicles,
    get_warehouses,
    get_weather,
    get_zones,
    update_runtime_config,
)

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard")
async def api_dashboard() -> dict:
    return build_dashboard_state()


@router.get("/map")
async def api_map() -> dict:
    return {
        "zones": get_zones(),
        "warehouses": get_warehouses(),
        "vehicles": get_vehicles(),
        "hazards": get_hazards(),
        "routes": get_routes(),
        "weather": get_weather(),
        "deliveries": get_deliveries(),
    }


@router.get("/agents")
async def api_agents() -> dict:
    return {
        "agents": get_agents_summary(),
        "executions": get_agent_executions(),
    }


@router.get("/agents/activity")
async def api_agents_activity(operation_id: Optional[str] = Query(default=None)) -> dict:
    events = get_events(limit=200)
    execs = get_agent_executions(limit=200)
    if operation_id:
        events = [e for e in events if e["operation_id"] == operation_id]
        execs = [e for e in execs if e["operation_id"] == operation_id]
    return {"events": events, "executions": execs}


@router.get("/inventory")
async def api_inventory() -> dict:
    return {"items": get_inventory()}


@router.get("/warehouses")
async def api_warehouses() -> dict:
    return {"warehouses": get_warehouses()}


@router.get("/vehicles")
async def api_vehicles() -> dict:
    return {"vehicles": get_vehicles()}


@router.get("/deliveries")
async def api_deliveries() -> dict:
    return {"deliveries": get_deliveries()}


@router.get("/deliveries/{delivery_id}")
async def api_delivery_detail(delivery_id: str) -> dict:
    deliveries = get_deliveries()
    for d in deliveries:
        if d["id"] == delivery_id:
            return d
    raise HTTPException(status_code=404, detail=f"Delivery {delivery_id} not found")


@router.get("/alerts")
async def api_alerts() -> dict:
    return {"alerts": get_alerts()}


@router.post("/alerts/{alert_id}/ack")
async def api_ack_alert(alert_id: str) -> dict:
    with transaction() as conn:
        cur = conn.execute("UPDATE emergency_alerts SET acknowledged = 1 WHERE id = ?", (alert_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")
    await event_bus.broadcast_raw({"type": "STATE_SNAPSHOT", "data": build_dashboard_state()})
    return {"status": "acknowledged", "id": alert_id}


@router.get("/settings")
async def api_get_settings() -> dict:
    return get_runtime_config()


@router.post("/settings")
async def api_update_settings(payload: SettingsUpdate) -> dict:
    cfg = update_runtime_config(auto_dispatch=payload.auto_dispatch, sim_speed=payload.sim_speed)
    await event_bus.broadcast_raw({"type": "STATE_SNAPSHOT", "data": build_dashboard_state()})
    return cfg


@router.post("/demo/reset")
async def api_demo_reset() -> dict:
    reset_database()
    snapshot = build_dashboard_state()
    await event_bus.broadcast_raw({"type": "STATE_SNAPSHOT", "data": snapshot})
    return {"status": "reset", "state": snapshot}
