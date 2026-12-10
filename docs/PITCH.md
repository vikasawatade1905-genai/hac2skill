# Hackathon Pitch Deck Outline — AEGIS Swarm (PromptWars)

## 1. The Problem
Disaster relief logistics fail in the **first 60 minutes**—not because supplies don't exist, but because coordination is fragmented across spreadsheets, weather advisories, flooded roads, and disconnected fleet dispatchers. Meanwhile, naive AI automation is dangerous: an LLM that hallucinates warehouse stock or routes a truck across a collapsed bridge costs lives.

## 2. Our Core Insight: **Propose, Validate, Commit**
AI should accelerate **triage, language intake, and strategic explanation**, while **deterministic validators** must hold absolute veto power over inventory arithmetic, vehicle capacity, exclusive fleet locking, and route safety.

## 3. Solution: AEGIS Swarm
An autonomous 7-agent emergency logistics platform for Bengaluru that converts one messy disaster SOS into a verified, multi-depot, hazard-aware relief operation—with real-time mid-delivery rerouting and zero-internet resilience.

## 4. Architecture (7 Specialized Agents)
- **Orchestrator:** Decomposes requests, runs parallel agent stages (`Weather ‖ Inventory`, then `Route ‖ Fleet`), resolves depot/route conflicts, records Decision Traces.
- **WeatherAgent:** Live Open-Meteo telemetry with timeout/cache/mock fallback & deterministic thresholds.
- **InventoryAgent:** Per-person relief ratios, multi-depot splitting, SQLite `BEGIN IMMEDIATE` atomic reservations.
- **RouteAgent:** OSRM + bundled corridor geometry checked against flood polygons & road closures; infeasible routes are strictly rejected.
- **FleetAgent:** 8-vehicle server-side polyline simulator, exclusive vehicle lock, breakdown recovery.
- **DispatchAgent:** Pre-dispatch validator, multi-leg `DeliveryOrder`, Auto-Dispatch or Human-Approval gate.
- **MonitoringAgent:** Continuous background watchdog triggering `ROUTE_UNSAFE` → `REROUTE_COMPLETED` or safe pause when all roads are cut.

## 5. Live Demo Beats
1. Multilingual SOS intake (English / Hindi / Kannada)
2. Multi-depot split (Whitefield + Hebbal) & flood-polygon route rejection
3. Live server-side vehicle movement over WebSocket
4. Mid-route road closure injection → autonomous detour in <2s
5. Scarcity triage ranking + Explainable "Why?" Decision Trace drawer

## 6. Measurable Impact
- **Time to multi-depot dispatch:** <2 seconds swarm orchestration vs ~45 min assumed manual coordination baseline.
- **Zero over-allocation:** Tested under concurrent reservation races.
- **Zero unsafe dispatches:** Confirmed road closures score `0 / is_feasible=false` regardless of LLM output.

## 7. Roadmap
- Integration with real municipal SCADA flood sensors & district warehouse ERPs
- Driver mobile app with offline turn-by-turn sync
- Multi-city map packs & drone last-mile drops for completely cut-off shelters

---

## 8. Top 6 Judge Q&A

**Q1: What if the LLM hallucinates quantities, vehicles, or routes?**
> **A:** It cannot affect execution. We enforce **Propose, Validate, Commit**. Gemini only proposes task rationale or parsed SOS fields. Inventory arithmetic, SQLite `BEGIN IMMEDIATE` stock locks, vehicle capacity checks, and geometric polygon/closure intersections are 100% deterministic Python. Invalid LLM JSON is discarded with a warning log and deterministic fallback runs.

**Q2: How do you handle two disasters competing for the same scarce water or trucks?**
> **A:** Our triage engine scores competing incidents deterministically using severity (`CRITICAL > HIGH > MEDIUM > LOW`), affected population, and vulnerable groups (`children`, `elderly`, `injured`). Higher-ranked operations reserve stock atomically first; lower-ranked operations transparently flag partial fulfillment and shortages rather than over-promising.

**Q3: Is the data real or simulated?**
> **A:** We label this honestly in the UI (`DEMO DATA` badge) and docs. Open-Meteo weather is real live telemetry (with mock fallback offline). Bengaluru depots, inventory counts, flood polygons, road closures, and vehicle GPS movement are simulated demo data. Crucially, weather is never treated as road passability—routes are always checked against explicit hazard geometry.

**Q4: What happens if ALL routes to a disaster zone are blocked?**
> **A:** Safety invariant: the vehicle never drives onto an unsafe route. `MonitoringAgent` and `Orchestrator` mark the order & leg `PAUSED` at the last safe coordinate and raise a `CRITICAL` alert requesting human intervention (e.g. airlift or boat transfer). We explicitly test this in `pytest`.

**Q5: What if two requests hit the API at the exact same millisecond for the last 100 water bottles?**
> **A:** All stock reservations execute inside SQLite WAL mode with `BEGIN IMMEDIATE` write locks and a guarded `WHERE (on_hand - reserved) >= ?` update. Our automated concurrency test fires 6 simultaneous requests for scarce stock and verifies `reserved <= on_hand` holds strictly.

**Q6: What happens if Wi-Fi or Gemini goes down on stage?**
> **A:** Every external call (Gemini, Open-Meteo, OSRM) has a ≤5s timeout and an automatic offline fallback (`cached_routes.json` for all 20 Bengaluru depot→zone pairs, mock weather baselines, deterministic NLP/planner). The full 6-beat demo works 100% offline with zero API keys.
