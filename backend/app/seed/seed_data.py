"""Idempotent Bengaluru emergency response seed data and deterministic reset."""

import json
from datetime import datetime, timezone
from app.config import get_settings
from app.database import clear_all_tables, get_connection, init_db, transaction


ZONES = [
    {
        "id": "ZONE-A",
        "code": "A",
        "name": "Yeshwanthpur",
        "center_lat": 13.0285,
        "center_lon": 77.5409,
        "population": 180000,
        "shelters": [
            {"name": "Yeshwanthpur Community Hall", "lat": 13.0298, "lon": 77.5425, "capacity": 450},
            {"name": "IISc North Relief Camp", "lat": 13.0210, "lon": 77.5610, "capacity": 600},
        ],
        "flood_polygon": [
            [13.014, 77.528],
            [13.022, 77.528],
            [13.022, 77.537],
            [13.014, 77.537],
        ],
    },
    {
        "id": "ZONE-B",
        "code": "B",
        "name": "Whitefield",
        "center_lat": 12.9698,
        "center_lon": 77.7499,
        "population": 220000,
        "shelters": [
            {"name": "Whitefield Govt School Shelter", "lat": 12.9712, "lon": 77.7485, "capacity": 700},
            {"name": "ITPL Emergency Relief Camp", "lat": 12.9850, "lon": 77.7360, "capacity": 900},
        ],
        # Bellandur-Varthur flood basin south-west of Whitefield
        "flood_polygon": [
            [12.930, 77.690],
            [12.958, 77.690],
            [12.958, 77.732],
            [12.930, 77.732],
        ],
    },
    {
        "id": "ZONE-C",
        "code": "C",
        "name": "Electronic City",
        "center_lat": 12.8452,
        "center_lon": 77.6602,
        "population": 195000,
        "shelters": [
            {"name": "Electronic City Phase 1 Camp", "lat": 12.8465, "lon": 77.6580, "capacity": 650},
            {"name": "Hosur Road Relief Hub", "lat": 12.8520, "lon": 77.6690, "capacity": 500},
        ],
        "flood_polygon": [
            [12.862, 77.648],
            [12.874, 77.648],
            [12.874, 77.666],
            [12.862, 77.666],
        ],
    },
    {
        "id": "ZONE-D",
        "code": "D",
        "name": "Hebbal",
        "center_lat": 13.0354,
        "center_lon": 77.5988,
        "population": 160000,
        "shelters": [
            {"name": "Hebbal Lakeview Shelter", "lat": 13.0372, "lon": 77.5962, "capacity": 550},
            {"name": "Nagavara Emergency Camp", "lat": 13.0440, "lon": 77.6190, "capacity": 480},
        ],
        # KR Puram - Outer Ring Road flood pocket intersecting direct Hebbal -> Whitefield route
        "flood_polygon": [
            [12.994, 77.674],
            [13.016, 77.674],
            [13.016, 77.706],
            [12.994, 77.706],
        ],
    },
    {
        "id": "ZONE-E",
        "code": "E",
        "name": "Central Bengaluru",
        "center_lat": 12.9716,
        "center_lon": 77.5946,
        "population": 250000,
        "shelters": [
            {"name": "Cubbon Park Command Shelter", "lat": 12.9756, "lon": 77.5929, "capacity": 1000},
            {"name": "Shivajinagar Relief Hall", "lat": 12.9857, "lon": 77.6057, "capacity": 650},
        ],
        "flood_polygon": [
            [12.952, 77.575],
            [12.962, 77.575],
            [12.962, 77.588],
            [12.952, 77.588],
        ],
    },
    # Hyderabad Zones (F - J)
    {
        "id": "ZONE-F",
        "code": "F",
        "name": "HITEC City / Madhapur (Hyderabad)",
        "center_lat": 17.4435,
        "center_lon": 78.3772,
        "population": 240000,
        "shelters": [
            {"name": "HITEC Cyber Towers Relief Hub", "lat": 17.4504, "lon": 78.3810, "capacity": 850},
            {"name": "Durgam Cheruvu Civic Shelter", "lat": 17.4310, "lon": 78.3885, "capacity": 600},
        ],
        "flood_polygon": [
            [17.428, 78.382],
            [17.438, 78.382],
            [17.438, 78.396],
            [17.428, 78.396],
        ],
    },
    {
        "id": "ZONE-G",
        "code": "G",
        "name": "Gachibowli (Hyderabad)",
        "center_lat": 17.4401,
        "center_lon": 78.3489,
        "population": 190000,
        "shelters": [
            {"name": "Gachibowli Stadium Relief Camp", "lat": 17.4458, "lon": 78.3432, "capacity": 1100},
            {"name": "Financial District Shelter", "lat": 17.4210, "lon": 78.3380, "capacity": 650},
        ],
        "flood_polygon": [
            [17.422, 78.352],
            [17.432, 78.352],
            [17.432, 78.366],
            [17.422, 78.366],
        ],
    },
    {
        "id": "ZONE-H",
        "code": "H",
        "name": "Secunderabad / Begumpet (Hyderabad)",
        "center_lat": 17.4399,
        "center_lon": 78.4983,
        "population": 260000,
        "shelters": [
            {"name": "Parade Grounds Command Shelter", "lat": 17.4435, "lon": 78.4960, "capacity": 1200},
            {"name": "Begumpet Civic Relief Hall", "lat": 17.4440, "lon": 78.4620, "capacity": 700},
        ],
        "flood_polygon": [
            [17.416, 78.468],
            [17.428, 78.468],
            [17.428, 78.486],
            [17.416, 78.486],
        ],
    },
    {
        "id": "ZONE-I",
        "code": "I",
        "name": "LB Nagar / Musi East (Hyderabad)",
        "center_lat": 17.3457,
        "center_lon": 78.5522,
        "population": 210000,
        "shelters": [
            {"name": "LB Nagar Indoor Stadium Camp", "lat": 17.3490, "lon": 78.5480, "capacity": 800},
            {"name": "Uppal Relief Hub", "lat": 17.4020, "lon": 78.5600, "capacity": 700},
        ],
        "flood_polygon": [
            [17.362, 78.485],
            [17.378, 78.485],
            [17.378, 78.525],
            [17.362, 78.525],
        ],
    },
    {
        "id": "ZONE-J",
        "code": "J",
        "name": "Shamshabad (Hyderabad)",
        "center_lat": 17.2403,
        "center_lon": 78.4294,
        "population": 150000,
        "shelters": [
            {"name": "Shamshabad Relief Terminal", "lat": 17.2430, "lon": 78.4310, "capacity": 900},
            {"name": "Rajendranagar Camp", "lat": 17.3160, "lon": 78.4010, "capacity": 550},
        ],
        "flood_polygon": [
            [17.285, 78.415],
            [17.298, 78.415],
            [17.298, 78.435],
            [17.285, 78.435],
        ],
    },
]

