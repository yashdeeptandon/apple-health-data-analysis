"""Apple Health Dashboard — main entry point.

Run: streamlit run app.py
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "src"))

import streamlit as st

st.set_page_config(
    page_title="Apple Health Dashboard",
    page_icon="🏃",
    layout="wide",
    initial_sidebar_state="expanded",
)

DATA_DIR = Path(__file__).parent / "data"
REQUIRED = ["records.parquet", "workouts.parquet", "activity_summaries.parquet"]


def run_etl():
    import parse_xml
    import parse_routes
    import parse_ecg
    parse_xml.run()
    parse_routes.parse_routes()
    parse_ecg.parse_ecg()


if not all((DATA_DIR / f).exists() for f in REQUIRED):
    st.title("🏃 Apple Health Dashboard")
    st.info("First run: parsing your Apple Health export. This takes 2–4 minutes...")
    with st.spinner("Parsing export.xml (streaming ~1.1 GB) ..."):
        run_etl()
    st.success("Data ready! Reloading...")
    st.rerun()

st.title("🏃 Apple Health Dashboard")
st.markdown(
    "Use the **sidebar** to navigate between sections. "
    "All charts respect the global date range filter."
)

import pandas as pd
from metrics import (
    load_records, load_workouts, load_activity_summaries,
    daily_steps, daily_calories, workout_day_stats,
    consistency_score, vo2max_latest, generate_insights,
)

@st.cache_data(ttl=3600)
def _load():
    rec = load_records()
    wk = load_workouts()
    act = load_activity_summaries()
    return rec, wk, act

records, workouts, activity = _load()

# Quick KPIs on the landing page
steps_df = daily_steps(records)
cal_df = daily_calories(records)
wk_stats = workout_day_stats(workouts)
score = consistency_score(workouts, records)
vo2 = vo2max_latest(records)

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Avg Steps/Day", f"{steps_df['steps'].mean():,.0f}")
col2.metric("Avg Active Cal/Day", f"{cal_df['active_calories'].mean():,.0f} kcal")
col3.metric("Total Workouts", f"{wk_stats['total_workouts']:,}")
col4.metric("Latest VO2 Max", f"{vo2:.1f}" if vo2 else "N/A")
col5.metric("Consistency Score", f"{score}/100")

st.divider()
st.subheader("Auto-generated Insights")
insights = generate_insights(records, workouts)
for ins in insights:
    color = {"green": "✅", "orange": "⚠️", "red": "🚨"}.get(ins["color"], "ℹ️")
    st.markdown(f"{color} {ins['text']}")

st.divider()
st.markdown("Navigate to detailed pages using the sidebar ➡️")
