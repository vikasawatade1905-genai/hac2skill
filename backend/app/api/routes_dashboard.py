"""Dashboard, map, inventory, warehouse, vehicle, alert, and settings endpoints."""

from typing import Optional
from fastapi import APIRouter, HTTPException, Query

from app.config import get_settings
from app.core.event_bus import event_bus
from app.database import transaction
from app.models.schemas import SettingsUpdate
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
    """Return full aggregated dashboard state (advancing serverless ticks when hosted on Vercel)."""
    from app.services.simulation_service import simulation_controller

    if get_settings().is_serverless:
        await simulation_controller.serverless_advance_tick()
    return build_dashboard_state()


@router.get("/map")
async def api_map() -> dict:
    """Return geospatial layers for zones, depots, vehicles, hazards, routes, and weather."""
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
    """Return status summaries for all 7 swarm agents and recent executions."""
    return {
        "agents": get_agents_summary(),
        "executions": get_agent_executions(),
    }


@router.get("/agents/activity")
async def api_agents_activity(operation_id: Optional[str] = Query(default=None)) -> dict:
    """Return event logs and agent executions, optionally filtered by operation_id."""
    events = get_events(limit=200)
    execs = get_agent_executions(limit=200)
    if operation_id:
        events = [e for e in events if e["operation_id"] == operation_id]
        execs = [e for e in execs if e["operation_id"] == operation_id]
    return {"events": events, "executions": execs}


@router.get("/inventory")
async def api_inventory() -> dict:
    """Return current stock levels across all depot inventory items."""
    return {"items": get_inventory()}


@router.get("/warehouses")
async def api_warehouses() -> dict:
    """Return all depot locations with aggregated stock totals."""
    return {"warehouses": get_warehouses()}


@router.get("/vehicles")
async def api_vehicles() -> dict:
    """Return all fleet vehicles and their live GPS coordinates and statuses."""
    return {"vehicles": get_vehicles()}


@router.get("/deliveries")
async def api_deliveries() -> dict:
    """Return all delivery orders with multi-depot shipment legs."""
    return {"deliveries": get_deliveries()}


@router.get("/deliveries/{delivery_id}")
async def api_delivery_detail(delivery_id: str) -> dict:
    """Return a single delivery order by ID or raise 404."""
    for delivery in get_deliveries():
        if delivery["id"] == delivery_id:
            return delivery
    raise HTTPException(status_code=404, detail=f"Delivery {delivery_id} not found")


@router.get("/alerts")
async def api_alerts() -> dict:
    """Return emergency alerts ordered newest first."""
    return {"alerts": get_alerts()}


@router.post("/alerts/{alert_id}/ack")
async def api_ack_alert(alert_id: str) -> dict:
    """Mark an emergency alert as acknowledged and broadcast updated state."""
    with transaction() as conn:
        cur = conn.execute("UPDATE emergency_alerts SET acknowledged = 1 WHERE id = ?", (alert_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")
    await event_bus.broadcast_raw({"type": "STATE_SNAPSHOT", "data": build_dashboard_state()})
    return {"status": "acknowledged", "id": alert_id}


@router.get("/settings")
async def api_get_settings() -> dict:
    """Return active runtime configuration."""
    return get_runtime_config()


@router.post("/settings")
async def api_update_settings(payload: SettingsUpdate) -> dict:
    """Update runtime auto-dispatch or simulation speed settings."""
    cfg = update_runtime_config(auto_dispatch=payload.auto_dispatch, sim_speed=payload.sim_speed)
    await event_bus.broadcast_raw({"type": "STATE_SNAPSHOT", "data": build_dashboard_state()})
    return cfg
