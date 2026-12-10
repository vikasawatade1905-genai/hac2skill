"""Inventory Management Agent: requirement calc, multi-depot split, atomic reserve/release."""

import math
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field

from app.agents.base import BaseAgent
from app.core.event_bus import event_bus
from app.core.geo import haversine_km
from app.database import get_connection, transaction
from app.models.schemas import (
    DEFAULT_SUPPLY_RATIOS,
    AgentMode,
    AgentStatus,
    EventType,
    SeverityLevel,
)


class InventoryInput(BaseModel):
    request_id: str
    zone_code: str
    affected_people: int = Field(ge=1)
    items_requested: Optional[Dict[str, int]] = None
    route_safety_hints: Dict[str, float] = Field(default_factory=dict)
    reserve: bool = True


def compute_requirements(
    affected_people: int,
    items_requested: Optional[Dict[str, int]] = None,
    ratios: Optional[Dict[str, float]] = None,
) -> Dict[str, int]:
    """Deterministic calculation of needed supplies from people count or explicit request."""
    if items_requested:
        return {k: int(v) for k, v in items_requested.items() if int(v) > 0}
    ratio_table = ratios or DEFAULT_SUPPLY_RATIOS
    return {
        "drinking_water": max(1, int(math.ceil(affected_people * ratio_table["drinking_water"]))),
        "food_packets": max(1, int(math.ceil(affected_people * ratio_table["food_packets"]))),
        "medical_kits": max(1, int(math.ceil(affected_people * ratio_table["medical_kits"]))),
    }


def _rank_regional_depots(
    zone_code: str,
    needed: Dict[str, int],
    route_safety_hints: Dict[str, float],
    db_path: Optional[str],
) -> List[Dict[str, Any]]:
    """Rank active regional depots (within 120 km) by coverage, route safety hint, and distance."""
    with get_connection(db_path) as conn:
        zone_row = conn.execute("SELECT * FROM zones WHERE code = ?", (zone_code,)).fetchone()
        if not zone_row:
            raise ValueError(f"Unknown zone_code {zone_code}")
        wh_rows = conn.execute("SELECT * FROM warehouses WHERE status = 'ACTIVE'").fetchall()
        all_items = conn.execute("SELECT * FROM inventory_items").fetchall()

    items_by_wh: Dict[str, List[Any]] = {}
    for row in all_items:
        items_by_wh.setdefault(row["warehouse_id"], []).append(row)

    z_lat, z_lon = zone_row["center_lat"], zone_row["center_lon"]
    total_needed = sum(needed.values())
    ranked: List[Dict[str, Any]] = []

    for wh in wh_rows:
        dist_km = haversine_km(wh["lat"], wh["lon"], z_lat, z_lon)
        if dist_km > 120.0:
            continue
        avail_map = {r["category"]: max(0, r["on_hand"] - r["reserved"]) for r in items_by_wh.get(wh["id"], [])}
        coverable = sum(min(qty, avail_map.get(cat, 0)) for cat, qty in needed.items())
        coverage_ratio = coverable / max(1, total_needed)
        safety_hint = route_safety_hints.get(wh["id"], 1.0)
        score = (coverage_ratio * 45.0) + (safety_hint * 20.0) - (dist_km * 1.5)
        ranked.append(
            {
                "id": wh["id"],
                "name": wh["name"],
                "zone_code": wh["zone_code"],
                "lat": wh["lat"],
                "lon": wh["lon"],
                "dist_km": round(dist_km, 2),
                "coverage_ratio": round(coverage_ratio, 3),
                "score": round(score, 2),
                "available": avail_map,
            }
        )

    ranked.sort(key=lambda w: w["score"], reverse=True)
    return ranked


