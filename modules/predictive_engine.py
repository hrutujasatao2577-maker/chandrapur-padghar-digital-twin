"""
predictive_engine.py — Analytics engine for the Chandrapur–Padghar 765 kV digital twin.

Provides:
  - Physics-based DLR computation (IEEE 738 heat-balance approximation)
  - Sag risk scoring with wind and solar inputs
  - Phase imbalance anomaly detection
  - Fleet-level maintenance alert generation
"""

import math
import random
import numpy as np
import pandas as pd


class PredictiveEngine:
    """
    The analytic 'brain' of the Digital Twin.
    Ingests sensor data and produces risk scores, DLR forecasts, and alerts.
    """

    # Conductor properties — ACSR Moose 900 mm² (twin bundle, 765 kV)
    MAX_CONDUCTOR_TEMP = 75.0   # °C design limit
    RATED_CURRENT_A    = 2400   # A per phase
    CONDUCTOR_DIAMETER = 0.031  # m
    RESISTANCE_OHM_KM  = 0.028  # Ω/km at 20 °C

    # IER 765 kV minimum ground clearance
    IER_CLEARANCE_M = 10.0

    # ------------------------------------------------------------------
    # Sag risk
    # ------------------------------------------------------------------

    def compute_sag_risk(self, conductor_temp: float,
                          ambient_temp: float = 32.0,
                          wind_speed_ms: float = 3.5,
                          solar_rad_wm2: float = 600.0) -> float:
        """
        Computes 0–100 sag risk score based on the thermal state of the conductor.

        Heat inputs:  Joule heating (I²R), solar absorption
        Heat outputs: Convective cooling (wind)

        Higher temp + lower wind → higher sag → higher risk score.
        """
        thermal_excess = max(0, conductor_temp - ambient_temp)

        # Wind convective cooling reduces effective risk
        cooling_factor = 1.0 + (wind_speed_ms / 10.0) * 1.5

        # Solar heating amplifier (hot + sunny = more risk)
        solar_factor = 1.0 + (solar_rad_wm2 / 1000.0) * 0.3

        raw_risk = (thermal_excess * solar_factor) / (cooling_factor * 6.0)
        return round(max(0.0, min(100.0, raw_risk * 10)), 1)

    # ------------------------------------------------------------------
    # DLR computation (IEEE 738 approximation)
    # ------------------------------------------------------------------

    def compute_dlr(self, ambient_temp: float = 34.0,
                    wind_speed_ms: float = 3.5,
                    solar_rad_wm2: float = 600.0,
                    max_conductor_temp: float = 75.0,
                    rated_power_mw: float = 2000.0) -> float:
        """
        Computes Dynamic Line Rating in MW using a simplified IEEE 738 heat balance.

        DLR increases when:
          - Ambient temperature is low (more cooling headroom)
          - Wind speed is high (convective cooling)
          - Solar radiation is low

        Args:
            ambient_temp:       Ambient air temperature (°C)
            wind_speed_ms:      Wind speed (m/s)
            solar_rad_wm2:      Solar irradiance (W/m²)
            max_conductor_temp: Design max conductor temp (°C)
            rated_power_mw:     Static rating at standard conditions (MW)

        Returns:
            Dynamic ampacity capacity in MW.
        """
        T_amb    = ambient_temp
        T_max    = max_conductor_temp
        T_std    = 34.0    # standard ambient for static rating
        V_std    = 0.6     # m/s standard wind for static rating

        # Thermal headroom ratio
        headroom_ratio = (T_max - T_amb) / max(1.0, T_max - T_std)

        # Wind cooling bonus (above standard condition)
        wind_factor = math.sqrt(max(V_std, wind_speed_ms) / V_std)

        # Solar penalty (extra heat source)
        solar_penalty = 1.0 - (solar_rad_wm2 - 600) / 5000.0
        solar_penalty = max(0.85, min(1.05, solar_penalty))

        dlr = rated_power_mw * headroom_ratio * wind_factor * solar_penalty
        return round(max(0, min(rated_power_mw * 1.4, dlr)), 1)

    # ------------------------------------------------------------------
    # Phase imbalance detection
    # ------------------------------------------------------------------

    def detect_phase_anomaly(self, current_r: float,
                              current_y: float,
                              current_b: float,
                              threshold_pct: float = 10.0) -> dict:
        """
        Detects current imbalance between the three phases.

        An imbalance > threshold_pct is flagged as anomalous —
        can indicate a fault, measurement error, or unbalanced load.

        Returns:
            dict with 'imbalance_pct', 'severity', and 'message'.
        """
        values   = [current_r, current_y, current_b]
        avg      = sum(values) / 3.0
        max_dev  = max(abs(v - avg) for v in values)
        imbalance_pct = (max_dev / avg * 100) if avg > 0 else 0.0

        if imbalance_pct > 20:
            severity = "CRITICAL"
            msg = f"Severe phase imbalance {imbalance_pct:.1f}% — check for fault or meter error"
        elif imbalance_pct > threshold_pct:
            severity = "WARNING"
            msg = f"Moderate imbalance {imbalance_pct:.1f}% — monitor closely"
        else:
            severity = "OK"
            msg = f"Phase balance within limits ({imbalance_pct:.1f}%)"

        return {
            "imbalance_pct": round(imbalance_pct, 2),
            "severity":      severity,
            "message":       msg,
        }

    # ------------------------------------------------------------------
    # Maintenance alert generation
    # ------------------------------------------------------------------

    def maintenance_alerts(self, fleet_df: pd.DataFrame) -> list:
        """
        Scans a fleet snapshot DataFrame (from TowerModel.simulate_fleet_snapshot)
        and returns a list of alert dicts.

        Each alert: {'tower_id', 'km', 'section', 'severity', 'category', 'detail'}
        """
        alerts = []

        for _, row in fleet_df.iterrows():
            tid     = row["tower_id"]
            km      = row["km"]
            section = row.get("section", "—")

            # Tilt alert
            if row["tilt_deg"] > 3.0:
                alerts.append({"tower_id": tid, "km": km, "section": section,
                                "severity": "CRITICAL", "category": "Structural",
                                "detail": f"Tilt {row['tilt_deg']}° > 3° limit — inspect foundation"})
            elif row["tilt_deg"] > 2.0:
                alerts.append({"tower_id": tid, "km": km, "section": section,
                                "severity": "WARNING", "category": "Structural",
                                "detail": f"Tilt {row['tilt_deg']}° approaching limit"})

            # Vibration alert
            if row["vibration_mmps"] > 8.0:
                alerts.append({"tower_id": tid, "km": km, "section": section,
                                "severity": "CRITICAL", "category": "Vibration",
                                "detail": f"Aeolian vibration {row['vibration_mmps']} mm/s — check Stockbridge dampers"})
            elif row["vibration_mmps"] > 5.0:
                alerts.append({"tower_id": tid, "km": km, "section": section,
                                "severity": "WARNING", "category": "Vibration",
                                "detail": f"Elevated vibration {row['vibration_mmps']} mm/s"})

            # Thermal alert
            if row["max_temp_c"] > 70:
                alerts.append({"tower_id": tid, "km": km, "section": section,
                                "severity": "CRITICAL", "category": "Thermal",
                                "detail": f"Conductor temp {row['max_temp_c']}°C near 75°C design limit"})
            elif row["max_temp_c"] > 60:
                alerts.append({"tower_id": tid, "km": km, "section": section,
                                "severity": "WARNING", "category": "Thermal",
                                "detail": f"Elevated conductor temp {row['max_temp_c']}°C"})

            # Clearance alert
            if row["ground_clearance_m"] < self.IER_CLEARANCE_M:
                alerts.append({"tower_id": tid, "km": km, "section": section,
                                "severity": "CRITICAL", "category": "Clearance",
                                "detail": f"Ground clearance {row['ground_clearance_m']} m < IER 10 m"})

        # Sort: CRITICAL first, then WARNING
        sev_order = {"CRITICAL": 0, "WARNING": 1}
        alerts.sort(key=lambda a: sev_order.get(a["severity"], 2))
        return alerts

    # ------------------------------------------------------------------
    # Carbon offset (retained from previous version)
    # ------------------------------------------------------------------

    def estimate_carbon_offset(self, actual_load: float, dlr: float) -> float:
        """Estimates CO₂ savings if DLR allows routing more renewable energy."""
        surplus = dlr - actual_load
        return round(max(0, surplus * 0.45), 1)   # kg CO₂ per MWh displaced


if __name__ == "__main__":
    engine = PredictiveEngine()

    # Sag risk at high temp, low wind
    print(f"Sag Risk (72°C, 1 m/s wind): {engine.compute_sag_risk(72, wind_speed_ms=1):.1f}%")

    # DLR in favourable conditions
    dlr = engine.compute_dlr(ambient_temp=28, wind_speed_ms=8, solar_rad_wm2=300)
    print(f"DLR (28°C, 8 m/s, 300 W/m²): {dlr} MW")

    # Phase imbalance
    anomaly = engine.detect_phase_anomaly(2100, 2090, 1850)
    print(f"Phase anomaly: {anomaly}")
