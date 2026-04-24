import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from metrics import load_ecg

st.set_page_config(page_title="ECG", page_icon="🫀", layout="wide")
st.title("🫀 ECG Recordings")

DATA_DIR = Path(__file__).parent.parent / "data"
WAVEFORM_DIR = DATA_DIR / "ecg_waveforms"


@st.cache_data(ttl=3600)
def _load():
    return load_ecg()


ecg = _load()

if ecg.empty:
    st.info("No ECG data found. Run `python src/parse_ecg.py` to generate it.")
    st.stop()

ecg = ecg.copy()
ecg["recorded_date"] = pd.to_datetime(ecg["recorded_date"], utc=True, errors="coerce")
ecg["date"] = pd.to_datetime(ecg["date"], utc=True, errors="coerce")
ecg["date_str"] = ecg["recorded_date"].apply(lambda x: str(x)[:16] if pd.notna(x) else "Unknown")

# KPIs
c1, c2, c3 = st.columns(3)
c1.metric("Total ECG Recordings", len(ecg))
c2.metric("Classifications", ecg["classification"].nunique())
most_common = ecg["classification"].mode()[0] if not ecg["classification"].isna().all() else "N/A"
c3.metric("Most Common Classification", most_common)

st.divider()

# Classification distribution
st.subheader("Classification Distribution")
col1, col2 = st.columns(2)

class_counts = ecg["classification"].value_counts().reset_index()
class_counts.columns = ["classification", "count"]

color_map = {
    "Sinus Rhythm": "green",
    "Atrial Fibrillation": "red",
    "High Heart Rate": "orange",
    "Low Heart Rate": "blue",
    "Inconclusive": "gray",
}
colors = [color_map.get(c, "steelblue") for c in class_counts["classification"]]

with col1:
    fig = px.pie(class_counts, values="count", names="classification",
                 title="Classification Pie Chart",
                 color="classification",
                 color_discrete_map=color_map)
    st.plotly_chart(fig, use_container_width=True)

with col2:
    fig = px.bar(class_counts, x="classification", y="count",
                 title="Classification Counts",
                 color="classification",
                 color_discrete_map=color_map)
    fig.update_layout(showlegend=False, height=350)
    st.plotly_chart(fig, use_container_width=True)

st.divider()

# Recordings over time
st.subheader("Recordings Over Time")
ecg_sorted = ecg.sort_values("recorded_date")
ecg_sorted["month"] = ecg_sorted["recorded_date"].dt.to_period("M").dt.to_timestamp()
monthly_ecg = ecg_sorted.groupby(["month", "classification"]).size().reset_index(name="count")

fig = px.bar(monthly_ecg, x="month", y="count", color="classification",
             color_discrete_map=color_map,
             title="ECG Recordings per Month",
             labels={"month": "Month", "count": "Count"})
fig.update_layout(height=300, legend=dict(orientation="h"))
st.plotly_chart(fig, use_container_width=True)

st.divider()

# Waveform viewer
st.subheader("ECG Waveform Viewer")
ecg_options = ecg.apply(lambda r: f"{r['date_str']} — {r['classification']}", axis=1).tolist()
selected_idx = st.selectbox("Select a recording", range(len(ecg_options)), format_func=lambda i: ecg_options[i])
selected = ecg.iloc[selected_idx]

col1, col2, col3, col4 = st.columns(4)
col1.metric("Date", selected["date_str"])
col2.metric("Classification", selected["classification"] or "Unknown")
col3.metric("Device", selected["device"] or "Unknown")
col4.metric("Duration", f"{selected['duration_sec']:.1f} sec" if pd.notna(selected.get("duration_sec")) else "N/A")

if selected.get("symptoms"):
    st.info(f"Symptoms reported: {selected['symptoms']}")

# Load waveform
waveform_path = WAVEFORM_DIR / (Path(selected["filename"]).stem + ".npy")
if waveform_path.exists():
    waveform = np.load(waveform_path)
    sample_rate = int(selected.get("sample_rate_hz", 512))

    # Time zoom
    max_sec = len(waveform) / sample_rate
    zoom = st.slider("Zoom (seconds to display)", 1, max(1, int(max_sec)), min(10, int(max_sec)))
    n_samples = zoom * sample_rate
    t = np.linspace(0, zoom, n_samples)
    v_slice = waveform[:n_samples]

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=t, y=v_slice, mode="lines", name="Lead I", line=dict(color="crimson", width=1)))
    fig.update_layout(
        title=f"ECG Waveform — {selected['classification']}",
        xaxis_title="Time (s)",
        yaxis_title="Voltage (µV)",
        height=350,
    )
    st.plotly_chart(fig, use_container_width=True)
else:
    st.warning(f"Waveform file not found: {waveform_path.name}")

st.divider()

# Metadata table
st.subheader("All ECG Recordings")
display = ecg[["date_str", "classification", "symptoms", "device", "software_version", "duration_sec", "sample_rate_hz"]].copy()
display.columns = ["Date", "Classification", "Symptoms", "Device", "SW Version", "Duration (s)", "Sample Rate"]
st.dataframe(display.sort_values("Date", ascending=False).reset_index(drop=True), use_container_width=True)
