import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from scipy import stats
from metrics import (
    load_records, load_workouts,
    vo2max_trend, training_load, vo2max_latest,
)

st.set_page_config(page_title="Performance", page_icon="🏆", layout="wide")
st.title("🏆 Performance")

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
    workouts = workouts[(workouts["date"] >= d0) & (workouts["date"] <= d1)]

vo2 = vo2max_latest(records)
tl = training_load(workouts)

# KPIs
c1, c2, c3, c4 = st.columns(4)
c1.metric("Latest VO2 Max", f"{vo2:.1f} ml/kg/min" if vo2 else "N/A")
c2.metric("Total Workouts", f"{len(workouts):,}")
if not tl.empty:
    c3.metric("Avg Weekly Load", f"{tl['weekly_load'].mean():,.0f}")
    c4.metric("Load Spikes Detected", f"{tl['spike'].sum()}")

st.divider()

# VO2 Max trend
st.subheader("VO2 Max Trend")
v2_result = vo2max_trend(records)
if isinstance(v2_result, tuple):
    v2_daily, v2_monthly = v2_result
else:
    v2_daily = v2_result
    v2_monthly = pd.DataFrame()

if not v2_daily.empty:
    v2_daily["date"] = pd.to_datetime(v2_daily["date"])
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=v2_daily["date"], y=v2_daily["vo2max"], mode="markers", name="VO2 Max readings", marker=dict(color="steelblue", size=6)))

    # Trendline
    x_num = np.arange(len(v2_daily))
    slope, intercept, r, p, _ = stats.linregress(x_num, v2_daily["vo2max"])
    trendline = slope * x_num + intercept
    fig.add_trace(go.Scatter(x=v2_daily["date"], y=trendline, name=f"Trend (slope={slope*30:.3f}/mo)", line=dict(color="red", dash="dash")))

    if not v2_monthly.empty:
        fig.add_trace(go.Scatter(x=v2_monthly["month"], y=v2_monthly["monthly_avg"], name="Monthly avg", mode="lines+markers", line=dict(color="darkblue", width=2)))

    fig.update_layout(height=400, yaxis_title="ml/kg/min", legend=dict(orientation="h"))
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("No VO2 Max data available in selected range.")

st.divider()

# Training load
st.subheader("Weekly Training Load")
if not tl.empty:
    colors = ["red" if spike else "steelblue" for spike in tl["spike"]]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=tl["date"], y=tl["weekly_load"], name="Weekly Load", marker_color=colors))

    rolling4 = tl["weekly_load"].rolling(4, min_periods=1).mean()
    fig.add_trace(go.Scatter(x=tl["date"], y=rolling4, name="4-week rolling avg", line=dict(color="orange", width=2)))

    spike_weeks = tl[tl["spike"]]
    if not spike_weeks.empty:
        fig.add_trace(go.Scatter(
            x=spike_weeks["date"], y=spike_weeks["weekly_load"],
            mode="markers", name="Spike (>20%)",
            marker=dict(color="red", size=12, symbol="star"),
        ))

    fig.update_layout(height=400, yaxis_title="Load (HR × min)", legend=dict(orientation="h"))
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("Insufficient workout data with heart rate to compute training load.")

st.divider()

# Workout type breakdown
st.subheader("Workout Type Breakdown")
if not workouts.empty:
    wk_types = workouts.groupby("workoutActivityType").agg(
        count=("workoutActivityType", "count"),
        total_cal=("activeCalories", "sum"),
        total_min=("duration", "sum"),
    ).reset_index().sort_values("count", ascending=False)

    col1, col2 = st.columns(2)
    with col1:
        fig = px.bar(wk_types, x="workoutActivityType", y="count",
                     title="Workout Count by Type", color="workoutActivityType",
                     labels={"workoutActivityType": "Type", "count": "Count"})
        fig.update_layout(showlegend=False, height=350, xaxis_tickangle=-30)
        st.plotly_chart(fig, use_container_width=True)
    with col2:
        fig = px.pie(wk_types, values="total_min", names="workoutActivityType",
                     title="Time Distribution by Workout Type")
        st.plotly_chart(fig, use_container_width=True)

st.divider()

# Best performances
st.subheader("Personal Bests")
if not workouts.empty:
    bests = []
    if workouts["duration"].notna().any():
        best_duration = workouts.loc[workouts["duration"].idxmax()]
        bests.append({"Metric": "Longest Workout", "Value": f"{best_duration['duration']:.0f} min",
                      "Date": str(best_duration["date"].date()), "Type": best_duration["workoutActivityType"]})
    if workouts["activeCalories"].notna().any():
        best_cal = workouts.loc[workouts["activeCalories"].idxmax()]
        bests.append({"Metric": "Most Calories in a Workout", "Value": f"{best_cal['activeCalories']:.0f} kcal",
                      "Date": str(best_cal["date"].date()), "Type": best_cal["workoutActivityType"]})
    if workouts["totalDistance"].notna().any():
        best_dist = workouts.loc[workouts["totalDistance"].idxmax()]
        bests.append({"Metric": "Longest Distance", "Value": f"{best_dist['totalDistance']:.2f} km",
                      "Date": str(best_dist["date"].date()), "Type": best_dist["workoutActivityType"]})
    if vo2:
        bests.append({"Metric": "Best VO2 Max", "Value": f"{vo2:.1f} ml/kg/min", "Date": "Latest", "Type": "—"})

    if bests:
        st.table(pd.DataFrame(bests).set_index("Metric"))

# Monthly summary table
st.divider()
st.subheader("Monthly Workout Summary")
if not workouts.empty:
    workouts["month"] = workouts["date"].dt.to_period("M").dt.to_timestamp()
    monthly_summary = workouts.groupby("month").agg(
        workout_days=("date", lambda x: x.dt.date.nunique()),
        total_min=("duration", "sum"),
        total_cal=("activeCalories", "sum"),
        avg_hr=("heartRateAvg", "mean"),
    ).reset_index()
    monthly_summary.columns = ["Month", "Workout Days", "Total Min", "Total Cal", "Avg HR"]
    monthly_summary["Month"] = monthly_summary["Month"].dt.strftime("%Y-%m")
    st.dataframe(monthly_summary.set_index("Month"), use_container_width=True)
