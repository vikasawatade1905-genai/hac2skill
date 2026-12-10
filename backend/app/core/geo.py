"""Pure-Python geospatial helpers: Haversine, point-in-polygon, segment intersections."""

import math
from typing import List, Sequence, Tuple

LatLon = Tuple[float, float]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return great-circle distance in kilometers between two WGS84 points."""
    r = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def polyline_length_km(coords: Sequence[Sequence[float]]) -> float:
    """Compute total length in km of a list of [lat, lon] coordinates."""
    if len(coords) < 2:
        return 0.0
    total = 0.0
    for i in range(len(coords) - 1):
        total += haversine_km(coords[i][0], coords[i][1], coords[i + 1][0], coords[i + 1][1])
    return round(total, 3)


def point_in_polygon(lat: float, lon: float, polygon: Sequence[Sequence[float]]) -> bool:
    """Ray-casting point-in-polygon test for [lat, lon] ring."""
    if len(polygon) < 3:
        return False
    inside = False
    n = len(polygon)
    j = n - 1
    for i in range(n):
        yi, xi = polygon[i][0], polygon[i][1]
        yj, xj = polygon[j][0], polygon[j][1]
        if ((yi > lat) != (yj > lat)) and (
            lon < (xj - xi) * (lat - yi) / ((yj - yi) if abs(yj - yi) > 1e-12 else 1e-12) + xi
        ):
            inside = not inside
        j = i
    return inside


def _orientation(p: LatLon, q: LatLon, r: LatLon) -> int:
    """Return orientation of ordered triplet (p, q, r): 0=collinear, 1=cw, 2=ccw."""
    val = (q[1] - p[1]) * (r[0] - q[0]) - (q[0] - p[0]) * (r[1] - q[1])
    if abs(val) < 1e-12:
        return 0
    return 1 if val > 0 else 2


def _on_segment(p: LatLon, q: LatLon, r: LatLon) -> bool:
    """Return True if point q lies on bounding box of segment p-r."""
    return (
        min(p[0], r[0]) - 1e-12 <= q[0] <= max(p[0], r[0]) + 1e-12
        and min(p[1], r[1]) - 1e-12 <= q[1] <= max(p[1], r[1]) + 1e-12
    )


def segments_intersect(p1: LatLon, q1: LatLon, p2: LatLon, q2: LatLon) -> bool:
    """Return True if line segments p1-q1 and p2-q2 intersect."""
    o1 = _orientation(p1, q1, p2)
    o2 = _orientation(p1, q1, q2)
    o3 = _orientation(p2, q2, p1)
    o4 = _orientation(p2, q2, q1)

    if o1 != o2 and o3 != o4:
        return True
    if o1 == 0 and _on_segment(p1, p2, q1):
        return True
    if o2 == 0 and _on_segment(p1, q2, q1):
        return True
    if o3 == 0 and _on_segment(p2, p1, q2):
        return True
    if o4 == 0 and _on_segment(p2, q1, q2):
        return True
    return False


def point_to_segment_distance_km(
    px: float, py: float, ax: float, ay: float, bx: float, by: float
) -> float:
    """Approximate shortest distance in km from point (px, py) to segment (ax, ay)-(bx, by)."""
    # Project in local equirectangular coordinates around the point
    cos_lat = math.cos(math.radians(px))
    kx = 111.32
    ky = 111.32 * cos_lat

    dx = (bx - ax) * kx
    dy = (by - ay) * ky
    if dx == 0 and dy == 0:
        return haversine_km(px, py, ax, ay)

    t = (((px - ax) * kx) * dx + ((py - ay) * ky) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    proj_lat = ax + t * (bx - ax)
    proj_lon = ay + t * (by - ay)
    return haversine_km(px, py, proj_lat, proj_lon)


def sample_polyline(coords: Sequence[Sequence[float]], step_km: float = 0.35) -> List[List[float]]:
    """Resample a [lat, lon] polyline so consecutive points are at most step_km apart."""
    if len(coords) < 2:
        return [[c[0], c[1]] for c in coords]
    result: List[List[float]] = [[coords[0][0], coords[0][1]]]
    for i in range(len(coords) - 1):
        a = coords[i]
        b = coords[i + 1]
        dist = haversine_km(a[0], a[1], b[0], b[1])
        steps = max(1, int(math.ceil(dist / step_km)))
        for s in range(1, steps + 1):
            frac = s / steps
            lat = a[0] + frac * (b[0] - a[0])
            lon = a[1] + frac * (b[1] - a[1])
            result.append([round(lat, 6), round(lon, 6)])
    return result


def polyline_intersects_polygon(
    coords: Sequence[Sequence[float]], polygon: Sequence[Sequence[float]]
) -> float:
    """Return estimated overlap length in km if polyline intersects a polygon."""
    if len(coords) < 2 or len(polygon) < 3:
        return 0.0

    dense = sample_polyline(coords, step_km=0.25)
    overlap_km = 0.0
    n_poly = len(polygon)

    for i in range(len(dense) - 1):
        a = (dense[i][0], dense[i][1])
        b = (dense[i + 1][0], dense[i + 1][1])
        mid_lat = 0.5 * (a[0] + b[0])
        mid_lon = 0.5 * (a[1] + b[1])
        hit = (
            point_in_polygon(a[0], a[1], polygon)
            or point_in_polygon(b[0], b[1], polygon)
            or point_in_polygon(mid_lat, mid_lon, polygon)
        )
        if not hit:
            for j in range(n_poly):
                p2 = (polygon[j][0], polygon[j][1])
                q2 = (polygon[(j + 1) % n_poly][0], polygon[(j + 1) % n_poly][1])
                if segments_intersect(a, b, p2, q2):
                    hit = True
                    break
        if hit:
            overlap_km += haversine_km(a[0], a[1], b[0], b[1])

    return round(overlap_km, 3)


def polyline_intersects_closure(
    coords: Sequence[Sequence[float]],
    closure_coords: Sequence[Sequence[float]] | None,
    center_lat: float | None = None,
    center_lon: float | None = None,
    radius_km: float = 0.35,
) -> bool:
    """Return True if polyline crosses a road-closure segment or proximity radius."""
    if len(coords) < 2:
        return False

    # Segment-to-segment check against closure segment(s)
    if closure_coords and len(closure_coords) >= 2:
        for i in range(len(coords) - 1):
            p1 = (coords[i][0], coords[i][1])
            q1 = (coords[i + 1][0], coords[i + 1][1])
            for j in range(len(closure_coords) - 1):
                p2 = (closure_coords[j][0], closure_coords[j][1])
                q2 = (closure_coords[j + 1][0], closure_coords[j + 1][1])
                if segments_intersect(p1, q1, p2, q2):
                    return True
                # Also check close proximity (< 120m) to closure endpoints/midpoints
                mid2_lat = 0.5 * (p2[0] + q2[0])
                mid2_lon = 0.5 * (p2[1] + q2[1])
                if point_to_segment_distance_km(mid2_lat, mid2_lon, p1[0], p1[1], q1[0], q1[1]) <= 0.15:
                    return True

    # Point + radius check
    if center_lat is not None and center_lon is not None:
        for i in range(len(coords) - 1):
            dist = point_to_segment_distance_km(
                center_lat, center_lon, coords[i][0], coords[i][1], coords[i + 1][0], coords[i + 1][1]
            )
            if dist <= radius_km:
                return True

    return False