WAREHOUSES = [
    {
        "id": "WH-YPR",
        "name": "Yeshwanthpur Central Depot",
        "zone_code": "A",
        "lat": 13.0250,
        "lon": 77.5450,
        "capacity_units": 6000,
    },
    {
        "id": "WH-WFD",
        "name": "Whitefield East Depot",
        "zone_code": "B",
        "lat": 12.9760,
        "lon": 77.7380,
        "capacity_units": 4000,
    },
    {
        "id": "WH-EC",
        "name": "Electronic City South Depot",
        "zone_code": "C",
        "lat": 12.8490,
        "lon": 77.6640,
        "capacity_units": 5500,
    },
    {
        "id": "WH-HBL",
        "name": "Hebbal North Depot",
        "zone_code": "D",
        "lat": 13.0380,
        "lon": 77.5950,
        "capacity_units": 5500,
    },
    {
        "id": "WH-HYD-W",
        "name": "Gachibowli West Depot (Hyderabad)",
        "zone_code": "G",
        "lat": 17.4370,
        "lon": 78.3560,
        "capacity_units": 5000,
    },
    {
        "id": "WH-HYD-E",
        "name": "Secunderabad Central Depot (Hyderabad)",
        "zone_code": "H",
        "lat": 17.4420,
        "lon": 78.4920,
        "capacity_units": 5500,
    },
]

