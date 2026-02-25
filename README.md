# ⚡ Chandrapur–Padghar 765 kV Corridor — Digital Twin

A real-time, geospatial **digital twin** of the ~820 km, 765 kV three-phase HVAC transmission corridor from Chandrapur (Gron SS) to Padghar (Palghar SS) in Maharashtra, India.

## Features

- 🗺️ **3D GIS Map** — Satellite map with R/Y/B conductor lines + 2050 geolocated towers (color-coded by thermal state)
- 📊 **Live Metrics HUD** — Per-phase current & temperature charts across the full corridor
- 📈 **Trends & DLR** — 24-hour Dynamic Line Rating, load trends, catenary sag visualizer
- 🔔 **Maintenance Alerts** — AI-driven per-tower tilt, vibration, thermal & clearance alerts

## Tech Stack

- **Streamlit** — Dashboard framework
- **pydeck** — 3D geospatial map rendering
- **Plotly** — Interactive charts
- **NumPy / Pandas** — Simulation and data processing

## Run Locally

```bash
pip install -r requirements.txt
streamlit run dashboard/app.py
```

## Project Structure

```
├── dashboard/app.py          # Main Streamlit app
├── modules/
│   ├── route_data.py         # Corridor waypoints & tower locations
│   ├── dem_simulator.py      # Terrain elevation model (Western Ghats DEM)
│   ├── tower_model.py        # 2050-tower fleet with live sensor simulation
│   ├── lidar_processor.py    # Catenary sag modelling (ACSR thermal expansion)
│   ├── iot_listener.py       # IoT/SCADA sensor simulation + 24h trends
│   └── predictive_engine.py  # DLR, sag risk, phase anomaly & maintenance alerts
└── requirements.txt
```

## Physics Models

| Feature | Model |
|---------|-------|
| Dynamic Line Rating | IEEE 738 heat-balance approximation |
| Conductor sag | ACSR thermal expansion (α = 19.3×10⁻⁶/°C) |
| Terrain profile | Piecewise DEM with Western Ghats spike (570–780 m) |
| Safety | Indian Electricity Rules min. clearance (10 m @ 765 kV) |
