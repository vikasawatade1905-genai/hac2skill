# AEGIS Swarm — Autonomous Emergency Response & Supply Chain Logistics

**Event:** PromptWars (Hack2Skill x NIAT_SVYASA)  
**Vision:** *One disaster request → seven collaborating specialist agents → one safe, optimised relief operation.*

---

## Problem Statement
During urban disasters such as monsoon flash floods, relief agencies face fragmented information across weather feeds, warehouse spreadsheets, blocked roads, and vehicle fleets. Manual coordination takes 30–60+ minutes while road conditions change minute by minute. Conversely, naive LLM automation risks hallucinating stock levels or routing trucks through flooded corridors.

## Solution & Core Design Principle: Propose, Validate, Commit
**AEGIS Swarm** coordinates disaster relief across Bengaluru using 7 specialized agents backed by deterministic safety validators:
- **LLM Agents (Gemini, optional)** propose task decomposition, multilingual SOS parsing, and human-readable explanations.
- **Deterministic Python Validators** hold absolute authority over inventory arithmetic, SQLite `BEGIN IMMEDIATE` stock reservations, vehicle capacity & exclusive locks, and geometric flood/closure feasibility checks.
- **Zero-Key & Offline Resilient:** Works seamlessly with **no API keys and no internet** (`FALLBACK MODE`), clearly labelled in the UI alongside `AI MODE`.

---

## Multi-Agent Architecture

```mermaid
flowchart LR
    SOS["Disaster / SOS Intake<br/>(EN / HI / KN)"] --> ORCH["1. Orchestrator Agent"]
    ORCH -->|Concurrent| WX["2. Weather Agent<br/>(Open-Meteo + Fallback)"]
    ORCH -->|Concurrent| INV["3. Inventory Agent<br/>(Multi-Depot Split + Locks)"]
    WX --> ORCH
    INV --> ORCH
    ORCH -->|Concurrent| RTE["4. Route Safety Agent<br/>(OSRM + Flood/Closure Geo)"]
    ORCH -->|Concurrent| FLT["5. Fleet Tracker Agent<br/>(8 Vehicles + GPS Loop)"]
    RTE --> ORCH
    FLT --> ORCH
    ORCH --> DISP["6. Dispatch Agent<br/>(Atomic Order + Approval)"]
    DISP --> MON["7. Monitoring Agent<br/>(Hazard Watchdog)"]
    MON -->|ROUTE_UNSAFE| ORCH
    ORCH -->|REROUTE_COMPLETED| DISP
    ORCH --> BUS["EventBus + SQLite WAL + WS /ws/events"]
```

### Operation & Replan Sequence

```mermaid
sequenceDiagram
    participant User as Citizen / Command UI
    participant Orch as Orchestrator
    participant WxInv as Weather || Inventory
    participant RteFlt as Route || Fleet
    participant Disp as DispatchAgent
    participant Mon as MonitoringAgent

    User->>Orch: Create Emergency Request (Zone B, 500 people)
    par Concurrent Assessment
        Orch->>WxInv: Fetch Weather + Rank & Reserve Multi-Depot Stock
    end
    WxInv-->>Orch: HIGH weather + Split (WH-WFD + WH-HBL)
    par Concurrent Logistics
        Orch->>RteFlt: Score OSRM/Cached Routes + Match IDLE Vehicles
    end
    RteFlt-->>Orch: Reject Flood Corridor, Select Green Bypass + Lock Vehicles
    Orch->>Disp: Atomic Pre-Dispatch Check & Launch Legs
    Note over Mon,Disp: Mid-delivery Road Closure Injected!
    Mon->>Orch: ROUTE_UNSAFE (remaining polyline hits closure)
    Orch->>RteFlt: re_evaluate() from live vehicle GPS
    RteFlt-->>Orch: New Safe Eastern Detour
    Orch->>Disp: Update Leg Route + Broadcast REROUTE_COMPLETED
```

---

## Per-Agent Responsibilities
1. **Orchestrator (`orchestrator.py`)**: Assigns `operation_id`, prioritizes via Gemini or deterministic scoring, runs `Weather ‖ Inventory` then `Route ‖ Fleet`, resolves depot/route conflicts, builds the explainable Decision Trace, and handles reroutes.
2. **WeatherAgent (`weather_agent.py`)**: Fetches Open-Meteo live telemetry (`<=4s` timeout, 120s TTL cache, mock fallback) and classifies `LOW | MODERATE | HIGH | CRITICAL` hazard levels.
3. **InventoryAgent (`inventory_agent.py`)**: Computes per-person relief needs, ranks depots by coverage + proximity + route safety, splits across depots, executes idempotent `BEGIN IMMEDIATE` reservations, and flags shortages/low-stock alerts.
4. **RouteAgent (`route_agent.py`)**: Queries OSRM alternatives + bundled `cached_routes.json`, checks every segment against active flood polygons and road closures (`geo.py`), deterministically scores `GREEN / AMBER / RED`, and provides `re_evaluate()` from live GPS.
5. **FleetAgent (`fleet_agent.py`)**: Manages 8 Bengaluru vehicles, enforces exclusive single-order locking, advances `EN_ROUTE` vehicles server-side along route polylines, and recovers from simulated breakdowns.
6. **DispatchAgent (`dispatch_agent.py`)**: Runs atomic pre-dispatch checklist, prevents duplicate dispatches, supports `AUTO_DISPATCH` or `PENDING_APPROVAL` human review, and reconciles `on_hand`/`reserved`/vehicle state upon completion.
7. **MonitoringAgent (`monitoring_agent.py`)**: Supervised background watchdog evaluating active remaining polylines against new hazards; triggers autonomous rerouting or pauses vehicles safely with a `CRITICAL` alert if all routes are blocked.

