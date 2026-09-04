"""
acoustic_physics.py
-------------------
Physics-based ballistic acoustic propagation model for small arms fire.
Simulates:
1. Supersonic Mach ballistic shockwave (Whitham N-wave profile, Mach cone geometry).
2. Spherical muzzle blast acoustic wave (Friedlander waveform profile).
3. Environmental speed of sound with temperature, atmospheric pressure, and humidity.
4. Ray-tracing from 3D shooter position and bullet trajectory to multi-channel sensor coordinates.
5. Multichannel synthetic waveform generation with realistic battlefield SNR.
"""

import numpy as np
from dataclasses import dataclass
from typing import Tuple, List, Dict, Optional

@dataclass
class EnvironmentalConditions:
    """Atmospheric conditions affecting sound propagation."""
    temperature_c: float = 25.0       # Ambient temperature in Celsius
    pressure_kpa: float = 101.325      # Atmospheric pressure in kPa
    relative_humidity: float = 50.0    # Relative humidity (0 - 100%)

    @property
    def speed_of_sound(self) -> float:
        """
        Speed of sound in dry/humid air (m/s) as a function of temperature:
        c = 331.3 * sqrt(1 + T / 273.15) with humidity adjustment.
        """
        # Base dry air formula
        c_dry = 331.3 * np.sqrt(1.0 + (self.temperature_c / 273.15))
        # Approximate water vapor partial pressure adjustment
        h_factor = 1.0 + (0.0016 * (self.relative_humidity / 100.0))
        return float(c_dry * h_factor)


@dataclass
class BulletProfile:
    """Ballistic ammunition properties."""
    name: str
    caliber_mm: float
    bullet_length_mm: float
    muzzle_velocity_mps: float         # Initial velocity (m/s)
    ballistic_coeff: float             # Drag slowdown coefficient (1/m)
    typical_n_wave_duration_us: float  # Typical N-wave period in microseconds


# Standard Military Cartridges
CALIBER_PROFILES: Dict[str, BulletProfile] = {
    "7.62x39mm_AK47": BulletProfile(
        name="7.62x39mm (AK-47 / Soviet Standard)",
        caliber_mm=7.62,
        bullet_length_mm=26.0,
        muzzle_velocity_mps=715.0,
        ballistic_coeff=0.00045,
        typical_n_wave_duration_us=180.0
    ),
    "5.56x45mm_NATO": BulletProfile(
        name="5.56x45mm NATO (M4 / INSAS / AR-15)",
        caliber_mm=5.56,
        bullet_length_mm=23.0,
        muzzle_velocity_mps=910.0,
        ballistic_coeff=0.00040,
        typical_n_wave_duration_us=130.0
    ),
    "7.62x51mm_NATO": BulletProfile(
        name="7.62x51mm NATO (M24 / SVD / Sniper)",
        caliber_mm=7.62,
        bullet_length_mm=29.0,
        muzzle_velocity_mps=850.0,
        ballistic_coeff=0.00035,
        typical_n_wave_duration_us=210.0
    ),
    "12.7x99mm_50BMG": BulletProfile(
        name="12.7x99mm .50 BMG (Heavy Anti-Material)",
        caliber_mm=12.7,
        bullet_length_mm=58.0,
        muzzle_velocity_mps=890.0,
        ballistic_coeff=0.00028,
        typical_n_wave_duration_us=350.0
    )
}


