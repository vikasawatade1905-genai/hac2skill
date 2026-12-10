"""Monitoring & Replanning Agent: watches active routes for hazards/closures and triggers autonomous rerouting."""

import asyncio
import json
from contextlib import suppress
from typing import Any, Dict, List, Optional
from pydantic import BaseModel

from app.agents.base import BaseAgent
from app.agents.route_agent import score_route_candidate, split_active_hazards
from app.core.event_bus import event_bus
from app.core.geo import sample_polyline
from app.core.logging import get_logger
from app.database import get_connection
from app.models.schemas import AgentMode, AgentStatus, EventType

logger = get_logger(__name__)


class MonitoringInput(BaseModel):
    trigger_reason: str = "periodic_scan"
    allow_live_osrm: bool = False


class MonitoringAgent(BaseAgent):
    agent_name = "MonitoringAgent"

    async def execute(self, payload: Any, operation_id: str, db_path: Optional[str] = None) -> Dict[str, Any]:
        """Scan active shipment legs and trigger autonomous replanning if hazards intersect."""
        inp = payload if isinstance(payload, MonitoringInput) else MonitoringInput.model_validate(payload)
        reroutes = await scan_and_replan_active_legs(
            allow_live_osrm=inp.allow_live_osrm, db_path=db_path
        )
        return {
            "status": AgentStatus.COMPLETED,
            "mode": AgentMode.FALLBACK,
            "confidence": 1.0,
            "reasoning": f"Scanned active legs ({inp.trigger_reason}): triggered {len(reroutes)} reroute(s).",
            "output": {"reroutes": reroutes},
        }


async def scan_and_replan_active_legs(
    allow_live_osrm: bool = False,
    db_path: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Inspect all EN_ROUTE/REROUTED legs' remaining polylines against active road hazards."""
    from app.agents.orchestrator import OrchestratorAgent

    with get_connection(db_path) as conn:
        legs = conn.execute(
            """
            SELECT l.*, r.geometry_json, r.id AS current_route_id, w.hazard_level
            FROM shipment_legs l
            JOIN routes r ON r.id = l.route_id
            LEFT JOIN weather_cache w ON w.zone_code = l.destination_zone
            WHERE l.status IN ('EN_ROUTE', 'REROUTED')
            """
        ).fetchall()
        hazards = [dict(r) for r in conn.execute("SELECT * FROM road_hazards WHERE is_active = 1").fetchall()]

    if not legs:
        return []

    flood_polys, closures = split_active_hazards(hazards)

    results: List[Dict[str, Any]] = []
    orchestrator = OrchestratorAgent()

    for leg in legs:
        dense = sample_polyline(json.loads(leg["geometry_json"]), step_km=0.4)
        idx = min(max(0, leg["current_waypoint_idx"]), max(0, len(dense) - 1))
        remaining_coords = dense[idx:]
        if len(remaining_coords) < 2:
            continue

        weather_hl = leg["hazard_level"] or "LOW"
        eval_rem = score_route_candidate(
            remaining_coords, weather_hl, flood_polys, closures, min_dist_km=1.0
        )

        # Trigger reroute if remaining path hits a closure (infeasible) or dropped to RED
        if not eval_rem["is_feasible"] or eval_rem["safety_level"] == "RED":
            reason = eval_rem["reasoning"]
            await event_bus.publish(
                event_type=EventType.ROUTE_UNSAFE,
                source_agent="MonitoringAgent",
                target_agent="Orchestrator",
                operation_id=leg["operation_id"],
                payload={
                    "leg_id": leg["id"],
                    "order_id": leg["order_id"],
                    "route_id": leg["current_route_id"],
                    "vehicle_id": leg["vehicle_id"],
                    "penalties": eval_rem["penalties"],
                },
                reasoning=f"Remaining route for {leg['vehicle_id']} unsafe: {reason}",
                db_path=db_path,
            )

            reroute_res = await orchestrator.handle_reroute(
                leg_id=leg["id"],
                reason=reason,
                weather_hazard=weather_hl,
                allow_live_osrm=allow_live_osrm,
                db_path=db_path,
            )
            results.append(reroute_res)

    return results


class MonitoringLoop:
    """Single supervised background monitor checking active routes and hazards."""

    def __init__(self) -> None:
        """Initialize background monitoring loop state."""
        self._task: Optional[asyncio.Task] = None
        self._running = False
        self._paused = False

    def start(self) -> None:
        """Start the background hazard monitoring loop."""
        if self._task and not self._task.done():
            return
        self._running = True
        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        """Gracefully cancel and await the background monitoring loop."""
        self._running = False
        if self._task:
            self._task.cancel()
            with suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    def pause(self) -> None:
        """Pause periodic hazard scanning."""
        self._paused = True

    def resume(self) -> None:
        """Resume periodic hazard scanning."""
        self._paused = False

    async def _loop(self) -> None:
        """Continuously scan active legs every 2 seconds."""
        while self._running:
            try:
                if not self._paused:
                    await scan_and_replan_active_legs(allow_live_osrm=False)
                await asyncio.sleep(2.0)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.warning("MonitoringLoop iteration error: %s", exc)
                await asyncio.sleep(2.0)


monitoring_loop = MonitoringLoop()
