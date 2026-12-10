"""Route Safety & Optimisation Agent: OSRM + cached corridors + hazard geometry scoring."""

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
import httpx
from pydantic import BaseModel, Field

from app.agents.base import BaseAgent
from app.core.event_bus import event_bus
from app.core.geo import (
    haversine_km,
    polyline_intersects_closure,
    polyline_intersects_polygon,
    polyline_length_km,
)
from app.database import get_connection, transaction
from app.models.schemas import AgentMode, AgentStatus, EventType, HazardLevel, SafetyLevel

OSRM_BASE = "https://router.project-osrm.org/route/v1/driving"
CACHED_ROUTES_PATH = Path(__file__).resolve().parent.parent / "seed" / "cached_routes.json"


def _load_cached_routes() -> Dict[str, List[Dict[str, Any]]]:
    if CACHED_ROUTES_PATH.exists():
        with open(CACHED_ROUTES_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


class RouteInput(BaseModel):
    origin_warehouse_ids: List[str]
    destination_zone: str
    weather_hazard: str = HazardLevel.LOW.value
    allow_live_osrm: bool = True
    timeout_seconds: float = 4.0


def score_route_candidate(
    coords: List[List[float]],
    weather_hazard: str,
    flood_polygons: List[Dict[str, Any]],
    closures: List[Dict[str, Any]],
    min_dist_km: float,
) -> Dict[str, Any]:
    """Deterministic safety scoring against weather, simulated flood polygons, and road closures."""
    dist_km = polyline_length_km(coords)
    weather_penalties = {
        HazardLevel.LOW.value: 0.0,
        HazardLevel.MODERATE.value: 10.0,
        HazardLevel.HIGH.value: 25.0,
        HazardLevel.CRITICAL.value: 35.0,
    }
    weather_penalty = weather_penalties.get(weather_hazard, 0.0)

    flood_overlap_km = 0.0
    hit_floods: List[str] = []
    for poly in flood_polygons:
        overlap = polyline_intersects_polygon(coords, poly["geometry"])
        if overlap > 0:
            flood_overlap_km += overlap
            hit_floods.append(poly["name"])

    flood_penalty = (40.0 + min(30.0, flood_overlap_km * 12.0)) if flood_overlap_km > 0 else 0.0

    hit_closures: List[str] = []
    for cl in closures:
        if polyline_intersects_closure(
            coords,
            cl.get("geometry"),
            center_lat=cl.get("lat"),
            center_lon=cl.get("lon"),
            radius_km=float(cl.get("radius_km", 0.4)),
        ):
            hit_closures.append(cl["name"])

    closure_penalty = 100.0 if hit_closures else 0.0
    length_penalty = min(15.0, max(0.0, (dist_km - min_dist_km) * 0.6))

    is_feasible = len(hit_closures) == 0
    if not is_feasible:
        raw_score = 0.0
    else:
        raw_score = max(0.0, min(100.0, 100.0 - weather_penalty - flood_penalty - length_penalty))
    score = round(raw_score, 1)

    if not is_feasible or score < 45.0:
        safety_level = SafetyLevel.RED.value
    elif score < 75.0:
        safety_level = SafetyLevel.AMBER.value
    else:
        safety_level = SafetyLevel.GREEN.value

    # Speed penalized slightly in bad weather
    avg_speed_kmh = 34.0 if weather_hazard in (HazardLevel.HIGH.value, HazardLevel.CRITICAL.value) else 40.0
    eta_minutes = round((dist_km / avg_speed_kmh) * 60.0, 1)

    reasons: List[str] = []
    if hit_closures:
        reasons.append(f"REJECTED (infeasible): crosses confirmed road closure(s): {', '.join(hit_closures)}")
    if hit_floods:
        reasons.append(f"intersects simulated flood zone(s) ({', '.join(hit_floods)}, {flood_overlap_km:.2f} km, -{flood_penalty:.0f} pts)")
    if weather_penalty > 0:
        reasons.append(f"weather={weather_hazard} (-{weather_penalty:.0f} pts)")
    if not reasons:
        reasons.append("clear of all flood polygons and road closures")

    return {
        "distance_km": dist_km,
        "eta_minutes": eta_minutes,
        "safety_score": score,
        "safety_level": safety_level,
        "is_feasible": is_feasible,
        "penalties": {
            "weather_penalty": weather_penalty,
            "flood_penalty": round(flood_penalty, 1),
            "flood_overlap_km": round(flood_overlap_km, 2),
            "closure_penalty": closure_penalty,
            "length_penalty": round(length_penalty, 1),
            "hit_floods": hit_floods,
            "hit_closures": hit_closures,
        },
        "reasoning": f"Score {score}/100 ({safety_level}): " + "; ".join(reasons),
    }


class RouteAgent(BaseAgent):
    agent_name = "RouteAgent"

    async def execute(self, payload: Any, operation_id: str, db_path: Optional[str] = None) -> Dict[str, Any]:
        inp = payload if isinstance(payload, RouteInput) else RouteInput.model_validate(payload)
        cached_map = _load_cached_routes()

        with get_connection(db_path) as conn:
            zone_row = conn.execute("SELECT * FROM zones WHERE code = ?", (inp.destination_zone,)).fetchone()
            if not zone_row:
                raise ValueError(f"Unknown destination zone {inp.destination_zone}")
            wh_rows = {
                r["id"]: dict(r)
                for r in conn.execute("SELECT * FROM warehouses").fetchall()
            }
            hazards = [dict(r) for r in conn.execute("SELECT * FROM road_hazards WHERE is_active = 1").fetchall()]

        flood_polys = []
        closures = []
        for h in hazards:
            geom = json.loads(h["geometry_json"])
            entry = {
                "id": h["id"],
                "name": h["name"],
                "geometry": geom,
                "lat": h["lat"],
                "lon": h["lon"],
                "radius_km": h["radius_km"],
            }
            if h["hazard_type"] == "FLOOD":
                flood_polys.append(entry)
            else:
                closures.append(entry)

        dest_lat, dest_lon = zone_row["center_lat"], zone_row["center_lon"]
        selected_by_wh: Dict[str, Dict[str, Any]] = {}
        all_candidates: List[Dict[str, Any]] = []
        route_reasons: List[str] = []
        now = datetime.now(timezone.utc).isoformat()

        for wh_id in inp.origin_warehouse_ids:
            wh = wh_rows.get(wh_id)
            if not wh:
                continue
            key = f"{wh_id}->{inp.destination_zone}"
            raw_candidates: List[Dict[str, Any]] = []

            # 1) Try live OSRM alternatives
            if inp.allow_live_osrm:
                osrm_routes = await self._fetch_osrm(
                    wh["lat"], wh["lon"], dest_lat, dest_lon, timeout_seconds=inp.timeout_seconds
                )
                for idx, coords in enumerate(osrm_routes):
                    raw_candidates.append(
                        {"name": f"OSRM-Live-{idx + 1}", "coords": coords, "source": "OSRM_LIVE"}
                    )

            # 2) Always include pre-cached Bengaluru corridor alternatives for deterministic safety comparison
            for c in cached_map.get(key, []):
                raw_candidates.append(
                    {"name": c["name"], "coords": c["coords"], "source": "CACHED_CORRIDOR"}
                )

            # 3) Straight-line emergency fallback if still empty
            if not raw_candidates:
                mid_lat = 0.5 * (wh["lat"] + dest_lat) + 0.018
                mid_lon = 0.5 * (wh["lon"] + dest_lon) + 0.018
                raw_candidates.append(
                    {
                        "name": f"{wh_id}->{inp.destination_zone} Detour Fallback",
                        "coords": [[wh["lat"], wh["lon"]], [mid_lat, mid_lon], [dest_lat, dest_lon]],
                        "source": "FALLBACK_GRAPH",
                    }
                )

            min_dist = min(polyline_length_km(c["coords"]) for c in raw_candidates)
            scored: List[Dict[str, Any]] = []
            for cand in raw_candidates:
                eval_res = score_route_candidate(
                    cand["coords"], inp.weather_hazard, flood_polys, closures, min_dist
                )
                route_id = str(uuid.uuid4())
                scored.append(
                    {
                        "id": route_id,
                        "operation_id": operation_id,
                        "origin_warehouse_id": wh_id,
                        "destination_zone": inp.destination_zone,
                        "name": cand["name"],
                        "geometry": cand["coords"],
                        "source": cand["source"],
                        **eval_res,
                    }
                )

            # Pick best feasible route (highest safety_score, then shortest ETA)
            feasible = [r for r in scored if r["is_feasible"]]
            feasible.sort(key=lambda r: (r["safety_score"], -r["eta_minutes"]), reverse=True)
            chosen = feasible[0] if feasible else None

            for r in scored:
                r["is_selected"] = chosen is not None and r["id"] == chosen["id"]

            # Persist all evaluated candidates so UI can show rejected dashed grey routes
            with transaction(db_path) as conn:
                for r in scored:
                    conn.execute(
                        """
                        INSERT INTO routes
                            (id, operation_id, origin_warehouse_id, destination_zone, geometry_json,
                             distance_km, eta_minutes, safety_score, safety_level, is_feasible,
                             source, penalties_json, reasoning, is_selected, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            r["id"],
                            operation_id,
                            r["origin_warehouse_id"],
                            r["destination_zone"],
                            json.dumps(r["geometry"]),
                            r["distance_km"],
                            r["eta_minutes"],
                            r["safety_score"],
                            r["safety_level"],
                            1 if r["is_feasible"] else 0,
                            r["source"],
                            json.dumps(r["penalties"]),
                            f"{r['name']}: {r['reasoning']}",
                            1 if r["is_selected"] else 0,
                            now,
                        ),
                    )

            all_candidates.extend(scored)
            if chosen:
                selected_by_wh[wh_id] = chosen
                rejected_notes = [
                    f"{r['name']} ({r['safety_score']}/100)" for r in scored if not r["is_selected"]
                ]
                route_reasons.append(
                    f"{wh_id}->{inp.destination_zone} selected {chosen['name']} "
                    f"[{chosen['safety_level']} {chosen['safety_score']}/100, {chosen['distance_km']} km, {chosen['eta_minutes']} min]"
                    + (f"; rejected/bypassed: {', '.join(rejected_notes)}" if rejected_notes else "")
                )
            else:
                route_reasons.append(
                    f"{wh_id}->{inp.destination_zone}: NO FEASIBLE ROUTE (all {len(scored)} candidates blocked)."
                )

        await event_bus.publish(
            event_type=EventType.ROUTE_CALCULATED,
            source_agent=self.agent_name,
            target_agent="Orchestrator",
            operation_id=operation_id,
            payload={
                "selected_routes": {k: {"id": v["id"], "name": v["name"], "safety_score": v["safety_score"], "safety_level": v["safety_level"]} for k, v in selected_by_wh.items()},
                "candidates_evaluated": len(all_candidates),
            },
            reasoning=" | ".join(route_reasons),
            db_path=db_path,
        )

        all_ok = len(selected_by_wh) == len(inp.origin_warehouse_ids)
        return {
            "status": AgentStatus.COMPLETED if all_ok else AgentStatus.WARNING,
            "mode": AgentMode.FALLBACK,
            "confidence": 0.96 if all_ok else 0.5,
            "reasoning": " | ".join(route_reasons),
            "output": {
                "selected_by_warehouse": selected_by_wh,
                "all_candidates": all_candidates,
                "all_feasible": all_ok,
            },
        }

    async def re_evaluate(
        self,
        origin_lat: float,
        origin_lon: float,
        origin_warehouse_id: str,
        destination_zone: str,
        weather_hazard: str,
        operation_id: str,
        allow_live_osrm: bool = False,
        db_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Re-evaluate remaining routes from a vehicle's current position against latest hazards."""
        cached_map = _load_cached_routes()
        with get_connection(db_path) as conn:
            zone_row = conn.execute("SELECT * FROM zones WHERE code = ?", (destination_zone,)).fetchone()
            if not zone_row:
                raise ValueError(f"Unknown destination zone {destination_zone}")
            hazards = [dict(r) for r in conn.execute("SELECT * FROM road_hazards WHERE is_active = 1").fetchall()]

        flood_polys = []
        closures = []
        for h in hazards:
            entry = {
                "id": h["id"],
                "name": h["name"],
                "geometry": json.loads(h["geometry_json"]),
                "lat": h["lat"],
                "lon": h["lon"],
                "radius_km": h["radius_km"],
            }
            if h["hazard_type"] == "FLOOD":
                flood_polys.append(entry)
            else:
                closures.append(entry)

        dest_lat, dest_lon = zone_row["center_lat"], zone_row["center_lon"]
        candidates: List[Dict[str, Any]] = []

        if allow_live_osrm:
            osrm_routes = await self._fetch_osrm(origin_lat, origin_lon, dest_lat, dest_lon, timeout_seconds=3.5)
            for idx, coords in enumerate(osrm_routes):
                candidates.append({"name": f"OSRM-Reroute-{idx + 1}", "coords": coords, "source": "OSRM_LIVE"})

        # Build dynamic reroute candidates starting at current vehicle position and joining safe waypoints
        key = f"{origin_warehouse_id}->{destination_zone}"
        for idx, c in enumerate(cached_map.get(key, [])):
            # Stitch vehicle current position into the tail waypoints of each corridor
            tail = c["coords"][1:] if len(c["coords"]) > 2 else c["coords"]
            stitched = [[round(origin_lat, 6), round(origin_lon, 6)]] + tail
            candidates.append({"name": f"Reroute-{c['name']}", "coords": stitched, "source": "REROUTE_CORRIDOR"})

        # Add clean outer-east & outer-west emergency bypass arcs from current position
        candidates.append(
            {
                "name": "Eastern-Outer-Bypass",
                "coords": [
                    [round(origin_lat, 6), round(origin_lon, 6)],
                    [round(origin_lat + 0.015, 6), round(max(origin_lon, dest_lon) + 0.025, 6)],
                    [round(dest_lat + 0.012, 6), round(dest_lon + 0.020, 6)],
                    [dest_lat, dest_lon],
                ],
                "source": "DYNAMIC_DETOUR",
            }
        )
        candidates.append(
            {
                "name": "Direct-Remaining",
                "coords": [[round(origin_lat, 6), round(origin_lon, 6)], [dest_lat, dest_lon]],
                "source": "DIRECT_FALLBACK",
            }
        )

        min_dist = min(polyline_length_km(c["coords"]) for c in candidates)
        scored: List[Dict[str, Any]] = []
        now = datetime.now(timezone.utc).isoformat()
        for cand in candidates:
            ev = score_route_candidate(cand["coords"], weather_hazard, flood_polys, closures, min_dist)
            scored.append(
                {
                    "id": str(uuid.uuid4()),
                    "operation_id": operation_id,
                    "origin_warehouse_id": origin_warehouse_id,
                    "destination_zone": destination_zone,
                    "name": cand["name"],
                    "geometry": cand["coords"],
                    "source": cand["source"],
                    **ev,
                }
            )

        feasible = [r for r in scored if r["is_feasible"]]
        feasible.sort(key=lambda r: (r["safety_score"], -r["eta_minutes"]), reverse=True)
        chosen = feasible[0] if feasible else None

        with transaction(db_path) as conn:
            for r in scored:
                r["is_selected"] = chosen is not None and r["id"] == chosen["id"]
                conn.execute(
                    """
                    INSERT INTO routes
                        (id, operation_id, origin_warehouse_id, destination_zone, geometry_json,
                         distance_km, eta_minutes, safety_score, safety_level, is_feasible,
                         source, penalties_json, reasoning, is_selected, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        r["id"],
                        operation_id,
                        r["origin_warehouse_id"],
                        r["destination_zone"],
                        json.dumps(r["geometry"]),
                        r["distance_km"],
                        r["eta_minutes"],
                        r["safety_score"],
                        r["safety_level"],
                        1 if r["is_feasible"] else 0,
                        r["source"],
                        json.dumps(r["penalties"]),
                        f"{r['name']}: {r['reasoning']}",
                        1 if r["is_selected"] else 0,
                        now,
                    ),
                )

        return {
            "selected_route": chosen,
            "candidates": scored,
            "all_blocked": chosen is None,
        }

    async def _fetch_osrm(
        self, lat1: float, lon1: float, lat2: float, lon2: float, timeout_seconds: float = 4.0
    ) -> List[List[List[float]]]:
        url = f"{OSRM_BASE}/{lon1},{lat1};{lon2},{lat2}"
        params = {"alternatives": "true", "geometries": "geojson", "overview": "full"}
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                resp = await client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()
                routes_out: List[List[List[float]]] = []
                for r in data.get("routes", []):
                    coords = r.get("geometry", {}).get("coordinates", [])
                    # OSRM returns [lon, lat]; convert to [lat, lon]
                    latlon = [[round(c[1], 6), round(c[0], 6)] for c in coords]
                    if len(latlon) >= 2:
                        routes_out.append(latlon)
                return routes_out
        except Exception as exc:
            self.logger.warning("OSRM fetch failed (%s); using cached Bengaluru corridors.", exc)
            return []
