import random
import time

class HighwaySimulator:
    """Simulates infrastructure and traffic data for the Samruddhi Mahamarg."""
    
    def __init__(self):
        self.total_length = 701 # km
        self.ev_chargers = 25 # along the route

    def get_traffic_metrics(self):
        """Simulates ITMS system data."""
        avg_speed = 100 + random.uniform(-10, 10)
        vehicle_count = random.randint(500, 2000) # per hour
        ev_percentage = random.uniform(5, 15)
        
        return {
            'avg_speed_kmh': round(avg_speed, 1),
            'hourly_vehicle_count': vehicle_count,
            'ev_load_mw': round((vehicle_count * ev_percentage / 100) * 0.05, 2), # Simplified EV load
            'active_itms_cameras': random.randint(180, 200)
        }

    def predict_fatigue_risk(self, hour_of_day):
        """Analyzes time-based risk for long-haul fatigue."""
        # Higher risk during 2 AM - 5 AM
        if 2 <= hour_of_day <= 5:
            return "HIGH"
        elif 12 <= hour_of_day <= 15:
            return "MODERATE"
        return "LOW"

    def detect_weather_hazards(self):
        """Simulates weather hazard detection (Fog/Landslides)."""
        hazards = []
        if random.random() < 0.05:
            hazards.append("HAZARD: Fog detected at Aurangabad-Nasik stretch")
        if random.random() < 0.02:
            hazards.append("HAZARD: Structural alert: Minor vibration at Viaduct 4 (near Igatpuri)")
        
        return hazards if hazards else ["CLEAR: Route Clear: No major hazards"]

if __name__ == "__main__":
    hw = HighwaySimulator()
    print(hw.get_traffic_metrics())
    print(f"Fatigue Risk (3 AM): {hw.predict_fatigue_risk(3)}")
    print(hw.detect_weather_hazards())
