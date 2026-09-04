"""
Soldier-Wearable 4-Microphone Gunshot Localization Engine.
"""
from .acoustic_physics import BallisticAcousticSimulator, EnvironmentalConditions, CALIBER_PROFILES
from .sensor_array import TacticalVestMicrophoneArray, IMUOrientation
from .tdoa_engine import TDOAEngine
from .triangulation_solver import GunshotTriangulationSolver
from .wrist_display import TacticalWristDisplay