class BallisticAcousticSimulator:
    """
    Simulates high-fidelity acoustic signatures from supersonic small arms fire
    at arbitrary 3D microphone array coordinates.
    """

    def __init__(self, env: Optional[EnvironmentalConditions] = None, sample_rate: int = 192000):
        self.env = env or EnvironmentalConditions()
        self.c = self.env.speed_of_sound
        self.fs = sample_rate

    def calculate_shot_kinematics(
        self,
        shooter_pos: np.ndarray,
        target_pos: np.ndarray,
        mic_positions: np.ndarray,
        bullet: BulletProfile
    ) -> Dict:
        """
        Computes the geometric ray-tracing and exact Times-of-Arrival (TOA)
        for both the Ballistic Shockwave (SW) and Muzzle Blast (MB) at each microphone.

        Parameters:
            shooter_pos: (3,) Shooter 3D coordinates [x, y, z] in meters.
            target_pos: (3,) Intended bullet trajectory aiming point [x, y, z].
            mic_positions: (M, 3) Microphone array 3D coordinates.
            bullet: Ballistic profile.

        Returns:
            Dictionary containing TOA_mb, TOA_sw, miss_distance, CPA, mach_angle.
        """
        shooter_pos = np.asarray(shooter_pos, dtype=np.float64)
        target_pos = np.asarray(target_pos, dtype=np.float64)
        mic_positions = np.asarray(mic_positions, dtype=np.float64)
        num_mics = mic_positions.shape[0]

        # Trajectory unit direction vector
        traj_vec = target_pos - shooter_pos
        traj_dist = np.linalg.norm(traj_vec)
        if traj_dist < 1e-6:
            raise ValueError("Target position cannot be identical to shooter position.")
        v_hat = traj_vec / traj_dist

        V = bullet.muzzle_velocity_mps
        c = self.c
        if V <= c:
            raise ValueError(f"Bullet velocity ({V} m/s) must be supersonic (> {c} m/s) for shockwave.")

        mach_number = V / c
        # Mach angle: sin(theta_M) = 1 / Mach = c / V
        theta_M = np.arcsin(c / V)

        # 1. Muzzle Blast TOA: Direct line-of-sight spherical expansion
        mb_vectors = mic_positions - shooter_pos
        mb_ranges = np.linalg.norm(mb_vectors, axis=1)
        toa_mb = mb_ranges / c

        # 2. Shockwave TOA: Conical Mach wave ray-tracing
        toa_sw = np.zeros(num_mics, dtype=np.float64)
        miss_distances = np.zeros(num_mics, dtype=np.float64)
        cpa_positions = np.zeros((num_mics, 3), dtype=np.float64)
        release_points = np.zeros((num_mics, 3), dtype=np.float64)

        for i in range(num_mics):
            p_mic = mic_positions[i]
            r_vec = p_mic - shooter_pos
            s_cpa = np.dot(r_vec, v_hat)
            p_cpa = shooter_pos + s_cpa * v_hat
            cpa_positions[i] = p_cpa

            d_perp = np.linalg.norm(p_mic - p_cpa)
            miss_distances[i] = d_perp

            # Distance along trajectory from CPA back to shockwave release point
            release_offset = d_perp / np.tan(theta_M)
            s_release = s_cpa - release_offset

            if s_release < 0:
                toa_sw[i] = np.nan
                release_points[i] = shooter_pos
            else:
                p_release = shooter_pos + s_release * v_hat
                release_points[i] = p_release

                t_bullet = s_release / V
                dist_acoustic = np.linalg.norm(p_mic - p_release)
                t_acoustic = dist_acoustic / c
                toa_sw[i] = t_bullet + t_acoustic

        tdoa_mb = toa_mb - toa_mb[0]
        valid_sw = not np.any(np.isnan(toa_sw))
        tdoa_sw = (toa_sw - toa_sw[0]) if valid_sw else None

        return {
            "c": c,
            "V": V,
            "mach_number": mach_number,
            "mach_angle_rad": theta_M,
            "mach_angle_deg": np.degrees(theta_M),
            "shooter_pos": shooter_pos,
            "target_pos": target_pos,
            "v_hat": v_hat,
            "mb_ranges": mb_ranges,
            "toa_mb": toa_mb,
            "tdoa_mb": tdoa_mb,
            "toa_sw": toa_sw,
            "tdoa_sw": tdoa_sw,
            "miss_distances": miss_distances,
            "release_points": release_points,
            "has_shockwave": valid_sw,
            "delta_t_mb_sw": (toa_mb[0] - toa_sw[0]) if valid_sw else None
        }

    def generate_synthetic_audio(
        self,
        kinematics: Dict,
        mic_positions: np.ndarray,
        bullet: BulletProfile,
        duration_s: float = 0.5,
        snr_db: float = 20.0
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Synthesizes multichannel 192 kHz acoustic waveforms containing
        Whitham N-waves (shockwave) and Friedlander spherical muzzle blast waves.
        """
        num_mics = mic_positions.shape[0]
        num_samples = int(duration_s * self.fs)
        t_axis = np.linspace(0, duration_s, num_samples, endpoint=False)
        signals = np.zeros((num_mics, num_samples), dtype=np.float64)

        toa_mb = kinematics["toa_mb"]
        toa_sw = kinematics["toa_sw"]
        has_sw = kinematics["has_shockwave"]

        # Base arrival alignment: shift relative to earliest arrival with buffer
        min_arrival = np.min(toa_sw) if (has_sw and not np.isnan(toa_sw[0])) else np.min(toa_mb)
        time_offset = min_arrival - 0.050

        t0_sw = bullet.typical_n_wave_duration_us * 1e-6
        t_pos_mb = 0.0025

        for i in range(num_mics):
            # Shockwave (N-Wave)
            if has_sw and not np.isnan(toa_sw[i]):
                t_arr_sw = toa_sw[i] - time_offset
                if 0 <= t_arr_sw < duration_s - t0_sw:
                    d = max(kinematics["miss_distances"][i], 0.1)
                    p_sw_amp = 1.0 / (d ** 0.75)

                    idx_start = int(t_arr_sw * self.fs)
                    n_samples_sw = int(t0_sw * self.fs)
                    if n_samples_sw > 2 and idx_start + n_samples_sw < num_samples:
                        sw_t = np.linspace(-t0_sw / 2, t0_sw / 2, n_samples_sw)
                        n_wave = -2.0 * p_sw_amp * (sw_t / t0_sw)
                        signals[i, idx_start:idx_start + n_samples_sw] += n_wave

            # Muzzle Blast (Friedlander wave)
            t_arr_mb = toa_mb[i] - time_offset
            if 0 <= t_arr_mb < duration_s - t_pos_mb:
                R = kinematics["mb_ranges"][i]
                p_mb_amp = 2.5 * (100.0 / max(R, 1.0))

                idx_start = int(t_arr_mb * self.fs)
                n_samples_mb = int(t_pos_mb * self.fs)
                if n_samples_mb > 2 and idx_start + n_samples_mb < num_samples:
                    tau_t = np.linspace(0, t_pos_mb, n_samples_mb)
                    theta_decay = t_pos_mb / 4.0
                    friedlander = p_mb_amp * (1.0 - (tau_t / t_pos_mb)) * np.exp(-tau_t / theta_decay)
                    signals[i, idx_start:idx_start + n_samples_mb] += friedlander

        # Background noise
        sig_power = np.mean(signals ** 2)
        if sig_power > 1e-12:
            noise_power = sig_power / (10.0 ** (snr_db / 10.0))
            noise = np.random.normal(0, np.sqrt(noise_power), signals.shape)
            signals += noise

        max_val = np.max(np.abs(signals))
        if max_val > 0:
            signals = signals / max_val

        return t_axis, signals
