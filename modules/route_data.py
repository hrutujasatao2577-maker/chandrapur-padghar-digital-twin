"""
route_data.py — Geospatial route definition for the Chandrapur–Padghar 765 kV corridor.

Waypoints follow the real geographical path:
Chandrapur → Wardha → Yavatmal → Aurangabad (Chhatrapati Sambhajinagar)
→ Nashik → Igatpuri (Western Ghats) → Padghar (Palghar district, near Mumbai)
Total corridor: ~820 km, ~2050 towers @ average 400 m span.
"""

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Major waypoints along the corridor
# Each entry: name, lat, lon, approx km from Chandrapur, elevation (m ASL)
# ---------------------------------------------------------------------------
WAYPOINTS = [
    {"name": "Chandrapur (Gron SS)",    "lat": 20.055, "lon": 79.305, "km": 0,   "elevation_m": 192},
    {"name": "Wardha",                   "lat": 20.745, "lon": 78.605, "km": 90,  "elevation_m": 270},
    {"name": "Yavatmal",                 "lat": 20.390, "lon": 78.120, "km": 160, "elevation_m": 450},
    {"name": "Hingoli",                  "lat": 19.720, "lon": 77.150, "km": 265, "elevation_m": 395},
    {"name": "Aurangabad",               "lat": 19.877, "lon": 75.340, "km": 390, "elevation_m": 513},
    {"name": "Nashik",                   "lat": 19.997, "lon": 73.790, "km": 520, "elevation_m": 565},
    {"name": "Igatpuri (Western Ghats)", "lat": 19.693, "lon": 73.560, "km": 590, "elevation_m": 780},
    {"name": "Ghoti",                    "lat": 19.703, "lon": 73.445, "km": 620, "elevation_m": 310},
    {"name": "Wada",                     "lat": 19.659, "lon": 73.188, "km": 700, "elevation_m": 52},
    {"name": "Padghar (Palghar SS)",     "lat": 19.617, "lon": 72.925, "km": 820, "elevation_m": 12},
]


def get_route_waypoints() -> list:
    """Returns the list of major waypoints along the corridor."""
    return WAYPOINTS


def _interpolate_route(n_points: int = 500) -> pd.DataFrame:
    """
    Linearly interpolates n_points along the corridor between waypoints.
    Returns DataFrame with columns: [km, lat, lon, elevation_m]
    """
    wps = WAYPOINTS
    km_vals, lat_vals, lon_vals, elev_vals = [], [], [], []

    for i in range(len(wps) - 1):
        p0, p1 = wps[i], wps[i + 1]
        steps = max(2, int((p1["km"] - p0["km"]) / (820 / n_points)))
        t = np.linspace(0, 1, steps, endpoint=False)
        km_vals.extend(p0["km"] + t * (p1["km"] - p0["km"]))
        lat_vals.extend(p0["lat"] + t * (p1["lat"] - p0["lat"]))
        lon_vals.extend(p0["lon"] + t * (p1["lon"] - p0["lon"]))
        elev_vals.extend(p0["elevation_m"] + t * (p1["elevation_m"] - p0["elevation_m"]))

    # Add final waypoint
    km_vals.append(wps[-1]["km"])
    lat_vals.append(wps[-1]["lat"])
    lon_vals.append(wps[-1]["lon"])
    elev_vals.append(wps[-1]["elevation_m"])

    return pd.DataFrame({"km": km_vals, "lat": lat_vals, "lon": lon_vals, "elevation_m": elev_vals})


def get_tower_locations(span_m: float = 400.0) -> pd.DataFrame:
    """
    Places a tower along the route every `span_m` metres.
    Returns a DataFrame with columns:
        tower_id, km, lat, lon, elevation_m, section_name
    """
    route = _interpolate_route(n_points=1000)
    total_km = route["km"].max()
    tower_km = np.arange(0, total_km, span_m / 1000.0)

    towers = []
    for tid, tkm in enumerate(tower_km):
        # Find nearest interpolated point
        idx = (route["km"] - tkm).abs().idxmin()
        row = route.iloc[idx]

        # Assign section name from nearest waypoint
        wp_kms = np.array([w["km"] for w in WAYPOINTS])
        section_idx = np.searchsorted(wp_kms, tkm, side="right") - 1
        section_idx = max(0, min(section_idx, len(WAYPOINTS) - 2))
        section = f"{WAYPOINTS[section_idx]['name']} → {WAYPOINTS[section_idx + 1]['name']}"

        towers.append({
            "tower_id": tid,
            "km": round(row["km"], 3),
            "lat": round(row["lat"], 6),
            "lon": round(row["lon"], 6),
            "elevation_m": round(row["elevation_m"], 1),
            "section": section,
        })

    return pd.DataFrame(towers)


if __name__ == "__main__":
    towers = get_tower_locations()
    print(f"Total towers: {len(towers)}")
    print(towers.head(10))