---

## Real vs. Simulated Data (Honest Labelling)
- **Real (when online):** Open-Meteo weather forecast (`temperature_2m`, `precipitation`, `wind_speed_10m`) and optional OSRM public driving geometries + Gemini structured proposals.
- **Simulated Demo Data (clearly badged `DEMO DATA` in the UI):** Bengaluru depots (`WH-YPR`, `WH-WFD`, `WH-EC`, `WH-HBL`), initial stock levels, 8 vehicle GPS telemetry feeds, flood-prone polygons, and road closures. Weather-derived hazard is never equated to road passability; route safety is always evaluated against explicit hazard geometry.

---

## Tech Stack
- **Backend:** Python 3.11+ (tested on 3.14), FastAPI, Pydantic v2, SQLite (WAL mode + `BEGIN IMMEDIATE`), HTTPX, WebSockets, pure-Python geospatial engine, `google-genai` (optional), `pytest`.
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, React Leaflet + OpenStreetMap, Recharts, Lucide Icons.

---

## Data Model & Event Flow
- **SQLite Tables:** `zones`, `warehouses`, `inventory_items`, `vehicles`, `disaster_events`, `relief_requests`, `inventory_reservations`, `routes`, `delivery_orders`, `shipment_legs`, `agent_executions`, `emergency_alerts`, `road_hazards`, `event_logs`, `weather_cache`, `app_runtime_config`.
- **Event Types (`WS /ws/events`):** `STATE_SNAPSHOT` (on connect), `DISASTER_CREATED`, `WEATHER_UPDATED`, `INVENTORY_CHECKED`, `INVENTORY_RESERVED`, `ROUTE_CALCULATED`, `ROUTE_UNSAFE`, `VEHICLE_ASSIGNED`, `DELIVERY_CREATED`, `DELIVERY_DISPATCHED`, `VEHICLE_MOVED`, `DELIVERY_COMPLETED`, `VEHICLE_FAILURE`, `REROUTE_TRIGGERED`, `REROUTE_COMPLETED`, `ALERT_CREATED`, `SIM_STATUS`.

---

## Key API Endpoints
| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Service & dependency status (`live` vs `fallback`) |
| `GET` | `/api/dashboard` | Full state snapshot, KPIs, impact metrics, agents |
| `GET` | `/api/map` | Zones, depots, vehicles, hazards, routes |
| `POST` | `/api/requests/parse` | Multilingual (EN/HI/KN) messy SOS message parser |
| `GET/POST` | `/api/requests` | List or create & orchestrate relief requests |
| `POST` | `/api/requests/{id}/approve` \| `reject` | Human-in-the-loop approval controls |
| `GET` | `/api/operations/{id}/trace` | Decision Trace, rejected routes & agent executions |
| `POST` | `/api/hazards` | Inject flood/road closure & trigger immediate monitor scan |
| `POST` | `/api/vehicles/{id}/breakdown` | Trigger vehicle failure & automatic replacement |
| `POST` | `/api/demo/simulate` \| `pause` \| `resume` \| `reset` | One-click 6-beat simulation lifecycle |
| `POST` | `/api/demo/triage` | Two-disaster scarcity triage demonstration |
| `WS` | `/ws/events` | Initial state snapshot + live event stream |

---

## Environment Configuration

### `backend/.env.example`
```env
GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.5-flash
DATABASE_URL=sqlite:///./emergency_response.db
APP_MODE=demo
AUTO_DISPATCH=true
WEATHER_REFRESH_SECONDS=60
VEHICLE_UPDATE_SECONDS=2
SIM_SPEED=1.0
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

### `frontend/.env.example`
```env
VITE_API_BASE_URL=http://localhost:8000
VITE_WS_URL=ws://localhost:8000/ws/events
```

---

## Quick Start (Install & Run)

### Option A: One-command Windows launcher
```powershell
.\run_demo.ps1
```

### Option B: Manual terminals
```bash
# Terminal 1 — Backend
cd backend
python -m venv .venv
.venv\Scripts\activate      # or source .venv/bin/activate on macOS/Linux
pip install -r requirements.txt
uvicorn app.main:app --reload

# Terminal 2 — Frontend
cd frontend
npm install
npm run dev
```
Open **http://127.0.0.1:5173**.

---

## Running Tests
```bash
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```
Tests cover multi-depot splitting, concurrent reservation race safety, Open-Meteo timeout fallback, flood-zone route penalty, confirmed-closure rejection, all-routes-blocked safe pause, duplicate-dispatch prevention, vehicle breakdown recovery, multilingual SOS intake, and scarcity triage ranking.

---

## Limitations & Future Work
- **Simulated telemetry:** Vehicle GPS, warehouse stocks, and road closures use seeded Bengaluru demo fixtures rather than live municipal feeds.
- **Manual baseline metric:** The 45-minute manual coordination comparison is a clearly labelled assumption for demonstration purposes.
- **Future work:** Connect real state disaster management feeds, driver mobile companion app, and drone last-mile routing for cut-off shelters.
