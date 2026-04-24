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
    daily_distance, daily_flights, workout_day_stats,
    activity_ring_completion,
)

st.set_page_config(page_title="Activity", page_icon="🏃", layout="wide")
st.title("🏃 Activity")

@st.cache_data(ttl=3600)
def _load():
    return load_records(), load_workouts(), load_activity_summaries()

records, workouts, activity = _load()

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
dist_df = daily_distance(records)
flights_df = daily_flights(records)
wk_stats = workout_day_stats(workouts)

# KPIs
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Avg Steps/Day", f"{steps_df['steps'].mean():,.0f}")
c2.metric("Avg Active Cal/Day", f"{cal_df['active_calories'].mean():,.0f}")
c3.metric("Avg Exercise Min/Day", f"{ex_df['exercise_min'].mean():.1f}")
c4.metric("Current Streak", f"{wk_stats['current_streak']} days")
c5.metric("Longest Streak", f"{wk_stats['longest_streak']} days")

st.divider()

# Steps trend
st.subheader("Steps")
fig = go.Figure()
fig.add_trace(go.Bar(x=steps_df["date"], y=steps_df["steps"], name="Daily Steps", marker_color="steelblue", opacity=0.5))
fig.add_trace(go.Scatter(x=steps_df["date"], y=steps_df["rolling7"], name="7-day avg", line=dict(color="royalblue", width=2)))
fig.add_hline(y=7500, line_dash="dash", line_color="green", annotation_text="Active threshold (7,500)")
fig.update_layout(height=350, legend=dict(orientation="h"))
st.plotly_chart(fig, use_container_width=True)

# Monthly steps
monthly_steps = steps_df.copy()
monthly_steps["month"] = pd.to_datetime(monthly_steps["date"]).dt.to_period("M").dt.to_timestamp()
monthly_steps = monthly_steps.groupby("month")["steps"].sum().reset_index()
fig_m = px.bar(monthly_steps, x="month", y="steps", title="Monthly Total Steps", color_discrete_sequence=["steelblue"])
fig_m.update_layout(height=300)
st.plotly_chart(fig_m, use_container_width=True)

st.divider()

# Calories
st.subheader("Calories")
fig = go.Figure()
fig.add_trace(go.Bar(x=cal_df["date"], y=cal_df["active_calories"], name="Active Calories", marker_color="tomato", opacity=0.6))
if cal_df["basal_calories"].notna().any():
    fig.add_trace(go.Bar(x=cal_df["date"], y=cal_df["basal_calories"], name="Basal Calories", marker_color="coral", opacity=0.4))
fig.add_trace(go.Scatter(x=cal_df["date"], y=cal_df["rolling7_active"], name="7-day avg (active)", line=dict(color="red", width=2)))
fig.update_layout(barmode="stack", height=350, legend=dict(orientation="h"))
st.plotly_chart(fig, use_container_width=True)

st.divider()

# Exercise time
st.subheader("Exercise Time")
all_days_avg = ex_df["exercise_min"].mean()
workout_days_set = workouts["date"].dt.date.unique()
workout_days_avg = ex_df[ex_df["date"].dt.date.isin(workout_days_set)]["exercise_min"].mean()

col1, col2 = st.columns(2)
col1.metric("Avg Exercise Min/Day (all days)", f"{all_days_avg:.1f} min")
col2.metric("Avg Exercise Min/Day (workout days only)", f"{workout_days_avg:.1f} min")

fig = go.Figure()
fig.add_trace(go.Bar(x=ex_df["date"], y=ex_df["exercise_min"], name="Exercise Min", marker_color="mediumseagreen", opacity=0.6))
fig.add_trace(go.Scatter(x=ex_df["date"], y=ex_df["rolling7"], name="7-day avg", line=dict(color="green", width=2)))
fig.add_hline(y=30, line_dash="dash", line_color="orange", annotation_text="WHO recommendation (30 min)")
fig.update_layout(height=300, legend=dict(orientation="h"))
st.plotly_chart(fig, use_container_width=True)

st.divider()

