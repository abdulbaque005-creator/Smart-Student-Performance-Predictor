"""Inference, Explainable AI, and performance forecasting utilities."""

from __future__ import annotations

import json
import math
from functools import lru_cache
import joblib
import numpy as np
import pandas as pd

from src.config import (
    FEATURE_COLUMNS,
    FEATURE_DISPLAY_NAMES,
    MARKS_MODEL_PATH,
    METADATA_PATH,
    NUMERIC_FEATURES,
    PASS_THRESHOLD,
    RISK_MODEL_PATH,
    marks_to_grade,
)
from src.preprocessing import extract_features
from src.train_model import train_and_evaluate


def ensure_models_trained() -> None:
    """Train models automatically if model artifacts are not yet present."""
    if (
        not MARKS_MODEL_PATH.exists()
        or not RISK_MODEL_PATH.exists()
        or not METADATA_PATH.exists()
    ):
        train_and_evaluate()


@lru_cache(maxsize=1)
def load_artifacts() -> tuple[object, object, dict]:
    """Load and cache trained marks regressor, risk classifier, and metadata."""
    ensure_models_trained()
    marks_model = joblib.load(MARKS_MODEL_PATH)
    risk_model = joblib.load(RISK_MODEL_PATH)
    metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
    return marks_model, risk_model, metadata


def clear_model_cache() -> None:
    """Clear cached models after retraining."""
    load_artifacts.cache_clear()


def _normal_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def compute_pass_probability(predicted_marks: float, rmse: float) -> float:
    """Estimate probability of scoring >= PASS_THRESHOLD using model error distribution."""
    sigma = max(rmse, 2.0)
    z_score = (predicted_marks - PASS_THRESHOLD) / sigma
    prob = _normal_cdf(z_score)
    return round(float(np.clip(prob, 0.001, 0.999)) * 100.0, 1)


def explain_risk_factors(student_input: dict, metadata: dict) -> list[dict]:
    """Compute feature-level risk drivers and protective factors for Explainable AI."""
    importances = metadata.get("risk_feature_importance", {})
    stats = metadata.get("feature_stats", {})

    explanations: list[dict] = []
    for feat in NUMERIC_FEATURES:
        val = float(student_input[feat])
        feat_stat = stats.get(feat, {"mean": val, "std": 1.0, "low_risk_mean": val})
        benchmark = float(feat_stat["low_risk_mean"])
        std = max(float(feat_stat["std"]), 1e-3)
        weight = float(importances.get(feat, 1.0 / len(NUMERIC_FEATURES)))

        # Positive deficit means student is below the low-risk benchmark (higher risk)
        deficit_z = (benchmark - val) / std
        risk_contribution = deficit_z * weight * 100.0

        if deficit_z > 0.35:
            status = "Risk Driver"
            summary = (
                f"{FEATURE_DISPLAY_NAMES[feat]} ({val:.1f}) is below the "
                f"low-risk average ({benchmark:.1f})."
            )
        elif deficit_z < -0.25:
            status = "Protective Factor"
            summary = (
                f"{FEATURE_DISPLAY_NAMES[feat]} ({val:.1f}) exceeds the "
                f"low-risk average ({benchmark:.1f})."
            )
        else:
            status = "Neutral"
            summary = (
                f"{FEATURE_DISPLAY_NAMES[feat]} ({val:.1f}) is near the "
                f"low-risk average ({benchmark:.1f})."
            )

        explanations.append(
            {
                "feature": feat,
                "display_name": FEATURE_DISPLAY_NAMES[feat],
                "value": round(val, 2),
                "benchmark": round(benchmark, 2),
                "importance": round(weight * 100.0, 1),
                "risk_impact_score": round(risk_contribution, 2),
                "status": status,
                "summary": summary,
            }
        )

    explanations.sort(key=lambda item: abs(item["risk_impact_score"]), reverse=True)
    return explanations


