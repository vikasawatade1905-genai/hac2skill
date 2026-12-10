"""Orchestrator Agent: concurrent swarm coordination, conflict resolution, Decision Trace, and rerouting."""

import asyncio
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.agents.base import BaseAgent
from app.agents.dispatch_agent import DispatchAgent, DispatchInput
from app.agents.fleet_agent import FleetAgent, FleetInput
from app.agents.inventory_agent import InventoryAgent, InventoryInput, release_reservations
from app.agents.route_agent import RouteAgent, RouteInput
from app.agents.weather_agent import WeatherAgent, WeatherInput
from app.core.event_bus import event_bus
from app.core.gemini_client import propose_json
from app.database import get_connection, transaction
from app.models.schemas import (
    AgentMode,
    AgentStatus,
    EventType,
    SeverityLevel,
)
from app.services.state_service import get_runtime_config


class OrchestratorPlanProposal(BaseModel):
    priority_rationale: str
    coordination_strategy: str
    risk_notes: List[str] = Field(default_factory=list)


class OrchestratorInput(BaseModel):
    request_id: str
    allow_live_external: bool = False
    auto_dispatch_override: Optional[bool] = None


def compute_priority_score(severity: str, affected_people: int, vulnerable_groups: List[str]) -> float:
    """Compute deterministic triage priority score from severity, headcount, and vulnerability."""
    sev_weight = {"LOW": 20.0, "MEDIUM": 45.0, "HIGH": 75.0, "CRITICAL": 100.0}.get(severity, 50.0)
    pop_score = min(40.0, affected_people / 25.0)
    vuln_bonus = min(20.0, len(vulnerable_groups) * 7.5)
    return round(sev_weight + pop_score + vuln_bonus, 1)


