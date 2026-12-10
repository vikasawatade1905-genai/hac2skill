"""SQLite database management with WAL mode and BEGIN IMMEDIATE transactional locking."""

import sqlite3
import threading
from contextlib import contextmanager, suppress
from typing import Iterator

from app.config import get_settings

_db_lock = threading.RLock()


def _connect(db_path: str | None = None) -> sqlite3.Connection:
    """Open a WAL-mode SQLite connection with foreign keys and busy timeout."""
    path = db_path or get_settings().sqlite_path
    conn = sqlite3.connect(path, timeout=15.0, check_same_thread=False, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA busy_timeout=10000;")
    return conn


@contextmanager
def get_connection(db_path: str | None = None) -> Iterator[sqlite3.Connection]:
    """Yield a read-ready SQLite connection and close it cleanly."""
    conn = _connect(db_path)
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def transaction(db_path: str | None = None) -> Iterator[sqlite3.Connection]:
    """Execute an atomic write transaction using BEGIN IMMEDIATE and process lock."""
    with _db_lock:
        conn = _connect(db_path)
        try:
            conn.execute("BEGIN IMMEDIATE;")
            yield conn
            conn.execute("COMMIT;")
        except Exception:
            with suppress(sqlite3.Error):
                conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS zones (
    id TEXT PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    center_lat REAL NOT NULL,
    center_lon REAL NOT NULL,
    population INTEGER NOT NULL,
    shelters_json TEXT NOT NULL,
    flood_polygon_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouses (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    zone_code TEXT NOT NULL,
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    capacity_units INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS inventory_items (
    id TEXT PRIMARY KEY,
    warehouse_id TEXT NOT NULL,
    category TEXT NOT NULL,
    item_name TEXT NOT NULL,
    unit TEXT NOT NULL,
    on_hand INTEGER NOT NULL CHECK(on_hand >= 0),
    reserved INTEGER NOT NULL DEFAULT 0 CHECK(reserved >= 0),
    min_threshold INTEGER NOT NULL DEFAULT 50,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (warehouse_id) REFERENCES warehouses(id) ON DELETE CASCADE,
    UNIQUE(warehouse_id, category)
);

CREATE TABLE IF NOT EXISTS vehicles (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    callsign TEXT NOT NULL,
    vehicle_type TEXT NOT NULL,
    capacity_units INTEGER NOT NULL,
    cargo_compatibility_json TEXT NOT NULL,
    current_lat REAL NOT NULL,
    current_lon REAL NOT NULL,
    home_warehouse_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'IDLE',
    assigned_order_id TEXT,
    speed_kmh REAL NOT NULL DEFAULT 36.0,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (home_warehouse_id) REFERENCES warehouses(id)
);

CREATE TABLE IF NOT EXISTS disaster_events (
    id TEXT PRIMARY KEY,
    operation_id TEXT NOT NULL,
    title TEXT NOT NULL,
    disaster_type TEXT NOT NULL,
    zone_code TEXT NOT NULL,
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    severity TEXT NOT NULL,
    affected_people INTEGER NOT NULL,
    vulnerable_groups_json TEXT NOT NULL DEFAULT '[]',
    description TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS relief_requests (
    id TEXT PRIMARY KEY,
    operation_id TEXT UNIQUE NOT NULL,
    disaster_id TEXT NOT NULL,
    title TEXT NOT NULL,
    disaster_type TEXT NOT NULL,
    zone_code TEXT NOT NULL,
    affected_people INTEGER NOT NULL,
    severity TEXT NOT NULL,
    items_requested_json TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'NEW',
    priority_score REAL NOT NULL DEFAULT 0.0,
    decision_trace_json TEXT NOT NULL DEFAULT '[]',
    plan_json TEXT NOT NULL DEFAULT '{}',
    mode TEXT NOT NULL DEFAULT 'FALLBACK',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (disaster_id) REFERENCES disaster_events(id)
);

CREATE TABLE IF NOT EXISTS inventory_reservations (
    id TEXT PRIMARY KEY,
    operation_id TEXT NOT NULL,
    request_id TEXT NOT NULL,
    warehouse_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    category TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    status TEXT NOT NULL DEFAULT 'RESERVED',
    idempotency_key TEXT UNIQUE NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (warehouse_id) REFERENCES warehouses(id),
    FOREIGN KEY (item_id) REFERENCES inventory_items(id)
);

CREATE TABLE IF NOT EXISTS routes (
    id TEXT PRIMARY KEY,
    operation_id TEXT NOT NULL,
    origin_warehouse_id TEXT NOT NULL,
    destination_zone TEXT NOT NULL,
    geometry_json TEXT NOT NULL,
    distance_km REAL NOT NULL,
    eta_minutes REAL NOT NULL,
    safety_score REAL NOT NULL,
    safety_level TEXT NOT NULL,
    is_feasible INTEGER NOT NULL,
    source TEXT NOT NULL,
    penalties_json TEXT NOT NULL DEFAULT '{}',
    reasoning TEXT NOT NULL DEFAULT '',
    is_selected INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS delivery_orders (
    id TEXT PRIMARY KEY,
    operation_id TEXT UNIQUE NOT NULL,
    request_id TEXT NOT NULL,
    status TEXT NOT NULL,
    total_eta_minutes REAL NOT NULL DEFAULT 0.0,
    requires_approval INTEGER NOT NULL DEFAULT 0,
    idempotency_key TEXT UNIQUE NOT NULL,
    reasoning TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS shipment_legs (
    id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    warehouse_id TEXT NOT NULL,
    destination_zone TEXT NOT NULL,
    vehicle_id TEXT NOT NULL,
    route_id TEXT NOT NULL,
    items_json TEXT NOT NULL,
    status TEXT NOT NULL,
    progress_pct REAL NOT NULL DEFAULT 0.0,
    current_waypoint_idx INTEGER NOT NULL DEFAULT 0,
    current_lat REAL NOT NULL,
    current_lon REAL NOT NULL,
    eta_minutes REAL NOT NULL,
    started_at TEXT,
    completed_at TEXT,
    FOREIGN KEY (order_id) REFERENCES delivery_orders(id) ON DELETE CASCADE,
    FOREIGN KEY (vehicle_id) REFERENCES vehicles(id),
    FOREIGN KEY (route_id) REFERENCES routes(id)
);

CREATE TABLE IF NOT EXISTS agent_executions (
    id TEXT PRIMARY KEY,
    operation_id TEXT NOT NULL,
    agent_name TEXT NOT NULL,
    status TEXT NOT NULL,
    mode TEXT NOT NULL,
    confidence REAL NOT NULL DEFAULT 1.0,
    input_json TEXT NOT NULL DEFAULT '{}',
    output_json TEXT NOT NULL DEFAULT '{}',
    reasoning TEXT NOT NULL DEFAULT '',
    duration_ms INTEGER NOT NULL DEFAULT 0,
    started_at TEXT NOT NULL,
    completed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS emergency_alerts (
    id TEXT PRIMARY KEY,
    operation_id TEXT NOT NULL,
    severity TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    source_agent TEXT NOT NULL,
    acknowledged INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS road_hazards (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    hazard_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    geometry_json TEXT NOT NULL,
    lat REAL,
    lon REAL,
    radius_km REAL NOT NULL DEFAULT 0.45,
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS event_logs (
    event_id TEXT PRIMARY KEY,
    operation_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    source_agent TEXT NOT NULL,
    target_agent TEXT,
    timestamp TEXT NOT NULL,
    payload_json TEXT NOT NULL DEFAULT '{}',
    reasoning TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS weather_cache (
    zone_code TEXT PRIMARY KEY,
    location TEXT NOT NULL,
    temperature REAL NOT NULL,
    precipitation REAL NOT NULL,
    wind_speed REAL NOT NULL,
    hazard_level TEXT NOT NULL,
    reasoning TEXT NOT NULL,
    source TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS app_runtime_config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_inv_items_wh_cat ON inventory_items(warehouse_id, category);
CREATE INDEX IF NOT EXISTS idx_vehicles_status ON vehicles(status, assigned_order_id);
CREATE INDEX IF NOT EXISTS idx_requests_op ON relief_requests(operation_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_res_op_status ON inventory_reservations(operation_id, status);
CREATE INDEX IF NOT EXISTS idx_routes_op_sel ON routes(operation_id, is_selected);
CREATE INDEX IF NOT EXISTS idx_legs_order_status ON shipment_legs(order_id, status);
CREATE INDEX IF NOT EXISTS idx_execs_op ON agent_executions(operation_id, completed_at DESC);
CREATE INDEX IF NOT EXISTS idx_events_op_ts ON event_logs(operation_id, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_alerts_ack ON emergency_alerts(acknowledged, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_hazards_active ON road_hazards(is_active, hazard_type);
"""

CLEAR_TABLE_STATEMENTS = (
    "DELETE FROM event_logs;",
    "DELETE FROM emergency_alerts;",
    "DELETE FROM agent_executions;",
    "DELETE FROM shipment_legs;",
    "DELETE FROM delivery_orders;",
    "DELETE FROM routes;",
    "DELETE FROM inventory_reservations;",
    "DELETE FROM relief_requests;",
    "DELETE FROM disaster_events;",
    "DELETE FROM road_hazards;",
    "DELETE FROM weather_cache;",
    "DELETE FROM vehicles;",
    "DELETE FROM inventory_items;",
    "DELETE FROM warehouses;",
    "DELETE FROM zones;",
    "DELETE FROM app_runtime_config;",
)


def init_db(db_path: str | None = None) -> None:
    """Create all tables and indexes if they do not already exist."""
    with _db_lock:
        conn = _connect(db_path)
        try:
            conn.executescript(SCHEMA_SQL)
        finally:
            conn.close()


def clear_all_tables(db_path: str | None = None) -> None:
    """Delete all rows from operational tables in dependency-safe order."""
    with transaction(db_path) as conn:
        for stmt in CLEAR_TABLE_STATEMENTS:
            conn.execute(stmt)
