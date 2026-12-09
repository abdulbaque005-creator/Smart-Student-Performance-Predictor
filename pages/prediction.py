"""Page 3: Performance Prediction with Explainable AI and Trajectory Forecast."""

from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from src.config import SUBJECTS
from src.database import fetch_all_students, fetch_prediction_history, log_prediction
from src.prediction import predict_student_performance
from src.recommendations import generate_recommendations
from src.ui_theme import render_risk_badge, style_matplotlib_figure


st.title("Performance Prediction")
st.caption(
    "Predict expected final exam marks, grade, pass probability, risk category, and Explainable AI drivers."
)

df = fetch_all_students()

mode = st.radio(
    "Input Source",
    ["Load Existing Student", "Enter Custom Student Details"],
    horizontal=True,
)

defaults = {
    "student_id": "STU102",
    "subject": "Maths",
    "attendance": 52.0,
    "assignment_score": 40.0,
    "midterm_marks": 38.0,
    "study_hours": 1.0,
    "previous_gpa": 4.90,
    "class_participation": 3.5,
}

if mode == "Load Existing Student" and not df.empty:
    default_idx = df["student_id"].tolist().index("STU102") if "STU102" in df["student_id"].values else 0
    selected_id = st.selectbox("Select Student", df["student_id"].tolist(), index=default_idx)
    row = df[df["student_id"] == selected_id].iloc[0]
    defaults = {
        "student_id": str(row["student_id"]),
        "subject": str(row["subject"]),
        "attendance": float(row["attendance"]),
        "assignment_score": float(row["assignment_score"]),
        "midterm_marks": float(row["midterm_marks"]),
        "study_hours": float(row["study_hours"]),
        "previous_gpa": float(row["previous_gpa"]),
        "class_participation": float(row["class_participation"]),
    }

with st.form("prediction_form"):
    c1, c2, c3 = st.columns(3)
    with c1:
        student_id = st.text_input("Student ID", value=defaults["student_id"])
        subject_opts = SUBJECTS if defaults["subject"] in SUBJECTS else [defaults["subject"]] + SUBJECTS
        subject = st.selectbox(
            "Subject",
            options=subject_opts,
            index=subject_opts.index(defaults["subject"]),
        )
        attendance = st.slider("Attendance (%)", 0.0, 100.0, float(defaults["attendance"]), 0.5)
    with c2:
        assignment_score = st.slider(
            "Assignment Score (/100)", 0.0, 100.0, float(defaults["assignment_score"]), 0.5
        )
        midterm_marks = st.slider(
            "Midterm Marks (/100)", 0.0, 100.0, float(defaults["midterm_marks"]), 0.5
        )
        study_hours = st.slider(
            "Daily Study Hours", 0.0, 12.0, float(defaults["study_hours"]), 0.5
        )
    with c3:
        previous_gpa = st.slider(
            "Previous CGPA (0-10.0)", 0.0, 10.0, float(defaults["previous_gpa"]), 0.05
        )
        class_participation = st.slider(
            "Class Participation (0-10)", 0.0, 10.0, float(defaults["class_participation"]), 0.5
        )
        save_to_history = st.checkbox("Log prediction to SQLite history", value=True)

    run_pred = st.form_submit_button("Predict Performance", type="primary")

student_input = {
    "student_id": student_id.strip() or "CUSTOM",
    "subject": subject,
    "attendance": attendance,
    "assignment_score": assignment_score,
    "midterm_marks": midterm_marks,
    "study_hours": study_hours,
    "previous_gpa": previous_gpa,
    "class_participation": class_participation,
}

result = predict_student_performance(student_input)
st.session_state["last_prediction_input"] = student_input
st.session_state["last_prediction_result"] = result

if run_pred and save_to_history:
    log_prediction(
        student_id=student_input["student_id"],
        predicted_marks=result["expected_marks"],
        expected_grade=result["expected_grade"],
        pass_probability=result["pass_probability"],
        predicted_risk=result["risk_category"],
    )
    st.toast(f"Logged prediction for {student_input['student_id']}")

