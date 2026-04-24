import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from metrics import (
    load_records, load_workouts, load_activity_summaries,
    daily_steps, daily_calories, daily_exercise_time,
    workout_day_stats, consistency_score, vo2max_latest,
    activity_ring_completion, generate_insights,
)

st.set_page_config(page_title="Overview", page_icon="📊", layout="wide")
st.title("📊 Overview")

@st.cache_data(ttl=3600)
def _load():
    return load_records(), load_workouts(), load_activity_summaries()

records, workouts, activity = _load()

# Date range filter
min_date = records["date"].min().date()
max_date = records["date"].max().date()
with st.sidebar:
    st.header("Filters")
    date_range = st.date_input("Date range", value=(min_date, max_date), min_value=min_date, max_value=max_date)

if len(date_range) == 2:
    d0, d1 = pd.Timestamp(date_range[0], tz="UTC"), pd.Timestamp(date_range[1], tz="UTC")
    records = records[(records["date"] >= d0) & (records["date"] <= d1)]
    workouts = workouts[(workouts["date"] >= d0) & (workouts["date"] <= d1)]

steps_df = daily_steps(records)
cal_df = daily_calories(records)
ex_df = daily_exercise_time(records)
wk_stats = workout_day_stats(workouts)
score = consistency_score(workouts, records)
vo2 = vo2max_latest(records)

# KPI row
c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Avg Steps/Day", f"{steps_df['steps'].mean():,.0f}", help="Mean daily step count in selected range")
c2.metric("Avg Active Cal/Day", f"{cal_df['active_calories'].mean():,.0f} kcal")
c3.metric("Workout Days", f"{wk_stats['total_workouts']:,}")
c4.metric("Current Streak", f"{wk_stats['current_streak']} days")
c5.metric("VO2 Max", f"{vo2:.1f} ml/kg/min" if vo2 else "N/A")
c6.metric("Consistency Score", f"{score}/100")

st.divider()

# Sparklines
col_left, col_right = st.columns(2)

with col_left:
    fig = go.Figure()
    fig.add_trace(go.Bar(x=steps_df["date"], y=steps_df["steps"], name="Daily Steps", marker_color="steelblue", opacity=0.5))
    fig.add_trace(go.Scatter(x=steps_df["date"], y=steps_df["rolling7"], name="7-day avg", line=dict(color="royalblue", width=2)))
    fig.update_layout(title="Steps", height=250, margin=dict(t=30, b=20), showlegend=True, legend=dict(orientation="h"))
    st.plotly_chart(fig, use_container_width=True)

with col_right:
    fig = go.Figure()
    fig.add_trace(go.Bar(x=cal_df["date"], y=cal_df["active_calories"], name="Active Cal", marker_color="tomato", opacity=0.5))
    fig.add_trace(go.Scatter(x=cal_df["date"], y=cal_df["rolling7_active"], name="7-day avg", line=dict(color="red", width=2)))
    fig.update_layout(title="Active Calories", height=250, margin=dict(t=30, b=20), showlegend=True, legend=dict(orientation="h"))
    st.plotly_chart(fig, use_container_width=True)

st.divider()

# Consistency gauge
fig_gauge = go.Figure(go.Indicator(
    mode="gauge+number",
    value=score,
    title={"text": "30-day Consistency Score"},
    gauge={
        "axis": {"range": [0, 100]},
        "bar": {"color": "royalblue"},
        "steps": [
            {"range": [0, 40], "color": "lightcoral"},
            {"range": [40, 70], "color": "lightyellow"},
            {"range": [70, 100], "color": "lightgreen"},
        ],
    },
))
fig_gauge.update_layout(height=300, margin=dict(t=30, b=20))
st.plotly_chart(fig_gauge, use_container_width=True)

# Activity rings (if available)
ring_df = activity_ring_completion(activity)
if not ring_df.empty:
    st.subheader("Activity Ring Completion")
    ring_recent = ring_df.tail(30)
    col1, col2, col3 = st.columns(3)
    for col, key, label in [
        (col1, "activeEnergyBurned_pct", "Move Ring (%)"),
        (col2, "ExerciseTime_pct", "Exercise Ring (%)"),
        (col3, "StandHours_pct", "Stand Ring (%)"),
    ]:
        if key in ring_recent.columns:
            col.metric(label, f"{ring_recent[key].mean():.0f}% avg (last 30 days)")

# Insights
st.divider()
st.subheader("Insights")
for ins in generate_insights(records, workouts):
    icon = {"green": "✅", "orange": "⚠️", "red": "🚨"}.get(ins["color"], "ℹ️")
    st.markdown(f"{icon} {ins['text']}")
