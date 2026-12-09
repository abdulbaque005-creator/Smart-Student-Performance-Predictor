"""Page 5: Personalized Improvement Plans & AI Weekly Study Planner."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.database import fetch_all_students
from src.prediction import predict_student_performance
from src.recommendations import generate_recommendations, generate_weekly_study_plan
from src.reporting import dataframe_to_csv_bytes
from src.ui_theme import render_risk_badge


st.title("Personalized Improvement Plans")
st.caption(
    "Actionable recommendations and an AI Weekly Study Planner tailored to each student's weak areas."
)

df = fetch_all_students()
if df.empty:
    st.warning("No student records available.")
    st.stop()

source_options = ["Select Existing Student"]
if "last_prediction_input" in st.session_state:
    source_options.insert(0, "Use Latest Custom Prediction")

source = st.radio("Student Profile Source", source_options, horizontal=True)

if source == "Use Latest Custom Prediction":
    student = dict(st.session_state["last_prediction_input"])
    prediction = dict(st.session_state["last_prediction_result"])
else:
    default_idx = df["student_id"].tolist().index("STU102") if "STU102" in df["student_id"].values else 0
    sid = st.selectbox("Select Student ID", df["student_id"].tolist(), index=default_idx)
    student = df[df["student_id"] == sid].iloc[0].to_dict()
    prediction = predict_student_performance(student)

# Student Header Card
h1, h2, h3, h4 = st.columns((1.5, 1.0, 1.0, 1.0))
with h1:
    st.subheader(f"{student.get('student_id', 'CUSTOM')} — {student['subject']}")
    st.markdown(render_risk_badge(prediction["risk_category"]), unsafe_allow_html=True)
with h2:
    st.metric("Attendance", f"{student['attendance']:.1f}%")
with h3:
    st.metric("Midterm Marks", f"{student['midterm_marks']:.1f}/100")
with h4:
    st.metric(
        "Predicted Final",
        f"{prediction['expected_marks']:.1f}/100 ({prediction['expected_grade']})",
    )

st.divider()

# Problem -> Recommendation Table
st.subheader("Tailored Improvement Recommendations")
recs = generate_recommendations(student, prediction)
rec_df = pd.DataFrame(recs).rename(
    columns={
        "priority": "Priority",
        "problem": "Identified Concern",
        "recommendation": "Recommended Action",
    }
)
st.dataframe(rec_df, use_container_width=True, hide_index=True)

st.divider()

# AI Weekly Study Planner
st.subheader("AI Study Planner — Weekly Schedule")
target_hours = st.slider(
    "Target Daily Study Hours",
    min_value=1.5,
    max_value=8.0,
    value=float(round(min(5.5, max(2.5, float(student["study_hours"]) + 1.5)), 1)),
    step=0.5,
)
study_plan_df = generate_weekly_study_plan(student, target_hours_per_day=target_hours)
st.dataframe(study_plan_df, use_container_width=True, hide_index=True)

total_weekly_hrs = study_plan_df["Duration (hrs)"].sum()
st.info(
    f"Total planned weekly study time: **{total_weekly_hrs:.1f} hours/week** "
    f"(up from **{float(student['study_hours']) * 7:.1f} hours/week** baseline)."
)

st.download_button(
    label="Download Weekly Study Plan (CSV)",
    data=dataframe_to_csv_bytes(study_plan_df),
    file_name=f"{student.get('student_id', 'student')}_study_plan.csv",
    mime="text/csv",
)