def _reserve_atomically(
    operation_id: str,
    request_id: str,
    needed: Dict[str, int],
    ranked_whs: List[Dict[str, Any]],
    db_path: Optional[str],
) -> Tuple[Dict[str, Dict[str, int]], List[str], Dict[str, int], List[Dict[str, Any]]]:
    """Perform idempotent multi-depot reservations inside a BEGIN IMMEDIATE transaction."""
    allocations: Dict[str, Dict[str, int]] = {}
    depot_reasons: List[str] = []
    shortages: Dict[str, int] = {}
    low_stock_alerts: List[Dict[str, Any]] = []
    now = datetime.now(timezone.utc).isoformat()

    with transaction(db_path) as conn:
        existing = conn.execute(
            "SELECT * FROM inventory_reservations WHERE operation_id = ? AND status = 'RESERVED'",
            (operation_id,),
        ).fetchall()
        if existing:
            for ex in existing:
                allocations.setdefault(ex["warehouse_id"], {})[ex["category"]] = (
                    allocations.get(ex["warehouse_id"], {}).get(ex["category"], 0) + ex["quantity"]
                )
            depot_reasons.append(f"Idempotent hit: reused {len(existing)} existing reservations for {operation_id}.")
            return allocations, depot_reasons, shortages, low_stock_alerts

        remaining = dict(needed)
        for wh in ranked_whs:
            if all(v <= 0 for v in remaining.values()):
                break
            wh_alloc: Dict[str, int] = {}
            for cat, rem_qty in list(remaining.items()):
                if rem_qty <= 0:
                    continue
                row = conn.execute(
                    "SELECT id, on_hand, reserved, min_threshold, item_name FROM inventory_items WHERE warehouse_id = ? AND category = ?",
                    (wh["id"], cat),
                ).fetchone()
                if not row:
                    continue
                avail = max(0, row["on_hand"] - row["reserved"])
                take = min(rem_qty, avail)
                if take <= 0:
                    continue

                cur = conn.execute(
                    """
                    UPDATE inventory_items
                    SET reserved = reserved + ?, updated_at = ?
                    WHERE id = ? AND (on_hand - reserved) >= ?
                    """,
                    (take, now, row["id"], take),
                )
                if cur.rowcount == 0:
                    continue

                idem_key = f"{operation_id}:{wh['id']}:{row['id']}"
                conn.execute(
                    """
                    INSERT INTO inventory_reservations
                        (id, operation_id, request_id, warehouse_id, item_id, category, quantity, status, idempotency_key, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 'RESERVED', ?, ?, ?)
                    """,
                    (str(uuid.uuid4()), operation_id, request_id, wh["id"], row["id"], cat, take, idem_key, now, now),
                )
                wh_alloc[cat] = take
                remaining[cat] -= take

                new_avail = avail - take
                if new_avail <= row["min_threshold"]:
                    low_stock_alerts.append(
                        {
                            "warehouse_id": wh["id"],
                            "category": cat,
                            "item_name": row["item_name"],
                            "remaining_available": new_avail,
                            "threshold": row["min_threshold"],
                        }
                    )

            if wh_alloc:
                allocations[wh["id"]] = wh_alloc
                parts = ", ".join(f"{k}={v}" for k, v in wh_alloc.items())
                depot_reasons.append(f"{wh['name']} ({wh['id']}, {wh['dist_km']} km away) allocated {parts}")

        shortages = {k: v for k, v in remaining.items() if v > 0}

    return allocations, depot_reasons, shortages, low_stock_alerts


def _plan_dry_run(
    needed: Dict[str, int],
    ranked_whs: List[Dict[str, Any]],
) -> Tuple[Dict[str, Dict[str, int]], List[str], Dict[str, int]]:
    """Compute multi-depot split without mutating database stock."""
    allocations: Dict[str, Dict[str, int]] = {}
    depot_reasons: List[str] = []
    remaining = dict(needed)
    for wh in ranked_whs:
        wh_alloc: Dict[str, int] = {}
        for cat, rem_qty in list(remaining.items()):
            if rem_qty <= 0:
                continue
            take = min(rem_qty, wh["available"].get(cat, 0))
            if take > 0:
                wh_alloc[cat] = take
                remaining[cat] -= take
        if wh_alloc:
            allocations[wh["id"]] = wh_alloc
            parts = ", ".join(f"{k}={v}" for k, v in wh_alloc.items())
            depot_reasons.append(f"{wh['name']} ({wh['id']}) planned {parts}")
    shortages = {k: v for k, v in remaining.items() if v > 0}
    return allocations, depot_reasons, shortages