# Designed so Zone B 500-person flood (1000 water, 500 food, 100 medical_kits)
# forces multi-depot split across WH-WFD (partial) + WH-HBL (remaining)
INVENTORY_STOCK = {
    "WH-YPR": {
        "drinking_water": (700, 150),
        "food_packets": (420, 100),
        "medical_kits": (85, 25),
        "emergency_medicines": (180, 30),
        "blankets": (450, 80),
        "fuel": (300, 50),
    },
    "WH-WFD": {
        "drinking_water": (350, 100),
        "food_packets": (250, 80),
        "medical_kits": (40, 20),
        "emergency_medicines": (60, 20),
        "blankets": (180, 40),
        "fuel": (120, 30),
    },
    "WH-EC": {
        "drinking_water": (550, 150),
        "food_packets": (300, 100),
        "medical_kits": (55, 25),
        "emergency_medicines": (150, 30),
        "blankets": (380, 60),
        "fuel": (280, 40),
    },
    "WH-HBL": {
        "drinking_water": (800, 150),
        "food_packets": (450, 120),
        "medical_kits": (85, 25),
        "emergency_medicines": (200, 30),
        "blankets": (500, 80),
        "fuel": (350, 50),
    },
    "WH-HYD-W": {
        "drinking_water": (450, 100),
        "food_packets": (300, 80),
        "medical_kits": (60, 20),
        "emergency_medicines": (120, 25),
        "blankets": (300, 50),
        "fuel": (220, 40),
    },
    "WH-HYD-E": {
        "drinking_water": (850, 150),
        "food_packets": (500, 100),
        "medical_kits": (100, 25),
        "emergency_medicines": (180, 30),
        "blankets": (450, 75),
        "fuel": (320, 50),
    },
}

ITEM_META = {
    "drinking_water": ("Drinking Water (10L Jerrycans)", "units"),
    "food_packets": ("Ready-to-Eat Food Packets", "packs"),
    "medical_kits": ("Trauma & First-Aid Kits", "kits"),
    "emergency_medicines": ("Emergency Medicine Packs", "packs"),
    "blankets": ("Thermal Relief Blankets", "units"),
    "fuel": ("Generator & Relief Fuel", "liters"),
}

