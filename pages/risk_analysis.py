"""Page 4: Risk Analysis - Identify at-risk students, drivers, and smart notifications."""

from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from src.config import FEATURE_DISPLAY_NAMES
from src.database import fetch_all_students
from src.prediction import load_artifacts, predict_batch
from src.recommendations import generate_recommendations, generate_smart_notifications
from src.ui_theme import RISK_COLORS, render_kpi_card, style_matplotlib_figure


st.title("At-Risk Student Analysis")
st.caption("Automatically identify students needing academic support before final exams.")

df = fetch_all_students()
if df.empty:
    st.warning("No student records found.")
    st.stop()

df_preds = predict_batch(df)
_, _, metadata = load_artifacts()

high_df = df_preds[df_preds["predicted_risk"] == "High"]
med_df = df_preds[df_preds["predicted_risk"] == "Medium"]
low_df = df_preds[df_preds["predicted_risk"] == "Low"]

k1, k2, k3, k4 = st.columns(4)
with k1:
    render_kpi_card("High risk students", f"{len(high_df)}", danger=len(high_df) > 0)
with k2:
    render_kpi_card("Medium risk students", f"{len(med_df)}")
with k3:
    render_kpi_card("Low risk students", f"{len(low_df)}")
with k4:
    avg_pass = df_preds["pass_probability"].mean()
    render_kpi_card("Cohort avg pass prob", f"{avg_pass:.1f}%")

st.divider()

# Scatter & Feature Importance
c_left, c_right = st.columns(2)

with c_left:
    st.subheader("Attendance vs Midterm Marks by Risk Tier")
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    for risk_level in ["Low", "Medium", "High"]:
        sub = df_preds[df_preds["predicted_risk"] == risk_level]
        ax.scatter(
            sub["attendance"],
            sub["midterm_marks"],
            label=f"{risk_level} ({len(sub)})",
            color=RISK_COLORS[risk_level],
            alpha=0.82,
            s=42,
            edgecolors="#0F172A",
            linewidth=0.5,
        )
    ax.axvline(65, color="#EF4444", linestyle="--", linewidth=1, alpha=0.6)
    ax.axhline(50, color="#EF4444", linestyle="--", linewidth=1, alpha=0.6)
    ax.set_xlabel("Attendance (%)")
    ax.set_ylabel("Midterm Marks (/100)")
    ax.legend(frameon=False, labelcolor="#CBD5E1")
    ax.grid(True, linestyle=":", alpha=0.3)
    style_matplotlib_figure(fig, ax)
    st.pyplot(fig, use_container_width=True)
    plt.close(fig)

with c_right:
    st.subheader("Global Risk Classification Feature Importance")
    imp_dict = metadata.get("risk_feature_importance", {})
    imp_df = pd.DataFrame(
        [
            {
                "Feature": FEATURE_DISPLAY_NAMES.get(k, k),
                "Importance (%)": round(v * 100, 1),
            }
            for k, v in imp_dict.items()
        ]
    ).sort_values("Importance (%)")

    fig2, ax2 = plt.subplots(figsize=(6.0, 4.0))
    ax2.barh(imp_df["Feature"], imp_df["Importance (%)"], color="#38BDF8", height=0.58)
    ax2.set_xlabel("Relative Importance (%)")
    style_matplotlib_figure(fig2, ax2)
    st.pyplot(fig2, use_container_width=True)
    plt.close(fig2)

st.divider()

# Priority Risk Triage Table
st.subheader("Students Needing Support")
f1, f2 = st.columns(2)
with f1:
    risk_tiers = st.multiselect(
        "Filter Risk Categories",
        ["High", "Medium", "Low"],
        default=["High", "Medium"],
    )
with f2:
    subj_filter = st.multiselect(
        "Filter Subjects",
        sorted(df_preds["subject"].unique().tolist()),
        default=sorted(df_preds["subject"].unique().tolist()),
    )

triage = (
    df_preds[
        df_preds["predicted_risk"].isin(risk_tiers)
        & df_preds["subject"].isin(subj_filter)
    ]
    .sort_values(["high_risk_probability", "predicted_marks"], ascending=[False, True])
)

display_cols = [
    "student_id",
    "subject",
    "attendance",
    "assignment_score",
    "midterm_marks",
    "predicted_marks",
    "expected_grade",
    "pass_probability",
    "predicted_risk",
    "high_risk_probability",
]
st.dataframe(triage[display_cols], use_container_width=True, hide_index=True)

if not triage.empty:
    pick_sid = st.selectbox(
        "Quick Support Action Preview", triage["student_id"].tolist()
    )
    picked_row = triage[triage["student_id"] == pick_sid].iloc[0].to_dict()
    recs = generate_recommendations(picked_row)
    st.info(
        f"**{pick_sid} ({picked_row['subject']}) — {picked_row['predicted_risk']} Risk** | "
        f"Expected Marks: {picked_row['predicted_marks']:.1f}/100 | "
        f"Top Action: {recs[0]['recommendation']}"
    )

st.divider()

st.subheader("Smart Notifications Feed")
alerts = generate_smart_notifications(df_preds, max_alerts=12)
for alert in alerts:
    if alert["severity"] == "Critical":
        st.error(f"**{alert['severity']}** — {alert['message']}")
    else:
        st.warning(f"**{alert['severity']}** — {alert['message']}")
