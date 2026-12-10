"""Read-only state aggregation and runtime configuration helpers."""

import json
from contextlib import suppress
from datetime import datetime
from typing import Any, Dict, List, Optional
from app.config import get_settings
from app.database import get_connection, transaction


def get_runtime_config(db_path: Optional[str] = None) -> Dict[str, Any]:
    """Return merged runtime settings from environment defaults and SQLite overrides."""
    settings = get_settings()
    result = {
        "auto_dispatch": settings.AUTO_DISPATCH,
        "sim_speed": settings.SIM_SPEED,
        "ai_mode": "AI" if settings.ai_enabled else "FALLBACK",
        "app_mode": settings.APP_MODE,
    }
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT key, value FROM app_runtime_config").fetchall()
        for r in rows:
            if r["key"] == "auto_dispatch":
                result["auto_dispatch"] = r["value"].lower() == "true"
            elif r["key"] == "sim_speed":
                with suppress(ValueError):
                    result["sim_speed"] = float(r["value"])
    return result


def update_runtime_config(
    auto_dispatch: Optional[bool] = None,
    sim_speed: Optional[float] = None,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Persist runtime auto_dispatch and sim_speed overrides to SQLite."""
    with transaction(db_path) as conn:
        if auto_dispatch is not None:
            conn.execute(
                "INSERT OR REPLACE INTO app_runtime_config (key, value) VALUES ('auto_dispatch', ?)",
                ("true" if auto_dispatch else "false",),
            )
        if sim_speed is not None:
            conn.execute(
                "INSERT OR REPLACE INTO app_runtime_config (key, value) VALUES ('sim_speed', ?)",
                (str(sim_speed),),
            )
    return get_runtime_config(db_path)


def get_zones(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return all seeded emergency zones ordered by zone code."""
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM zones ORDER BY code").fetchall()
    return [
        {
            "id": r["id"],
            "code": r["code"],
            "name": r["name"],
            "center_lat": r["center_lat"],
            "center_lon": r["center_lon"],
            "population": r["population"],
            "shelters": json.loads(r["shelters_json"]),
            "flood_polygon": json.loads(r["flood_polygon_json"]),
        }
        for r in rows
    ]


def get_warehouses(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return all warehouses with nested inventory items and total available counts."""
    with get_connection(db_path) as conn:
        wh_rows = conn.execute("SELECT * FROM warehouses ORDER BY id").fetchall()
        inv_rows = conn.execute("SELECT * FROM inventory_items ORDER BY warehouse_id, category").fetchall()
    inv_by_wh: Dict[str, List[Dict[str, Any]]] = {}
    for item in inv_rows:
        inv_by_wh.setdefault(item["warehouse_id"], []).append(
            {
                "id": item["id"],
                "warehouse_id": item["warehouse_id"],
                "category": item["category"],
                "item_name": item["item_name"],
                "unit": item["unit"],
                "on_hand": item["on_hand"],
                "reserved": item["reserved"],
                "available": max(0, item["on_hand"] - item["reserved"]),
                "min_threshold": item["min_threshold"],
                "updated_at": item["updated_at"],
            }
        )
    return [
        {
            "id": w["id"],
            "name": w["name"],
            "zone_code": w["zone_code"],
            "lat": w["lat"],
            "lon": w["lon"],
            "capacity_units": w["capacity_units"],
            "status": w["status"],
            "items": inv_by_wh.get(w["id"], []),
            "total_available": sum(i["available"] for i in inv_by_wh.get(w["id"], [])),
        }
        for w in wh_rows
    ]


def get_inventory(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return flat inventory rows joined with warehouse metadata and low-stock flags."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT i.*, w.name AS warehouse_name, w.zone_code
            FROM inventory_items i
            JOIN warehouses w ON w.id = i.warehouse_id
            ORDER BY w.id, i.category
            """
        ).fetchall()
    return [
        {
            "id": r["id"],
            "warehouse_id": r["warehouse_id"],
            "warehouse_name": r["warehouse_name"],
            "zone_code": r["zone_code"],
            "category": r["category"],
            "item_name": r["item_name"],
            "unit": r["unit"],
            "on_hand": r["on_hand"],
            "reserved": r["reserved"],
            "available": max(0, r["on_hand"] - r["reserved"]),
            "min_threshold": r["min_threshold"],
            "is_low": (r["on_hand"] - r["reserved"]) <= r["min_threshold"],
            "updated_at": r["updated_at"],
        }
        for r in rows
    ]


def get_vehicles(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return all fleet vehicles with parsed cargo compatibility lists."""
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM vehicles ORDER BY id").fetchall()
    return [
        {
            "id": r["id"],
            "name": r["name"],
            "callsign": r["callsign"],
            "vehicle_type": r["vehicle_type"],
            "capacity_units": r["capacity_units"],
            "cargo_compatibility": json.loads(r["cargo_compatibility_json"]),
            "current_lat": r["current_lat"],
            "current_lon": r["current_lon"],
            "home_warehouse_id": r["home_warehouse_id"],
            "status": r["status"],
            "assigned_order_id": r["assigned_order_id"],
            "speed_kmh": r["speed_kmh"],
            "updated_at": r["updated_at"],
        }
        for r in rows
    ]


def get_hazards(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return active flood polygons and road closure hazards."""
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM road_hazards WHERE is_active = 1 ORDER BY created_at DESC").fetchall()
    return [
        {
            "id": r["id"],
            "name": r["name"],
            "hazard_type": r["hazard_type"],
            "severity": r["severity"],
            "is_active": bool(r["is_active"]),
            "geometry": json.loads(r["geometry_json"]),
            "lat": r["lat"],
            "lon": r["lon"],
            "radius_km": r["radius_km"],
            "description": r["description"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def get_weather(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return cached or live weather telemetry rows ordered by zone code."""
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM weather_cache ORDER BY zone_code").fetchall()
    return [dict(r) for r in rows]


def get_requests(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return relief requests with parsed decision traces and plans."""
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM relief_requests ORDER BY created_at DESC").fetchall()
    return [
        {
            "id": r["id"],
            "operation_id": r["operation_id"],
            "disaster_id": r["disaster_id"],
            "title": r["title"],
            "disaster_type": r["disaster_type"],
            "zone_code": r["zone_code"],
            "affected_people": r["affected_people"],
            "severity": r["severity"],
            "items_requested": json.loads(r["items_requested_json"]),
            "description": r["description"],
            "status": r["status"],
            "priority_score": r["priority_score"],
            "decision_trace": json.loads(r["decision_trace_json"]),
            "plan": json.loads(r["plan_json"]),
            "mode": r["mode"],
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        }
        for r in rows
    ]


def get_deliveries(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return delivery orders joined with shipment legs and selected route geometries."""
    with get_connection(db_path) as conn:
        orders = conn.execute("SELECT * FROM delivery_orders ORDER BY created_at DESC").fetchall()
        legs = conn.execute("SELECT * FROM shipment_legs ORDER BY id").fetchall()
        routes = conn.execute("SELECT * FROM routes").fetchall()

    route_map = {
        r["id"]: {
            "id": r["id"],
            "origin_warehouse_id": r["origin_warehouse_id"],
            "destination_zone": r["destination_zone"],
            "geometry": json.loads(r["geometry_json"]),
            "distance_km": r["distance_km"],
            "eta_minutes": r["eta_minutes"],
            "safety_score": r["safety_score"],
            "safety_level": r["safety_level"],
            "is_feasible": bool(r["is_feasible"]),
            "source": r["source"],
            "penalties": json.loads(r["penalties_json"]),
            "reasoning": r["reasoning"],
            "is_selected": bool(r["is_selected"]),
        }
        for r in routes
    }

    legs_by_order: Dict[str, List[Dict[str, Any]]] = {}
    for leg in legs:
        legs_by_order.setdefault(leg["order_id"], []).append(
            {
                "id": leg["id"],
                "order_id": leg["order_id"],
                "operation_id": leg["operation_id"],
                "warehouse_id": leg["warehouse_id"],
                "destination_zone": leg["destination_zone"],
                "vehicle_id": leg["vehicle_id"],
                "route_id": leg["route_id"],
                "route": route_map.get(leg["route_id"]),
                "items": json.loads(leg["items_json"]),
                "status": leg["status"],
                "progress_pct": leg["progress_pct"],
                "current_waypoint_idx": leg["current_waypoint_idx"],
                "current_lat": leg["current_lat"],
                "current_lon": leg["current_lon"],
                "eta_minutes": leg["eta_minutes"],
                "started_at": leg["started_at"],
                "completed_at": leg["completed_at"],
            }
        )

    return [
        {
            "id": o["id"],
            "operation_id": o["operation_id"],
            "request_id": o["request_id"],
            "status": o["status"],
            "total_eta_minutes": o["total_eta_minutes"],
            "requires_approval": bool(o["requires_approval"]),
            "reasoning": o["reasoning"],
            "created_at": o["created_at"],
            "completed_at": o["completed_at"],
            "legs": legs_by_order.get(o["id"], []),
        }
        for o in orders
    ]


def get_routes(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return recent evaluated route candidates ordered newest first."""
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM routes ORDER BY created_at DESC LIMIT 80").fetchall()
    return [
        {
            "id": r["id"],
            "operation_id": r["operation_id"],
            "origin_warehouse_id": r["origin_warehouse_id"],
            "destination_zone": r["destination_zone"],
            "geometry": json.loads(r["geometry_json"]),
            "distance_km": r["distance_km"],
            "eta_minutes": r["eta_minutes"],
            "safety_score": r["safety_score"],
            "safety_level": r["safety_level"],
            "is_feasible": bool(r["is_feasible"]),
            "source": r["source"],
            "penalties": json.loads(r["penalties_json"]),
            "reasoning": r["reasoning"],
            "is_selected": bool(r["is_selected"]),
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def get_alerts(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return recent emergency alerts ordered newest first."""
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM emergency_alerts ORDER BY created_at DESC LIMIT 100").fetchall()
    return [
        {
            "id": r["id"],
            "operation_id": r["operation_id"],
            "severity": r["severity"],
            "title": r["title"],
            "message": r["message"],
            "source_agent": r["source_agent"],
            "acknowledged": bool(r["acknowledged"]),
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def get_events(db_path: Optional[str] = None, limit: int = 120) -> List[Dict[str, Any]]:
    """Return persisted EventLog entries up to limit."""
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM event_logs ORDER BY timestamp DESC LIMIT ?", (limit,)).fetchall()
    return [
        {
            "event_id": r["event_id"],
            "operation_id": r["operation_id"],
            "event_type": r["event_type"],
            "source_agent": r["source_agent"],
            "target_agent": r["target_agent"],
            "timestamp": r["timestamp"],
            "payload": json.loads(r["payload_json"]),
            "reasoning": r["reasoning"],
        }
        for r in rows
    ]


def get_agent_executions(db_path: Optional[str] = None, limit: int = 120) -> List[Dict[str, Any]]:
    """Return persisted agent execution records ordered most recent first."""
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM agent_executions ORDER BY completed_at DESC LIMIT ?", (limit,)).fetchall()
    return [
        {
            "id": r["id"],
            "operation_id": r["operation_id"],
            "agent_name": r["agent_name"],
            "status": r["status"],
            "mode": r["mode"],
            "confidence": r["confidence"],
            "input": json.loads(r["input_json"]),
            "output": json.loads(r["output_json"]),
            "reasoning": r["reasoning"],
            "duration_ms": r["duration_ms"],
            "started_at": r["started_at"],
            "completed_at": r["completed_at"],
        }
        for r in rows
    ]


AGENT_DEFINITIONS = [
    ("Orchestrator", "Decomposes disasters, coordinates concurrent agents, resolves conflicts & produces Relief Plans"),
    ("WeatherAgent", "Fetches Open-Meteo weather forecasts, applies deterministic hazard thresholds & flags storm risks"),
    ("InventoryAgent", "Computes per-person requirements, splits stock across depots & executes atomic reservations"),
    ("RouteAgent", "Queries OSRM + cached Bengaluru corridors, checks flood/closure geometry & scores safety"),
    ("FleetAgent", "Tracks 8 response vehicles server-side along polylines, locks units & handles breakdowns"),
    ("DispatchAgent", "Validates pre-dispatch checklist, creates multi-leg orders & enforces approval/completion"),
    ("MonitoringAgent", "Continuously watches active deliveries for new hazards/closures & triggers autonomous rerouting"),
]


def get_agents_summary(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Aggregate latest status, reasoning, mode, and task count for each of the 7 agents."""
    cfg = get_runtime_config(db_path)
    default_mode = cfg["ai_mode"]
    with get_connection(db_path) as conn:
        execs = conn.execute("SELECT * FROM agent_executions ORDER BY completed_at DESC").fetchall()

    by_agent: Dict[str, List[Any]] = {}
    for e in execs:
        by_agent.setdefault(e["agent_name"], []).append(e)

    summary: List[Dict[str, Any]] = []
    for name, role in AGENT_DEFINITIONS:
        rows = by_agent.get(name, [])
        latest = rows[0] if rows else None
        summary.append(
            {
                "name": name,
                "responsibility": role,
                "status": latest["status"] if latest else "IDLE",
                "mode": latest["mode"] if latest else default_mode,
                "last_reasoning": latest["reasoning"] if latest else "Standing by for incoming disaster operations.",
                "last_operation_id": latest["operation_id"] if latest else None,
                "confidence": latest["confidence"] if latest else 1.0,
                "tasks_completed": len(rows),
                "last_updated": latest["completed_at"] if latest else None,
            }
        )
    return summary


def _compute_impact_metrics(
    deliveries: List[Dict[str, Any]],
    requests: List[Dict[str, Any]],
    executions: List[Dict[str, Any]],
    routes: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Compute real operational impact metrics alongside the documented manual baseline."""
    rejected_routes_count = sum(1 for r in routes if not r["is_feasible"] or r["safety_level"] == "RED")
    completed_durations_sec = []
    for o in deliveries:
        if o["completed_at"] and o["created_at"]:
            with suppress(ValueError):
                t0 = datetime.fromisoformat(o["created_at"])
                t1 = datetime.fromisoformat(o["completed_at"])
                completed_durations_sec.append(max(1.0, (t1 - t0).total_seconds()))

    avg_swarm_plan_sec = round(sum(e["duration_ms"] for e in executions) / max(1, len(requests)) / 1000.0, 2) if requests else 0.0
    ratios = [float(req["plan"]["coverage_pct"]) for req in requests if isinstance(req.get("plan"), dict) and "coverage_pct" in req["plan"]]
    coverage_pct = round(sum(ratios) / len(ratios), 1) if ratios else 100.0

    return {
        "swarm_dispatch_time_sec": avg_swarm_plan_sec,
        "manual_baseline_minutes": 45,
        "manual_baseline_assumption": "Assumed manual phone/spreadsheet coordination baseline: 45 min per multi-depot dispatch",
        "supply_coverage_pct": coverage_pct,
        "unsafe_routes_rejected": rejected_routes_count,
        "avg_delivery_duration_sec": round(sum(completed_durations_sec) / len(completed_durations_sec), 1) if completed_durations_sec else 0.0,
    }


def build_dashboard_state(db_path: Optional[str] = None) -> Dict[str, Any]:
    """Assemble KPI metrics, impact metrics vs manual baseline, and full state snapshot."""
    from app.services.simulation_service import simulation_controller

    cfg = get_runtime_config(db_path)
    zones = get_zones(db_path)
    warehouses = get_warehouses(db_path)
    inventory = get_inventory(db_path)
    vehicles = get_vehicles(db_path)
    hazards = get_hazards(db_path)
    weather = get_weather(db_path)
    requests = get_requests(db_path)
    deliveries = get_deliveries(db_path)
    routes = get_routes(db_path)
    alerts = get_alerts(db_path)
    events = get_events(db_path)
    agents = get_agents_summary(db_path)
    executions = get_agent_executions(db_path)

    with get_connection(db_path) as conn:
        disasters = [dict(r) for r in conn.execute("SELECT * FROM disaster_events ORDER BY created_at DESC").fetchall()]

    return {
        "config": cfg,
        "simulation": simulation_controller.get_state(),
        "kpis": {
            "active_disasters": sum(1 for d in disasters if d["status"] == "ACTIVE"),
            "total_requests": len(requests),
            "available_supplies": sum(i["available"] for i in inventory),
            "available_vehicles": sum(1 for v in vehicles if v["status"] == "IDLE"),
            "total_vehicles": len(vehicles),
            "active_deliveries": sum(1 for o in deliveries if o["status"] in ("DISPATCHED", "IN_TRANSIT", "REROUTING", "PAUSED")),
            "completed_deliveries": sum(1 for o in deliveries if o["status"] == "COMPLETED"),
            "unacknowledged_alerts": sum(1 for a in alerts if not a["acknowledged"]),
        },
        "impact_metrics": _compute_impact_metrics(deliveries, requests, executions, routes),
        "zones": zones,
        "warehouses": warehouses,
        "inventory": inventory,
        "vehicles": vehicles,
        "hazards": hazards,
        "weather": weather,
        "disasters": disasters,
        "requests": requests,
        "deliveries": deliveries,
        "routes": routes,
        "alerts": alerts,
        "events": events,
        "agents": agents,
        "executions": executions,
    }
