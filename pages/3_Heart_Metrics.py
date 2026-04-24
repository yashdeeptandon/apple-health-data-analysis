import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from metrics import (
    load_records, load_workouts,
    daily_heart_rate, daily_resting_hr, daily_hrv,
    hr_zone_distribution, recovery_score,
)

st.set_page_config(page_title="Heart Metrics", page_icon="❤️", layout="wide")
st.title("❤️ Heart Metrics")

@st.cache_data(ttl=3600)
def _load():
    return load_records(), load_workouts()

records, workouts = _load()

min_date = records["date"].min().date()
max_date = records["date"].max().date()
with st.sidebar:
    st.header("Filters")
    date_range = st.date_input("Date range", value=(min_date, max_date), min_value=min_date, max_value=max_date)

if len(date_range) == 2:
    d0, d1 = pd.Timestamp(date_range[0], tz="UTC"), pd.Timestamp(date_range[1], tz="UTC")
    records = records[(records["date"] >= d0) & (records["date"] <= d1)]

hr_df = daily_heart_rate(records)
rhr_df = daily_resting_hr(records)
hrv_df = daily_hrv(records)
zones = hr_zone_distribution(records)
rec_df = recovery_score(records)

# KPIs
c1, c2, c3, c4 = st.columns(4)
c1.metric("Avg Heart Rate", f"{hr_df['hr_avg'].mean():.0f} bpm")
c2.metric("Avg Resting HR", f"{rhr_df['resting_hr'].mean():.0f} bpm" if not rhr_df.empty else "N/A")
c3.metric("Avg Max HR", f"{hr_df['hr_max'].mean():.0f} bpm")
hrv_val = hrv_df["hrv_avg"].mean() if not hrv_df.empty else None
c4.metric("Avg HRV", f"{hrv_val:.1f} ms" if hrv_val else "N/A")

st.divider()

# HR trend
st.subheader("Heart Rate Trends")
fig = go.Figure()
fig.add_trace(go.Scatter(x=hr_df["date"], y=hr_df["hr_max"], name="Max HR", line=dict(color="red", dash="dot"), opacity=0.6))
fig.add_trace(go.Scatter(x=hr_df["date"], y=hr_df["rolling7_avg"], name="Avg HR (7-day rolling)", line=dict(color="crimson", width=2)))
if not rhr_df.empty:
    rhr_df_plot = rhr_df.copy()
    rhr_df_plot["date"] = pd.to_datetime(rhr_df_plot["date"])
    fig.add_trace(go.Scatter(x=rhr_df_plot["date"], y=rhr_df_plot["resting_hr"], name="Resting HR", line=dict(color="orange", width=2)))
fig.update_layout(height=400, legend=dict(orientation="h"), yaxis_title="bpm")
st.plotly_chart(fig, use_container_width=True)

st.divider()

# HR Zones
st.subheader("Heart Rate Zone Distribution")
col1, col2 = st.columns(2)

with col1:
    if not zones.empty:
        fig_pie = px.pie(
            zones, values="count", names="zone",
            color_discrete_sequence=px.colors.sequential.RdBu,
            title="Overall HR Zone Distribution",
        )
        fig_pie.update_traces(textposition="inside", textinfo="percent+label")
        st.plotly_chart(fig_pie, use_container_width=True)

with col2:
    if not zones.empty:
        fig_bar = px.bar(
            zones, x="zone", y="pct",
            title="Time in Each Zone (%)",
            color="zone",
            color_discrete_sequence=["#4575b4", "#74add1", "#fed976", "#f46d43", "#d73027"],
            text="pct",
        )
        fig_bar.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        fig_bar.update_layout(height=350, showlegend=False)
        st.plotly_chart(fig_bar, use_container_width=True)

st.divider()

# HRV
if not hrv_df.empty:
    st.subheader("Heart Rate Variability (HRV)")
    fig = go.Figure()
    fig.add_trace(go.Bar(x=hrv_df["date"], y=hrv_df["hrv_avg"], name="Daily HRV", marker_color="mediumorchid", opacity=0.5))
    fig.add_trace(go.Scatter(x=hrv_df["date"], y=hrv_df["rolling7"], name="7-day avg", line=dict(color="purple", width=2)))
    fig.update_layout(height=300, legend=dict(orientation="h"), yaxis_title="ms")
    st.plotly_chart(fig, use_container_width=True)
    st.divider()

# Recovery score
if not rec_df.empty:
    st.subheader("Recovery Score")
    rec_df["date"] = pd.to_datetime(rec_df["date"])
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=rec_df["date"], y=rec_df["recovery_score"],
        fill="tozeroy", name="Recovery Score",
        line=dict(color="teal"),
        fillcolor="rgba(0,128,128,0.2)",
    ))
    fig.add_hline(y=70, line_dash="dash", line_color="green", annotation_text="Good recovery (70)")
    fig.add_hline(y=40, line_dash="dash", line_color="orange", annotation_text="Low recovery (40)")
    fig.update_layout(height=300, yaxis=dict(range=[0, 100]), yaxis_title="Score")
    st.plotly_chart(fig, use_container_width=True)

# Blood oxygen
o2_df = records[records["type"] == "OxygenSaturation"].copy()
if not o2_df.empty:
    st.divider()
    st.subheader("Blood Oxygen (SpO2)")
    daily_o2 = o2_df.groupby("date")["value"].mean().reset_index()
    daily_o2["value"] = daily_o2["value"] * 100  # fraction → percentage if needed
    if daily_o2["value"].max() <= 1.5:
        daily_o2["value"] *= 100
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=daily_o2["date"], y=daily_o2["value"], mode="lines+markers", name="SpO2 %", line=dict(color="dodgerblue")))
    fig.add_hline(y=95, line_dash="dash", line_color="red", annotation_text="Low threshold (95%)")
    fig.update_layout(height=300, yaxis=dict(range=[85, 102]), yaxis_title="%")
    st.plotly_chart(fig, use_container_width=True)
