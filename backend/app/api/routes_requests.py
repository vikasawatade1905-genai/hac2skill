"""Emergency request, natural-language intake, planning, dispatch, and approval endpoints."""

from fastapi import APIRouter, HTTPException

from app.agents.dispatch_agent import DuplicateDispatchError, approve_order, reject_order
from app.agents.orchestrator import OrchestratorAgent, OrchestratorInput, create_and_orchestrate_request
from app.core.event_bus import event_bus
from app.database import get_connection
from app.models.schemas import ParseEmergencyTextRequest, ReliefRequestCreate
from app.services.intake_service import parse_emergency_message
from app.services.state_service import build_dashboard_state, get_requests

router = APIRouter(prefix="/api/requests", tags=["requests"])


@router.get("")
async def list_requests() -> dict:
    """List all relief requests ordered newest first."""
    return {"requests": get_requests()}


@router.post("/parse")
async def parse_request_text(payload: ParseEmergencyTextRequest) -> dict:
    """Parse unstructured multilingual SOS text into a structured relief request draft."""
    parsed = await parse_emergency_message(payload.raw_text)
    return parsed.model_dump()


@router.post("", status_code=201)
async def create_request(payload: ReliefRequestCreate) -> dict:
    """Create a disaster event and relief request, optionally running the full swarm."""
    try:
        res = await create_and_orchestrate_request(
            title=payload.title,
            disaster_type=payload.disaster_type.value,
            zone_code=payload.zone_code,
            affected_people=payload.affected_people,
            severity=payload.severity.value,
            items_requested=payload.items_requested,
            vulnerable_groups=payload.vulnerable_groups,
            description=payload.description,
            auto_plan=payload.auto_plan,
            allow_live_external=False,
        )
        await event_bus.broadcast_raw({"type": "STATE_SNAPSHOT", "data": build_dashboard_state()})
        return res
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.get("/{request_id}")
async def get_request(request_id: str) -> dict:
    """Fetch a single relief request by ID or raise 404."""
    for req in get_requests():
        if req["id"] == request_id:
            return req
    raise HTTPException(status_code=404, detail=f"Request {request_id} not found")


@router.post("/{request_id}/plan")
async def plan_request(request_id: str) -> dict:
    """Trigger Orchestrator planning for an un-dispatched relief request."""
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM relief_requests WHERE id = ?", (request_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Request {request_id} not found")
        existing_order = conn.execute(
            "SELECT id, status FROM delivery_orders WHERE request_id = ?", (request_id,)
        ).fetchone()
        if existing_order:
            raise HTTPException(
                status_code=409,
                detail=f"Request {request_id} already has order {existing_order['id']} ({existing_order['status']}).",
            )
    orch = OrchestratorAgent()
    res = await orch.run(OrchestratorInput(request_id=request_id), operation_id=row["operation_id"])
    await event_bus.broadcast_raw({"type": "STATE_SNAPSHOT", "data": build_dashboard_state()})
    return res.model_dump()


@router.post("/{request_id}/dispatch")
async def dispatch_request(request_id: str) -> dict:
    """Dispatch a request immediately or approve its pending delivery order."""
    with get_connection() as conn:
        order = conn.execute("SELECT * FROM delivery_orders WHERE request_id = ?", (request_id,)).fetchone()
        req = conn.execute("SELECT * FROM relief_requests WHERE id = ?", (request_id,)).fetchone()
    if not req:
        raise HTTPException(status_code=404, detail=f"Request {request_id} not found")
    if order:
        if order["status"] == "PENDING_APPROVAL":
            res = await approve_order(order["id"])
            await event_bus.broadcast_raw({"type": "STATE_SNAPSHOT", "data": build_dashboard_state()})
            return res
        raise HTTPException(status_code=409, detail=f"Order {order['id']} already dispatched (status={order['status']}).")

    orch = OrchestratorAgent()
    res = await orch.run(
        OrchestratorInput(request_id=request_id, auto_dispatch_override=True),
        operation_id=req["operation_id"],
    )
    await event_bus.broadcast_raw({"type": "STATE_SNAPSHOT", "data": build_dashboard_state()})
    return res.model_dump()


@router.post("/{request_id}/approve")
async def approve_request(request_id: str) -> dict:
    """Approve a pending human-in-the-loop order for a relief request."""
    with get_connection() as conn:
        order = conn.execute("SELECT id FROM delivery_orders WHERE request_id = ?", (request_id,)).fetchone()
    if not order:
        raise HTTPException(status_code=404, detail=f"No pending order found for request {request_id}")
    try:
        res = await approve_order(order["id"])
        await event_bus.broadcast_raw({"type": "STATE_SNAPSHOT", "data": build_dashboard_state()})
        return res
    except DuplicateDispatchError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.post("/{request_id}/reject")
async def reject_request(request_id: str) -> dict:
    """Reject a pending order, releasing reserved inventory and freeing assigned vehicles."""
    with get_connection() as conn:
        order = conn.execute("SELECT id FROM delivery_orders WHERE request_id = ?", (request_id,)).fetchone()
    if not order:
        raise HTTPException(status_code=404, detail=f"No order found for request {request_id}")
    try:
        res = await reject_order(order["id"])
        await event_bus.broadcast_raw({"type": "STATE_SNAPSHOT", "data": build_dashboard_state()})
        return res
    except DuplicateDispatchError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
