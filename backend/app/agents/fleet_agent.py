"""Fleet Tracker Agent: vehicle matching, exclusive locking, server-side polyline movement & breakdown recovery."""

import asyncio
import json
from contextlib import suppress
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pydantic import BaseModel

from app.agents.base import BaseAgent
from app.core.event_bus import event_bus
from app.core.geo import haversine_km, sample_polyline
from app.core.logging import get_logger
from app.database import get_connection, transaction
from app.models.schemas import AgentMode, AgentStatus, EventType, SeverityLevel, VehicleStatus

logger = get_logger(__name__)


class FleetInput(BaseModel):
    allocations: Dict[str, Dict[str, int]]  # warehouse_id -> {category: qty}
    preferred_only_idle: bool = True


def score_vehicle_for_leg(
    vehicle: Dict[str, Any],
    warehouse: Dict[str, Any],
    leg_items: Dict[str, int],
) -> Optional[Dict[str, Any]]:
    """Score an IDLE vehicle for a single warehouse leg; return None if ineligible."""
    if vehicle["status"] != VehicleStatus.IDLE.value or vehicle["assigned_order_id"] is not None:
        return None
    total_units = sum(leg_items.values())
    if vehicle["capacity_units"] < total_units:
        return None

    compat = set(vehicle["cargo_compatibility"])
    needed_cats = set(leg_items.keys())
    if not needed_cats.issubset(compat):
        return None

    dist_km = haversine_km(vehicle["current_lat"], vehicle["current_lon"], warehouse["lat"], warehouse["lon"])
    if dist_km > 120.0:
        return None
    cap_ratio = total_units / max(1, vehicle["capacity_units"])
    # Prefer vehicles stationed at or near the origin depot, good capacity utilization, medical preference if med heavy
    med_bonus = 0.0
    if "medical_kits" in needed_cats and vehicle["vehicle_type"] in ("Medical Vehicle", "Emergency Response Vehicle"):
        med_bonus = 12.0
    if vehicle["home_warehouse_id"] == warehouse["id"]:
        med_bonus += 15.0

    score = round(70.0 + (cap_ratio * 20.0) + med_bonus - (dist_km * 1.4), 2)
    return {
        "vehicle_id": vehicle["id"],
        "name": vehicle["name"],
        "vehicle_type": vehicle["vehicle_type"],
        "capacity_units": vehicle["capacity_units"],
        "leg_units": total_units,
        "dist_to_depot_km": round(dist_km, 2),
        "score": score,
    }


class FleetAgent(BaseAgent):
    agent_name = "FleetAgent"

    async def execute(self, payload: Any, operation_id: str, db_path: Optional[str] = None) -> Dict[str, Any]:
        """Match compatible IDLE vehicles with sufficient capacity to warehouse legs."""
        inp = payload if isinstance(payload, FleetInput) else FleetInput.model_validate(payload)

        with get_connection(db_path) as conn:
            wh_map = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM warehouses").fetchall()}
            v_rows = conn.execute("SELECT * FROM vehicles").fetchall()

        vehicles = [
            {
                **dict(v),
                "cargo_compatibility": json.loads(v["cargo_compatibility_json"]),
            }
            for v in v_rows
        ]

        assigned_ids: set[str] = set()
        assignments: Dict[str, Dict[str, Any]] = {}
        unassigned_legs: List[str] = []
        reasons: List[str] = []

        for wh_id, leg_items in inp.allocations.items():
            wh = wh_map.get(wh_id)
            if not wh:
                unassigned_legs.append(wh_id)
                continue
            candidates = []
            for v in vehicles:
                if v["id"] in assigned_ids:
                    continue
                scored = score_vehicle_for_leg(v, wh, leg_items)
                if scored:
                    candidates.append(scored)

            candidates.sort(key=lambda c: c["score"], reverse=True)
            if candidates:
                best = candidates[0]
                assigned_ids.add(best["vehicle_id"])
                assignments[wh_id] = best
                reasons.append(
                    f"{wh_id} ({sum(leg_items.values())} units) -> {best['name']} [{best['vehicle_id']}] "
                    f"(cap {best['capacity_units']}, {best['dist_to_depot_km']} km away, score {best['score']})"
                )
            else:
                unassigned_legs.append(wh_id)
                reasons.append(f"{wh_id}: NO compatible IDLE vehicle with capacity >= {sum(leg_items.values())}")

        if unassigned_legs:
            await self.create_alert(
                operation_id=operation_id,
                severity=SeverityLevel.HIGH,
                title="Insufficient Fleet Capacity",
                message=f"Could not find available vehicles for warehouse leg(s): {', '.join(unassigned_legs)}.",
                db_path=db_path,
            )

        return {
            "status": AgentStatus.COMPLETED if not unassigned_legs else AgentStatus.WARNING,
            "mode": AgentMode.FALLBACK,
            "confidence": 0.96 if not unassigned_legs else 0.4,
            "reasoning": "; ".join(reasons) or "No legs to assign.",
            "output": {
                "assignments": assignments,
                "unassigned_legs": unassigned_legs,
                "all_assigned": len(unassigned_legs) == 0,
            },
        }


