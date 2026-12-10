"""Unit tests for pure geospatial, priority, requirement, and multilingual helpers."""

import pytest
from app.agents.inventory_agent import compute_requirements
from app.agents.orchestrator import compute_priority_score
from app.core.geo import haversine_km, point_in_polygon, polyline_intersects_polygon, polyline_length_km
from app.services.intake_service import parse_emergency_message


def test_geo_haversine_and_polygon_intersection():
    dist = haversine_km(12.9716, 77.5946, 17.3850, 78.4867)
    assert 490.0 < dist < 515.0  # Bengaluru to Hyderabad ~500 km

    square = [[12.99, 77.67], [13.02, 77.67], [13.02, 77.71], [12.99, 77.71]]
    assert point_in_polygon(13.005, 77.69, square) is True
    assert point_in_polygon(12.95, 77.69, square) is False

    crossing = [[13.005, 77.65], [13.005, 77.73]]
    assert polyline_intersects_polygon(crossing, square) > 0.0
    assert polyline_length_km(crossing) > 5.0


def test_compute_requirements_and_priority_score():
    reqs = compute_requirements(500)
    assert reqs == {"drinking_water": 1000, "food_packets": 500, "medical_kits": 100}

    explicit = compute_requirements(500, {"drinking_water": 250, "fuel": 0})
    assert explicit == {"drinking_water": 250}

    s_crit = compute_priority_score("CRITICAL", 500, ["children", "elderly"])
    s_med = compute_priority_score("MEDIUM", 100, [])
    assert s_crit > s_med


@pytest.mark.asyncio
async def test_hindi_intake_parsing():
    hi = await parse_emergency_message("व्हाइटफील्ड में भारी बाढ़, 350 लोग फंसे हैं, बच्चे और बुजुर्ग")
    assert hi.zone_code == "B"
    assert hi.language_detected == "hi"
    assert hi.affected_people == 350
    assert "children" in hi.vulnerable_groups