st.divider()

# Predicted Outcome Summary Card
head_col1, head_col2 = st.columns((3, 1))
with head_col1:
    st.subheader(f"Predicted Outcome — {student_input['student_id']} ({subject})")
with head_col2:
    st.markdown(render_risk_badge(result["risk_category"]), unsafe_allow_html=True)

m1, m2, m3, m4 = st.columns(4)
m1.metric("Expected Final Marks", f"{result['expected_marks']:.1f} / 100")
m2.metric("Expected Grade", result["expected_grade"])
m3.metric("Pass Probability", f"{result['pass_probability']:.1f}%")
m4.metric(
    "Trend vs Midterm",
    result["performance_trend"],
    delta=f"{result['marks_delta_vs_midterm']:+.1f} pts",
)

# Risk confidence & Explainable AI
col_xai, col_forecast = st.columns(2)

with col_xai:
    st.subheader("Explainable AI — Why This Risk Score?")
    st.caption("Feature contributions relative to low-risk student benchmarks.")
    exp_df = pd.DataFrame(result["explanations"]).sort_values("risk_impact_score")

    fig, ax = plt.subplots(figsize=(6.0, 3.8))
    colors = ["#EF4444" if v > 0 else "#10B981" for v in exp_df["risk_impact_score"]]
    ax.barh(exp_df["display_name"], exp_df["risk_impact_score"], color=colors, height=0.58)
    ax.axvline(0, color="#94A3B8", linewidth=1)
    ax.set_xlabel("Risk Contribution (+ increases risk, - reduces risk)")
    style_matplotlib_figure(fig, ax)
    st.pyplot(fig, use_container_width=True)
    plt.close(fig)

    for item in result["explanations"][:4]:
        icon = "🔴" if item["status"] == "Risk Driver" else ("🟢" if item["status"] == "Protective Factor" else "⚪")
        st.write(f"{icon} **{item['status']}**: {item['summary']}")

with col_forecast:
    st.subheader("Performance Forecast (With Improvement Plan)")
    st.caption("Projected marks trajectory as study habits and attendance improve.")
    forecast_df = pd.DataFrame(result["forecast"])

    fig2, ax2 = plt.subplots(figsize=(6.0, 3.8))
    ax2.plot(
        forecast_df["milestone"],
        forecast_df["projected_marks"],
        marker="o",
        linewidth=2.5,
        color="#38BDF8",
    )
    ax2.fill_between(
        range(len(forecast_df)),
        forecast_df["projected_marks"],
        alpha=0.18,
        color="#38BDF8",
    )
    for idx, row_f in forecast_df.iterrows():
        ax2.text(
            idx,
            row_f["projected_marks"] + 2.0,
            f"{row_f['projected_marks']:.1f} ({row_f['projected_grade']})",
            ha="center",
            fontsize=9,
            color="#E2E8F0",
        )
    ax2.set_ylim(0, 108)
    ax2.set_ylabel("Projected Marks (/100)")
    ax2.tick_params(axis="x", rotation=15)
    ax2.grid(True, linestyle=":", alpha=0.3)
    style_matplotlib_figure(fig2, ax2)
    st.pyplot(fig2, use_container_width=True)
    plt.close(fig2)

    st.dataframe(forecast_df, use_container_width=True, hide_index=True)

st.divider()

# Quick Suggested Actions
st.subheader("Immediate Suggested Actions")
recs = generate_recommendations(student_input, result)
for rec in recs:
    st.markdown(f"- **[{rec['priority']} Priority]** {rec['problem']} → {rec['recommendation']}")

# Recent prediction history
with st.expander("Recent Logged Predictions (SQLite)"):
    history_df = fetch_prediction_history(limit=15)
    if history_df.empty:
        st.info("No predictions logged yet.")
    else:
        st.dataframe(history_df, use_container_width=True, hide_index=True)
