"""
lidar_processor.py — Enhanced catenary modelling for the Chandrapur–Padghar 765 kV corridor.

Improvements over previous version:
  - Thermal expansion modelling (ACSR conductor elongation with temperature)
  - Non-level span support (different tower elevation at each end)
  - Indian Electricity Rules ground clearance check (min 10 m for 765 kV)
  - Per-phase vertical offset for a realistic 3-phase profile view
"""

import numpy as np


# ACSR Moose conductor properties (common on 765 kV lines in India)
ACSR_ALPHA        = 19.3e-6   # thermal expansion coefficient (1/°C)
ACSR_RATED_TEMP   = 75.0      # °C max design temperature
ACSR_UNIT_WEIGHT  = 19.65     # N/m (approx. for ACSR Moose 900 mm²)
EDS_SAG_COEFF_BASE= 5.5       # baseline mid-span sag (m) at 20 °C, 400 m span

# Indian Electricity Rules 1956 – Schedule V: minimum ground clearance 765 kV EHV
IER_MIN_CLEARANCE_M = 10.0


class LiDARProcessor:
    """
    Processes simulated LiDAR data and thermal models for the transmission line.
    Outputs 3D catenary wire profiles accounting for temperature, wind, and terrain.
    """

    # ------------------------------------------------------------------
    # Core catenary computation
    # ------------------------------------------------------------------

    def _sag_at_temp(self, span_m: float, conductor_temp: float,
                     wind_speed_ms: float = 5.0) -> float:
        """
        Estimates mid-span sag using a simplified thermal model.

        Sag increases with conductor temperature (thermal expansion) and
        decreases slightly with higher wind speed (cooling effect).

        Args:
            span_m:         Span length in metres.
            conductor_temp: Current conductor temperature (°C).
            wind_speed_ms:  Wind speed in m/s.

        Returns:
            Mid-span sag in metres.
        """
        # Normalise to 400 m reference span (sag scales as L²)
        span_factor = (span_m / 400.0) ** 2

        # Thermal expansion factor vs 20 °C baseline
        delta_t = max(0, conductor_temp - 20.0)
        thermal_sag_inc = EDS_SAG_COEFF_BASE * (1 + ACSR_ALPHA * delta_t * 30)

        # Wind cooling reduces conductor temp effectively; reduce sag slightly
        wind_cooling = min(1.0, wind_speed_ms / 20.0) * 0.4
        effective_sag = thermal_sag_inc * (1 - wind_cooling * 0.1)

        return round(effective_sag * span_factor, 3)

    def fit_catenary(self, span_length: float,
                     conductor_temp: float = 45.0,
                     wind_speed_ms: float = 5.0,
                     tower_height_start: float = 40.0,
                     tower_height_end: float = 40.0,
                     terrain_elev_start: float = 0.0,
                     terrain_elev_end: float = 0.0) -> dict:
        """
        Computes 3-phase catenary wire profile for a single span.

        Args:
            span_length:        Horizontal span in metres.
            conductor_temp:     Worst-phase conductor temperature (°C).
            wind_speed_ms:      Wind speed at span (m/s).
            tower_height_start: Tower height at start (m).
            tower_height_end:   Tower height at end (m) — for non-level spans.
            terrain_elev_start: Ground elevation at span start (m ASL).
            terrain_elev_end:   Ground elevation at span end (m ASL).

        Returns:
            Dict mapping phase name → (x_array, z_array) in metres above ground.
        """
        x = np.linspace(0, span_length, 150)
        sag = self._sag_at_temp(span_length, conductor_temp, wind_speed_ms)

        # Catenary parameter
        k = (4 * sag) / (span_length ** 2)

        # Suspension heights at each tower attachment point (absolute)
        h_start = terrain_elev_start + tower_height_start
        h_end   = terrain_elev_end + tower_height_end

        # Non-level catenary: linear tilt + parabolic sag
        tilt_z = h_start + (h_end - h_start) * (x / span_length)
        parabolic_sag = k * x * (span_length - x)
        base_wire_asl = tilt_z - parabolic_sag

        # Ground profile (linearly interpolated)
        ground_asl = terrain_elev_start + (terrain_elev_end - terrain_elev_start) * (x / span_length)

        # Height above local ground
        base_z_agl = base_wire_asl - ground_asl

        # Per-phase vertical and horizontal offsets (cross-arm separation ~6 m)
        phase_offsets = {
            "Phase R": +1.5,
            "Phase Y":  0.0,
            "Phase B": -1.5,
        }

        phases = {}
        for name, v_offset in phase_offsets.items():
            phases[name] = (x.copy(), base_z_agl + v_offset)

        return phases

    def fit_catenary_simple(self, span_length: float) -> dict:
        """Backward-compatible wrapper for simple catenary (no thermal args)."""
        return self.fit_catenary(span_length)

    # ------------------------------------------------------------------
    # Clearance checking
    # ------------------------------------------------------------------

    def ground_clearance(self, wire_height_agl: float,
                         terrain_rise: float = 0.0) -> tuple:
        """
        Computes effective ground clearance and safety status.

        Args:
            wire_height_agl: Wire height above local ground (m).
            terrain_rise:    Additional terrain rise within span (m).

        Returns:
            (clearance_m, status_string)
        """
        effective_clearance = wire_height_agl - terrain_rise
        if effective_clearance < IER_MIN_CLEARANCE_M:
            status = f"⛔ CRITICAL: {effective_clearance:.1f} m < {IER_MIN_CLEARANCE_M} m IER limit"
        elif effective_clearance < IER_MIN_CLEARANCE_M + 2:
            status = f"⚠️ WARNING: {effective_clearance:.1f} m (marginal clearance)"
        else:
            status = f"✅ OK: {effective_clearance:.1f} m clearance"
        return round(effective_clearance, 2), status

    def detect_encroachment(self, tree_height: float, wire_height: float) -> tuple:
        """
        Calculates clearance between vegetation and power lines.
        Returns (clearance_m, status).
        """
        clearance = wire_height - tree_height
        status = "⛔ CRITICAL: Vegetation Danger" if clearance < 4.0 else "✅ CLEAR: Safe Clearance"
        return round(clearance, 2), status


if __name__ == "__main__":
    lp = LiDARProcessor()

    # Level span at nominal conditions
    phases = lp.fit_catenary(400, conductor_temp=45, wind_speed_ms=5)
    for name, (x, z) in phases.items():
        print(f"{name}: min height above ground = {z.min():.2f} m, sag = {40 - z.min():.2f} m")

    # High-temp scenario (Western Ghats, hot day, low wind)
    phases_hot = lp.fit_catenary(400, conductor_temp=72, wind_speed_ms=1,
                                  terrain_elev_start=565, terrain_elev_end=780)
    sag_vals = [z.min() for _, (_, z) in phases_hot.items()]
    print(f"\nHigh-temp Western Ghats scenario — min clearance: {min(sag_vals):.2f} m")
    print(lp.ground_clearance(min(sag_vals)))
