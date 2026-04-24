import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from metrics import load_routes

st.set_page_config(page_title="Routes", page_icon="🗺️", layout="wide")
st.title("🗺️ GPS Routes")

DATA_DIR = Path(__file__).parent.parent / "data"


@st.cache_data(ttl=3600)
def _load():
    routes = load_routes()
    tracks_path = DATA_DIR / "route_tracks.parquet"
    tracks = pd.read_parquet(tracks_path) if tracks_path.exists() else pd.DataFrame()
    return routes, tracks


routes, tracks = _load()

if routes.empty:
    st.info("No route data found. Run `python src/parse_routes.py` to generate it.")
    st.stop()

routes = routes.copy()
routes["date"] = pd.to_datetime(routes["date"], utc=True)
routes["date_str"] = routes["start_time"].apply(lambda x: str(x)[:16] if pd.notna(x) else "Unknown")

# KPIs
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Routes", f"{len(routes):,}")
c2.metric("Total Distance", f"{routes['distance_km'].sum():.1f} km")
c3.metric("Avg Distance", f"{routes['distance_km'].mean():.2f} km")
c4.metric("Total Elevation Gain", f"{routes['elevation_gain_m'].sum():.0f} m" if routes["elevation_gain_m"].notna().any() else "N/A")

st.divider()

# Route selector
st.subheader("Route Map Viewer")
route_options = routes.apply(lambda r: f"{r['date_str']} — {r['distance_km']:.2f} km", axis=1).tolist()
selected_idx = st.selectbox("Select a route", range(len(route_options)), format_func=lambda i: route_options[i])
selected_route = routes.iloc[selected_idx]

col1, col2, col3, col4 = st.columns(4)
col1.metric("Distance", f"{selected_route['distance_km']:.2f} km")
col2.metric("Duration", f"{selected_route['duration_min']:.1f} min" if pd.notna(selected_route['duration_min']) else "N/A")
col3.metric("Avg Pace", f"{selected_route['avg_pace_min_per_km']:.2f} min/km" if pd.notna(selected_route['avg_pace_min_per_km']) else "N/A")
col4.metric("Elevation Gain", f"{selected_route['elevation_gain_m']:.0f} m" if pd.notna(selected_route['elevation_gain_m']) else "N/A")

# Map for selected route
if not tracks.empty:
    route_file = selected_route["route_file"]
    track = tracks[tracks["route_file"] == route_file].copy()
    track["time"] = pd.to_datetime(track["time"], utc=True, errors="coerce")

    if not track.empty:
        try:
            import folium
            from streamlit_folium import st_folium

            center_lat = track["lat"].mean()
            center_lon = track["lon"].mean()
            m = folium.Map(location=[center_lat, center_lon], zoom_start=14, tiles="OpenStreetMap")

            coords = list(zip(track["lat"], track["lon"]))
            folium.PolyLine(coords, color="blue", weight=3, opacity=0.8).add_to(m)
            folium.Marker(coords[0], popup="Start", icon=folium.Icon(color="green")).add_to(m)
            folium.Marker(coords[-1], popup="End", icon=folium.Icon(color="red")).add_to(m)

            st_folium(m, width="100%", height=450)
        except ImportError:
            st.warning("Install `folium` and `streamlit-folium` to view maps: `pip install folium streamlit-folium`")

        # Elevation profile
        if track["ele"].notna().any():
            fig_ele = go.Figure()
            fig_ele.add_trace(go.Scatter(
                x=track.index, y=track["ele"],
                fill="tozeroy", name="Elevation",
                line=dict(color="saddlebrown"),
                fillcolor="rgba(139,69,19,0.2)",
            ))
            fig_ele.update_layout(title="Elevation Profile", height=250, yaxis_title="m", xaxis_title="Trackpoint")
            st.plotly_chart(fig_ele, use_container_width=True)

        # Speed profile
        if track["speed"].notna().any():
            fig_spd = go.Figure()
            fig_spd.add_trace(go.Scatter(x=track.index, y=track["speed"] * 3.6, name="Speed (km/h)", line=dict(color="teal")))
            fig_spd.update_layout(title="Speed Profile", height=250, yaxis_title="km/h", xaxis_title="Trackpoint")
            st.plotly_chart(fig_spd, use_container_width=True)

st.divider()

# All routes stats
st.subheader("All Routes — Distance Over Time")
routes_sorted = routes.sort_values("start_time")
fig = go.Figure()
fig.add_trace(go.Bar(x=routes_sorted["date"], y=routes_sorted["distance_km"], name="Distance", marker_color="royalblue"))
fig.update_layout(height=300, yaxis_title="km", xaxis_title="Date")
st.plotly_chart(fig, use_container_width=True)

st.subheader("Pace Distribution")
pace_df = routes.dropna(subset=["avg_pace_min_per_km"])
if not pace_df.empty:
    fig = px.histogram(pace_df, x="avg_pace_min_per_km", nbins=20, title="Avg Pace Distribution", color_discrete_sequence=["steelblue"])
    fig.update_layout(xaxis_title="Pace (min/km)", yaxis_title="Count", height=300)
    st.plotly_chart(fig, use_container_width=True)

st.subheader("Elevation Gain Over Time")
ele_df = routes.dropna(subset=["elevation_gain_m"]).sort_values("start_time")
if not ele_df.empty:
    fig = px.bar(ele_df, x="date", y="elevation_gain_m", title="Elevation Gain per Route", color_discrete_sequence=["saddlebrown"])
    fig.update_layout(height=300, yaxis_title="m")
    st.plotly_chart(fig, use_container_width=True)

st.divider()
st.subheader("All Routes Table")
display_cols = ["date_str", "distance_km", "duration_min", "avg_pace_min_per_km", "elevation_gain_m", "avg_speed_ms"]
display_cols = [c for c in display_cols if c in routes.columns]
st.dataframe(routes[display_cols].sort_values("date_str", ascending=False).reset_index(drop=True), use_container_width=True)
