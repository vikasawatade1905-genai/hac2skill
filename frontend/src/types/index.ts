export type AgentStatus = 'IDLE' | 'RUNNING' | 'COMPLETED' | 'FAILED' | 'WARNING';
export type AgentMode = 'AI' | 'FALLBACK';
export type SeverityLevel = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
export type SafetyLevel = 'GREEN' | 'AMBER' | 'RED';
export type VehicleStatus = 'IDLE' | 'ASSIGNED' | 'EN_ROUTE' | 'UNAVAILABLE' | 'MAINTENANCE';

export interface RuntimeConfig {
  auto_dispatch: boolean;
  sim_speed: number;
  ai_mode: AgentMode;
  app_mode: string;
}

export interface SimulationState {
  status: 'IDLE' | 'RUNNING' | 'PAUSED' | 'COMPLETED' | 'FAILED';
  current_phase: string;
  caption: string;
  operation_id: string | null;
  order_id: string | null;
}

export interface KPIs {
  active_disasters: number;
  total_requests: number;
  available_supplies: number;
  available_vehicles: number;
  total_vehicles: number;
  active_deliveries: number;
  completed_deliveries: number;
  unacknowledged_alerts: number;
}

export interface ImpactMetrics {
  swarm_dispatch_time_sec: number;
  manual_baseline_minutes: number;
  manual_baseline_assumption: string;
  supply_coverage_pct: number;
  unsafe_routes_rejected: number;
  avg_delivery_duration_sec: number;
}

export interface Shelter {
  name: string;
  lat: number;
  lon: number;
  capacity: number;
}

export interface Zone {
  id: string;
  code: string;
  name: string;
  center_lat: number;
  center_lon: number;
  population: number;
  shelters: Shelter[];
  flood_polygon: [number, number][];
}

export interface InventoryItem {
  id: string;
  warehouse_id: string;
  warehouse_name?: string;
  zone_code?: string;
  category: string;
  item_name: string;
  unit: string;
  on_hand: number;
  reserved: number;
  available: number;
  min_threshold: number;
  is_low?: boolean;
  updated_at: string;
}

export interface Warehouse {
  id: string;
  name: string;
  zone_code: string;
  lat: number;
  lon: number;
  capacity_units: number;
  status: string;
  items: InventoryItem[];
  total_available: number;
}

export interface Vehicle {
  id: string;
  name: string;
  callsign: string;
  vehicle_type: string;
  capacity_units: number;
  cargo_compatibility: string[];
  current_lat: number;
  current_lon: number;
  home_warehouse_id: string;
  status: VehicleStatus;
  assigned_order_id: string | null;
  speed_kmh: number;
  updated_at: string;
}

export interface RoadHazard {
  id: string;
  name: string;
  hazard_type: 'FLOOD' | 'CLOSURE';
  severity: SeverityLevel;
  is_active: boolean;
  geometry: [number, number][];
  lat: number | null;
  lon: number | null;
  radius_km: number;
  description: string;
  created_at: string;
}

export interface WeatherZone {
  zone_code: string;
  location: string;
  temperature: number;
  precipitation: number;
  wind_speed: number;
  hazard_level: string;
  reasoning: string;
  source: string;
  updated_at: string;
}

export interface RouteRecord {
  id: string;
  operation_id?: string;
  origin_warehouse_id: string;
  destination_zone: string;
  geometry: [number, number][];
  distance_km: number;
  eta_minutes: number;
  safety_score: number;
  safety_level: SafetyLevel;
  is_feasible: boolean;
  source: string;
  penalties: Record<string, unknown>;
  reasoning: string;
  is_selected: boolean;
  created_at?: string;
}

export interface ShipmentLeg {
  id: string;
  order_id: string;
  operation_id: string;
  warehouse_id: string;
  destination_zone: string;
  vehicle_id: string;
  route_id: string;
  route?: RouteRecord | null;
  items: Record<string, number>;
  status: string;
  progress_pct: number;
  current_waypoint_idx: number;
  current_lat: number;
  current_lon: number;
  eta_minutes: number;
  started_at: string | null;
  completed_at: string | null;
}

export interface DeliveryOrder {
  id: string;
  operation_id: string;
  request_id: string;
  status: string;
  total_eta_minutes: number;
  requires_approval: boolean;
  reasoning: string;
  created_at: string;
  completed_at: string | null;
  legs: ShipmentLeg[];
}

export interface DecisionStep {
  step: string;
  agent: string;
  mode: AgentMode;
  decision: string;
  reasoning: string;
  confidence: number;
  rejected_routes?: Array<{ name: string; score: number; level: string; reason: string }>;
  alternatives_considered?: Array<Record<string, unknown>>;
}

export interface ReliefRequest {
  id: string;
  operation_id: string;
  disaster_id: string;
  title: string;
  disaster_type: string;
  zone_code: string;
  affected_people: number;
  severity: SeverityLevel;
  items_requested: Record<string, number>;
  description: string;
  status: string;
  priority_score: number;
  decision_trace: DecisionStep[];
  plan: Record<string, unknown>;
  mode: AgentMode;
  created_at: string;
  updated_at: string;
}

export interface EmergencyAlert {
  id: string;
  operation_id: string;
  severity: SeverityLevel;
  title: string;
  message: string;
  source_agent: string;
  acknowledged: boolean;
  created_at: string;
}

export interface EventLog {
  event_id: string;
  operation_id: string;
  event_type: string;
  source_agent: string;
  target_agent: string | null;
  timestamp: string;
  payload: Record<string, unknown>;
  reasoning: string;
}

export interface AgentSummary {
  name: string;
  responsibility: string;
  status: AgentStatus;
  mode: AgentMode;
  last_reasoning: string;
  last_operation_id: string | null;
  confidence: number;
  tasks_completed: number;
  last_updated: string | null;
}

export interface AgentExecution {
  id: string;
  operation_id: string;
  agent_name: string;
  status: AgentStatus;
  mode: AgentMode;
  confidence: number;
  input: Record<string, unknown>;
  output: Record<string, unknown>;
  reasoning: string;
  duration_ms: number;
  started_at: string;
  completed_at: string;
}

export interface DashboardState {
  config: RuntimeConfig;
  simulation: SimulationState;
  kpis: KPIs;
  impact_metrics: ImpactMetrics;
  zones: Zone[];
  warehouses: Warehouse[];
  inventory: InventoryItem[];
  vehicles: Vehicle[];
  hazards: RoadHazard[];
  weather: WeatherZone[];
  disasters: Array<Record<string, unknown>>;
  requests: ReliefRequest[];
  deliveries: DeliveryOrder[];
  routes: RouteRecord[];
  alerts: EmergencyAlert[];
  events: EventLog[];
  agents: AgentSummary[];
  executions: AgentExecution[];
}

export interface ParsedEmergencyResponse {
  title: string;
  disaster_type: string;
  zone_code: string;
  zone_name: string;
  affected_people: number;
  severity: SeverityLevel;
  vulnerable_groups: string[];
  items_requested: Record<string, number>;
  description: string;
  language_detected: string;
  confidence: number;
  mode: AgentMode;
  reasoning: string;
}

export interface OperationTrace {
  operation_id: string;
  request: ReliefRequest | null;
  executions: AgentExecution[];
  events: EventLog[];
  routes: RouteRecord[];
}