# Workout frequency heatmap (GitHub-style calendar)
st.subheader("Workout Calendar")
if not workouts.empty:
    wk_cal = workouts.copy()
    wk_cal["date_only"] = wk_cal["date"].dt.date
    wk_cal["count"] = 1
    wk_cal = wk_cal.groupby("date_only")["count"].sum().reset_index()
    wk_cal["date_only"] = pd.to_datetime(wk_cal["date_only"])
    wk_cal["week"] = wk_cal["date_only"].dt.isocalendar().week.astype(int)
    wk_cal["year"] = wk_cal["date_only"].dt.year
    wk_cal["dow"] = wk_cal["date_only"].dt.dayofweek

    fig = px.scatter(
        wk_cal, x="week", y="dow", color="count",
        color_continuous_scale="Greens", size="count",
        hover_data={"date_only": True, "count": True, "week": False, "dow": False},
        facet_row="year",
        title="Workout Frequency Heatmap",
    )
    fig.update_yaxes(tickvals=list(range(7)), ticktext=["Mon","Tue","Wed","Thu","Fri","Sat","Sun"])
    fig.update_layout(height=150 * len(wk_cal["year"].unique()) + 80)
    st.plotly_chart(fig, use_container_width=True)

st.divider()

# Active vs Sedentary
st.subheader("Day Classification")
active_pct = steps_df["active"].mean() * 100
sedentary_pct = steps_df["sedentary"].mean() * 100
moderate_pct = 100 - active_pct - sedentary_pct

fig_pie = px.pie(
    values=[active_pct, moderate_pct, sedentary_pct],
    names=["Active (≥7,500)", "Moderate (5,000–7,499)", "Sedentary (<5,000)"],
    color_discrete_sequence=["green", "orange", "red"],
    title="Day Classification by Steps",
)
st.plotly_chart(fig_pie, use_container_width=True)

# Monthly workout counts
st.divider()
st.subheader("Monthly Workout Counts")
col1, col2 = st.columns(2)

monthly_wk = wk_stats["monthly"]
if not monthly_wk.empty:
    fig = px.bar(monthly_wk, x="date", y="workout_days", title="Workout Days per Month", color_discrete_sequence=["mediumslateblue"])
    fig.update_layout(height=300)
    col1.plotly_chart(fig, use_container_width=True)

yearly_wk = wk_stats["yearly"]
if not yearly_wk.empty:
    fig = px.bar(yearly_wk, x="year", y="workout_days", title="Workout Days per Year", color_discrete_sequence=["slateblue"])
    fig.update_layout(height=300)
    col2.plotly_chart(fig, use_container_width=True)

# Activity rings
ring_df = activity_ring_completion(activity)
if not ring_df.empty:
    st.divider()
    st.subheader("Activity Rings Completion")
    ring_df["date"] = pd.to_datetime(ring_df["date"])
    ring_plot = ring_df.copy()

    pct_cols = [c for c in ring_plot.columns if c.endswith("_pct")]
    if pct_cols:
        fig = go.Figure()
        color_map = {"activeEnergyBurned_pct": "red", "ExerciseTime_pct": "green", "StandHours_pct": "blue"}
        label_map = {"activeEnergyBurned_pct": "Move Ring", "ExerciseTime_pct": "Exercise Ring", "StandHours_pct": "Stand Ring"}
        for col in pct_cols:
            if col in ring_plot.columns:
                fig.add_trace(go.Scatter(
                    x=ring_plot["date"], y=ring_plot[col],
                    name=label_map.get(col, col),
                    line=dict(color=color_map.get(col, "gray")),
                ))
        fig.add_hline(y=100, line_dash="dash", line_color="black", annotation_text="Goal")
        fig.update_layout(height=350, title="Ring Completion % Over Time", legend=dict(orientation="h"))
        st.plotly_chart(fig, use_container_width=True)

        closed_days = ring_df["all_rings_closed"].sum() if "all_rings_closed" in ring_df.columns else 0
        st.metric("Days with All 3 Rings Closed", f"{closed_days:,}")
