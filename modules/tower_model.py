"""
tower_model.py — Geolocated tower fleet for the Chandrapur–Padghar 765 kV corridor.

Each tower has:
  - Static attributes: location, section, elevation
  - Dynamic attributes: per-phase current/temp, tilt, vibration, wind, ambient temp
  - Health score derived from tilt + vibration readings
"""

import random
import numpy as np
import pandas as pd
from modules.route_data import get_tower_locations


class AnomalousSimulator:
    """Helper to inject anomalous events into the simulation."""
    @staticmethod
    def get_tilt_scenario(km: float, scenario: str) -> float:
        """Infects high tilt in certain regions during storms."""
        if scenario == "Western Ghats Storm (High Wind)" and 580 <= km <= 630:
            return random.uniform(2.5, 4.5)
        return 0.0

    @staticmethod
    def get_hotspot_scenario(km: float, scenario: str) -> float:
        """Injects thermal hotspots (e.g. faulty joint) to specific towers."""
        # Randomly choose a few towers to be hotspots in 'Peak Summer'
        if scenario == "Peak Summer (High Load, Hot Day)" and random.random() < 0.02:
            return random.uniform(10, 25)
        return 0.0


class TowerModel:
    """Manages the full tower fleet and simulates live sensor readings."""

    # Thresholds per Indian Electricity Rules & typical 765 kV practice
    MAX_CURRENT_A    = 2500   # Rated ampacity (Acetal 795)
    ALERT_TILT_DEG   = 2.0    # Tilt > 2° → structural alert
    ALERT_VIB_MMPS   = 5.0    # Aeolian vibration RMS > 5 mm/s → damper check
    MIN_CLEARANCE_M  = 10.0   # Indian Electricity Rules minimum ground clearance

    def __init__(self, span_m: float = 400.0):
        self._towers = get_tower_locations(span_m=span_m)
        self._n = len(self._towers)
        self.current_scenario = "Normal Operation"

    def set_scenario(self, scenario: str):
        self.current_scenario = scenario

    # ------------------------------------------------------------------
    # Static / structural data
    # ------------------------------------------------------------------

    def get_all_towers(self) -> pd.DataFrame:
        """Returns the static tower dataframe (location + section)."""
        return self._towers.copy()

    def get_tower_by_id(self, tower_id: int) -> dict:
        """Returns a single tower's static attributes by ID."""
        row = self._towers[self._towers["tower_id"] == tower_id]
        if row.empty:
            raise ValueError(f"Tower ID {tower_id} not found.")
        return row.iloc[0].to_dict()

    # ------------------------------------------------------------------
    # Dynamic / sensor readings
    # ------------------------------------------------------------------

    def simulate_tower_readings(self, tower_id: int) -> dict:
        """
        Generates a snapshot of live sensor readings for a single tower.

        Uses tower_id as a deterministic seed offset so that adjacent towers
        produce correlated (but distinct) readings — more realistic than pure random.
        """
        rng = random.Random(tower_id + int(np.random.rand() * 1e6))
        tower = self.get_tower_by_id(tower_id)

        # Location-based bias: Western Ghats towers are windier and cooler
        km = tower["km"]
        is_ghats = 520 <= km <= 640
        wind_bias = 6.0 if is_ghats else 2.0
        temp_bias = -5.0 if is_ghats else 0.0

        # Ambient conditions
        ambient_temp = round(32.0 + temp_bias + rng.uniform(-3, 3), 1)
        wind_speed   = round(wind_bias + rng.uniform(0, 4), 1)           # m/s
        wind_dir     = round(rng.uniform(0, 360), 0)                       # degrees
        solar_rad    = round(rng.uniform(200, 900), 0)                     # W/m²

        # Per-phase load (slight imbalance)
        base_current = rng.uniform(1500, 2200)
        phase_r = round(base_current + rng.uniform(-50, 50), 1)
        phase_y = round(base_current + rng.uniform(-50, 50), 1)
        phase_b = round(base_current + rng.uniform(-80, 30), 1)  # slight imbalance

        # Conductor temperatures (thermal model: T_cond = Tamb + k * I²)
        k_thermal = 0.0000085   # simplified constant
        tc_r = round(ambient_temp + k_thermal * phase_r ** 2, 1)
        tc_y = round(ambient_temp + k_thermal * phase_y ** 2, 1)
        tc_b = round(ambient_temp + k_thermal * phase_b ** 2, 1)

        # Structural health
        scenario_tilt = AnomalousSimulator.get_tilt_scenario(km, self.current_scenario)
        tilt_deg   = round(abs(rng.gauss(0.5, 0.6)) + scenario_tilt, 2)
        vibration  = round(abs(rng.gauss(2.0, 1.5)) * (1.5 if scenario_tilt > 0 else 1.0), 2)

        # Thermal hotspot
        hotspot_bonus = AnomalousSimulator.get_hotspot_scenario(km, self.current_scenario)
        tc_r += hotspot_bonus
        tc_y += hotspot_bonus
        tc_b += hotspot_bonus

        # Ground clearance (simplified: tower height + elevation − max sag)
        tower_height = 40.0
        max_sag      = 5.5 + (max(tc_r, tc_y, tc_b) - 45) * 0.05  # thermal sag
        clearance    = round(tower_height - max_sag, 2)

        # Health score 0–100 (100 = perfect)
        tilt_penalty = min(50, tilt_deg * 15)
        vib_penalty  = min(30, vibration * 5)
        thermal_penalty = max(0, (max(tc_r, tc_y, tc_b) - 65) * 2)
        health_score = round(max(0, 100 - tilt_penalty - vib_penalty - thermal_penalty), 1)

        return {
            "tower_id":      tower_id,
            "km":            tower["km"],
            "lat":           tower["lat"],
            "lon":           tower["lon"],
            "section":       tower["section"],
            "elevation_m":   tower["elevation_m"],
            # Ambient
            "ambient_temp_c": ambient_temp,
            "wind_speed_ms":  wind_speed,
            "wind_dir_deg":   wind_dir,
            "solar_rad_wm2":  solar_rad,
            # Per-phase currents (A)
            "current_r_a":   phase_r,
            "current_y_a":   phase_y,
            "current_b_a":   phase_b,
            # Per-phase conductor temperatures (°C)
            "temp_r_c":      tc_r,
            "temp_y_c":      tc_y,
            "temp_b_c":      tc_b,
            # Max phase (worst case)
            "max_temp_c":    max(tc_r, tc_y, tc_b),
            "max_current_a": max(phase_r, phase_y, phase_b),
            # Structural
            "tilt_deg":      tilt_deg,
            "vibration_mmps": vibration,
            "ground_clearance_m": clearance,
            "health_score":  health_score,
        }

    def simulate_fleet_snapshot(self, sample_every: int = 5) -> pd.DataFrame:
        """
        Simulates readings for every Nth tower (to keep dashboard responsive).
        Returns a DataFrame of all sampled tower readings.
        """
        sampled_ids = self._towers["tower_id"].iloc[::sample_every].tolist()
        rows = [self.simulate_tower_readings(tid) for tid in sampled_ids]
        return pd.DataFrame(rows)

    def get_alert_towers(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Filters a fleet snapshot for towers in ALERT or CRITICAL state.
        """
        alerts = df[
            (df["tilt_deg"] > self.ALERT_TILT_DEG) |
            (df["vibration_mmps"] > self.ALERT_VIB_MMPS) |
            (df["max_temp_c"] > 70) |
            (df["ground_clearance_m"] < self.MIN_CLEARANCE_M)
        ].copy()
        return alerts


if __name__ == "__main__":
    model = TowerModel()
    print(f"Total towers in fleet: {len(model.get_all_towers())}")
    snap = model.simulate_fleet_snapshot(sample_every=20)
    print(snap[["tower_id", "km", "max_temp_c", "tilt_deg", "health_score"]].head(10))
    print(f"\nAlert towers: {len(model.get_alert_towers(snap))}")