class InventoryAgent(BaseAgent):
    agent_name = "InventoryAgent"

    async def execute(self, payload: Any, operation_id: str, db_path: Optional[str] = None) -> Dict[str, Any]:
        """Rank regional depots, split stock across depots if needed, and reserve atomically."""
        req = payload if isinstance(payload, InventoryInput) else InventoryInput.model_validate(payload)
        needed = compute_requirements(req.affected_people, req.items_requested)
        ranked_whs = _rank_regional_depots(req.zone_code, needed, req.route_safety_hints, db_path)

        await event_bus.publish(
            event_type=EventType.INVENTORY_CHECKED,
            source_agent=self.agent_name,
            target_agent="Orchestrator",
            operation_id=operation_id,
            payload={
                "needed": needed,
                "depot_rankings": [
                    {"warehouse_id": w["id"], "dist_km": w["dist_km"], "coverage_ratio": w["coverage_ratio"], "score": w["score"]}
                    for w in ranked_whs
                ],
            },
            reasoning=f"Evaluated {len(ranked_whs)} regional depots for {sum(needed.values())} total relief units.",
            db_path=db_path,
        )

        low_stock_alerts: List[Dict[str, Any]] = []
        if req.reserve:
            allocations, depot_reasons, shortages, low_stock_alerts = _reserve_atomically(
                operation_id, req.request_id, needed, ranked_whs, db_path
            )
        else:
            allocations, depot_reasons, shortages = _plan_dry_run(needed, ranked_whs)

        total_needed = sum(needed.values())
        total_shortage = sum(shortages.values())
        coverage_pct = round(((total_needed - total_shortage) / max(1, total_needed)) * 100.0, 1)
        is_partial = total_shortage > 0

        if req.reserve and allocations:
            await event_bus.publish(
                event_type=EventType.INVENTORY_RESERVED,
                source_agent=self.agent_name,
                target_agent="DispatchAgent",
                operation_id=operation_id,
                payload={"allocations": allocations, "shortages": shortages, "coverage_pct": coverage_pct},
                reasoning="; ".join(depot_reasons),
                db_path=db_path,
            )

        for alert_info in low_stock_alerts:
            await self.create_alert(
                operation_id=operation_id,
                severity=SeverityLevel.MEDIUM,
                title=f"Low Stock Warning: {alert_info['warehouse_id']} ({alert_info['category']})",
                message=(
                    f"{alert_info['item_name']} at {alert_info['warehouse_id']} dropped to "
                    f"{alert_info['remaining_available']} available (threshold {alert_info['threshold']})."
                ),
                db_path=db_path,
            )

        if is_partial:
            shortage_txt = ", ".join(f"{k}:{v}" for k, v in shortages.items())
            await self.create_alert(
                operation_id=operation_id,
                severity=SeverityLevel.HIGH,
                title=f"Partial Supply Fulfilment ({coverage_pct}%)",
                message=f"Fulfilling {coverage_pct}% of requested relief supplies; shortage: {shortage_txt}.",
                db_path=db_path,
            )

        split_note = f"Split across {len(allocations)} depots: " if len(allocations) > 1 else "Single-depot allocation: "
        if not allocations:
            split_note = "Zero stock available across all regional depots. "
        reasoning = split_note + "; ".join(depot_reasons)
        if is_partial:
            reasoning += f" | PARTIAL FULFILMENT ({coverage_pct}%): shortage {shortages}."

        return {
            "status": AgentStatus.WARNING if is_partial else AgentStatus.COMPLETED,
            "mode": AgentMode.FALLBACK,
            "confidence": 1.0 if not is_partial else 0.8,
            "reasoning": reasoning,
            "output": {
                "needed": needed,
                "allocations": allocations,
                "shortages": shortages,
                "coverage_pct": coverage_pct,
                "is_partial": is_partial,
                "split_count": len(allocations),
                "depot_rankings": ranked_whs,
            },
        }


def release_reservations(operation_id: str, db_path: Optional[str] = None) -> int:
    """Release all active reservations for an operation (e.g. on rejection or rollback)."""
    now = datetime.now(timezone.utc).isoformat()
    released = 0
    with transaction(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM inventory_reservations WHERE operation_id = ? AND status = 'RESERVED'",
            (operation_id,),
        ).fetchall()
        for r in rows:
            conn.execute(
                """
                UPDATE inventory_items
                SET reserved = MAX(0, reserved - ?), updated_at = ?
                WHERE id = ?
                """,
                (r["quantity"], now, r["item_id"]),
            )
            conn.execute(
                "UPDATE inventory_reservations SET status = 'RELEASED', updated_at = ? WHERE id = ?",
                (now, r["id"]),
            )
            released += 1
    return released
