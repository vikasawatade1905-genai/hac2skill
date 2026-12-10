# Timed 3-Minute Live Demo Script — AEGIS Swarm

> **Goal:** Show a judge in 180 seconds how one messy disaster message triggers 7 collaborating AI agents, safe multi-depot allocation, live vehicle tracking, mid-route autonomous rerouting around a collapsed road, and verified delivery completion — even with zero internet or API keys.

---

## Pre-Flight Checklist (30 seconds before judges arrive)
1. Start backend & frontend (`.\run_demo.ps1` or two terminals).
2. Open `http://127.0.0.1:5173` in Chrome/Edge.
3. Confirm Top Bar shows: `WS: CONNECTED`, `DEMO DATA`, `FALLBACK MODE` (or `AI MODE` if `GEMINI_API_KEY` is set), and `Auto-Dispatch` ON.
4. Click **Reset** so Bengaluru seed data is pristine.

---

## Beat-by-Beat Script (0:00 – 3:00)

### 0:00 – 0:25 | The Hook & Honest Architecture
- **Click:** Point to Top Bar (`DEMO DATA`, `AI/FALLBACK MODE`, `WS: CONNECTED`) and Bengaluru map.
- **Say:**
  > "During urban floods, emergency teams lose 30–60 minutes manually checking depot spreadsheets, guessing safe roads, and calling drivers. **AEGIS Swarm** replaces that with 7 specialized collaborating agents built on a **Propose, Validate, Commit** safety rule: AI can propose plans and parse SOS texts, but deterministic Python validators enforce every stock reservation, vehicle lock, and road closure check."

### 0:25 – 0:50 | Multilingual Messy-Message Intake (P1)
- **Click:** Sidebar → **Emergency Requests** → Click **Kannada SOS** or **English WhatsApp SOS** sample → Click **Parse SOS Message into Form**.
- **Say:**
  > "First, citizens don't fill out neat forms—they send panicked WhatsApp messages in English, Hindi, or Kannada. Our intake parser extracts the zone (Whitefield / Zone B), 500 affected people, vulnerable groups (kids & elderly), and calculates exact water, food, and medical kit requirements."

### 0:50 – 1:40 | One-Click 6-Beat Disaster Simulation & Swarm Collaboration
- **Click:** Return to **Command Centre** (or stay on **Command Centre** with Judge Mode ON) → Click **RUN DISASTER SIMULATION**.
- **Watch Judge Mode Stepper:** `DETECT → COLLABORATE → DISPATCH`
- **Say:**
  > "Watch the Judge Mode stepper and the Live Agent Activity Feed. The **Orchestrator** launches **WeatherAgent** and **InventoryAgent** in parallel. Notice Whitefield depot only has 350 water units for 1,000 needed—so Inventory automatically **splits** the order transactionally across Whitefield and Hebbal depots. Next, **RouteAgent** and **FleetAgent** run concurrently. Look at the dashed grey line on the map: the direct KR Puram route crosses our simulated flood polygon, gets penalized, and is **rejected** in favor of the green Northern Outer Ring Road bypass."

### 1:40 – 2:20 | Mid-Delivery Road Closure & Autonomous Reroute
- **Watch Judge Mode Stepper:** `HAZARD → REPLAN`
- **Click:** Open **Why?** on any operation event in the feed (or watch the map toast flash!).
- **Say:**
  > "Our trucks are moving server-side along the route via WebSocket. Suddenly—a bridge closure is injected right ahead of the Hebbal truck at Hoodi Flyover. Within 2 seconds, **MonitoringAgent** detects the remaining polyline is infeasible, emits `ROUTE_UNSAFE`, and the **Orchestrator** triggers **RouteAgent** to recompute a safe eastern Kadugodi detour from the vehicle's live GPS coordinate. Old route fades dashed red, new safe corridor lights up cyan—zero human intervention needed."

### 2:20 – 2:45 | Delivery Completion, Triage & Human Approval
- **Watch Judge Mode Stepper:** `DELIVER` (Completed!)
- **Click:** Sidebar → **Emergency Requests** → Click **Run Triage Scenario** (or show **AI Agent Swarm** page).
- **Say:**
  > "The shipment completes at Zone B, inventory `on_hand` and `reserved` reconcile atomically, and vehicles return to `IDLE`. Under scarcity, our **Run Triage Scenario** proves how the Orchestrator ranks a Critical flood with children & elderly ahead of a medium incident—and with one toggle in the top bar, operators can switch from Auto-Dispatch to **Human Approval Mode**."

### 2:45 – 3:00 | Close
- **Say:**
  > "Every decision is persisted, explainable in our Decision Trace drawer, and tested against race conditions and network outages. Thank you!"

---

## Backup Plan if Internet / Wi-Fi Fails Completely
- **No action needed!** Open-Meteo falls back automatically to cached/mock telemetry (`MOCK`), OSRM falls back to `backend/app/seed/cached_routes.json` (all 20 Bengaluru depot→zone corridors bundled locally), and Gemini falls back to deterministic Python planning & multilingual regex parsing (`FALLBACK MODE`).
- OpenStreetMap tiles: if offline and browser cache is empty, all Leaflet vector layers (zones, flood polygons, closures, routes, depots, moving vehicles) continue rendering cleanly over the dark canvas!
