"""Base agent abstraction with execution persistence and alert helpers."""

import json
import time
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from app.core.event_bus import event_bus
from app.core.logging import get_logger
from app.database import transaction
from app.models.schemas import AgentMode, AgentResult, AgentStatus, EventType, SeverityLevel


class BaseAgent(ABC):
    """Common lifecycle, persistence, and error-handling for all 7 swarm agents."""

    agent_name: str = "BaseAgent"

    def __init__(self) -> None:
        """Initialize per-agent structured logger."""
        self.logger = get_logger(f"agent.{self.agent_name}")

    @abstractmethod
    async def execute(self, payload: Any, operation_id: str, db_path: Optional[str] = None) -> Dict[str, Any]:
        """Implement core agent logic and return dict with output, reasoning, confidence, mode, status."""

    async def run(self, payload: Any, operation_id: str, db_path: Optional[str] = None) -> AgentResult:
        """Run the agent with timing, exception capture, and AgentExecution persistence."""
        started_at = datetime.now(timezone.utc).isoformat()
        t0 = time.perf_counter()
        exec_id = str(uuid.uuid4())

        input_dict = payload.model_dump() if hasattr(payload, "model_dump") else (payload if isinstance(payload, dict) else {"value": str(payload)})

        try:
            res = await self.execute(payload, operation_id=operation_id, db_path=db_path)
            status = AgentStatus(res.get("status", AgentStatus.COMPLETED))
            mode = AgentMode(res.get("mode", AgentMode.FALLBACK))
            confidence = float(res.get("confidence", 0.9))
            reasoning = str(res.get("reasoning", ""))
            output = res.get("output", {})
        except Exception as exc:
            self.logger.exception("Agent %s failed on op %s: %s", self.agent_name, operation_id, exc)
            status = AgentStatus.FAILED
            mode = AgentMode.FALLBACK
            confidence = 0.0
            reasoning = f"{self.agent_name} encountered an error: {exc}"
            output = {"error": str(exc)}

        duration_ms = int((time.perf_counter() - t0) * 1000)
        completed_at = datetime.now(timezone.utc).isoformat()

        with transaction(db_path) as conn:
            conn.execute(
                """
                INSERT INTO agent_executions
                    (id, operation_id, agent_name, status, mode, confidence, input_json, output_json,
                     reasoning, duration_ms, started_at, completed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    exec_id,
                    operation_id,
                    self.agent_name,
                    status.value,
                    mode.value,
                    confidence,
                    json.dumps(input_dict, default=str),
                    json.dumps(output, default=str),
                    reasoning,
                    duration_ms,
                    started_at,
                    completed_at,
                ),
            )

        return AgentResult(
            agent_name=self.agent_name,
            operation_id=operation_id,
            status=status,
            mode=mode,
            confidence=confidence,
            reasoning=reasoning,
            output=output,
            duration_ms=duration_ms,
            started_at=started_at,
            completed_at=completed_at,
        )

    async def create_alert(
        self,
        operation_id: str,
        severity: SeverityLevel | str,
        title: str,
        message: str,
        db_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Persist an EmergencyAlert row and publish ALERT_CREATED to the EventBus."""
        sev = severity.value if isinstance(severity, SeverityLevel) else str(severity)
        alert_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        with transaction(db_path) as conn:
            conn.execute(
                """
                INSERT INTO emergency_alerts
                    (id, operation_id, severity, title, message, source_agent, acknowledged, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (alert_id, operation_id, sev, title, message, self.agent_name, now),
            )
        alert = {
            "id": alert_id,
            "operation_id": operation_id,
            "severity": sev,
            "title": title,
            "message": message,
            "source_agent": self.agent_name,
            "acknowledged": False,
            "created_at": now,
        }
        await event_bus.publish(
            event_type=EventType.ALERT_CREATED,
            source_agent=self.agent_name,
            operation_id=operation_id,
            payload=alert,
            reasoning=message,
            db_path=db_path,
        )
        return alert
