"""
app.py — Chandrapur–Padghar 765 kV Corridor Digital Twin Dashboard
============================================================
4-tab Streamlit application:
  Tab 1 – 🗺️  3D GIS Map          (pydeck with R/Y/B conductor lines + towers)
  Tab 2 – 📊  Live Metrics HUD     (per-tower expandable cards, RAG badges)
  Tab 3 – 📈  Trends & DLR         (24h time-series + catenary profile)
  Tab 4 – 🔔  Alerts & Maintenance  (severity-coded alert feed)
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
import pydeck as pdk
import math
import time
import sys
import os

# ── Path setup ─────────────────────────────────────────────────────────────
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules.iot_listener      import GridSensorSimulator
from modules.predictive_engine import PredictiveEngine
from modules.lidar_processor   import LiDARProcessor
from modules.tower_model       import TowerModel
from modules.dem_simulator     import get_elevation_profile
from modules.route_data        import get_route_waypoints

# ══════════════════════════════════════════════════════════════════════════════
# Page config
# ══════════════════════════════════════════════════════════════════════════════
st.set_page_config(
    page_title="Chandrapur–Padghar 765 kV Digital Twin",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ──────────────────────────────────────────────────────────────
st.markdown("""
<style>
  /* Premium Dark Mode Glassmorphism */
  .stApp {
    background: radial-gradient(circle at top right, #1e293b, #0f172a);
    color: #f8fafc;
  }

  /* Glass Card Effect */
  div[data-testid="metric-container"] {
    background: rgba(255, 255, 255, 0.03) !important;
    backdrop-filter: blur(10px);
    border: 1px solid rgba(255, 255, 255, 0.1) !important;
    border-radius: 16px !important;
    padding: 20px !important;
    box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37);
    transition: transform 0.3s ease, border-color 0.3s ease;
  }
  div[data-testid="metric-container"]:hover {
    transform: translateY(-5px);
    border-color: rgba(59, 130, 246, 0.5) !important;
  }

  /* Glow effects for alerts */
  .badge-critical {
    background: #ff4b4b;
    box-shadow: 0 0 15px rgba(255, 75, 75, 0.6);
    color: white; border-radius: 8px; padding: 4px 12px; font-size: 13px; font-weight: 800;
  }
  .badge-warning {
    background: #fbbf24;
    box-shadow: 0 0 15px rgba(251, 191, 36, 0.6);
    color: #1e293b; border-radius: 8px; padding: 4px 12px; font-size: 13px; font-weight: 800;
  }

  /* Tab Styling */
  button[data-baseweb="tab"] {
    font-size: 16px !important;
    font-weight: 700 !important;
    color: #94a3b8 !important;
  }
  button[data-baseweb="tab"][aria-selected="true"] {
    color: #3b82f6 !important;
    border-bottom-color: #3b82f6 !important;
  }