async def step_vehicles_tick(sim_speed: float = 1.0, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Advance all EN_ROUTE shipment legs along their route polylines and complete arrived legs."""
    from app.agents.dispatch_agent import complete_leg_if_arrived

    with get_connection(db_path) as conn:
        legs = conn.execute(
            """
            SELECT l.*, r.geometry_json, r.distance_km, v.speed_kmh, v.name AS vehicle_name
            FROM shipment_legs l
            JOIN routes r ON r.id = l.route_id
            JOIN vehicles v ON v.id = l.vehicle_id
            WHERE l.status IN ('EN_ROUTE', 'REROUTED')
            """
        ).fetchall()

    moved_events: List[Dict[str, Any]] = []
    now = datetime.now(timezone.utc).isoformat()

    for leg in legs:
        raw_coords = json.loads(leg["geometry_json"])
        dense = sample_polyline(raw_coords, step_km=0.4)
        total_pts = len(dense)
        if total_pts < 2:
            continue

        # Advance waypoints proportionally to sim_speed so a ~24 km trip (~60 pts) takes ~30-45s at 1.5x speed
        step_inc = max(1, int(round(1.5 * sim_speed)))
        next_idx = min(total_pts - 1, leg["current_waypoint_idx"] + step_inc)
        next_lat, next_lon = dense[next_idx][0], dense[next_idx][1]
        progress = round((next_idx / (total_pts - 1)) * 100.0, 1)
        remaining_frac = max(0.0, 1.0 - (next_idx / (total_pts - 1)))
        eta_min = round((float(leg["distance_km"]) * remaining_frac / max(10.0, float(leg["speed_kmh"]))) * 60.0, 1)

        with transaction(db_path) as conn:
            conn.execute(
                """
                UPDATE shipment_legs
                SET current_waypoint_idx = ?, current_lat = ?, current_lon = ?, progress_pct = ?, eta_minutes = ?
                WHERE id = ?
                """,
                (next_idx, next_lat, next_lon, progress, eta_min, leg["id"]),
            )
            conn.execute(
                """
                UPDATE vehicles
                SET current_lat = ?, current_lon = ?, updated_at = ?
                WHERE id = ?
                """,
                (next_lat, next_lon, now, leg["vehicle_id"]),
            )

        ev = await event_bus.publish(
            event_type=EventType.VEHICLE_MOVED,
            source_agent="FleetAgent",
            target_agent="MonitoringAgent",
            operation_id=leg["operation_id"],
            payload={
                "leg_id": leg["id"],
                "order_id": leg["order_id"],
                "vehicle_id": leg["vehicle_id"],
                "vehicle_name": leg["vehicle_name"],
                "lat": next_lat,
                "lon": next_lon,
                "progress_pct": progress,
                "eta_minutes": eta_min,
            },
            reasoning=f"{leg['vehicle_name']} ({leg['vehicle_id']}) at {progress}% along route to Zone {leg['destination_zone']} (ETA {eta_min} min).",
            db_path=db_path,
        )
        moved_events.append(ev)

        if next_idx >= total_pts - 1:
            await complete_leg_if_arrived(leg["id"], db_path=db_path)

    return moved_events


async def simulate_vehicle_breakdown(vehicle_id: str, db_path: Optional[str] = None) -> Dict[str, Any]:
    """Fail an active vehicle mid-route and automatically assign a compatible replacement if available."""
    now = datetime.now(timezone.utc).isoformat()
    with transaction(db_path) as conn:
        veh = conn.execute("SELECT * FROM vehicles WHERE id = ?", (vehicle_id,)).fetchone()
        if not veh:
            raise ValueError(f"Vehicle {vehicle_id} not found")
        active_leg = conn.execute(
            "SELECT * FROM shipment_legs WHERE vehicle_id = ? AND status IN ('EN_ROUTE', 'REROUTED', 'PAUSED') LIMIT 1",
            (vehicle_id,),
        ).fetchone()

        conn.execute(
            "UPDATE vehicles SET status = 'UNAVAILABLE', assigned_order_id = NULL, updated_at = ? WHERE id = ?",
            (now, vehicle_id),
        )

        if not active_leg:
            return {"vehicle_id": vehicle_id, "status": "UNAVAILABLE", "reassigned_to": None}

        leg_items = json.loads(active_leg["items_json"])
        idle_rows = conn.execute(
            "SELECT * FROM vehicles WHERE status = 'IDLE' AND assigned_order_id IS NULL AND id != ?",
            (vehicle_id,),
        ).fetchall()

        wh = {"id": active_leg["warehouse_id"], "lat": active_leg["current_lat"], "lon": active_leg["current_lon"]}
        candidates = []
        for r in idle_rows:
            v_dict = {**dict(r), "cargo_compatibility": json.loads(r["cargo_compatibility_json"])}
            scored = score_vehicle_for_leg(v_dict, wh, leg_items)
            if scored:
                candidates.append(scored)
        candidates.sort(key=lambda c: c["score"], reverse=True)

        replacement = candidates[0] if candidates else None
        if replacement:
            conn.execute(
                "UPDATE vehicles SET status = 'EN_ROUTE', assigned_order_id = ?, current_lat = ?, current_lon = ?, updated_at = ? WHERE id = ?",
                (active_leg["order_id"], active_leg["current_lat"], active_leg["current_lon"], now, replacement["vehicle_id"]),
            )
            conn.execute(
                "UPDATE shipment_legs SET vehicle_id = ? WHERE id = ?",
                (replacement["vehicle_id"], active_leg["id"]),
            )
        else:
            conn.execute("UPDATE shipment_legs SET status = 'PAUSED' WHERE id = ?", (active_leg["id"],))

    op_id = active_leg["operation_id"]
    await event_bus.publish(
        event_type=EventType.VEHICLE_FAILURE,
        source_agent="FleetAgent",
        target_agent="DispatchAgent",
        operation_id=op_id,
        payload={
            "failed_vehicle_id": vehicle_id,
            "leg_id": active_leg["id"],
            "replacement_vehicle_id": replacement["vehicle_id"] if replacement else None,
        },
        reasoning=(
            f"Vehicle {vehicle_id} reported mechanical failure; automatically transferred leg to "
            f"{replacement['name']} ({replacement['vehicle_id']})."
            if replacement
            else f"Vehicle {vehicle_id} failed; no compatible replacement vehicle available — leg PAUSED."
        ),
        db_path=db_path,
    )
    return {
        "vehicle_id": vehicle_id,
        "status": "UNAVAILABLE",
        "reassigned_to": replacement["vehicle_id"] if replacement else None,
    }


class FleetMovementLoop:
    """Single supervised background loop advancing EN_ROUTE vehicles."""

    def __init__(self) -> None:
        """Initialize background movement loop state."""
        self._task: Optional[asyncio.Task] = None
        self._running = False
        self._paused = False

    def start(self) -> None:
        """Start the background movement task if not already running."""
        if self._task and not self._task.done():
            return
        self._running = True
        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        """Gracefully cancel and await the background movement task."""
        self._running = False
        if self._task:
            self._task.cancel()
            with suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    def pause(self) -> None:
        """Pause server-side vehicle advancement."""
        self._paused = True

    def resume(self) -> None:
        """Resume server-side vehicle advancement."""
        self._paused = False

    @property
    def is_paused(self) -> bool:
        """Return True if movement advancement is paused."""
        return self._paused

    async def _loop(self) -> None:
        """Periodically advance all EN_ROUTE vehicles at configured cadence."""
        from app.config import get_settings
        from app.services.state_service import get_runtime_config

        while self._running:
            try:
                settings = get_settings()
                if not self._paused:
                    cfg = get_runtime_config()
                    await step_vehicles_tick(sim_speed=float(cfg.get("sim_speed", settings.SIM_SPEED)))
                await asyncio.sleep(max(0.5, float(settings.VEHICLE_UPDATE_SECONDS)))
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.warning("FleetMovementLoop iteration error: %s", exc)
                await asyncio.sleep(2.0)


fleet_loop = FleetMovementLoop()
