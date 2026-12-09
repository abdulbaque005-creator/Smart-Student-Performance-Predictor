"""Page 6: Reports & ML Model Evaluation."""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import streamlit as st

from src.database import fetch_all_students
from src.prediction import clear_model_cache, load_artifacts, predict_batch, predict_student_performance
from src.recommendations import generate_recommendations
from src.reporting import (
    build_cohort_pdf_report,
    build_student_pdf_report,
    dataframe_to_csv_bytes,
)
from src.train_model import train_and_evaluate
from src.ui_theme import style_matplotlib_figure


st.title("Reports & Model Evaluation")
st.caption(
    "Compare regression and classification models with separate evaluation metrics, and export CSV/PDF reports."
)

df = fetch_all_students()
if df.empty:
    st.warning("No student records found.")
    st.stop()

df_preds = predict_batch(df)
_, _, metadata = load_artifacts()

# Section 1: Downloadable Cohort & Student Reports
st.subheader("Export Performance Reports")
c1, c2 = st.columns(2)

with c1:
    st.markdown("#### Cohort Performance Report")
    st.write("Includes all student records, predicted final marks, grades, pass probability, and risk tiers.")
    cohort_csv = dataframe_to_csv_bytes(df_preds)
    cohort_pdf = build_cohort_pdf_report(df_preds, metadata)
    b1, b2 = st.columns(2)
    b1.download_button(
        "Download Cohort CSV",
        data=cohort_csv,
        file_name="student_performance_cohort.csv",
        mime="text/csv",
        use_container_width=True,
    )
    b2.download_button(
        "Download Cohort PDF",
        data=cohort_pdf,
        file_name="student_performance_cohort.pdf",
        mime="application/pdf",
        use_container_width=True,
    )

with c2:
    st.markdown("#### Individual Student Report (PDF)")
    default_idx = df["student_id"].tolist().index("STU102") if "STU102" in df["student_id"].values else 0
    selected_sid = st.selectbox("Choose Student", df["student_id"].tolist(), index=default_idx)
    stu_dict = df[df["student_id"] == selected_sid].iloc[0].to_dict()
    stu_pred = predict_student_performance(stu_dict)
    stu_recs = generate_recommendations(stu_dict, stu_pred)
    stu_pdf = build_student_pdf_report(stu_dict, stu_pred, stu_recs)
    st.download_button(
        f"Download {selected_sid} PDF Report",
        data=stu_pdf,
        file_name=f"{selected_sid}_performance_report.pdf",
        mime="application/pdf",
        use_container_width=True,
    )

st.divider()

# Section 2: ML Model Comparison (Separate Regression & Classification Metrics)
st.subheader("ML Model Evaluation & Comparison")
st.caption(
    f"Trained on {metadata['train_rows']} records, evaluated on {metadata['test_rows']} held-out test records "
    "(separate targets and metrics for regression vs classification)."
)

col_reg, col_clf = st.columns(2)

with col_reg:
    st.markdown(f"#### 1. Marks Prediction (Regression)")
    st.success(f"Selected Best Regressor: **{metadata['best_marks_model']}**")
    reg_df = pd.DataFrame(metadata["regression_comparison"]).rename(
        columns={"model": "Model", "mae": "MAE", "rmse": "RMSE", "r2": "R² Score"}
    )
    st.dataframe(reg_df, use_container_width=True, hide_index=True)

with col_clf:
    st.markdown("#### 2. Risk Detection (Classification)")
    st.success(f"Selected Best Classifier: **{metadata['best_risk_model']}**")
    clf_df = pd.DataFrame(metadata["classification_comparison"]).rename(
        columns={
            "model": "Model",
            "accuracy": "Accuracy",
            "precision": "Precision",
            "recall": "Recall",
            "f1_score": "F1 Score",
        }
    )
    st.dataframe(clf_df, use_container_width=True, hide_index=True)

# Confusion Matrix for Best Risk Classifier
st.subheader(f"Confusion Matrix — {metadata['best_risk_model']}")
cm = np.array(metadata["best_risk_confusion_matrix"])
labels = metadata["confusion_matrix_labels"]

fig, ax = plt.subplots(figsize=(5.2, 3.8))
sns.heatmap(
    cm,
    annot=True,
    fmt="d",
    cmap="Blues",
    xticklabels=labels,
    yticklabels=labels,
    cbar=False,
    ax=ax,
)
ax.set_xlabel("Predicted Risk")
ax.set_ylabel("Actual Risk")
style_matplotlib_figure(fig, ax)
st.pyplot(fig, use_container_width=False)
plt.close(fig)

st.divider()

if st.button("Retrain ML Models on Current Database"):
    with st.spinner("Training and evaluating models..."):
        new_meta = train_and_evaluate(df)
        clear_model_cache()
    st.success(
        f"Retrained! Marks model: {new_meta['best_marks_model']} | "
        f"Risk model: {new_meta['best_risk_model']}"
    )
    st.rerun()