</style>
""", unsafe_allow_html=True)

# ══════════════════════════════════════════════════════════════════════════════
# Sidebar – global controls
# ══════════════════════════════════════════════════════════════════════════════
with st.sidebar:
    st.image("https://upload.wikimedia.org/wikipedia/commons/thumb/e/e2/Maharashtra_in_India_%28disputed%29.svg/400px-Maharashtra_in_India_%28disputed%29.svg.png",
             caption="Maharashtra, India", use_container_width=True)
    st.title("⚡ Control Panel")
    st.markdown("**Chandrapur → Padghar**  \n765 kV Three-Phase HVAC | ~820 km")
    st.markdown("---")

    auto_refresh  = st.checkbox("🔄 Live Update (3 s)", value=True)
    fleet_sample  = st.slider("Tower sample every N", 1, 20, 8,
                               help="Sample every Nth tower for the HUD/alerts")
    selected_span = st.slider("Catenary preview: span length (m)", 200, 600, 400, step=50)
    scenario      = st.selectbox("📡 Simulate Scenario",
                                  ["Normal Operation",
                                   "Peak Summer (High Load, Hot Day)",
                                   "Western Ghats Storm (High Wind)",
                                   "Night Low-Load"])
    st.markdown("---")
    st.caption("Data: Simulated SCADA / IoT feeds  \nMap: OpenStreetMap / ESRI Satellite")

# ── Scenario presets ────────────────────────────────────────────────────────
SCENARIO_PARAMS = {
    "Normal Operation":               dict(ambient=34, wind=3.5, solar=650),
    "Peak Summer (High Load, Hot Day)": dict(ambient=44, wind=1.0, solar=950),
    "Western Ghats Storm (High Wind)": dict(ambient=26, wind=14, solar=200),
    "Night Low-Load":                  dict(ambient=28, wind=2.0, solar=0),
}
sp = SCENARIO_PARAMS[scenario]

# ══════════════════════════════════════════════════════════════════════════════
# Backend initialisation (cached)
# ══════════════════════════════════════════════════════════════════════════════
@st.cache_resource(show_spinner=False)
def _init_backends():
    return (
        GridSensorSimulator(),
        PredictiveEngine(),
        LiDARProcessor(),
        TowerModel(span_m=400),
    )

sensors, engine, lidar, towers_model = _init_backends()

# ── Dynamic scenario update ────────────────────────────────────────────────
towers_model.set_scenario(scenario)

# ── Live data snapshot ──────────────────────────────────────────────────────
metrics    = sensors.get_real_time_metrics()
# Override ambient/wind/solar from scenario
metrics["ambient_temp_c"]  = round(sp["ambient"] + np.random.uniform(-1, 1), 1)
metrics["wind_speed_ms"]   = round(sp["wind"]    + np.random.uniform(-0.3, 0.3), 1)
metrics["solar_rad_wm2"]   = round(sp["solar"]   + np.random.uniform(-20, 20), 0)

dlr        = engine.compute_dlr(metrics["ambient_temp_c"],
                                 metrics["wind_speed_ms"],
                                 metrics["solar_rad_wm2"])
sag_risk   = engine.compute_sag_risk(metrics["conductor_temp"],
                                      metrics["ambient_temp_c"],
                                      metrics["wind_speed_ms"],
                                      metrics["solar_rad_wm2"])
phase_anom = engine.detect_phase_anomaly(metrics["current_r_a"],
                                          metrics["current_y_a"],
                                          metrics["current_b_a"])
trend      = sensors.get_24h_trend()
fleet_snap = towers_model.simulate_fleet_snapshot(sample_every=fleet_sample)
maint_alerts = engine.maintenance_alerts(fleet_snap)
waypoints    = get_route_waypoints()

# ── Header ──────────────────────────────────────────────────────────────────
st.title("⚡ Chandrapur–Padghar 765 kV Corridor — Digital Twin")
st.caption(f"Scenario: **{scenario}** | Live as of: {time.strftime('%H:%M:%S')} IST")
st.markdown("---")

# ── Top KPI strip ────────────────────────────────────────────────────────────
k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Load",        f"{metrics['load_mw']:.0f} MW",
          delta=f"{metrics['load_mw']-1600:+.0f}")
k2.metric("DLR",         f"{dlr:.0f} MW",
          delta=f"{dlr - metrics['load_mw']:+.0f} headroom")
k3.metric("Max Cond. Temp", f"{metrics['conductor_temp']:.1f} °C",
          delta=f"{metrics['conductor_temp']-45:+.1f}",
          delta_color="inverse")
k4.metric("Sag Risk",    f"{sag_risk:.1f}%",
          delta="High" if sag_risk > 60 else "Normal",
          delta_color="inverse" if sag_risk > 60 else "normal")
k5.metric("Wind Speed",  f"{metrics['wind_speed_ms']:.1f} m/s")
k6.metric("Solar Rad.",  f"{metrics['solar_rad_wm2']:.0f} W/m²")

st.markdown("---")

# ══════════════════════════════════════════════════════════════════════════════
# Tabs
# ══════════════════════════════════════════════════════════════════════════════
tab_map, tab_hud, tab_trends, tab_alerts = st.tabs([
    "🗺️  3D GIS Map",
    "📊  Live Metrics HUD",
    "📈  Trends & DLR",
    "🔔  Alerts & Maintenance",
])

# ─────────────────────────────────────────────────────────────────────────────
# TAB 1 — 3D GIS MAP
# ─────────────────────────────────────────────────────────────────────────────
with tab_map:
    st.subheader("🗺️ Three-Phase Conductor Route — Chandrapur to Padghar (Palghar)")
    st.caption("R/Y/B phase conductors shown with parallel 0.04° lat offsets. "
               "Tower dots color-coded by max conductor temperature.")

    col_map, col_legend = st.columns([4, 1])

    with col_legend:
        st.markdown("#### Map Legend")
        st.markdown("""