VEHICLES = [
    {
        "id": "VEH-01",
        "name": "Garuda-1 Heavy Truck",
        "callsign": "KA-01-ER-101",
        "vehicle_type": "Supply Truck",
        "capacity_units": 1400,
        "cargo_compatibility": ["drinking_water", "food_packets", "blankets", "fuel", "medical_kits"],
        "home_warehouse_id": "WH-HBL",
        "lat": 13.0380,
        "lon": 77.5950,
        "speed_kmh": 42.0,
    },
    {
        "id": "VEH-02",
        "name": "Garuda-2 Heavy Truck",
        "callsign": "KA-01-ER-102",
        "vehicle_type": "Supply Truck",
        "capacity_units": 1400,
        "cargo_compatibility": ["drinking_water", "food_packets", "blankets", "fuel", "medical_kits"],
        "home_warehouse_id": "WH-EC",
        "lat": 12.8490,
        "lon": 77.6640,
        "speed_kmh": 40.0,
    },
    {
        "id": "VEH-03",
        "name": "Vayu-3 Supply Truck",
        "callsign": "KA-01-ER-103",
        "vehicle_type": "Supply Truck",
        "capacity_units": 1200,
        "cargo_compatibility": ["drinking_water", "food_packets", "blankets", "fuel"],
        "home_warehouse_id": "WH-YPR",
        "lat": 13.0250,
        "lon": 77.5450,
        "speed_kmh": 40.0,
    },
    {
        "id": "VEH-04",
        "name": "Vayu-4 Supply Truck",
        "callsign": "KA-01-ER-104",
        "vehicle_type": "Supply Truck",
        "capacity_units": 1200,
        "cargo_compatibility": ["drinking_water", "food_packets", "blankets", "medical_kits"],
        "home_warehouse_id": "WH-WFD",
        "lat": 12.9760,
        "lon": 77.7380,
        "speed_kmh": 38.0,
    },
    {
        "id": "VEH-05",
        "name": "Nandi-5 Medium Van",
        "callsign": "KA-01-ER-201",
        "vehicle_type": "Medium Van",
        "capacity_units": 700,
        "cargo_compatibility": ["drinking_water", "food_packets", "medical_kits", "emergency_medicines"],
        "home_warehouse_id": "WH-WFD",
        "lat": 12.9760,
        "lon": 77.7380,
        "speed_kmh": 46.0,
    },
    {
        "id": "VEH-06",
        "name": "Nandi-6 Medium Van",
        "callsign": "KA-01-ER-202",
        "vehicle_type": "Medium Van",
        "capacity_units": 700,
        "cargo_compatibility": ["drinking_water", "food_packets", "medical_kits", "emergency_medicines", "blankets"],
        "home_warehouse_id": "WH-HBL",
        "lat": 13.0380,
        "lon": 77.5950,
        "speed_kmh": 46.0,
    },
    {
        "id": "VEH-07",
        "name": "Sanjeevani-7 Medical Unit",
        "callsign": "KA-01-MD-301",
        "vehicle_type": "Medical Vehicle",
        "capacity_units": 450,
        "cargo_compatibility": ["medical_kits", "emergency_medicines", "drinking_water"],
        "home_warehouse_id": "WH-YPR",
        "lat": 13.0250,
        "lon": 77.5450,
        "speed_kmh": 50.0,
    },
    {
        "id": "VEH-08",
        "name": "Kavach-8 Rapid Response",
        "callsign": "KA-01-RR-401",
        "vehicle_type": "Emergency Response Vehicle",
        "capacity_units": 500,
        "cargo_compatibility": ["drinking_water", "food_packets", "medical_kits", "emergency_medicines", "fuel"],
        "home_warehouse_id": "WH-EC",
        "lat": 12.8490,
        "lon": 77.6640,
        "speed_kmh": 54.0,
    },
    {
        "id": "VEH-09",
        "name": "Deccan-9 Heavy Truck (HYD)",
        "callsign": "TS-09-ER-501",
        "vehicle_type": "Supply Truck",
        "capacity_units": 1400,
        "cargo_compatibility": ["drinking_water", "food_packets", "blankets", "fuel", "medical_kits"],
        "home_warehouse_id": "WH-HYD-E",
        "lat": 17.4420,
        "lon": 78.4920,
        "speed_kmh": 44.0,
    },
    {
        "id": "VEH-10",
        "name": "Charminar-10 Medium Van (HYD)",
        "callsign": "TS-09-ER-502",
        "vehicle_type": "Medium Van",
        "capacity_units": 750,
        "cargo_compatibility": ["drinking_water", "food_packets", "medical_kits", "emergency_medicines"],
        "home_warehouse_id": "WH-HYD-W",
        "lat": 17.4370,
        "lon": 78.3560,
        "speed_kmh": 48.0,
    },
    {
        "id": "VEH-11",
        "name": "Nizam-11 Medical Unit (HYD)",
        "callsign": "TS-09-MD-503",
        "vehicle_type": "Medical Vehicle",
        "capacity_units": 500,
        "cargo_compatibility": ["medical_kits", "emergency_medicines", "drinking_water", "food_packets"],
        "home_warehouse_id": "WH-HYD-W",
        "lat": 17.4370,
        "lon": 78.3560,
        "speed_kmh": 52.0,
    },
    {
        "id": "VEH-12",
        "name": "Golconda-12 Rapid Response (HYD)",
        "callsign": "TS-09-RR-504",
        "vehicle_type": "Emergency Response Vehicle",
        "capacity_units": 650,
        "cargo_compatibility": ["drinking_water", "food_packets", "medical_kits", "emergency_medicines", "fuel"],
        "home_warehouse_id": "WH-HYD-E",
        "lat": 17.4420,
        "lon": 78.4920,
        "speed_kmh": 54.0,
    },
]

