"""One-click scripted disaster simulation driving real backend agents with Pause/Resume/Reset."""

import asyncio
import json
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from app.agents.fleet_agent import fleet_loop
from app.agents.monitoring_agent import monitoring_loop, scan_and_replan_active_legs
from app.agents.orchestrator import create_and_orchestrate_request
from app.core.event_bus import event_bus
from app.database import get_connection, transaction
from app.models.schemas import EventType, SeverityLevel
from app.seed.seed_data import reset_database
from app.services.state_service import build_dashboard_state, get_runtime_config


class SimulationController:
    """Controls the 6-beat deterministic Bengaluru Whitefield Flood simulation."""

    def __init__(self) -> None:
        self._task: Optional[asyncio.Task] = None
        self.status: str = "IDLE"  # IDLE | RUNNING | PAUSED | COMPLETED | FAILED
        self.current_phase: str = "IDLE"
        self.caption: str = "Ready to launch autonomous disaster response simulation."
        self.operation_id: Optional[str] = None
        self.order_id: Optional[str] = None
        self._pause_event = asyncio.Event()
        self._pause_event.set()

    def get_state(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "current_phase": self.current_phase,
            "caption": self.caption,
            "operation_id": self.operation_id,
            "order_id": self.order_id,
        }

    async def _broadcast_sim_state(self) -> None:
        await event_bus.broadcast_raw({"type": "SIM_STATUS", "data": self.get_state()})

    async def start(self) -> Dict[str, Any]:
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

        # Clean reset so demo is 100% deterministic every single run
        reset_database()
        fleet_loop.resume()
        monitoring_loop.resume()
        self._pause_event.set()
        self.status = "RUNNING"
        self.current_phase = "DETECT"
        self.caption = "Detecting flood emergency in Whitefield (Zone B)..."
        self.operation_id = None
        self.order_id = None
        await event_bus.broadcast_raw({"type": "STATE_SNAPSHOT", "data": build_dashboard_state()})
        await self._broadcast_sim_state()

        self._task = asyncio.create_task(self._run_beats())
        return self.get_state()

    async def pause(self) -> Dict[str, Any]:
        if self.status == "RUNNING":
            self.status = "PAUSED"
            self._pause_event.clear()
            fleet_loop.pause()
            monitoring_loop.pause()
            self.caption = f"Simulation paused during {self.current_phase} phase."
            await self._broadcast_sim_state()
        return self.get_state()

    async def resume(self) -> Dict[str, Any]:
        if self.status == "PAUSED":
            self.status = "RUNNING"
            self._pause_event.set()
            fleet_loop.resume()
            monitoring_loop.resume()
            self.caption = f"Simulation resumed in {self.current_phase} phase."
            await self._broadcast_sim_state()
        return self.get_state()

    async def reset(self) -> Dict[str, Any]:
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self._task = None
        self._pause_event.set()
        fleet_loop.resume()
        monitoring_loop.resume()
        reset_database()
        self.status = "IDLE"
        self.current_phase = "IDLE"
        self.caption = "Clean Bengaluru seed state restored."
        self.operation_id = None
        self.order_id = None
        snapshot = build_dashboard_state()
        await event_bus.broadcast_raw({"type": "STATE_SNAPSHOT", "data": snapshot})
        await self._broadcast_sim_state()
        return {"status": "reset", "simulation": self.get_state(), "state": snapshot}

    async def _wait_scaled(self, seconds: float) -> None:
        elapsed = 0.0
        step = 0.25
        while elapsed < seconds:
            await self._pause_event.wait()
            cfg = get_runtime_config()
            speed = max(0.25, float(cfg.get("sim_speed", 1.0)))
            await asyncio.sleep(step)
            elapsed += step * speed

    async def _run_beats(self) -> None:
        try:
            # Beat 1 & 2: Detect -> Collaborate (Weather || Inventory -> Route || Fleet) -> Beat 3: Dispatch
            await self._pause_event.wait()
            self.current_phase = "DETECT"
            self.caption = "Beat 1: Severe monsoon flood detected in Whitefield (Zone B) — 500 citizens stranded."
            await self._broadcast_sim_state()
            await self._wait_scaled(2.0)

            await self._pause_event.wait()
            self.current_phase = "COLLABORATE"
            self.caption = "Beat 2: Orchestrator running Weather || Inventory, then Route || Fleet concurrently..."
            await self._broadcast_sim_state()

            res = await create_and_orchestrate_request(
                title="Whitefield Monsoon Flash Flood (Zone B)",
                disaster_type="Flood",
                zone_code="B",
                affected_people=500,
                severity=SeverityLevel.CRITICAL.value,
                vulnerable_groups=["children", "elderly"],
                description="Heavy waterlogging near Whitefield & Varthur; 500 residents need drinking water, food & medical kits.",
                auto_plan=True,
                allow_live_external=False,
            )
            self.operation_id = res["operation_id"]
            orch_out = (res.get("orchestration") or {}).get("output", {})
            self.order_id = orch_out.get("order_id")

            # Ensure order is dispatched even if user had auto_dispatch off in settings? Respect approval mode if set!
            await self._pause_event.wait()
            self.current_phase = "DISPATCH"
            self.caption = f"Beat 3: Multi-depot split dispatched ({self.order_id}); vehicles moving live along safe corridors."
            await self._broadcast_sim_state()
            await event_bus.broadcast_raw({"type": "STATE_SNAPSHOT", "data": build_dashboard_state()})

            # Wait until WH-HBL leg has traveled ~25%-45% along North ORR corridor before injecting hazard
            for _ in range(30):
                await self._wait_scaled(1.5)
                with get_connection() as conn:
                    hbl_leg = conn.execute(
                        "SELECT * FROM shipment_legs WHERE operation_id = ? AND warehouse_id = 'WH-HBL' LIMIT 1",
                        (self.operation_id,),
                    ).fetchone()
                if hbl_leg and (hbl_leg["progress_pct"] >= 22.0 or hbl_leg["status"] == "COMPLETED"):
                    break

            # Beat 4: Inject road closure right on the active WH-HBL corridor [13.022, 77.752]
            await self._pause_event.wait()
            self.current_phase = "HAZARD"
            self.caption = "Beat 4: EMERGENCY — Road closure reported at Hoodi-Whitefield Flyover on active route!"
            await self._broadcast_sim_state()

            now = datetime.now(timezone.utc).isoformat()
            haz_id = "HAZ-DEMO-HOODI"
            haz_geom = [[13.020, 77.748], [13.024, 77.756]]
            with transaction() as conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO road_hazards
                        (id, name, hazard_type, severity, is_active, geometry_json, lat, lon, radius_km, description, created_at)
                    VALUES (?, 'Hoodi-Whitefield Flyover Collapse (Live Hazard)', 'CLOSURE', 'CRITICAL', 1, ?, 13.022, 77.752, 0.55,
                            'Sudden bridge abutment collapse blocking North ORR-Hoodi corridor.', ?)
                    """,
                    (haz_id, json.dumps(haz_geom), now),
                )

            await event_bus.publish(
                event_type=EventType.ALERT_CREATED,
                source_agent="HazardSensor",
                target_agent="MonitoringAgent",
                operation_id=self.operation_id or "SIM",
                payload={"hazard_id": haz_id, "lat": 13.022, "lon": 77.752, "hazard_type": "CLOSURE"},
                reasoning="Road closure detected at Hoodi-Whitefield Flyover (13.022, 77.752).",
            )

            # Beat 5: Replan via MonitoringAgent -> Orchestrator -> RouteAgent
            await self._pause_event.wait()
            self.current_phase = "REPLAN"
            self.caption = "Beat 5: MonitoringAgent detected blocked corridor — Orchestrator & RouteAgent computing safe eastern detour!"
            await self._broadcast_sim_state()
            await scan_and_replan_active_legs(allow_live_osrm=False)
            await event_bus.broadcast_raw({"type": "STATE_SNAPSHOT", "data": build_dashboard_state()})

            # Beat 6: Wait for vehicle(s) to finish delivery
            await self._pause_event.wait()
            self.current_phase = "DELIVER"
            self.caption = "Beat 6: Vehicles navigating safe detour to Zone B shelter..."
            await self._broadcast_sim_state()

            for _ in range(90):
                await self._wait_scaled(1.5)
                if not self.order_id:
                    break
                with get_connection() as conn:
                    order_row = conn.execute(
                        "SELECT status FROM delivery_orders WHERE id = ?", (self.order_id,)
                    ).fetchone()
                if order_row and order_row["status"] == "COMPLETED":
                    break

            self.status = "COMPLETED"
            self.current_phase = "DELIVER"
            self.caption = f"Delivery {self.order_id} COMPLETED — 500 citizens served, inventory & fleet reconciled."
            await event_bus.broadcast_raw({"type": "STATE_SNAPSHOT", "data": build_dashboard_state()})
            await self._broadcast_sim_state()

        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self.status = "FAILED"
            self.caption = f"Simulation error: {exc}"
            await self._broadcast_sim_state()


simulation_controller = SimulationController()