| Color | Meaning |
|-------|---------|
| 🔴 Red | Phase R conductor |
| 🟡 Yellow | Phase Y conductor |
| 🔵 Blue | Phase B conductor |
| 🟢 Green | Tower — OK (<55°C) |
| 🟠 Orange | Tower — Warning (55–65°C) |
| 🔴 Red dot | Tower — Critical (>65°C) |
""")
        st.markdown("#### Corridor Stats")
        st.markdown(f"""
- **Length**: ~820 km  
- **Voltage**: 765 kV  
- **Towers**: ~2 050  
- **Span**: ~400 m avg  
- **Rating**: 2 000 MW static  
- **DLR now**: **{dlr:.0f} MW**
""")
        st.markdown("#### Waypoints")
        for wp in waypoints:
            st.caption(f"📍 **{wp['name']}** ({wp['km']} km)")

    with col_map:
        # ── Tower scatter layer ──────────────────────────────────────────
        def _temp_color(temp):
            if temp > 65: return [255, 60, 60, 220]
            if temp > 55: return [255, 160, 0, 200]
            return [40, 200, 80, 180]

        tower_df = fleet_snap.copy()
        tower_df["color"]  = tower_df["max_temp_c"].apply(_temp_color)
        tower_df["radius"] = 600  # metres

        # ── Three-phase conductor line layers ────────────────────────────
        #    Parallel lat offsets: R +0.04°, Y 0°, B -0.04°
        phase_configs = [
            ("Phase R", +0.030, [255,  60,  60, 200]),
            ("Phase Y",  0.000, [255, 210,   0, 200]),
            ("Phase B", -0.030, [  60, 120, 255, 200]),
        ]

        line_layers = []
        for _, (ph_name, lat_off, ph_color) in enumerate(phase_configs):
            segs = []
            wps  = waypoints
            for i in range(len(wps) - 1):
                segs.append({
                    "start": [wps[i]["lon"],  wps[i]["lat"]  + lat_off],
                    "end":   [wps[i+1]["lon"], wps[i+1]["lat"] + lat_off],
                    "color": ph_color,
                })
            line_layers.append(
                pdk.Layer(
                    "LineLayer",
                    pd.DataFrame(segs),
                    get_source_position="start",
                    get_target_position="end",
                    get_color="color",
                    get_width=5,
                    pickable=False,
                )
            )

        # ── Waypoint label layer ─────────────────────────────────────────
        wp_df = pd.DataFrame([{
            "lat": w["lat"], "lon": w["lon"],
            "label": w["name"], "elevation": w["elevation_m"]
        } for w in waypoints])

        text_layer = pdk.Layer(
            "TextLayer",
            wp_df,
            get_position=["lon", "lat"],
            get_text="label",
            get_size=14,
            get_color=[255, 255, 255, 230],
            get_alignment_baseline="'bottom'",
            billboard=True,
        )

        # ── 3D Tower Column Layer ───────────────────────────────────────────
        # Representing towers as 3D columns whose height reflects their health
        tower_df["elevation_height"] = 1000 + (tower_df["health_score"] * 10) 
        
        column_layer = pdk.Layer(
            "ColumnLayer",
            tower_df,
            get_position=["lon", "lat"],
            get_fill_color="color",
            get_elevation="elevation_height",
            radius=400,
            elevation_scale=1,
            pickable=True,
            auto_highlight=True,
        )

        view_state = pdk.ViewState(
            latitude=19.85, longitude=76.0, zoom=6, pitch=45, bearing=-15
        )

        deck = pdk.Deck(
            map_style="mapbox://styles/mapbox/satellite-streets-v11",
            initial_view_state=view_state,
            layers=[*line_layers, column_layer, text_layer],
            tooltip={"text": "Tower {tower_id} | {km:.1f} km\nSection: {section}\nMax Temp: {max_temp_c}°C\nHealth: {health_score}%"},
        )
        st.pydeck_chart(deck, use_container_width=True)

    # Elevation profile chart
    st.subheader("⛰️ Terrain Elevation Profile — Western Ghats Crossing")
    elev_df = get_elevation_profile(resolution_km=5)
    fig_elev = go.Figure()
    fig_elev.add_trace(go.Scatter(
        x=elev_df["km"], y=elev_df["elevation_m"],
        fill="tozeroy", mode="lines",
        line=dict(color="#3b82f6", width=2),
        fillcolor="rgba(59,130,246,0.15)",
        name="Terrain (m ASL)"
    ))
    # Wire height above sea level (simplified: terrain + 40 m tower - sag)
    wire_asl = elev_df["elevation_m"] + 40 - 6
    fig_elev.add_trace(go.Scatter(
        x=elev_df["km"], y=wire_asl,
        mode="lines", line=dict(color="#f59e0b", width=1.5, dash="dash"),
        name="Approx. Wire Height (m ASL)"
    ))
    for wp in waypoints:
        fig_elev.add_vline(x=wp["km"], line_width=1, line_dash="dot",
                            line_color="rgba(255,255,255,0.3)",
                            annotation_text=wp["name"].split(" ")[0], annotation_position="top")
    fig_elev.update_layout(
        xaxis_title="Distance from Chandrapur (km)",
        yaxis_title="Elevation (m ASL)",
        height=280, template="plotly_dark",
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
        margin=dict(t=30, b=30),
    )
    st.plotly_chart(fig_elev, use_container_width=True)

# ─────────────────────────────────────────────────────────────────────────────
# TAB 2 — LIVE METRICS HUD
# ─────────────────────────────────────────────────────────────────────────────
with tab_hud:
    st.subheader("📊 Live Tower Metrics HUD")
    st.caption(f"Showing every {fleet_sample}th tower | {len(fleet_snap)} towers sampled")

    # Summary KPIs
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Avg Conductor Temp",
              f"{fleet_snap['max_temp_c'].mean():.1f} °C",
              delta=f"max {fleet_snap['max_temp_c'].max():.1f} °C", delta_color="inverse")
    c2.metric("Avg Health Score",
              f"{fleet_snap['health_score'].mean():.1f} / 100")
    c3.metric("Towers with Tilt Alert",
              int((fleet_snap["tilt_deg"] > 2.0).sum()))
    c4.metric("Towers with Thermal Alert",
              int((fleet_snap["max_temp_c"] > 65).sum()))

    st.markdown("---")

    # Per-phase current & temperature gauges (line chart view)
    st.markdown("#### Per-Phase Currents Across Sampled Towers")
    fig_phases = go.Figure()
    fig_phases.add_trace(go.Scatter(x=fleet_snap["km"], y=fleet_snap["current_r_a"],
                                    mode="lines", name="Phase R", line=dict(color="#ff4b4b", width=1.5)))
    fig_phases.add_trace(go.Scatter(x=fleet_snap["km"], y=fleet_snap["current_y_a"],
                                    mode="lines", name="Phase Y", line=dict(color="#fbbf24", width=1.5)))
    fig_phases.add_trace(go.Scatter(x=fleet_snap["km"], y=fleet_snap["current_b_a"],
                                    mode="lines", name="Phase B", line=dict(color="#60a5fa", width=1.5)))
    fig_phases.add_hline(y=2400, line_dash="dash", line_color="red",
                          annotation_text="Rated 2400 A")
    fig_phases.update_layout(
        xaxis_title="Distance (km)", yaxis_title="Current (A)",
        height=300, template="plotly_dark", legend=dict(orientation="h"),
        margin=dict(t=30, b=30)
    )
    st.plotly_chart(fig_phases, use_container_width=True)

    # Conductor temperature heatmap-style line
    st.markdown("#### Conductor Temperature Across Corridor")
    fig_temp = go.Figure()
    fig_temp.add_trace(go.Scatter(x=fleet_snap["km"], y=fleet_snap["temp_r_c"],
                                   mode="lines", name="Phase R", line=dict(color="#ff4b4b")))
    fig_temp.add_trace(go.Scatter(x=fleet_snap["km"], y=fleet_snap["temp_y_c"],
                                   mode="lines", name="Phase Y", line=dict(color="#fbbf24")))
    fig_temp.add_trace(go.Scatter(x=fleet_snap["km"], y=fleet_snap["temp_b_c"],
                                   mode="lines", name="Phase B", line=dict(color="#60a5fa")))
    fig_temp.add_hline(y=75, line_dash="dash", line_color="red",
                        annotation_text="Design Limit 75 °C")
    fig_temp.add_hline(y=65, line_dash="dot", line_color="orange",
                        annotation_text="Warning 65 °C")
    fig_temp.update_layout(
        xaxis_title="Distance (km)", yaxis_title="Conductor Temp (°C)",
        height=300, template="plotly_dark", legend=dict(orientation="h"),
        margin=dict(t=30, b=30)
    )
    st.plotly_chart(fig_temp, use_container_width=True)

    # Structural health
    st.markdown("#### Tower Structural Health Score")
    fig_health = go.Figure(go.Bar(
        x=fleet_snap["km"], y=fleet_snap["health_score"],
        marker=dict(
            color=fleet_snap["health_score"],
            colorscale="RdYlGn", cmin=40, cmax=100,
            colorbar=dict(title="Score"),
        ),
        name="Health Score",
    ))
    fig_health.add_hline(y=70, line_dash="dash", line_color="orange",
                          annotation_text="Watch below 70")
    fig_health.update_layout(
        xaxis_title="Distance (km)", yaxis_title="Health Score (0-100)",
        height=280, template="plotly_dark", margin=dict(t=30, b=30)
    )
    st.plotly_chart(fig_health, use_container_width=True)

    # Raw tower data table
    st.markdown("#### Raw Tower Data (Top 20 by Criticality)")
    display_cols = ["tower_id", "km", "section", "max_temp_c", "max_current_a",
                    "tilt_deg", "vibration_mmps", "ground_clearance_m", "health_score"]
    sorted_fleet = fleet_snap[display_cols].sort_values("health_score").head(20)
    st.dataframe(sorted_fleet.style.background_gradient(
        cmap="RdYlGn", subset=["health_score"], vmin=40, vmax=100
    ).background_gradient(cmap="RdYlGn_r", subset=["max_temp_c"], vmin=40, vmax=75),
    use_container_width=True, hide_index=True)

# ─────────────────────────────────────────────────────────────────────────────
# TAB 3 — TRENDS & DLR
# ─────────────────────────────────────────────────────────────────────────────
with tab_trends:
    st.subheader("📈 24-Hour Operational Trends")

    col_t1, col_t2 = st.columns(2)

    with col_t1:
        # DLR vs Load
        fig_dlr = go.Figure()
        fig_dlr.add_trace(go.Scatter(
            x=trend["hour"], y=trend["dlr_mw"],
            mode="lines+markers", name="DLR",
            line=dict(color="#21c55d", width=2.5),
            fill="tonexty",
        ))
        fig_dlr.add_trace(go.Scatter(
            x=trend["hour"], y=trend["load_mw"],
            mode="lines+markers", name="Actual Load",
            line=dict(color="#f59e0b", width=2),
        ))
        fig_dlr.add_hrect(y0=0, y1=1600, fillcolor="rgba(33,197,93,0.05)", line_width=0)
        fig_dlr.update_layout(
            title="Dynamic Line Rating vs Actual Load (MW)",
            xaxis_title="Hour of Day (IST)", yaxis_title="MW",
            height=350, template="plotly_dark",
            legend=dict(orientation="h"), margin=dict(t=50, b=30)
        )
        st.plotly_chart(fig_dlr, use_container_width=True)

        # Wind & Solar
        fig_wx = go.Figure()
        fig_wx.add_trace(go.Bar(
            x=trend["hour"], y=trend["solar_rad_wm2"],
            name="Solar (W/m²)", marker_color="rgba(251,191,36,0.6)",
            yaxis="y2"
        ))
        fig_wx.add_trace(go.Scatter(
            x=trend["hour"], y=trend["wind_speed_ms"],
            mode="lines+markers", name="Wind (m/s)",
            line=dict(color="#38bdf8", width=2),
        ))
        fig_wx.update_layout(
            title="Wind Speed & Solar Radiation",
            xaxis_title="Hour of Day (IST)",
            yaxis=dict(title="Wind (m/s)"),
            yaxis2=dict(title="Solar (W/m²)", overlaying="y", side="right"),
            height=350, template="plotly_dark",
            legend=dict(orientation="h"), margin=dict(t=50, b=30)
        )
        st.plotly_chart(fig_wx, use_container_width=True)

    with col_t2:
        # Conductor temperature trend
        fig_tc = go.Figure()
        fig_tc.add_trace(go.Scatter(
            x=trend["hour"], y=trend["conductor_temp_c"],
            mode="lines+markers", name="Conductor Temp",
            line=dict(color="#ef4444", width=2.5),
            fill="tozeroy", fillcolor="rgba(239,68,68,0.08)"
        ))
        fig_tc.add_trace(go.Scatter(
            x=trend["hour"], y=trend["ambient_temp_c"],
            mode="lines", name="Ambient Temp",
            line=dict(color="#94a3b8", width=1.5, dash="dash")
        ))
        fig_tc.add_hline(y=75, line_dash="dash", line_color="red",
                          annotation_text="75 °C limit")
        fig_tc.update_layout(
            title="Conductor vs Ambient Temperature (°C)",
            xaxis_title="Hour of Day (IST)", yaxis_title="Temperature (°C)",
            height=350, template="plotly_dark",
            legend=dict(orientation="h"), margin=dict(t=50, b=30)
        )
        st.plotly_chart(fig_tc, use_container_width=True)

        # DLR headroom gauge (current moment)
        headroom_pct = min(100, max(0, (dlr - metrics["load_mw"]) / dlr * 100))
        fig_gauge = go.Figure(go.Indicator(
            mode="gauge+number+delta",
            value=dlr,
            delta={"reference": metrics["load_mw"], "suffix": " MW vs Load"},
            title={"text": f"Current DLR — {scenario}"},
            gauge={
                "axis": {"range": [0, 2800]},
                "bar":  {"color": "#21c55d" if headroom_pct > 20 else "#f59e0b"},
                "steps": [
                    {"range": [0,    1200], "color": "#1e293b"},
                    {"range": [1200, 2000], "color": "#0f3460"},
                    {"range": [2000, 2800], "color": "#12335c"},
                ],
                "threshold": {
                    "line": {"color": "orange", "width": 3},
                    "thickness": 0.75,
                    "value": metrics["load_mw"],
                },
            },
            number={"suffix": " MW"},
        ))
        fig_gauge.update_layout(height=350, template="plotly_dark", margin=dict(t=50, b=10))
        st.plotly_chart(fig_gauge, use_container_width=True)

    st.markdown("---")
    st.subheader(f"🚠 Catenary Wire Profile — {selected_span} m Span")

    # Catenary chart at current conditions
    phases = lidar.fit_catenary(
        selected_span,
        conductor_temp=metrics["conductor_temp"],
        wind_speed_ms=metrics["wind_speed_ms"],
    )
    fig_cat = go.Figure()
    phase_colors = {"Phase R": "#ef4444", "Phase Y": "#fbbf24", "Phase B": "#60a5fa"}
    for name, (x, z) in phases.items():
        fig_cat.add_trace(go.Scatter(
            x=x, y=z, mode="lines", name=name,
            line=dict(color=phase_colors[name], width=3),
        ))
    fig_cat.add_shape(type="line", x0=0, y0=10, x1=selected_span, y1=10,
                       line=dict(color="#ef4444", dash="dash", width=1.5))
    fig_cat.add_annotation(x=selected_span/2, y=10.5, text="⚠️ IER 10 m min clearance",
                             showarrow=False, font=dict(color="#ef4444", size=11))
    fig_cat.add_shape(type="rect", x0=0, y0=0, x1=20, y1=40,
                       fillcolor="rgba(100,100,100,0.4)", line_color="gray")
    fig_cat.add_shape(type="rect", x0=selected_span-20, y0=0, x1=selected_span, y1=40,
                       fillcolor="rgba(100,100,100,0.4)", line_color="gray")
    fig_cat.add_annotation(x=10, y=42, text="Tower A", showarrow=False, font=dict(color="gray"))
    fig_cat.add_annotation(x=selected_span-10, y=42, text="Tower B", showarrow=False, font=dict(color="gray"))
    fig_cat.update_layout(
        xaxis_title="Span Length (m)", yaxis_title="Height Above Ground (m)",
        height=350, template="plotly_dark",
        yaxis=dict(range=[0, 50]),
        legend=dict(orientation="h"), margin=dict(t=30, b=30)
    )
    st.plotly_chart(fig_cat, use_container_width=True)
    min_clearances = {n: round(z.min(), 2) for n, (_, z) in phases.items()}
    clr_col1, clr_col2, clr_col3 = st.columns(3)
    for col, (ph, clr) in zip([clr_col1, clr_col2, clr_col3], min_clearances.items()):
        status = "🔴 CRITICAL" if clr < 10 else ("🟠 WARNING" if clr < 12 else "🟢 OK")
        col.metric(f"{ph} Min Clearance", f"{clr} m", delta=status)

# ─────────────────────────────────────────────────────────────────────────────
# TAB 4 — ALERTS & MAINTENANCE
# ─────────────────────────────────────────────────────────────────────────────
with tab_alerts:
    st.subheader("🔔 Predictive Maintenance & Safety Alerts")

    # Phase imbalance banner
    sev_color = {"CRITICAL": "error", "WARNING": "warning", "OK": "success"}[phase_anom["severity"]]
    if phase_anom["severity"] == "CRITICAL":
        st.error(f"⛔ **Phase Imbalance CRITICAL** — {phase_anom['message']}")
    elif phase_anom["severity"] == "WARNING":
        st.warning(f"⚠️ **Phase Imbalance WARNING** — {phase_anom['message']}")
    else:
        st.success(f"✅ **Phase Balance** — {phase_anom['message']}")

    # Sag risk banner  
    if sag_risk > 70:
        st.error(f"⛔ **Sag Risk CRITICAL: {sag_risk:.1f}%** — Conductor thermal expansion approaching dangerous level.")
    elif sag_risk > 45:
        st.warning(f"⚠️ **Sag Risk ELEVATED: {sag_risk:.1f}%** — Monitor conductor temperature closely.")
    else:
        st.success(f"✅ **Sag Risk Normal: {sag_risk:.1f}%**")

    st.markdown("---")

    # Alert summary counts
    crit_count = sum(1 for a in maint_alerts if a["severity"] == "CRITICAL")
    warn_count = sum(1 for a in maint_alerts if a["severity"] == "WARNING")
    a1, a2, a3 = st.columns(3)
    a1.metric("🔴 Critical Alerts", crit_count)
    a2.metric("🟠 Warning Alerts",  warn_count)
    a3.metric("✅ Towers Checked",  len(fleet_snap))

    # Category filter
    categories = list({a["category"] for a in maint_alerts})
    filter_cat = st.multiselect("Filter by Category", options=["All"] + sorted(categories),
                                 default=["All"])
    show_all = "All" in filter_cat or not filter_cat

    st.markdown("---")
    if not maint_alerts:
        st.success("✅ No maintenance alerts in current fleet sample. All towers within limits.")
    else:
        for alert in maint_alerts:
            if not show_all and alert["category"] not in filter_cat:
                continue
            icon = "🔴" if alert["severity"] == "CRITICAL" else "🟠"
            with st.expander(
                f"{icon} **Tower {alert['tower_id']}** | {alert['km']:.1f} km | "
                f"[{alert['category']}] {alert['severity']}"
            ):
                st.markdown(f"- **Section**: {alert['section']}")
                st.markdown(f"- **Detail**: {alert['detail']}")
                # Show readings for this tower
                tower_row = fleet_snap[fleet_snap["tower_id"] == alert["tower_id"]]
                if not tower_row.empty:
                    r = tower_row.iloc[0]
                    col_a, col_b, col_c = st.columns(3)
                    col_a.metric("Max Conductor Temp", f"{r['max_temp_c']} °C")
                    col_b.metric("Tilt",               f"{r['tilt_deg']} °")
                    col_c.metric("Vibration",           f"{r['vibration_mmps']} mm/s")
                st.caption(f"Recommended action: Schedule inspection within "
                           f"{'24 h' if alert['severity'] == 'CRITICAL' else '7 days'}.")

    # Carbon offset from DLR
    co2_saved = engine.estimate_carbon_offset(metrics["load_mw"], dlr)
    st.markdown("---")
    st.info(f"🌱 **Estimated Carbon Offset via DLR optimality**: **{co2_saved:.0f} kg CO₂** "
            f"(if DLR headroom ({dlr - metrics['load_mw']:.0f} MW) routes green energy).")

# ══════════════════════════════════════════════════════════════════════════════
# Auto-refresh
# ══════════════════════════════════════════════════════════════════════════════
if auto_refresh:
    time.sleep(3)
    st.rerun()