def simulate_performance_forecast(student_input: dict) -> list[dict]:
    """Forecast marks trajectory across baseline and progressive improvement milestones."""
    marks_model, risk_model, _ = load_artifacts()

    scenarios = [
        ("Current Trajectory", 0.0, 0.0, 0.0, 0.0),
        ("Week 2 (+Study & Assignments)", 4.0, 8.0, 1.0, 0.8),
        ("Week 4 (+Attendance & Practice)", 10.0, 15.0, 1.5, 1.5),
        ("Finals Target (Full Plan)", 16.0, 22.0, 2.0, 2.0),
    ]

    forecast: list[dict] = []
    for label, d_att, d_assign, d_hours, d_part in scenarios:
        modified = dict(student_input)
        modified["attendance"] = min(100.0, float(student_input["attendance"]) + d_att)
        modified["assignment_score"] = min(100.0, float(student_input["assignment_score"]) + d_assign)
        modified["study_hours"] = min(10.0, float(student_input["study_hours"]) + d_hours)
        modified["class_participation"] = min(
            10.0, float(student_input["class_participation"]) + d_part
        )
        X_row = extract_features(pd.DataFrame([modified]))
        pred_marks = float(np.clip(marks_model.predict(X_row)[0], 0, 100))
        pred_risk = str(risk_model.predict(X_row)[0])
        forecast.append(
            {
                "milestone": label,
                "projected_marks": round(pred_marks, 1),
                "projected_grade": marks_to_grade(pred_marks),
                "projected_risk": pred_risk,
            }
        )
    return forecast


def predict_student_performance(student_input: dict) -> dict:
    """Run full marks prediction, risk classification, and explainability for one student."""
    marks_model, risk_model, metadata = load_artifacts()

    row_df = pd.DataFrame([{col: student_input[col] for col in FEATURE_COLUMNS}])
    X_row = extract_features(row_df)

    expected_marks = float(np.clip(marks_model.predict(X_row)[0], 0, 100))
    expected_marks = round(expected_marks, 1)
    expected_grade = marks_to_grade(expected_marks)

    best_reg_name = metadata["best_marks_model"]
    reg_rmse = next(
        (r["rmse"] for r in metadata["regression_comparison"] if r["model"] == best_reg_name),
        3.5,
    )
    pass_probability = compute_pass_probability(expected_marks, reg_rmse)

    midterm = float(student_input["midterm_marks"])
    delta = round(expected_marks - midterm, 1)
    if delta >= 3.0:
        trend = "Improving"
    elif delta <= -3.0:
        trend = "Declining"
    else:
        trend = "Stable"

    risk_category = str(risk_model.predict(X_row)[0])
    classes = list(risk_model.classes_)
    probs = risk_model.predict_proba(X_row)[0]
    risk_probabilities = {
        cls: round(float(prob) * 100.0, 1) for cls, prob in zip(classes, probs)
    }

    explanations = explain_risk_factors(student_input, metadata)
    forecast = simulate_performance_forecast(student_input)

    return {
        "expected_marks": expected_marks,
        "expected_grade": expected_grade,
        "pass_probability": pass_probability,
        "marks_delta_vs_midterm": delta,
        "performance_trend": trend,
        "risk_category": risk_category,
        "risk_probabilities": risk_probabilities,
        "explanations": explanations,
        "forecast": forecast,
    }


def predict_batch(df: pd.DataFrame) -> pd.DataFrame:
    """Predict expected marks, grades, pass probability, and risk category for a dataframe."""
    marks_model, risk_model, metadata = load_artifacts()
    X = extract_features(df)

    best_reg_name = metadata["best_marks_model"]
    reg_rmse = next(
        (r["rmse"] for r in metadata["regression_comparison"] if r["model"] == best_reg_name),
        3.5,
    )

    pred_marks = np.clip(marks_model.predict(X), 0, 100)
    pred_risk = risk_model.predict(X)
    risk_probs = risk_model.predict_proba(X)
    classes = list(risk_model.classes_)
    high_idx = classes.index("High") if "High" in classes else 0

    result = df.copy()
    result["predicted_marks"] = np.round(pred_marks, 1)
    result["expected_grade"] = [marks_to_grade(m) for m in result["predicted_marks"]]
    result["pass_probability"] = [
        compute_pass_probability(m, reg_rmse) for m in result["predicted_marks"]
    ]
    result["predicted_risk"] = pred_risk
    result["high_risk_probability"] = np.round(risk_probs[:, high_idx] * 100.0, 1)
    result["predicted_change"] = np.round(
        result["predicted_marks"] - pd.to_numeric(result["midterm_marks"], errors="coerce"),
        1,
    )
    return result
