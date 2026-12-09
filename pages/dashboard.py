"""Page 1: University Student Analytics Dashboard."""

from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from src.config import SUBJECTS
from src.database import fetch_all_students
from src.prediction import predict_batch
from src.recommendations import generate_smart_notifications
from src.ui_theme import RISK_COLORS, render_kpi_card, style_matplotlib_figure


st.title("Student Analytics Dashboard")
st.caption("Overall university academic performance, subject trends, and early-warning alerts.")

df = fetch_all_students()
if df.empty:
    st.warning("No student records found in the database.")
    st.stop()

# Sidebar / top filters
col_f1, col_f2 = st.columns(2)
with col_f1:
    selected_subjects = st.multiselect(
        "Filter by Subject",
        options=sorted(df["subject"].unique().tolist()),
        default=sorted(df["subject"].unique().tolist()),
    )
with col_f2:
    semesters = sorted(df["semester"].unique().tolist())
    selected_sems = st.multiselect(
        "Filter by Semester",
        options=semesters,
        default=semesters,
    )

filtered = df[df["subject"].isin(selected_subjects) & df["semester"].isin(selected_sems)]
if filtered.empty:
    st.info("No records match the selected filters.")
    st.stop()

df_preds = predict_batch(filtered)

# Top KPI Cards
total_students = len(df_preds)
avg_attendance = df_preds["attendance"].mean()
avg_marks = df_preds["final_marks"].fillna(df_preds["predicted_marks"]).mean()
at_risk_count = int((df_preds["predicted_risk"] == "High").sum())

k1, k2, k3, k4 = st.columns(4)
with k1:
    render_kpi_card("Total students", f"{total_students:,}")
with k2:
    render_kpi_card("Average attendance", f"{avg_attendance:.0f}%")
with k3:
    render_kpi_card("Average marks", f"{avg_marks:.0f}")
with k4:
    render_kpi_card("At-risk students", f"{at_risk_count:,}", danger=at_risk_count > 0)

st.divider()

# Charts row: Subject-wise performance & Risk distribution
c_left, c_right = st.columns((1.15, 1.0))

with c_left:
    st.subheader("Performance Overview by Subject")
    st.caption("Average marks out of 100 across subjects.")
    subject_order = [s for s in SUBJECTS if s in df_preds["subject"].unique()] + [
        s for s in df_preds["subject"].unique() if s not in SUBJECTS
    ]
    subj_means = (
        df_preds.assign(
            score=df_preds["final_marks"].fillna(df_preds["predicted_marks"])
        )
        .groupby("subject")["score"]
        .mean()
        .reindex(subject_order)
        .dropna()
    )

    fig, ax = plt.subplots(figsize=(6.2, 4.0))
    bars = ax.bar(
        subj_means.index,
        subj_means.values,
        color="#1D6FE8",
        width=0.58,
        edgecolor="none",
    )
    ax.set_ylim(0, 108)
    ax.set_ylabel("Average Marks (/100)")
    ax.grid(axis="y", linestyle=":", alpha=0.35)
    for bar, val in zip(bars, subj_means.values):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            val + 2.0,
            f"{val:.0f}/100",
            ha="center",
            va="bottom",
            fontsize=10,
            fontweight="bold",
            color="#E2E8F0",
        )
    style_matplotlib_figure(fig, ax)
    st.pyplot(fig, use_container_width=True)
    plt.close(fig)

with c_right:
    st.subheader("Student Risk Distribution")
    st.caption("Breakdown across Low, Medium, and High risk tiers.")
    risk_counts = (
        df_preds["predicted_risk"]
        .value_counts()
        .reindex(["Low", "Medium", "High"], fill_value=0)
    )

    fig2, ax2 = plt.subplots(figsize=(5.2, 4.0))
    wedges, _ = ax2.pie(
        risk_counts.values,
        colors=[RISK_COLORS[r] for r in risk_counts.index],
        startangle=90,
        counterclock=False,
        wedgeprops={"width": 0.44, "edgecolor": "#0F172A", "linewidth": 2},
    )
    ax2.set(aspect="equal")
    fig2.patch.set_alpha(0.0)
    st.pyplot(fig2, use_container_width=True)
    plt.close(fig2)

    m1, m2, m3 = st.columns(3)
    m1.metric("Low risk", int(risk_counts["Low"]))
    m2.metric("Medium risk", int(risk_counts["Medium"]))
    m3.metric("High risk", int(risk_counts["High"]))

st.divider()

# Bottom row: Top Performers, At-Risk Watchlist, and Performance Trends by Semester
b1, b2 = st.columns(2)

with b1:
    st.subheader("Top-Performing Students")
    top_df = (
        df_preds.assign(
            score=df_preds["final_marks"].fillna(df_preds["predicted_marks"])
        )
        .sort_values("score", ascending=False)
        .head(8)[
            ["student_id", "subject", "semester", "attendance", "midterm_marks", "score", "expected_grade"]
        ]
        .rename(
            columns={
                "student_id": "Student ID",
                "subject": "Subject",
                "semester": "Sem",
                "attendance": "Attend (%)",
                "midterm_marks": "Midterm",
                "score": "Final/Pred",
                "expected_grade": "Grade",
            }
        )
    )
    st.dataframe(top_df, use_container_width=True, hide_index=True)

with b2:
    st.subheader("Performance Trend by Semester")
    sem_trend = (
        df_preds.groupby("semester")[["attendance", "midterm_marks", "predicted_marks"]]
        .mean()
        .sort_index()
    )
    fig3, ax3 = plt.subplots(figsize=(6.0, 3.3))
    ax3.plot(sem_trend.index, sem_trend["midterm_marks"], marker="o", label="Avg Midterm", color="#94A3B8")
    ax3.plot(sem_trend.index, sem_trend["predicted_marks"], marker="o", label="Avg Predicted Final", color="#38BDF8", linewidth=2.2)
    ax3.set_xlabel("Semester")
    ax3.set_ylabel("Marks (/100)")
    ax3.set_ylim(40, 100)
    ax3.grid(True, linestyle=":", alpha=0.3)
    ax3.legend(frameon=False, labelcolor="#CBD5E1")
    style_matplotlib_figure(fig3, ax3)
    st.pyplot(fig3, use_container_width=True)
    plt.close(fig3)

# Smart Notifications panel
st.subheader("Smart Notifications")
alerts = generate_smart_notifications(df_preds, max_alerts=6)
if not alerts:
    st.success("No critical performance drop alerts for the current filter.")
else:
    for alert in alerts:
        if alert["severity"] == "Critical":
            st.error(f"**{alert['severity']}**: {alert['message']}")
        else:
            st.warning(f"**{alert['severity']}**: {alert['message']}")
