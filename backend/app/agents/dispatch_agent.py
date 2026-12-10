"""Order & Dispatch Agent: pre-dispatch checklist, atomic order creation, approval, and completion."""

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pydantic import BaseModel

from app.agents.base import BaseAgent
from app.agents.inventory_agent import release_reservations
from app.core.event_bus import event_bus
from app.core.geo import sample_polyline
from app.database import transaction
from app.models.schemas import (
    AgentMode,
    AgentStatus,
    EventType,
    LegStatus,
    OrderStatus,
    VehicleStatus,
)


class DispatchInput(BaseModel):
    request_id: str
    destination_zone: str
    allocations: Dict[str, Dict[str, int]]
    selected_routes: Dict[str, Dict[str, Any]]
    vehicle_assignments: Dict[str, Dict[str, Any]]
    auto_dispatch: bool = True
    reasoning_summary: str = ""


class DuplicateDispatchError(Exception):
    """Raised when an operation_id has already been dispatched."""


class DispatchValidationError(Exception):
    """Raised when pre-dispatch deterministic safety checks fail."""


class DispatchAgent(BaseAgent):
    agent_name = "DispatchAgent"

    async def execute(self, payload: Any, operation_id: str, db_path: Optional[str] = None) -> Dict[str, Any]:
        """Validate reservations, vehicles, and routes, then atomically create DeliveryOrder and ShipmentLegs."""
        inp = payload if isinstance(payload, DispatchInput) else DispatchInput.model_validate(payload)
        now = datetime.now(timezone.utc).isoformat()
        order_id = f"ORD-{operation_id[:8].upper()}"
        created_legs: List[Dict[str, Any]] = []
        checklist_notes: List[str] = []

        with transaction(db_path) as conn:
            # 1) Idempotency / duplicate-dispatch check
            existing = conn.execute(
                "SELECT id, status FROM delivery_orders WHERE idempotency_key = ? OR operation_id = ?",
                (operation_id, operation_id),
            ).fetchone()
            if existing:
                raise DuplicateDispatchError(
                    f"Order {existing['id']} already exists for operation {operation_id} (status={existing['status']})."
                )

            # 2) Validate stock reservations exist for every warehouse leg
            res_rows = conn.execute(
                "SELECT warehouse_id, category, quantity FROM inventory_reservations WHERE operation_id = ? AND status = 'RESERVED'",
                (operation_id,),
            ).fetchall()
            reserved_map: Dict[str, Dict[str, int]] = {}
            for r in res_rows:
                reserved_map.setdefault(r["warehouse_id"], {})[r["category"]] = (
                    reserved_map.get(r["warehouse_id"], {}).get(r["category"], 0) + r["quantity"]
                )

            for wh_id, items in inp.allocations.items():
                for cat, qty in items.items():
                    if reserved_map.get(wh_id, {}).get(cat, 0) < qty:
                        raise DispatchValidationError(
                            f"Pre-dispatch check failed: insufficient reservation at {wh_id} for {cat} (need {qty})."
                        )
            checklist_notes.append("Stock reservations verified")

            # 3) Validate routes are feasible & vehicles are IDLE and have capacity
            max_eta = 0.0
            leg_records: List[Dict[str, Any]] = []
            for wh_id, items in inp.allocations.items():
                route = inp.selected_routes.get(wh_id)
                if not route:
                    raise DispatchValidationError(f"No route selected for warehouse {wh_id}.")
                route_row = conn.execute("SELECT * FROM routes WHERE id = ?", (route["id"],)).fetchone()
                if not route_row or not route_row["is_feasible"]:
                    raise DispatchValidationError(f"Route {route['id']} from {wh_id} is not feasible.")

                veh_info = inp.vehicle_assignments.get(wh_id)
                if not veh_info:
                    raise DispatchValidationError(f"No vehicle assigned for warehouse {wh_id}.")
                v_row = conn.execute("SELECT * FROM vehicles WHERE id = ?", (veh_info["vehicle_id"],)).fetchone()
                if not v_row or v_row["status"] != VehicleStatus.IDLE.value or v_row["assigned_order_id"] is not None:
                    raise DispatchValidationError(
                        f"Vehicle {veh_info['vehicle_id']} is not free (status={v_row['status'] if v_row else 'MISSING'})."
                    )
                total_units = sum(items.values())
                if v_row["capacity_units"] < total_units:
                    raise DispatchValidationError(
                        f"Vehicle {v_row['id']} capacity {v_row['capacity_units']} < cargo {total_units}."
                    )

                eta = float(route_row["eta_minutes"])
                max_eta = max(max_eta, eta)
                wh_row = conn.execute("SELECT lat, lon FROM warehouses WHERE id = ?", (wh_id,)).fetchone()
                leg_records.append(
                    {
                        "id": f"LEG-{str(uuid.uuid4())[:8].upper()}",
                        "wh_id": wh_id,
                        "vehicle_id": v_row["id"],
                        "route_id": route_row["id"],
                        "items": items,
                        "lat": wh_row["lat"],
                        "lon": wh_row["lon"],
                        "eta": eta,
                    }
                )

            checklist_notes.append(f"All {len(leg_records)} vehicle(s) & feasible route(s) verified")

            order_status = OrderStatus.IN_TRANSIT.value if inp.auto_dispatch else OrderStatus.PENDING_APPROVAL.value
            leg_status = LegStatus.EN_ROUTE.value if inp.auto_dispatch else LegStatus.PENDING.value
            veh_status = VehicleStatus.EN_ROUTE.value if inp.auto_dispatch else VehicleStatus.ASSIGNED.value

            conn.execute(
                """
                INSERT INTO delivery_orders
                    (id, operation_id, request_id, status, total_eta_minutes, requires_approval, idempotency_key, reasoning, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    operation_id,
                    inp.request_id,
                    order_status,
                    round(max_eta, 1),
                    0 if inp.auto_dispatch else 1,
                    operation_id,
                    inp.reasoning_summary or "; ".join(checklist_notes),
                    now,
                ),
            )

            for leg in leg_records:
                # Atomic exclusive vehicle lock
                cur = conn.execute(
                    """
                    UPDATE vehicles
                    SET status = ?, assigned_order_id = ?, current_lat = ?, current_lon = ?, updated_at = ?
                    WHERE id = ? AND status = 'IDLE' AND assigned_order_id IS NULL
                    """,
                    (veh_status, order_id, leg["lat"], leg["lon"], now, leg["vehicle_id"]),
                )
                if cur.rowcount == 0:
                    raise DispatchValidationError(f"Concurrent lock failed for vehicle {leg['vehicle_id']}.")

                conn.execute(
                    """
                    INSERT INTO shipment_legs
                        (id, order_id, operation_id, warehouse_id, destination_zone, vehicle_id, route_id,
                         items_json, status, progress_pct, current_waypoint_idx, current_lat, current_lon, eta_minutes, started_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0.0, 0, ?, ?, ?, ?)
                    """,
                    (
                        leg["id"],
                        order_id,
                        operation_id,
                        leg["wh_id"],
                        inp.destination_zone,
                        leg["vehicle_id"],
                        leg["route_id"],
                        json.dumps(leg["items"]),
                        leg_status,
                        leg["lat"],
                        leg["lon"],
                        leg["eta"],
                        now if inp.auto_dispatch else None,
                    ),
                )
                created_legs.append(leg)

            conn.execute(
                "UPDATE relief_requests SET status = ?, updated_at = ? WHERE id = ?",
                ("IN_PROGRESS" if inp.auto_dispatch else "PENDING_APPROVAL", now, inp.request_id),
            )

        await event_bus.publish(
            event_type=EventType.DELIVERY_CREATED,
            source_agent=self.agent_name,
            target_agent="FleetAgent",
            operation_id=operation_id,
            payload={"order_id": order_id, "status": order_status, "legs": created_legs},
            reasoning=f"Created order {order_id} with {len(created_legs)} shipment leg(s). Checklist: {', '.join(checklist_notes)}.",
            db_path=db_path,
        )

        for leg in created_legs:
            await event_bus.publish(
                event_type=EventType.VEHICLE_ASSIGNED,
                source_agent=self.agent_name,
                target_agent="FleetAgent",
                operation_id=operation_id,
                payload={"order_id": order_id, "leg_id": leg["id"], "vehicle_id": leg["vehicle_id"], "warehouse_id": leg["wh_id"]},
                reasoning=f"Locked {leg['vehicle_id']} to {order_id} leg from {leg['wh_id']} (ETA {leg['eta']} min).",
                db_path=db_path,
            )

        if inp.auto_dispatch:
            await event_bus.publish(
                event_type=EventType.DELIVERY_DISPATCHED,
                source_agent=self.agent_name,
                target_agent="MonitoringAgent",
                operation_id=operation_id,
                payload={"order_id": order_id, "total_eta_minutes": round(max_eta, 1)},
                reasoning=f"Auto-dispatched {order_id} immediately; MonitoringAgent watching active corridors.",
                db_path=db_path,
            )

        return {
            "status": AgentStatus.COMPLETED,
            "mode": AgentMode.FALLBACK,
            "confidence": 1.0,
            "reasoning": f"Order {order_id} ({order_status}) created with {len(created_legs)} leg(s).",
            "output": {
                "order_id": order_id,
                "order_status": order_status,
                "legs": created_legs,
                "total_eta_minutes": round(max_eta, 1),
            },
        }


async def approve_order(order_id: str, db_path: Optional[str] = None) -> Dict[str, Any]:
    """Approve a PENDING_APPROVAL order and launch its vehicles."""
    now = datetime.now(timezone.utc).isoformat()
    with transaction(db_path) as conn:
        order = conn.execute("SELECT * FROM delivery_orders WHERE id = ?", (order_id,)).fetchone()
        if not order:
            raise ValueError(f"Order {order_id} not found")
        if order["status"] != OrderStatus.PENDING_APPROVAL.value:
            raise DuplicateDispatchError(f"Order {order_id} cannot be approved (status={order['status']}).")

        conn.execute(
            "UPDATE delivery_orders SET status = ?, requires_approval = 0 WHERE id = ?",
            (OrderStatus.IN_TRANSIT.value, order_id),
        )
        conn.execute(
            "UPDATE shipment_legs SET status = 'EN_ROUTE', started_at = ? WHERE order_id = ?",
            (now, order_id),
        )
        conn.execute(
            "UPDATE vehicles SET status = 'EN_ROUTE', updated_at = ? WHERE assigned_order_id = ?",
            (now, order_id),
        )
        conn.execute(
            "UPDATE relief_requests SET status = 'IN_PROGRESS', updated_at = ? WHERE id = ?",
            (now, order["request_id"]),
        )
        op_id = order["operation_id"]

    await event_bus.publish(
        event_type=EventType.DELIVERY_DISPATCHED,
        source_agent="DispatchAgent",
        target_agent="MonitoringAgent",
        operation_id=op_id,
        payload={"order_id": order_id, "approved_by": "HUMAN_OPERATOR"},
        reasoning=f"Human operator approved {order_id}; vehicles dispatched EN_ROUTE.",
        db_path=db_path,
    )
    return {"order_id": order_id, "status": OrderStatus.IN_TRANSIT.value}


async def reject_order(order_id: str, reason: str = "Rejected by operator", db_path: Optional[str] = None) -> Dict[str, Any]:
    """Reject a PENDING_APPROVAL order, release reservations, and free vehicles."""
    now = datetime.now(timezone.utc).isoformat()
    with transaction(db_path) as conn:
        order = conn.execute("SELECT * FROM delivery_orders WHERE id = ?", (order_id,)).fetchone()
        if not order:
            raise ValueError(f"Order {order_id} not found")
        if order["status"] not in (OrderStatus.PENDING_APPROVAL.value, OrderStatus.PAUSED.value):
            raise DuplicateDispatchError(f"Order {order_id} cannot be rejected (status={order['status']}).")

        conn.execute(
            "UPDATE delivery_orders SET status = ?, reasoning = ? WHERE id = ?",
            (OrderStatus.REJECTED.value, reason, order_id),
        )
        conn.execute(
            "UPDATE shipment_legs SET status = 'FAILED' WHERE order_id = ?",
            (order_id,),
        )
        conn.execute(
            "UPDATE vehicles SET status = 'IDLE', assigned_order_id = NULL, updated_at = ? WHERE assigned_order_id = ?",
            (now, order_id),
        )
        conn.execute(
            "UPDATE relief_requests SET status = 'REJECTED', updated_at = ? WHERE id = ?",
            (now, order["request_id"]),
        )
        op_id = order["operation_id"]

    release_reservations(op_id, db_path=db_path)
    return {"order_id": order_id, "status": OrderStatus.REJECTED.value}


async def complete_leg_if_arrived(leg_id: str, db_path: Optional[str] = None) -> bool:
    """Complete a leg only if it reached its final route waypoint; finalize order when all legs complete."""
    now = datetime.now(timezone.utc).isoformat()
    order_completed = False
    op_id = ""
    order_id = ""
    dest_zone = ""
    vehicle_id = ""

    with transaction(db_path) as conn:
        leg = conn.execute(
            """
            SELECT l.*, r.geometry_json
            FROM shipment_legs l
            JOIN routes r ON r.id = l.route_id
            WHERE l.id = ?
            """,
            (leg_id,),
        ).fetchone()
        if not leg or leg["status"] == LegStatus.COMPLETED.value:
            return False

        dense = sample_polyline(json.loads(leg["geometry_json"]), step_km=0.4)
        if leg["current_waypoint_idx"] < len(dense) - 1:
            return False  # Invariant: never mark delivered before reaching destination

        op_id = leg["operation_id"]
        order_id = leg["order_id"]
        dest_zone = leg["destination_zone"]
        vehicle_id = leg["vehicle_id"]
        items = json.loads(leg["items_json"])

        conn.execute(
            """
            UPDATE shipment_legs
            SET status = 'COMPLETED', progress_pct = 100.0, eta_minutes = 0.0, completed_at = ?
            WHERE id = ?
            """,
            (now, leg_id),
        )
        # Free vehicle
        conn.execute(
            "UPDATE vehicles SET status = 'IDLE', assigned_order_id = NULL, updated_at = ? WHERE id = ?",
            (now, vehicle_id),
        )
        # Consume reservations and decrement on_hand for this warehouse leg
        for cat, qty in items.items():
            conn.execute(
                """
                UPDATE inventory_items
                SET on_hand = MAX(0, on_hand - ?), reserved = MAX(0, reserved - ?), updated_at = ?
                WHERE warehouse_id = ? AND category = ?
                """,
                (qty, qty, now, leg["warehouse_id"], cat),
            )
            conn.execute(
                """
                UPDATE inventory_reservations
                SET status = 'CONSUMED', updated_at = ?
                WHERE operation_id = ? AND warehouse_id = ? AND category = ? AND status = 'RESERVED'
                """,
                (now, op_id, leg["warehouse_id"], cat),
            )

        # Check if all legs for order are now completed
        remaining = conn.execute(
            "SELECT COUNT(*) FROM shipment_legs WHERE order_id = ? AND status != 'COMPLETED'",
            (order_id,),
        ).fetchone()[0]
        if remaining == 0:
            order_completed = True
            conn.execute(
                "UPDATE delivery_orders SET status = 'COMPLETED', completed_at = ? WHERE id = ?",
                (now, order_id),
            )
            order_row = conn.execute("SELECT request_id FROM delivery_orders WHERE id = ?", (order_id,)).fetchone()
            if order_row:
                conn.execute(
                    "UPDATE relief_requests SET status = 'COMPLETED', updated_at = ? WHERE id = ?",
                    (now, order_row["request_id"]),
                )
                req_row = conn.execute("SELECT disaster_id FROM relief_requests WHERE id = ?", (order_row["request_id"],)).fetchone()
                if req_row:
                    conn.execute(
                        "UPDATE disaster_events SET status = 'RESOLVED' WHERE id = ?",
                        (req_row["disaster_id"],),
                    )

    if order_completed:
        await event_bus.publish(
            event_type=EventType.DELIVERY_COMPLETED,
            source_agent="DispatchAgent",
            target_agent="Orchestrator",
            operation_id=op_id,
            payload={"order_id": order_id, "destination_zone": dest_zone, "vehicle_id": vehicle_id},
            reasoning=f"Order {order_id} completed delivery to Zone {dest_zone}; inventory consumed and vehicles released.",
            db_path=db_path,
        )
        # Create completion alert notification
        alert_id = str(uuid.uuid4())
        with transaction(db_path) as conn:
            conn.execute(
                """
                INSERT INTO emergency_alerts
                    (id, operation_id, severity, title, message, source_agent, acknowledged, created_at)
                VALUES (?, ?, 'LOW', ?, ?, 'DispatchAgent', 0, ?)
                """,
                (
                    alert_id,
                    op_id,
                    f"Delivery Completed: {order_id}",
                    f"All relief supplies for Zone {dest_zone} delivered safely. Fleet returned to IDLE.",
                    now,
                ),
            )
    return True
