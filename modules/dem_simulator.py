"""
dem_simulator.py — Simulated Digital Elevation Model (DEM) for the
Chandrapur–Padghar 765 kV corridor.

Provides terrain elevation as a function of distance from Chandrapur.
Profile mimics real topography:
  0–160 km   : Vidarbha plateau (gentle undulation, 200–450 m)
  160–390 km : Deccan plateau (450–520 m, relatively flat)
  390–520 km : Gradual ascent toward Nashik (520–570 m)
  520–590 km : Steep Western Ghats rise (570–780 m)
  590–640 km : Ghats descent (780→300 m) — most critical section
  640–820 km : Coastal plain, approaching Mumbai (300→12 m)
"""

import numpy as np
import pandas as pd


# Piecewise profile: list of (km_start, km_end, elev_start, elev_end)
_SEGMENTS = [
    (0,   90,  192, 270),    # Chandrapur → Wardha
    (90,  160, 270, 450),    # Wardha → Yavatmal
    (160, 265, 450, 395),    # Yavatmal → Hingoli (slight dip)
    (265, 390, 395, 513),    # Hingoli → Aurangabad
    (390, 520, 513, 565),    # Aurangabad → Nashik
    (520, 590, 565, 780),    # Nashik → Igatpuri (steep ascent)
    (590, 640, 780, 310),    # Igatpuri → Ghoti (steep descent)
    (640, 700, 310, 52),     # Ghoti → Wada
    (700, 820, 52,  12),     # Wada → Padghar
]


def get_elevation_at_km(km: float) -> float:
    """
    Returns the terrain elevation in metres ASL at `km` from Chandrapur.
    Uses piecewise linear interpolation with a small random noise overlay
    to simulate realistic terrain variation.
    """
    km = float(np.clip(km, 0, 820))
    for (k0, k1, e0, e1) in _SEGMENTS:
        if k0 <= km <= k1:
            t = (km - k0) / (k1 - k0) if k1 > k0 else 0
            base = e0 + t * (e1 - e0)
            # Add terrain roughness (deterministic via sin, not random, for reproducibility)
            roughness = 8 * np.sin(km * 0.5) + 4 * np.sin(km * 1.3)
            return round(max(0.0, base + roughness), 1)
    return 12.0  # default (coastal)


def get_elevation_profile(resolution_km: float = 5.0) -> pd.DataFrame:
    """
    Returns a DataFrame of terrain elevation along the corridor.

    Args:
        resolution_km: Sampling interval in km.

    Returns:
        DataFrame with columns [km, elevation_m, zone]
    """
    km_points = np.arange(0, 820.1, resolution_km)
    elevations = [get_elevation_at_km(k) for k in km_points]

    def _zone(km):
        if km < 160:   return "Vidarbha Plateau"
        if km < 390:   return "Deccan Plateau"
        if km < 520:   return "Nashik Plateau"
        if km < 640:   return "Western Ghats"
        return "Konkan Coast"

    return pd.DataFrame({
        "km": km_points,
        "elevation_m": elevations,
        "zone": [_zone(k) for k in km_points],
    })


def get_critical_spans(clearance_limit_m: float = 10.0,
                       tower_height_m: float = 40.0,
                       max_sag_m: float = 8.0) -> pd.DataFrame:
    """
    Identifies terrain sections where ground clearance may be marginal.
    A span is flagged if the terrain rises such that:
        tower_base_elevation + tower_height - max_sag - clearance_limit < terrain_elevation

    Returns: DataFrame of flagged km positions.
    """
    profile = get_elevation_profile(resolution_km=1.0)
    # Effective wire height above sea level (simplified: assume tower sits on terrain)
    profile["wire_asl_m"] = profile["elevation_m"] + tower_height_m - max_sag_m
    # Ground at same point = elevation_m
    profile["clearance_m"] = profile["wire_asl_m"] - profile["elevation_m"] - max_sag_m
    profile["critical"] = profile["clearance_m"] < clearance_limit_m
    return profile[profile["critical"]][["km", "elevation_m", "clearance_m", "zone"]]


if __name__ == "__main__":
    profile = get_elevation_profile(10.0)
    print(profile)
    print(f"\nMax elevation: {profile['elevation_m'].max()} m at km {profile.loc[profile['elevation_m'].idxmax(), 'km']}")
    crits = get_critical_spans()
    print(f"\nCritical clearance spans: {len(crits)}")
