"""
sensor_array.py
---------------
Defines the 3D geometry of the 4-microphone array embedded in a soldier's tactical plate carrier,
incorporates 9-DOF IMU orientation tracking (quaternion transformation),
and models acoustic body shadowing and front-back disambiguation.
"""

import numpy as np
from dataclasses import dataclass
from typing import Tuple, Optional


@dataclass
class IMUOrientation:
    """IMU orientation tracking (Euler angles in degrees)."""
    yaw_deg: float = 0.0     # Heading relative to Magnetic North (0 = North, 90 = East)
    pitch_deg: float = 0.0   # Forward / backward tilt (-90 to +90)
    roll_deg: float = 0.0    # Sideways tilt (-180 to +180)

    def rotation_matrix(self) -> np.ndarray:
        """
        Computes 3D rotation matrix R_world_from_local (ZYX convention).
        """
        yaw = np.radians(self.yaw_deg)
        pitch = np.radians(self.pitch_deg)
        roll = np.radians(self.roll_deg)

        Rz = np.array([
            [np.cos(yaw), -np.sin(yaw), 0],
            [np.sin(yaw),  np.cos(yaw), 0],
            [0,            0,           1]
        ])
        Ry = np.array([
            [ np.cos(pitch), 0, np.sin(pitch)],
            [ 0,             1, 0            ],
            [-np.sin(pitch), 0, np.cos(pitch)]
        ])
        Rx = np.array([
            [1, 0,            0           ],
            [0, np.cos(roll), -np.sin(roll)],
            [0, np.sin(roll),  np.cos(roll)]
        ])

        return Rz @ Ry @ Rx


class TacticalVestMicrophoneArray:
    """
    4-Microphone Non-Coplanar Array integrated on a Standard NIJ Level IV Ballistic Plate.
    The ceramic/polyethylene composite plate provides a dimensionally stable, rigid foundation
    (25 cm x 30 cm) immune to fabric sagging or dynamic running flexing.
    """

    def __init__(self, imu: Optional[IMUOrientation] = None):
        self.imu = imu or IMUOrientation()

        # Nominal local coordinates (in meters) relative to plate centroid (0,0,0):
        # X: Right (+), Left (-)
        # Y: Forward (+), Backward (-) [torso curvature]
        # Z: Upward (+), Downward (-)
        # Notice: Mic 0 & 1 are slightly forward (+0.03m), Mic 2 & 3 are slightly back (-0.02m)
        # This deliberate non-coplanar baseline (~5 cm depth) breaks front-back mirror symmetry!
        self.local_mic_positions = np.array([
            [-0.110, +0.030, +0.150],  # Mic 0: Upper Left Chest
            [+0.110, +0.030, +0.150],  # Mic 1: Upper Right Chest
            [-0.130, -0.020, -0.130],  # Mic 2: Lower Left Flank
            [+0.130, -0.020, -0.130]   # Mic 3: Lower Right Flank
        ], dtype=np.float64)

        # Baseline distances
        self.baseline_x = np.linalg.norm(self.local_mic_positions[1] - self.local_mic_positions[0])
        self.baseline_z = np.linalg.norm(self.local_mic_positions[0] - self.local_mic_positions[2])
        self.max_baseline = np.max([
            np.linalg.norm(self.local_mic_positions[i] - self.local_mic_positions[j])
            for i in range(4) for j in range(i+1, 4)
        ])

    def get_world_coordinates(self, soldier_world_pos: Optional[np.ndarray] = None) -> np.ndarray:
        """
        Calculates world coordinates of the 4 microphones transformed by the IMU orientation.
        """
        if soldier_world_pos is None:
            soldier_world_pos = np.array([0.0, 0.0, 1.4], dtype=np.float64) # Chest height ~ 1.4m

        R = self.imu.rotation_matrix()
        # Rotate local positions and translate to soldier world position
        world_mics = np.zeros_like(self.local_mic_positions)
        for i in range(4):
            world_mics[i] = soldier_world_pos + R @ self.local_mic_positions[i]

        return world_mics

    def calculate_body_shadowing_gain(self, incoming_azimuth_deg: float) -> np.ndarray:
        """
        Approximates acoustic diffraction and torso shadowing attenuation.
        When a shot arrives from behind (120 to 240 degrees), high frequencies
        are attenuated by 6-12 dB by the torso, while low frequencies wrap around.

        Returns:
            attenuation_factors: (4,) relative gain multiplier [0.0 - 1.0].
        """
        rad = np.radians(incoming_azimuth_deg)
        # Front is Y+, so angle relative to front
        # If from rear, dot product with vest normal (0, 1, 0) is negative
        incident_dir = np.array([-np.sin(rad), -np.cos(rad), 0.0])
        gains = np.ones(4)

        for i, pos in enumerate(self.local_mic_positions):
            # Normal vector of mic surface roughly facing forward (+Y)
            mic_normal = np.array([np.sign(pos[0]) * 0.1, 0.95, 0.0])
            mic_normal /= np.linalg.norm(mic_normal)
            cos_incidence = np.dot(-incident_dir, mic_normal)

            if cos_incidence < 0:
                # Behind torso: acoustic shadow zone
                # Diffracted attenuation (diffraction loss factor ~ 0.5 to 0.7)
                gains[i] = 0.55 + 0.15 * (1.0 + cos_incidence)
            else:
                # Direct line of sight
                gains[i] = 1.0

        return gains

    def local_vector_to_clock_bearing(self, unit_vector_local: np.ndarray) -> Tuple[float, str, float]:
        """
        Converts a 3D unit vector pointing towards the shooter (in soldier local coordinates)
        into:
        1. Azimuth angle (0 to 360 degrees, 0 = straight ahead, 90 = right, 180 = behind, 270 = left).
        2. Military clock-face direction string (e.g. '10 O'CLOCK').
        3. Elevation angle (-90 to +90 degrees, + = elevated sniper / rooftop).
        """
        dx, dy, dz = unit_vector_local[0], unit_vector_local[1], unit_vector_local[2]

        # In vest frame: Y is Forward, X is Right, Z is Up
        # Azimuth: angle clockwise from Forward (+Y)
        # atan2(dx, dy): dy=1, dx=0 -> 0; dy=0, dx=1 -> 90; dy=-1, dx=0 -> 180; dy=0, dx=-1 -> 270
        azimuth_rad = np.arctan2(dx, dy)
        azimuth_deg = float(np.degrees(azimuth_rad) % 360.0)

        # Elevation: angle above horizontal plane
        horiz_dist = np.sqrt(dx**2 + dy**2)
        elevation_rad = np.arctan2(dz, max(horiz_dist, 1e-6))
        elevation_deg = float(np.degrees(elevation_rad))

        # Clock calculation: 360 degrees divided into 12 sectors of 30 degrees each
        clock_hour = int(round(azimuth_deg / 30.0))
        if clock_hour == 0:
            clock_hour = 12
        clock_str = f"{clock_hour} O'CLOCK"

        return azimuth_deg, clock_str, elevation_deg
