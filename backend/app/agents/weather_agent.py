"""Weather Monitoring Agent: Open-Meteo live fetch with TTL cache, timeout, and mock fallback."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
import httpx
from pydantic import BaseModel, Field

from app.agents.base import BaseAgent
from app.core.event_bus import event_bus
from app.database import get_connection, transaction
from app.models.schemas import AgentMode, AgentStatus, EventType, HazardLevel, SeverityLevel

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

MOCK_ZONE_WEATHER = {
    "A": (26.4, 2.1, 14.0),
    "B": (24.8, 18.4, 34.0),
    "C": (25.9, 6.5, 19.0),
    "D": (25.2, 8.2, 22.0),
    "E": (26.1, 3.0, 15.0),
    "F": (27.2, 16.5, 31.0),
    "G": (26.8, 7.4, 21.0),
    "H": (27.5, 11.2, 25.0),
    "I": (26.5, 19.1, 33.0),
    "J": (28.0, 3.5, 16.0),
}


def classify_weather_hazard(precipitation: float, wind_speed: float) -> HazardLevel:
    """Deterministic weather hazard classification."""
    if precipitation >= 30.0 or wind_speed >= 55.0:
        return HazardLevel.CRITICAL
    if precipitation >= 15.0 or wind_speed >= 32.0:
        return HazardLevel.HIGH
    if precipitation >= 5.0 or wind_speed >= 20.0:
        return HazardLevel.MODERATE
    return HazardLevel.LOW


class WeatherInput(BaseModel):
    zone_codes: List[str] = Field(default_factory=lambda: ["B"])
    force_refresh: bool = False
    allow_live: bool = True
    timeout_seconds: float = 4.0


class WeatherAgent(BaseAgent):
    agent_name = "WeatherAgent"

    async def execute(self, payload: Any, operation_id: str, db_path: Optional[str] = None) -> Dict[str, Any]:
        """Fetch or resolve cached/mock weather telemetry for target zones and classify hazards."""
        inp = payload if isinstance(payload, WeatherInput) else WeatherInput.model_validate(payload)

        with get_connection(db_path) as conn:
            zone_rows = conn.execute("SELECT code, name, center_lat, center_lon FROM zones").fetchall()
            cache_rows = conn.execute("SELECT * FROM weather_cache").fetchall()

        zones_by_code = {r["code"]: dict(r) for r in zone_rows}
        cache_by_code = {r["zone_code"]: dict(r) for r in cache_rows}

        now = datetime.now(timezone.utc)
        results: Dict[str, Dict[str, Any]] = {}
        live_count = 0
        cached_count = 0
        mock_count = 0
        highest_hazard = HazardLevel.LOW
        hazard_order = {HazardLevel.LOW: 0, HazardLevel.MODERATE: 1, HazardLevel.HIGH: 2, HazardLevel.CRITICAL: 3}

        for zc in inp.zone_codes:
            z = zones_by_code.get(zc)
            if not z:
                continue

            cached = cache_by_code.get(zc)
            use_cache = False
            if cached and not inp.force_refresh and cached.get("source") in ("LIVE", "CACHED"):
                try:
                    updated_dt = datetime.fromisoformat(cached["updated_at"])
                    if (now - updated_dt) < timedelta(seconds=120):
                        use_cache = True
                except ValueError as exc:
                    self.logger.debug("Invalid cached weather timestamp for zone %s: %s", zc, exc)

            if use_cache and cached:
                item = dict(cached)
                item["source"] = "CACHED"
                cached_count += 1
            else:
                fetched = None
                if inp.allow_live:
                    fetched = await self._fetch_open_meteo(
                        z["center_lat"], z["center_lon"], timeout_seconds=inp.timeout_seconds
                    )
                if fetched:
                    temp, precip, wind = fetched
                    source = "LIVE"
                    live_count += 1
                else:
                    # Fallback to existing DB mock or deterministic mock baseline
                    if cached and cached.get("source") == "MOCK":
                        temp = float(cached["temperature"])
                        precip = float(cached["precipitation"])
                        wind = float(cached["wind_speed"])
                    else:
                        temp, precip, wind = MOCK_ZONE_WEATHER.get(zc, (26.0, 4.0, 15.0))
                    source = "MOCK"
                    mock_count += 1

                hl = classify_weather_hazard(precip, wind)
                reason = (
                    f"{source} Open-Meteo telemetry for Zone {zc} ({z['name']}): "
                    f"temp={temp}°C, precip={precip} mm/h, wind={wind} km/h -> {hl.value} weather hazard. "
                    f"(Note: weather hazard is distinct from simulated flood-zone passability.)"
                )
                item = {
                    "zone_code": zc,
                    "location": f"Zone {zc} ({z['name']})",
                    "temperature": round(temp, 1),
                    "precipitation": round(precip, 1),
                    "wind_speed": round(wind, 1),
                    "hazard_level": hl.value,
                    "reasoning": reason,
                    "source": source,
                    "updated_at": now.isoformat(),
                }

                with transaction(db_path) as conn:
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO weather_cache
                            (zone_code, location, temperature, precipitation, wind_speed, hazard_level, reasoning, source, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            item["zone_code"],
                            item["location"],
                            item["temperature"],
                            item["precipitation"],
                            item["wind_speed"],
                            item["hazard_level"],
                            item["reasoning"],
                            item["source"],
                            item["updated_at"],
                        ),
                    )

            results[zc] = item
            hl_enum = HazardLevel(item["hazard_level"])
            if hazard_order[hl_enum] > hazard_order[highest_hazard]:
                highest_hazard = hl_enum

        await event_bus.publish(
            event_type=EventType.WEATHER_UPDATED,
            source_agent=self.agent_name,
            target_agent="Orchestrator",
            operation_id=operation_id,
            payload={"zones": results, "highest_hazard": highest_hazard.value},
            reasoning=(
                f"Checked weather for zones {', '.join(results.keys())}: "
                f"live={live_count}, cached={cached_count}, mock={mock_count}; peak hazard={highest_hazard.value}."
            ),
            db_path=db_path,
        )

        if highest_hazard in (HazardLevel.HIGH, HazardLevel.CRITICAL):
            await self.create_alert(
                operation_id=operation_id,
                severity=SeverityLevel.HIGH if highest_hazard == HazardLevel.HIGH else SeverityLevel.CRITICAL,
                title=f"Severe Weather Advisory ({highest_hazard.value})",
                message=f"Weather hazard reached {highest_hazard.value} across monitored relief corridors.",
                db_path=db_path,
            )

        status = AgentStatus.WARNING if mock_count > 0 and inp.allow_live and live_count == 0 and cached_count == 0 else AgentStatus.COMPLETED
        summary = "; ".join(v["reasoning"] for v in results.values())
        return {
            "status": status,
            "mode": AgentMode.FALLBACK,
            "confidence": 0.95 if live_count > 0 else 0.85,
            "reasoning": summary or "No zones requested.",
            "output": {
                "weather_by_zone": results,
                "highest_hazard": highest_hazard.value,
                "live_count": live_count,
                "cached_count": cached_count,
                "mock_count": mock_count,
            },
        }

    async def _fetch_open_meteo(
        self, lat: float, lon: float, timeout_seconds: float = 4.0
    ) -> Optional[tuple[float, float, float]]:
        """Query Open-Meteo current forecast API with strict timeout."""
        params = {
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,precipitation,wind_speed_10m",
        }
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                resp = await client.get(OPEN_METEO_URL, params=params)
                resp.raise_for_status()
                data = resp.json()
                curr = data.get("current", {})
                temp = float(curr.get("temperature_2m", 26.0))
                precip = float(curr.get("precipitation", 0.0))
                wind = float(curr.get("wind_speed_10m", 10.0))
                return (temp, precip, wind)
        except Exception as exc:
            self.logger.warning("Open-Meteo fetch failed (%s); falling back to cache/mock.", exc)
            return None
