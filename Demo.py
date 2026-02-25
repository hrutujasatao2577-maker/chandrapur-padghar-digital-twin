from modules.lidar_processor import LiDARProcessor
from modules.iot_listener import GridSensorSimulator
from modules.predictive_engine import PredictiveEngine
from modules.highway_twin import HighwaySimulator
import time
import random

def run_pilot():
    print("[PILOT] Initializing Integrated Chandrapur-Mumbai Corridor Twin...")
    
    lidar = LiDARProcessor()
    sensors = GridSensorSimulator()
    engine = PredictiveEngine()
    highway = HighwaySimulator()
    
    print("\n--- Phase 1: Energy Grid Asset Check (Three-Phase) ---")
    phases = lidar.fit_catenary( span_length=400 )
    print(f"OK: Catenary curves fitted for {len(phases)} phases.")
    
    # Using center wire (Phase Y) for clearance check
    x, sag_z = phases['Phase Y']
    clearance, status = lidar.detect_encroachment(tree_height=12, wire_height=min(sag_z))
    print(f"Vegetation Check: {status} (Clearance: {clearance}m)")

    print("\n--- Phase 2: Highway Infrastructure Overlay ---")
    hw_data = highway.get_traffic_metrics()
    print(f"ITMS Feed: {hw_data['active_itms_cameras']} cameras online. Avg Speed: {hw_data['avg_speed_kmh']} km/h")
    hazards = highway.detect_weather_hazards()
    print(f"Status: {hazards[0]}")

    print("\n--- Phase 3: Integrated Real-time Feed ---")
    for i in range(3):
        metrics = sensors.get_real_time_metrics()
        hw_metrics = highway.get_traffic_metrics()
        
        print(f"[{time.strftime('%H:%M:%S')}] Grid: {metrics['load_mw']}MW | EV Load: {hw_metrics['ev_load_mw']}MW | Flows Normal")
        time.sleep(0.5)

    print("\nOK: Corridor pilot completed. Launch the dashboard for the full visual experience.")

if __name__ == "__main__":
    run_pilot()
