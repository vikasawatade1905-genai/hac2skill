"""Multi-incident triage under scarcity: ranks competing requests and allocates optimally."""

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.agents.orchestrator import OrchestratorAgent, OrchestratorInput, compute_priority_score
from app.core.event_bus import event_bus
from app.database import get_connection, transaction
from app.models.schemas import EventType, SeverityLevel

TRIAGE_SCENARIOS = [
    {
        "title": "Electronic City Industrial Fire",
        "disaster_type": "Fire",
        "zone_code": "C",
        "affected_people": 180,
        "severity": SeverityLevel.MEDIUM.value,
        "vulnerable_groups": [],
        "items_requested": {"drinking_water": 400, "food_packets": 200, "medical_kits": 60},
        "description": "Warehouse fire near Electronic City Phase 1; 180 workers evacuated.",
    },
    {
        "title": "Whitefield Severe Flash Flood (Vulnerable Shelter)",
        "disaster_type": "Flood",
        "zone_code": "B",
        "affected_people": 650,
        "severity": SeverityLevel.CRITICAL.value,
        "vulnerable_groups": ["children", "elderly", "injured"],
        "items_requested": {"drinking_water": 1300, "food_packets": 650, "medical_kits": 130},
        "description": "Severe flash flooding at Whitefield Govt School shelter with children & elderly trapped.",
    },
]


def rank_requests_for_triage(requests_list: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Deterministically rank competing incidents by severity, vulnerable groups, headcount, and route risk."""
    scored = [
        {**r, "priority_score": compute_priority_score(r["severity"], r["affected_people"], r.get("vulnerable_groups", []))}
        for r in requests_list
    ]
    scored.sort(key=lambda x: x["priority_score"], reverse=True)
    return scored


async def _seed_triage_incidents(db_path: Optional[str]) -> List[Dict[str, Any]]:
    """Persist competing disaster events and relief requests for scarcity triage."""
    now = datetime.now(timezone.utc).isoformat()
    with get_connection(db_path) as conn:
        zones = {r["code"]: dict(r) for r in conn.execute("SELECT * FROM zones").fetchall()}

    created_items: List[Dict[str, Any]] = []
    for sc in TRIAGE_SCENARIOS:
        op_id = f"OP-TRI-{str(uuid.uuid4())[:6].upper()}"
        dis_id = f"DIS-{str(uuid.uuid4())[:8].upper()}"
        req_id = f"REQ-{str(uuid.uuid4())[:8].upper()}"
        z = zones[sc["zone_code"]]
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
                    sc["title"],
                    sc["disaster_type"],
                    sc["zone_code"],
                    z["center_lat"],
                    z["center_lon"],
                    sc["severity"],
                    sc["affected_people"],
                    json.dumps(sc["vulnerable_groups"]),
                    sc["description"],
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
                    sc["title"],
                    sc["disaster_type"],
                    sc["zone_code"],
                    sc["affected_people"],
                    sc["severity"],
                    json.dumps(sc["items_requested"]),
                    sc["description"],
                    now,
                    now,
                ),
            )
        await event_bus.publish(
            event_type=EventType.DISASTER_CREATED,
            source_agent="TriageIntake",
            target_agent="Orchestrator",
            operation_id=op_id,
            payload={"request_id": req_id, "zone_code": sc["zone_code"], "severity": sc["severity"], "affected_people": sc["affected_people"]},
            reasoning=f"Simultaneous triage incident queued: {sc['title']} ({sc['severity']}).",
            db_path=db_path,
        )
        created_items.append({**sc, "operation_id": op_id, "request_id": req_id})
    return created_items


async def run_triage_scenario(
    allow_live_external: bool = False,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Create two simultaneous competing disasters under scarcity (Zone B Critical Flood vs Zone C Medium Fire),
    rank them deterministically, allocate in priority order, and explain who got what and why.
    """
    created_items = await _seed_triage_incidents(db_path)
    ranked = rank_requests_for_triage(created_items)
    orch = OrchestratorAgent()
    outcomes: List[Dict[str, Any]] = []

    for rank_idx, item in enumerate(ranked, start=1):
        res = await orch.run(
            OrchestratorInput(request_id=item["request_id"], allow_live_external=allow_live_external),
            operation_id=item["operation_id"],
            db_path=db_path,
        )
        outcomes.append(
            {
                "rank": rank_idx,
                "request_id": item["request_id"],
                "operation_id": item["operation_id"],
                "title": item["title"],
                "zone_code": item["zone_code"],
                "severity": item["severity"],
                "affected_people": item["affected_people"],
                "vulnerable_groups": item["vulnerable_groups"],
                "priority_score": item["priority_score"],
                "order_id": res.output.get("order_id"),
                "order_status": res.output.get("order_status"),
                "coverage_pct": (res.output.get("plan") or {}).get("coverage_pct", 0),
                "reasoning": res.reasoning,
            }
        )

    explanation = (
        f"Triage ranked '{outcomes[0]['title']}' #1 (score {outcomes[0]['priority_score']}) ahead of "
        f"'{outcomes[1]['title']}' #2 (score {outcomes[1]['priority_score']}) due to {outcomes[0]['severity']} severity, "
        f"vulnerable groups {outcomes[0]['vulnerable_groups']}, and {outcomes[0]['affected_people']} affected citizens. "
        f"Priority #1 received first claim on scarce water/medical stock & vehicles."
    )
    return {"ranked_outcomes": outcomes, "triage_explanation": explanation}