PRE_SEEDED_HAZARDS = [
    {
        "id": "HAZ-FLOOD-KRP",
        "name": "KR Puram Underpass Flood Zone (Simulated)",
        "hazard_type": "FLOOD",
        "severity": "HIGH",
        "geometry": [
            [12.994, 77.674],
            [13.016, 77.674],
            [13.016, 77.706],
            [12.994, 77.706],
        ],
        "lat": 13.005,
        "lon": 77.690,
        "radius_km": 1.6,
        "description": "Waterlogging along Old Madras Rd & KR Puram cable bridge corridor.",
    },
    {
        "id": "HAZ-FLOOD-BLR",
        "name": "Bellandur-Varthur Flood Basin (Simulated)",
        "hazard_type": "FLOOD",
        "severity": "HIGH",
        "geometry": [
            [12.930, 77.690],
            [12.958, 77.690],
            [12.958, 77.732],
            [12.930, 77.732],
        ],
        "lat": 12.944,
        "lon": 77.711,
        "radius_km": 1.8,
        "description": "Overflowing Bellandur-Varthur lake channel impacting ORR South-East.",
    },
    {
        "id": "HAZ-CLOSE-SILK",
        "name": "Silk Board Flyover Structural Closure (Simulated)",
        "hazard_type": "CLOSURE",
        "severity": "CRITICAL",
        "geometry": [[12.9145, 77.6200], [12.9205, 77.6260]],
        "lat": 12.9175,
        "lon": 77.6228,
        "radius_km": 0.45,
        "description": "Confirmed structural barrier blocking Silk Board junction.",
    },
    {
        "id": "HAZ-FLOOD-MUSI",
        "name": "Musi River Basin Overflow (Hyderabad Simulated)",
        "hazard_type": "FLOOD",
        "severity": "HIGH",
        "geometry": [
            [17.362, 78.485],
            [17.378, 78.485],
            [17.378, 78.525],
            [17.362, 78.525],
        ],
        "lat": 17.370,
        "lon": 78.505,
        "radius_km": 2.0,
        "description": "Musi river waterlogging impacting Chaderghat-Malakpet-LB Nagar corridor.",
    },
    {
        "id": "HAZ-CLOSE-BEGUMPET",
        "name": "Hussain Sagar Tank Bund Closure (Hyderabad Simulated)",
        "hazard_type": "CLOSURE",
        "severity": "CRITICAL",
        "geometry": [[17.4200, 78.4720], [17.4270, 78.4820]],
        "lat": 17.4235,
        "lon": 78.4770,
        "radius_km": 0.45,
        "description": "Confirmed road closure across Tank Bund causeway.",
    },
]

SEED_WEATHER = [
    ("A", "Zone A (Yeshwanthpur)", 26.4, 2.1, 14.0, "LOW", "Light overcast conditions; roads clear.", "MOCK"),
    ("B", "Zone B (Whitefield)", 24.8, 18.4, 34.0, "HIGH", "Heavy monsoon squall over Whitefield basin; elevated flood risk.", "MOCK"),
    ("C", "Zone C (Electronic City)", 25.9, 6.5, 19.0, "MODERATE", "Moderate rainfall; caution advised on low-lying feeder roads.", "MOCK"),
    ("D", "Zone D (Hebbal)", 25.2, 8.2, 22.0, "MODERATE", "Steady rain near Hebbal & Outer Ring Road.", "MOCK"),
    ("E", "Zone E (Central Bengaluru)", 26.1, 3.0, 15.0, "LOW", "Mild drizzle in Central Bengaluru.", "MOCK"),
    ("F", "Zone F (HITEC City, HYD)", 27.2, 16.5, 31.0, "HIGH", "Heavy rain over Madhapur & Durgam Cheruvu catchment.", "MOCK"),
    ("G", "Zone G (Gachibowli, HYD)", 26.8, 7.4, 21.0, "MODERATE", "Moderate rainfall along Nehru ORR West.", "MOCK"),
    ("H", "Zone H (Secunderabad, HYD)", 27.5, 11.2, 25.0, "MODERATE", "Steady showers near Begumpet & Hussain Sagar.", "MOCK"),
    ("I", "Zone I (LB Nagar, HYD)", 26.5, 19.1, 33.0, "HIGH", "Heavy storm activity along Musi East basin.", "MOCK"),
    ("J", "Zone J (Shamshabad, HYD)", 28.0, 3.5, 16.0, "LOW", "Clear visibility along PVNR Expressway & ORR South.", "MOCK"),
]


