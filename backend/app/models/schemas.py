"""Typed Pydantic v2 schemas and domain enums."""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class AgentStatus(str, Enum):
    IDLE = "IDLE"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    WARNING = "WARNING"


class AgentMode(str, Enum):
    AI = "AI"
    FALLBACK = "FALLBACK"


class SeverityLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class DisasterType(str, Enum):
    FLOOD = "Flood"
    EARTHQUAKE = "Earthquake"
    FIRE = "Fire"
    CYCLONE = "Cyclone"
    LANDSLIDE = "Landslide"
    OTHER = "Other"


class HazardLevel(str, Enum):
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class SafetyLevel(str, Enum):
    GREEN = "GREEN"
    AMBER = "AMBER"
    RED = "RED"


class VehicleStatus(str, Enum):
    IDLE = "IDLE"
    ASSIGNED = "ASSIGNED"
    EN_ROUTE = "EN_ROUTE"
    UNAVAILABLE = "UNAVAILABLE"
    MAINTENANCE = "MAINTENANCE"


class OrderStatus(str, Enum):
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    DISPATCHED = "DISPATCHED"
    IN_TRANSIT = "IN_TRANSIT"
    PAUSED = "PAUSED"
    REROUTING = "REROUTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class LegStatus(str, Enum):
    PENDING = "PENDING"
    EN_ROUTE = "EN_ROUTE"
    PAUSED = "PAUSED"
    REROUTED = "REROUTED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class EventType(str, Enum):
    DISASTER_CREATED = "DISASTER_CREATED"
    WEATHER_UPDATED = "WEATHER_UPDATED"
    INVENTORY_CHECKED = "INVENTORY_CHECKED"
    INVENTORY_RESERVED = "INVENTORY_RESERVED"
    ROUTE_CALCULATED = "ROUTE_CALCULATED"
    ROUTE_UNSAFE = "ROUTE_UNSAFE"
    VEHICLE_ASSIGNED = "VEHICLE_ASSIGNED"
    DELIVERY_CREATED = "DELIVERY_CREATED"
    DELIVERY_DISPATCHED = "DELIVERY_DISPATCHED"
    VEHICLE_MOVED = "VEHICLE_MOVED"
    DELIVERY_COMPLETED = "DELIVERY_COMPLETED"
    VEHICLE_FAILURE = "VEHICLE_FAILURE"
    REROUTE_TRIGGERED = "REROUTE_TRIGGERED"
    REROUTE_COMPLETED = "REROUTE_COMPLETED"
    ALERT_CREATED = "ALERT_CREATED"


class SupplyCategory(str, Enum):
    DRINKING_WATER = "drinking_water"
    FOOD_PACKETS = "food_packets"
    MEDICAL_KITS = "medical_kits"
    EMERGENCY_MEDICINES = "emergency_medicines"
    BLANKETS = "blankets"
    FUEL = "fuel"


# Per-person default supply ratios
DEFAULT_SUPPLY_RATIOS: Dict[str, float] = {
    SupplyCategory.DRINKING_WATER.value: 2.0,
    SupplyCategory.FOOD_PACKETS.value: 1.0,
    SupplyCategory.MEDICAL_KITS.value: 0.2,
    SupplyCategory.EMERGENCY_MEDICINES.value: 0.1,
    SupplyCategory.BLANKETS.value: 0.5,
    SupplyCategory.FUEL.value: 0.05,
}


class ReliefRequestCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    disaster_type: DisasterType = DisasterType.FLOOD
    zone_code: str = Field(..., pattern="^[A-J]$")
    affected_people: int = Field(..., ge=1, le=500000)
    severity: SeverityLevel = SeverityLevel.HIGH
    items_requested: Optional[Dict[str, int]] = None
    vulnerable_groups: List[str] = Field(default_factory=list)
    description: str = ""
    auto_plan: bool = True


class ParseEmergencyTextRequest(BaseModel):
    raw_text: str = Field(..., min_length=3, max_length=2000)


class ParsedEmergencyResponse(BaseModel):
    title: str
    disaster_type: DisasterType
    zone_code: str
    zone_name: str
    affected_people: int
    severity: SeverityLevel
    vulnerable_groups: List[str]
    items_requested: Dict[str, int]
    description: str
    language_detected: str = "en"
    confidence: float = 0.85
    mode: AgentMode = AgentMode.FALLBACK
    reasoning: str = ""


class RoadHazardCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=200)
    hazard_type: str = Field(default="CLOSURE", pattern="^(FLOOD|CLOSURE)$")
    severity: SeverityLevel = SeverityLevel.CRITICAL
    geometry: List[List[float]] = Field(..., min_length=2)
    lat: Optional[float] = None
    lon: Optional[float] = None
    radius_km: float = Field(default=0.45, ge=0.05, le=10.0)
    description: str = ""


class SettingsUpdate(BaseModel):
    auto_dispatch: Optional[bool] = None
    sim_speed: Optional[float] = Field(default=None, ge=0.25, le=20.0)


class AgentResult(BaseModel):
    agent_name: str
    operation_id: str
    status: AgentStatus
    mode: AgentMode
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str
    output: Dict[str, Any] = Field(default_factory=dict)
    duration_ms: int = 0
    started_at: str
    completed_at: str