class OrchestratorAgent(BaseAgent):
    agent_name = "Orchestrator"

    async def execute(self, payload: Any, operation_id: str, db_path: Optional[str] = None) -> Dict[str, Any]:
        """Coordinate concurrent swarm stages, resolve conflicts, validate gates, and persist plan."""
        inp = payload if isinstance(payload, OrchestratorInput) else OrchestratorInput.model_validate(payload)

        with get_connection(db_path) as conn:
            req_row = conn.execute("SELECT * FROM relief_requests WHERE id = ?", (inp.request_id,)).fetchone()
            if not req_row:
                raise ValueError(f"ReliefRequest {inp.request_id} not found")
            dis_row = conn.execute("SELECT * FROM disaster_events WHERE id = ?", (req_row["disaster_id"],)).fetchone()

        items_requested = json.loads(req_row["items_requested_json"]) or None
        vulnerable = json.loads(dis_row["vulnerable_groups_json"]) if dis_row else []
        priority_score = compute_priority_score(req_row["severity"], req_row["affected_people"], vulnerable)
        zone_code = req_row["zone_code"]
        decision_trace: List[Dict[str, Any]] = []

        # Step 1: Optional Gemini task decomposition & prioritization proposal (Propose, Validate, Commit)
        mode, strategy_note, trace_step1 = await self._propose_strategy(
            req_row=req_row, zone_code=zone_code, vulnerable=vulnerable, priority_score=priority_score
        )
        decision_trace.append(trace_step1)

        # Step 2: Concurrent Weather || Inventory
        weather_agent = WeatherAgent()
        inventory_agent = InventoryAgent()
        wx_res, inv_res = await asyncio.gather(
            weather_agent.run(
                WeatherInput(zone_codes=[zone_code], allow_live=inp.allow_live_external),
                operation_id=operation_id,
                db_path=db_path,
            ),
            inventory_agent.run(
                InventoryInput(
                    request_id=inp.request_id,
                    zone_code=zone_code,
                    affected_people=req_row["affected_people"],
                    items_requested=items_requested,
                    reserve=True,
                ),
                operation_id=operation_id,
                db_path=db_path,
            ),
        )

        weather_hazard = wx_res.output.get("highest_hazard", "LOW")
        allocations = inv_res.output.get("allocations", {})
        decision_trace.extend(
            [
                {
                    "step": "2a. Weather Telemetry (Concurrent)",
                    "agent": "WeatherAgent",
                    "mode": wx_res.mode.value,
                    "decision": f"Zone {zone_code} weather hazard = {weather_hazard}",
                    "reasoning": wx_res.reasoning,
                    "confidence": wx_res.confidence,
                },
                {
                    "step": "2b. Multi-Depot Stock Allocation (Concurrent)",
                    "agent": "InventoryAgent",
                    "mode": inv_res.mode.value,
                    "decision": f"Allocated across {len(allocations)} depot(s) ({inv_res.output.get('coverage_pct', 0)}% coverage)",
                    "reasoning": inv_res.reasoning,
                    "confidence": inv_res.confidence,
                    "alternatives_considered": inv_res.output.get("depot_rankings", []),
                },
            ]
        )

        if not allocations:
            return self._halt_no_stock(inp.request_id, priority_score, decision_trace, mode, db_path=db_path)

        # Step 3: Concurrent Route || Fleet (+ conflict resolution if a depot has no safe route)
        rte_res, flt_res = await self._run_route_and_fleet(
            allocations, zone_code, weather_hazard, inp.allow_live_external, operation_id, db_path
        )
        selected_routes = rte_res.output.get("selected_by_warehouse", {})
        blocked_whs = [wh_id for wh_id in allocations if wh_id not in selected_routes]
        if blocked_whs:
            inv_res, rte_res, flt_res, allocations, selected_routes = await self._resolve_route_conflicts(
                inventory_agent, inp, req_row, items_requested, weather_hazard, blocked_whs, decision_trace, operation_id, db_path
            )

        decision_trace.extend(
            [
                {
                    "step": "3a. Route Safety & Geometry Analysis (Concurrent)",
                    "agent": "RouteAgent",
                    "mode": rte_res.mode.value,
                    "decision": f"Selected {len(selected_routes)} safe corridor(s)",
                    "reasoning": rte_res.reasoning,
                    "confidence": rte_res.confidence,
                    "rejected_routes": [
                        {"name": c["name"], "score": c["safety_score"], "level": c["safety_level"], "reason": c["reasoning"]}
                        for c in rte_res.output.get("all_candidates", [])
                        if not c.get("is_selected")
                    ],
                },
                {
                    "step": "3b. Fleet Matching & Capacity Lock (Concurrent)",
                    "agent": "FleetAgent",
                    "mode": flt_res.mode.value,
                    "decision": f"Assigned {len(flt_res.output.get('assignments', {}))} vehicle(s)",
                    "reasoning": flt_res.reasoning,
                    "confidence": flt_res.confidence,
                },
            ]
        )

        if not rte_res.output.get("all_feasible") or not flt_res.output.get("all_assigned"):
            return await self._halt_blocked_dispatch(
                operation_id, inp.request_id, zone_code, priority_score, decision_trace, allocations, inv_res, rte_res, flt_res, mode, db_path
            )

        # Step 4: Dispatch Agent atomic execution
        cfg = get_runtime_config(db_path)
        auto_disp = cfg["auto_dispatch"] if inp.auto_dispatch_override is None else inp.auto_dispatch_override
        disp_agent = DispatchAgent()
        disp_res = await disp_agent.run(
            DispatchInput(
                request_id=inp.request_id,
                destination_zone=zone_code,
                allocations=allocations,
                selected_routes=selected_routes,
                vehicle_assignments=flt_res.output["assignments"],
                auto_dispatch=auto_disp,
                reasoning_summary=strategy_note,
            ),
            operation_id=operation_id,
            db_path=db_path,
        )

        decision_trace.append(
            {
                "step": "4. Atomic Order & Dispatch",
                "agent": "DispatchAgent",
                "mode": disp_res.mode.value,
                "decision": f"Order {disp_res.output.get('order_id')} -> {disp_res.output.get('order_status')}",
                "reasoning": disp_res.reasoning,
                "confidence": disp_res.confidence,
            }
        )

        plan_obj = {
            "allocations": allocations,
            "coverage_pct": inv_res.output.get("coverage_pct", 100.0),
            "shortages": inv_res.output.get("shortages", {}),
            "weather_hazard": weather_hazard,
            "selected_routes": {
                k: {"id": v["id"], "name": v["name"], "safety_score": v["safety_score"], "eta_minutes": v["eta_minutes"]}
                for k, v in selected_routes.items()
            },
            "vehicles": flt_res.output["assignments"],
            "order_id": disp_res.output.get("order_id"),
            "order_status": disp_res.output.get("order_status"),
            "strategy_note": strategy_note,
        }
        req_status = "IN_PROGRESS" if auto_disp else "PENDING_APPROVAL"
        self._persist_plan(inp.request_id, priority_score, decision_trace, plan_obj, mode.value, req_status, db_path)

        return {
            "status": AgentStatus.COMPLETED,
            "mode": mode,
            "confidence": 0.95,
            "reasoning": (
                f"Coordinated 7-agent response for Zone {zone_code}: "
                f"split across {len(allocations)} depot(s), order {disp_res.output.get('order_id')} ({disp_res.output.get('order_status')})."
            ),
            "output": {
                "operation_id": operation_id,
                "order_id": disp_res.output.get("order_id"),
                "order_status": disp_res.output.get("order_status"),
                "plan": plan_obj,
                "decision_trace": decision_trace,
            },
        }

    async def _propose_strategy(
        self,
        req_row: Any,
        zone_code: str,
        vulnerable: List[str],
        priority_score: float,
    ) -> tuple[AgentMode, str, Dict[str, Any]]:
        """Propose task prioritization via Gemini with deterministic fallback."""
        ai_proposal = await propose_json(
            prompt=(
                f"You are an emergency logistics orchestrator. "
                f"Disaster: {req_row['disaster_type']} in Zone {zone_code}, severity={req_row['severity']}, "
                f"affected_people={req_row['affected_people']}, vulnerable_groups={vulnerable}. "
                f"Return JSON with keys: priority_rationale (string), coordination_strategy (string), risk_notes (list of strings)."
            ),
            schema_model=OrchestratorPlanProposal,
        )
        mode = AgentMode.AI if ai_proposal else AgentMode.FALLBACK
        strategy_note = (
            ai_proposal["coordination_strategy"]
            if ai_proposal
            else f"Deterministic parallel swarm graph for {req_row['severity']} {req_row['disaster_type']} in Zone {zone_code}."
        )
        trace_step = {
            "step": "1. Task Decomposition & Triage",
            "agent": "Orchestrator",
            "mode": mode.value,
            "decision": f"Priority score {priority_score}",
            "reasoning": ai_proposal["priority_rationale"] if ai_proposal else strategy_note,
            "confidence": 0.92 if ai_proposal else 1.0,
        }
        return mode, strategy_note, trace_step

    def _halt_no_stock(
        self,
        request_id: str,
        priority_score: float,
        decision_trace: List[Dict[str, Any]],
        mode: AgentMode,
        db_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Persist blocked state when zero inventory is available across regional depots."""
        decision_trace.append(
            {
                "step": "3. Operation Halted",
                "agent": "Orchestrator",
                "mode": AgentMode.FALLBACK.value,
                "decision": "No stock available across all depots",
                "reasoning": "Zero allocatable inventory; awaiting replenishment.",
                "confidence": 1.0,
            }
        )
        self._persist_plan(request_id, priority_score, decision_trace, {"allocations": {}, "coverage_pct": 0}, mode.value, "BLOCKED_NO_STOCK", db_path)
        return {
            "status": AgentStatus.WARNING,
            "mode": mode,
            "confidence": 0.5,
            "reasoning": "Halted: zero available stock across regional depots.",
            "output": {"decision_trace": decision_trace, "order_id": None},
        }

    async def _resolve_route_conflicts(
        self,
        inventory_agent: InventoryAgent,
        inp: OrchestratorInput,
        req_row: Any,
        items_requested: Optional[Dict[str, int]],
        weather_hazard: str,
        blocked_whs: List[str],
        decision_trace: List[Dict[str, Any]],
        operation_id: str,
        db_path: Optional[str],
    ) -> tuple[Any, Any, Any, Dict[str, Dict[str, int]], Dict[str, Any]]:
        """Penalize depots with infeasible routes and re-allocate from reachable depots."""
        release_reservations(operation_id, db_path=db_path)
        hints = {wh_id: -50.0 for wh_id in blocked_whs}
        inv_res = await inventory_agent.run(
            InventoryInput(
                request_id=inp.request_id,
                zone_code=req_row["zone_code"],
                affected_people=req_row["affected_people"],
                items_requested=items_requested,
                route_safety_hints=hints,
                reserve=True,
            ),
            operation_id=operation_id,
            db_path=db_path,
        )
        allocations = inv_res.output.get("allocations", {})
        rte_res, flt_res = await self._run_route_and_fleet(
            allocations, req_row["zone_code"], weather_hazard, inp.allow_live_external, operation_id, db_path
        )
        selected_routes = rte_res.output.get("selected_by_warehouse", {})
        decision_trace.append(
            {
                "step": "3c. Conflict Resolution",
                "agent": "Orchestrator",
                "mode": AgentMode.FALLBACK.value,
                "decision": f"Re-allocated away from blocked depot(s): {', '.join(blocked_whs)}",
                "reasoning": f"Initial depot(s) {blocked_whs} had no feasible safe route; switched to reachable depots.",
                "confidence": 0.95,
            }
        )
        return inv_res, rte_res, flt_res, allocations, selected_routes

    async def _halt_blocked_dispatch(
        self,
        operation_id: str,
        request_id: str,
        zone_code: str,
        priority_score: float,
        decision_trace: List[Dict[str, Any]],
        allocations: Dict[str, Dict[str, int]],
        inv_res: Any,
        rte_res: Any,
        flt_res: Any,
        mode: AgentMode,
        db_path: Optional[str],
    ) -> Dict[str, Any]:
        """Release reservations, alert operators, and persist BLOCKED status on validator failure."""
        release_reservations(operation_id, db_path=db_path)
        await self.create_alert(
            operation_id=operation_id,
            severity=SeverityLevel.CRITICAL,
            title="Dispatch Blocked by Safety/Fleet Validator",
            message=f"Could not dispatch Zone {zone_code}: route_ok={rte_res.output.get('all_feasible')}, fleet_ok={flt_res.output.get('all_assigned')}.",
            db_path=db_path,
        )
        self._persist_plan(
            request_id,
            priority_score,
            decision_trace,
            {"allocations": allocations, "coverage_pct": inv_res.output.get("coverage_pct", 0), "blocked": True},
            mode.value,
            "BLOCKED",
            db_path,
        )
        return {
            "status": AgentStatus.WARNING,
            "mode": mode,
            "confidence": 0.4,
            "reasoning": "Dispatch blocked because route safety or fleet assignment failed deterministic validation.",
            "output": {"decision_trace": decision_trace, "order_id": None},
        }

    async def _run_route_and_fleet(
        self,
        allocations: Dict[str, Dict[str, int]],
        zone_code: str,
        weather_hazard: str,
        allow_live_osrm: bool,
        operation_id: str,
        db_path: Optional[str],
    ) -> tuple[Any, Any]:
        """Run RouteAgent and FleetAgent concurrently for the given depot allocations."""
        route_agent = RouteAgent()
        fleet_agent = FleetAgent()
        return await asyncio.gather(
            route_agent.run(
                RouteInput(
                    origin_warehouse_ids=list(allocations.keys()),
                    destination_zone=zone_code,
                    weather_hazard=weather_hazard,
                    allow_live_osrm=allow_live_osrm,
                ),
                operation_id=operation_id,
                db_path=db_path,
            ),
            fleet_agent.run(
                FleetInput(allocations=allocations),
                operation_id=operation_id,
                db_path=db_path,
            ),
        )

    def _persist_plan(
        self,
        request_id: str,
        priority_score: float,
        decision_trace: List[Dict[str, Any]],
        plan: Dict[str, Any],
        mode: str,
        status: str,
        db_path: Optional[str],
    ) -> None:
        """Persist priority score, Decision Trace, Relief Plan, and status on ReliefRequest."""
        now = datetime.now(timezone.utc).isoformat()
        with transaction(db_path) as conn:
            conn.execute(
                """
                UPDATE relief_requests
                SET priority_score = ?, decision_trace_json = ?, plan_json = ?, mode = ?, status = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    priority_score,
                    json.dumps(decision_trace, default=str),
                    json.dumps(plan, default=str),
                    mode,
                    status,
                    now,
                    request_id,
                ),
            )

    async def handle_reroute(
        self,
        leg_id: str,
        reason: str,
        weather_hazard: str = "MODERATE",
        allow_live_osrm: bool = False,
        db_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Coordinate RouteAgent + FleetAgent + DispatchAgent to reroute an active leg mid-delivery."""
        with get_connection(db_path) as conn:
            leg = conn.execute("SELECT * FROM shipment_legs WHERE id = ?", (leg_id,)).fetchone()
            if not leg:
                raise ValueError(f"Leg {leg_id} not found")
            old_route = conn.execute("SELECT * FROM routes WHERE id = ?", (leg["route_id"],)).fetchone()
            veh = conn.execute("SELECT * FROM vehicles WHERE id = ?", (leg["vehicle_id"],)).fetchone()

        op_id = leg["operation_id"]
        await event_bus.publish(
            event_type=EventType.REROUTE_TRIGGERED,
            source_agent="Orchestrator",
            target_agent="RouteAgent",
            operation_id=op_id,
            payload={"leg_id": leg_id, "order_id": leg["order_id"], "vehicle_id": leg["vehicle_id"]},
            reasoning=f"Orchestrator initiating autonomous reroute for {leg['vehicle_id']} due to: {reason}",
            db_path=db_path,
        )

        route_agent = RouteAgent()
        re_eval = await route_agent.re_evaluate(
            origin_lat=leg["current_lat"],
            origin_lon=leg["current_lon"],
            origin_warehouse_id=leg["warehouse_id"],
            destination_zone=leg["destination_zone"],
            weather_hazard=weather_hazard,
            operation_id=op_id,
            allow_live_osrm=allow_live_osrm,
            db_path=db_path,
        )

        now = datetime.now(timezone.utc).isoformat()
        if re_eval["all_blocked"] or not re_eval["selected_route"]:
            # Invariant: NEVER continue on an unsafe route; pause at last safe point & raise CRITICAL alert
            with transaction(db_path) as conn:
                conn.execute("UPDATE shipment_legs SET status = 'PAUSED' WHERE id = ?", (leg_id,))
                conn.execute("UPDATE delivery_orders SET status = 'PAUSED' WHERE id = ?", (leg["order_id"],))
                conn.execute("UPDATE vehicles SET status = 'ASSIGNED', updated_at = ? WHERE id = ?", (now, leg["vehicle_id"]))
            await self.create_alert(
                operation_id=op_id,
                severity=SeverityLevel.CRITICAL,
                title=f"ALL ROUTES BLOCKED — Vehicle {leg['vehicle_id']} Paused",
                message=f"No safe detour exists to Zone {leg['destination_zone']}. Vehicle paused at ({leg['current_lat']:.4f}, {leg['current_lon']:.4f}); human decision required.",
                db_path=db_path,
            )
            return {"leg_id": leg_id, "rerouted": False, "all_blocked": True}

        new_route = re_eval["selected_route"]
        with transaction(db_path) as conn:
            # Mark old route unselected so map shows old faded/dashed and new active
            conn.execute("UPDATE routes SET is_selected = 0 WHERE id = ?", (leg["route_id"],))
            conn.execute(
                """
                UPDATE shipment_legs
                SET route_id = ?, status = 'REROUTED', current_waypoint_idx = 0, eta_minutes = ?
                WHERE id = ?
                """,
                (new_route["id"], new_route["eta_minutes"], leg_id),
            )
            conn.execute(
                "UPDATE delivery_orders SET status = 'IN_TRANSIT', total_eta_minutes = ? WHERE id = ?",
                (new_route["eta_minutes"], leg["order_id"]),
            )

        await event_bus.publish(
            event_type=EventType.REROUTE_COMPLETED,
            source_agent="Orchestrator",
            target_agent="DispatchAgent",
            operation_id=op_id,
            payload={
                "leg_id": leg_id,
                "order_id": leg["order_id"],
                "vehicle_id": leg["vehicle_id"],
                "vehicle_name": veh["name"] if veh else leg["vehicle_id"],
                "old_route_id": leg["route_id"],
                "old_geometry": json.loads(old_route["geometry_json"]) if old_route else [],
                "new_route_id": new_route["id"],
                "new_route_name": new_route["name"],
                "new_geometry": new_route["geometry"],
                "safety_score": new_route["safety_score"],
                "eta_minutes": new_route["eta_minutes"],
            },
            reasoning=(
                f"Autonomous reroute complete for {veh['name'] if veh else leg['vehicle_id']}: "
                f"switched to {new_route['name']} (score {new_route['safety_score']}/100, ETA {new_route['eta_minutes']} min)."
            ),
            db_path=db_path,
        )
        return {
            "leg_id": leg_id,
            "rerouted": True,
            "all_blocked": False,
            "new_route": new_route,
        }


async def create_and_orchestrate_request(
    title: str,
    disaster_type: str,
    zone_code: str,
    affected_people: int,
    severity: str,
    items_requested: Optional[Dict[str, int]] = None,
    vulnerable_groups: Optional[List[str]] = None,
    description: str = "",
    auto_plan: bool = True,
    allow_live_external: bool = False,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Create DisasterEvent + ReliefRequest and optionally run the full Orchestrator swarm."""
    now = datetime.now(timezone.utc).isoformat()
    op_id = f"OP-{str(uuid.uuid4())[:8].upper()}"
    dis_id = f"DIS-{str(uuid.uuid4())[:8].upper()}"
    req_id = f"REQ-{str(uuid.uuid4())[:8].upper()}"

    with get_connection(db_path) as conn:
        z = conn.execute("SELECT center_lat, center_lon FROM zones WHERE code = ?", (zone_code,)).fetchone()
        if not z:
            raise ValueError(f"Zone {zone_code} not found")

    with transaction(db_path) as conn:
        conn.execute(
            """
            INSERT INTO disaster_events
                (id, operation_id, title, disaster_type, zone_code, lat, lon, severity, affected_people, vulnerable_groups_json, description, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', ?)
            """,
            (
                dis_id,
                op_id,
                title,
                disaster_type,
                zone_code,
                z["center_lat"],
                z["center_lon"],
                severity,
                affected_people,
                json.dumps(vulnerable_groups or []),
                description,
                now,
            ),
        )
        conn.execute(
            """
            INSERT INTO relief_requests
                (id, operation_id, disaster_id, title, disaster_type, zone_code, affected_people, severity,
                 items_requested_json, description, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'NEW', ?, ?)
            """,
            (
                req_id,
                op_id,
                dis_id,
                title,
                disaster_type,
                zone_code,
                affected_people,
                severity,
                json.dumps(items_requested or {}),
                description,
                now,
                now,
            ),
        )

    await event_bus.publish(
        event_type=EventType.DISASTER_CREATED,
        source_agent="IntakeSystem",
        target_agent="Orchestrator",
        operation_id=op_id,
        payload={
            "disaster_id": dis_id,
            "request_id": req_id,
            "zone_code": zone_code,
            "affected_people": affected_people,
            "severity": severity,
        },
        reasoning=f"{severity} {disaster_type} reported in Zone {zone_code} impacting {affected_people} people.",
        db_path=db_path,
    )

    orch_result = None
    if auto_plan:
        orch = OrchestratorAgent()
        orch_result = await orch.run(
            OrchestratorInput(request_id=req_id, allow_live_external=allow_live_external),
            operation_id=op_id,
            db_path=db_path,
        )

    return {
        "operation_id": op_id,
        "disaster_id": dis_id,
        "request_id": req_id,
        "orchestration": orch_result.model_dump() if orch_result else None,
    }