def _insert_zones_and_depots(conn, now: str) -> None:
    """Insert Bengaluru & Hyderabad zones, depot warehouses, and initial stock levels."""
    for z in ZONES:
        conn.execute(
            """
            INSERT INTO zones (id, code, name, center_lat, center_lon, population, shelters_json, flood_polygon_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                z["id"],
                z["code"],
                z["name"],
                z["center_lat"],
                z["center_lon"],
                z["population"],
                json.dumps(z["shelters"]),
                json.dumps(z["flood_polygon"]),
            ),
        )

    for wh in WAREHOUSES:
        conn.execute(
            """
            INSERT INTO warehouses (id, name, zone_code, lat, lon, capacity_units, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'ACTIVE', ?)
            """,
            (wh["id"], wh["name"], wh["zone_code"], wh["lat"], wh["lon"], wh["capacity_units"], now),
        )

    for wh_id, items in INVENTORY_STOCK.items():
        for cat, (qty, min_thresh) in items.items():
            name, unit = ITEM_META[cat]
            conn.execute(
                """
                INSERT INTO inventory_items
                    (id, warehouse_id, category, item_name, unit, on_hand, reserved, min_threshold, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (f"{wh_id}-{cat}", wh_id, cat, name, unit, qty, min_thresh, now),
            )


def _insert_fleet_hazards_weather(conn, now: str) -> None:
    """Insert seeded fleet vehicles, pre-seeded road hazards, and baseline weather cache."""
    for v in VEHICLES:
        conn.execute(
            """
            INSERT INTO vehicles
                (id, name, callsign, vehicle_type, capacity_units, cargo_compatibility_json,
                 current_lat, current_lon, home_warehouse_id, status, assigned_order_id, speed_kmh, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'IDLE', NULL, ?, ?)
            """,
            (
                v["id"],
                v["name"],
                v["callsign"],
                v["vehicle_type"],
                v["capacity_units"],
                json.dumps(v["cargo_compatibility"]),
                v["lat"],
                v["lon"],
                v["home_warehouse_id"],
                v["speed_kmh"],
                now,
            ),
        )

    for haz in PRE_SEEDED_HAZARDS:
        conn.execute(
            """
            INSERT INTO road_hazards
                (id, name, hazard_type, severity, is_active, geometry_json, lat, lon, radius_km, description, created_at)
            VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?)
            """,
            (
                haz["id"],
                haz["name"],
                haz["hazard_type"],
                haz["severity"],
                json.dumps(haz["geometry"]),
                haz["lat"],
                haz["lon"],
                haz["radius_km"],
                haz["description"],
                now,
            ),
        )

    for zc, loc, temp, precip, wind, hl, reason, src in SEED_WEATHER:
        conn.execute(
            """
            INSERT INTO weather_cache
                (zone_code, location, temperature, precipitation, wind_speed, hazard_level, reasoning, source, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (zc, loc, temp, precip, wind, hl, reason, src, now),
        )


def seed_database(db_path: str | None = None, force: bool = False) -> None:
    """Seed the database idempotently (or wipe and re-seed when force=True)."""
    init_db(db_path)
    settings = get_settings()

    if not force:
        with get_connection(db_path) as conn:
            count = conn.execute("SELECT COUNT(*) FROM warehouses").fetchone()[0]
            if count > 0:
                return

    if force:
        clear_all_tables(db_path)

    now = datetime.now(timezone.utc).isoformat()
    with transaction(db_path) as conn:
        _insert_zones_and_depots(conn, now)
        _insert_fleet_hazards_weather(conn, now)

        conn.execute(
            "INSERT OR REPLACE INTO app_runtime_config (key, value) VALUES ('auto_dispatch', ?)",
            ("true" if settings.AUTO_DISPATCH else "false",),
        )
        conn.execute(
            "INSERT OR REPLACE INTO app_runtime_config (key, value) VALUES ('sim_speed', ?)",
            (str(settings.SIM_SPEED),),
        )


def reset_database(db_path: str | None = None) -> None:
    """Restore exact clean seeded state."""
    seed_database(db_path=db_path, force=True)
