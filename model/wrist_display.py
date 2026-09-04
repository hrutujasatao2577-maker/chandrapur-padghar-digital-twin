"""
wrist_display.py
----------------
Tactical Wrist-Mounted Display and Haptic Interface Module.
Simulates:
1. Low-power 0.96" / 1.3" OLED tactical screen HUD rendering (ASCII and structured telemetry).
2. Directional clock-face vector rendering (e.g. 10 O'CLOCK, 320m, ELEV +14°).
3. Haptic vibration motor trigger pattern generator (eyes-free tactile direction).
4. Binary / BLE 5.2 packet generation for soldier mesh network (ATAK / Cursor-on-Target).
"""

import json
import struct
import time
from typing import Dict, Optional


class TacticalWristDisplay:
    """
    Renders the tactical interface for the soldier's wrist-mounted unit.
    Engineered for instantaneous situational awareness under acute stress.
    """

    def __init__(self, soldier_callsign: str = "ALPHA-01"):
        self.callsign = soldier_callsign

    def format_ble_packet(self, telemetry: Dict) -> bytes:
        """
        Packs telemetry into a compact 16-byte binary payload for ultra-low latency
        BLE 5.2 / 802.15.4 tactical radio transmission (< 4 ms airtime).

        Byte Layout:
        - 0..1: Packet Header (0xAC, 0x51)
        - 2..3: Azimuth (uint16 in tenths of degrees: 0..3600)
        - 4..5: Elevation (int16 in tenths of degrees: -900..+900)
        - 6..7: Range (uint16 in meters: 0..65535)
        - 8:    Confidence (uint8: 0..100)
        - 9:    Threat Caliber ID (uint8 enum)
        - 10:   Haptic Code (uint8)
        - 11..14: System Timestamp ms (uint32)
        - 15:   CRC-8 Checksum
        """
        az_val = int(telemetry["azimuth_deg"] * 10) % 3600
        el_val = int(telemetry["elevation_deg"] * 10)
        rng_val = int(telemetry["range_m"])
        conf_val = int(telemetry["confidence"])

        # Threat ID mapping
        threat_str = telemetry["threat_caliber"].lower()
        if "5.56" in threat_str:
            threat_id = 1
        elif "7.62" in threat_str and "39" in threat_str:
            threat_id = 2  # AK-47
        elif "7.62" in threat_str:
            threat_id = 3  # NATO Sniper
        elif "12.7" in threat_str:
            threat_id = 4  # Heavy Caliber
        else:
            threat_id = 0

        # Haptic code: 1 = Far, 2 = Medium, 3 = Close Threat (<150m)
        if rng_val < 150:
            haptic_code = 3
        elif rng_val < 400:
            haptic_code = 2
        else:
            haptic_code = 1

        ts_ms = int(time.time() * 1000) & 0xFFFFFFFF

        payload = struct.pack(
            ">BBhHHBBBIB",
            0xAC, 0x51,
            el_val,
            az_val,
            rng_val,
            conf_val,
            threat_id,
            haptic_code,
            ts_ms,
            0x00 # placeholder CRC
        )
        return payload

    def generate_ascii_hud(self, telemetry: Dict, latency_ms: float) -> str:
        """
        Generates an ASCII visualization of the wrist OLED screen (128x64 px).
        """
        clock_dir = telemetry["bearing_clock"]
        az = telemetry["azimuth_deg"]
        el = telemetry["elevation_deg"]
        rng = telemetry["range_m"]
        cal = telemetry["threat_caliber"]
        conf = telemetry["confidence"]

        # Determine directional arrow icon for clock face
        # Clock sectors: 12, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11
        arrows = {
            "12 O'CLOCK": "    ▲ [12]    ",
            "1 O'CLOCK":  "      ↗ [1]   ",
            "2 O'CLOCK":  "      ➚ [2]   ",
            "3 O'CLOCK":  "   [3] ►      ",
            "4 O'CLOCK":  "      ➘ [4]   ",
            "5 O'CLOCK":  "      ↘ [5]   ",
            "6 O'CLOCK":  "    ▼ [6]    ",
            "7 O'CLOCK":  "   [7] ↙      ",
            "8 O'CLOCK":  "   [8] ≲      ",
            "9 O'CLOCK":  " ◄ [9]        ",
            "10 O'CLOCK": "  [10] ↖      ",
            "11 O'CLOCK": "  [11] ⇖      "
        }
        arrow_art = arrows.get(clock_dir, "    ▲ [12]    ")

        # Elevation indicator
        el_str = f"+{el:.0f}° HIGH" if el > 3 else (f"{el:.0f}° LOW" if el < -3 else "LEVEL")

        hud = f"""
┌──────────────────────────────────────────────┐
│  ⚡ THREAT INCOMING: SHOT DETECTED ⚡        │
├──────────────────────────────────────────────┤
│                {arrow_art}               │
│                                              │
│   BEARING:  {clock_dir:<10} (AZ: {az:>5.1f}°)      │
│   ELEVATION:{el_str:<12} (EL: {el:>5.1f}°)      │
│   RANGE:    {rng:>5.0f} METERS                   │
│   THREAT:   {cal[:24]:<24} │
│   CONF:     {conf:>4.1f}%   | LATENCY: {latency_ms:>4.1f} ms     │
│   HAPTIC:   [{'█'*int(conf/20):<5}] PULSE ACTIVE            │
└──────────────────────────────────────────────┘
"""
        return hud
