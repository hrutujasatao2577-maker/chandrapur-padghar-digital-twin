"""
iot_listener.py — Enhanced IoT sensor simulation for the Chandrapur–Padghar 765 kV corridor.

Simulates a realistic SCADA / PMU data stream including:
  - Per-phase current and conductor temperature
  - Micro-climate: ambient temp, wind speed/direction, solar radiation
  - Grid: frequency, voltage, load MW
  - 24-hour historical trend generation for DLR, load, and temperature
"""

import random
import math
import time
import numpy as np
import pandas as pd


class GridSensorSimulator:
    """
    Simulates the live IoT / SCADA sensor feed for the Chandrapur–Mumbai corridor.
    All numerical outputs are calibrated for the real 765 kV Chandrapur–Padghar link.
    """

    # Conductor ratings (ACSR Moose 900 mm², twin bundle per phase)
    RATED_CURRENT_A  = 2400    # A per phase (continuous @ 75 °C)
    LINE_VOLTAGE_KV  = 765     # kV
    RATED_POWER_MW   = 2000    # MW (approx. 765 kV × rated current × √3)
    BASE_LOAD_MW     = 1600    # MW typical dispatch

    def __init__(self):
        self._rng = random.Random()

    # ------------------------------------------------------------------
    # Live snapshot
    # ------------------------------------------------------------------

    def get_real_time_metrics(self) -> dict:
        """
        Returns a comprehensive live sensor snapshot.
        Simulates realistic correlation: high load → high conductor temp → more sag.
        """
        load = self.BASE_LOAD_MW + self._rng.uniform(-120, 180)

        # Ambient micro-climate (midday summer baseline)
        ambient_temp   = round(34.0 + self._rng.uniform(-4, 6), 1)   # °C
        wind_speed     = round(3.5 + self._rng.uniform(-1.5, 5.5), 1) # m/s
        wind_direction = round(self._rng.uniform(0, 360), 0)           # °
        solar_rad      = round(self._rng.uniform(400, 950), 0)         # W/m²

        # Per-phase currents (slight imbalance)
        base_I = (load * 1e6) / (math.sqrt(3) * self.LINE_VOLTAGE_KV * 1e3)
        phase_r = round(base_I + self._rng.uniform(-15, 15), 1)
        phase_y = round(base_I + self._rng.uniform(-15, 15), 1)
        phase_b = round(base_I + self._rng.uniform(-25, 10), 1)  # slight imbalance

        # Conductor temperatures (simplified heat-balance)
        k = 8.5e-6   # simplified thermal constant
        tc_r = round(ambient_temp + k * phase_r ** 2 + self._rng.uniform(-1, 1), 1)
        tc_y = round(ambient_temp + k * phase_y ** 2 + self._rng.uniform(-1, 1), 1)
        tc_b = round(ambient_temp + k * phase_b ** 2 + self._rng.uniform(-1, 1), 1)

        # Grid electrical
        frequency_hz = round(50.0 + self._rng.uniform(-0.05, 0.05), 3)
        voltage_kv   = round(self.LINE_VOLTAGE_KV + self._rng.uniform(-15, 10), 1)

        return {
            # Grid
            "load_mw":         round(load, 1),
            "frequency_hz":    frequency_hz,
            "voltage_kv":      voltage_kv,
            # Micro-climate
            "ambient_temp_c":  ambient_temp,
            "wind_speed_ms":   wind_speed,
            "wind_dir_deg":    wind_direction,
            "solar_rad_wm2":   solar_rad,
            # Per-phase currents (A)
            "current_r_a":     phase_r,
            "current_y_a":     phase_y,
            "current_b_a":     phase_b,
            # Per-phase conductor temps (°C)
            "temp_r_c":        tc_r,
            "temp_y_c":        tc_y,
            "temp_b_c":        tc_b,
            # Worst-case (summary)
            "conductor_temp":  max(tc_r, tc_y, tc_b),
            "max_current_a":   max(phase_r, phase_y, phase_b),
        }

    # ------------------------------------------------------------------
    # DLR prediction
    # ------------------------------------------------------------------

    def predict_dlr(self, conductor_temp: float,
                    ambient_temp: float = 34.0,
                    wind_speed_ms: float = 3.5) -> float:
        """
        Dynamic Line Rating using a simplified IEEE 738 heat-balance:
        Available capacity scales with remaining thermal headroom,
        adjusted for wind cooling (higher wind → more capacity).

        Args:
            conductor_temp: Current worst-phase conductor temperature (°C).
            ambient_temp:   Ambient temperature (°C).
            wind_speed_ms:  Wind speed (m/s) — better cooling → higher DLR.

        Returns:
            DLR in MW.
        """
        max_temp   = 75.0   # °C design limit
        headroom   = max_temp - conductor_temp
        wind_bonus = min(1.3, 1.0 + (wind_speed_ms - 3.5) * 0.02)
        base_factor = max(0.4, min(1.35, headroom / (max_temp - ambient_temp)))
        return round(self.RATED_POWER_MW * base_factor * wind_bonus, 1)

    # ------------------------------------------------------------------
    # 24-hour historical trend
    # ------------------------------------------------------------------

    def get_24h_trend(self) -> pd.DataFrame:
        """
        Generates a realistic 24-hour historical trend for key line parameters.

        Models a typical Maharashtra summer day:
          - Load: morning and evening peaks
          - Ambient temp: sinusoidal with peak at 14:00
          - Wind: higher during daytime
          - DLR: inverse of conductor temp

        Returns:
            DataFrame with columns: [hour, load_mw, ambient_temp_c,
                                      conductor_temp_c, wind_speed_ms,
                                      dlr_mw, solar_rad_wm2]
        """
        hours = list(range(24))
        rows  = []

        for h in hours:
            # Load profile: morning ramp 6-9, peak 18-21, trough 2-5
            if 6 <= h <= 9:
                load = 1400 + (h - 6) * 80
            elif 9 <= h <= 17:
                load = 1600 + 30 * math.sin(math.pi * (h - 9) / 8)
            elif 17 <= h <= 21:
                load = 1750 + (h - 17) * 40
            elif h >= 21:
                load = 1900 - (h - 21) * 100
            else:
                load = 1150 + h * 20   # off-peak night

            load += random.uniform(-20, 20)

            # Ambient temp (sinusoidal, peak 14:00)
            ambient = 26 + 10 * math.sin(math.pi * (h - 5) / 14) + random.uniform(-1, 1)
            ambient = max(20, ambient)

            # Wind (higher daytime convection)
            wind = 2.0 + 4 * abs(math.sin(math.pi * h / 12)) + random.uniform(-0.5, 1.0)

            # Solar radiation
            if 6 <= h <= 18:
                solar = 900 * math.sin(math.pi * (h - 6) / 12) + random.uniform(-50, 50)
            else:
                solar = 0.0

            # Conductor temp tracks load with thermal lag
            base_I  = (load * 1e6) / (math.sqrt(3) * 765e3)
            tc      = ambient + 8.5e-6 * base_I ** 2 + random.uniform(-1, 1)

            dlr = self.predict_dlr(tc, ambient, wind)

            rows.append({
                "hour":             h,
                "load_mw":          round(load, 1),
                "ambient_temp_c":   round(ambient, 1),
                "conductor_temp_c": round(tc, 1),
                "wind_speed_ms":    round(wind, 1),
                "dlr_mw":           round(dlr, 1),
                "solar_rad_wm2":    round(max(0, solar), 0),
            })

        return pd.DataFrame(rows)


if __name__ == "__main__":
    sim = GridSensorSimulator()
    m = sim.get_real_time_metrics()
    print("Live metrics:")
    for k, v in m.items():
        print(f"  {k}: {v}")
    print(f"\nDLR: {sim.predict_dlr(m['conductor_temp'], m['ambient_temp_c'], m['wind_speed_ms'])} MW")
    trend = sim.get_24h_trend()
    print("\n24h trend sample:")
    print(trend[["hour", "load_mw", "conductor_temp_c", "dlr_mw"]].to_string(index=False))
