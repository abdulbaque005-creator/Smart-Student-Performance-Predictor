"""Train, compare, evaluate, and persist ML models for marks prediction and risk classification."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    precision_score,
    r2_score,
    recall_score,
    root_mean_squared_error,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

from src.config import (
    CSV_PATH,
    FEATURE_COLUMNS,
    MARKS_MODEL_PATH,
    MARKS_TARGET,
    METADATA_PATH,
    NUMERIC_FEATURES,
    RISK_LABELS,
    RISK_MODEL_PATH,
    RISK_TARGET,
)
from src.data_generator import generate_student_dataset
from src.preprocessing import build_preprocessor, clean_student_dataframe


def _extract_feature_importances(pipeline: Pipeline) -> dict[str, float]:
    """Aggregate transformed feature importances/coefficients back to original feature names."""
    preprocessor = pipeline.named_steps["preprocessor"]
    model = pipeline.named_steps["model"]
    feature_names = list(preprocessor.get_feature_names_out())

    if hasattr(model, "feature_importances_"):
        raw_weights = np.abs(model.feature_importances_)
    elif hasattr(model, "coef_"):
        coef = np.asarray(model.coef_)
        raw_weights = np.mean(np.abs(coef), axis=0) if coef.ndim > 1 else np.abs(coef)
    else:
        return {col: 1.0 / len(FEATURE_COLUMNS) for col in FEATURE_COLUMNS}

    grouped: dict[str, float] = {col: 0.0 for col in FEATURE_COLUMNS}
    for name, weight in zip(feature_names, raw_weights):
        clean_name = name.split("__", 1)[-1]
        matched = False
        for col in FEATURE_COLUMNS:
            if clean_name == col or clean_name.startswith(f"{col}_"):
                grouped[col] += float(weight)
                matched = True
                break
        if not matched:
            grouped[clean_name] = grouped.get(clean_name, 0.0) + float(weight)

    total = sum(grouped.values()) or 1.0
    return {k: round(v / total, 4) for k, v in sorted(grouped.items(), key=lambda x: -x[1])}


def train_and_evaluate(
    df: pd.DataFrame | None = None,
    marks_model_path: Path | None = None,
    risk_model_path: Path | None = None,
    metadata_path: Path | None = None,
    random_state: int = 42,
) -> dict:
    """Train marks regression and risk classification models, evaluate separately, and save best."""
    if df is None:
        if not CSV_PATH.exists():
            generate_student_dataset(output_path=CSV_PATH)
        df = pd.read_csv(CSV_PATH)

    cleaned = clean_student_dataframe(df, require_targets=True)
    X = cleaned[FEATURE_COLUMNS]
    y_marks = cleaned[MARKS_TARGET]
    y_risk = cleaned[RISK_TARGET]

    X_train, X_test, y_marks_train, y_marks_test, y_risk_train, y_risk_test = train_test_split(
        X,
        y_marks,
        y_risk,
        test_size=0.2,
        random_state=random_state,
        stratify=y_risk,
    )

    # 1. Marks Prediction (Regression)
    regressors = {
        "Linear Regression": LinearRegression(),
        "Decision Tree Regressor": DecisionTreeRegressor(
            max_depth=6, min_samples_leaf=5, random_state=random_state
        ),
        "Random Forest Regressor": RandomForestRegressor(
            n_estimators=200, max_depth=10, min_samples_leaf=3, random_state=random_state
        ),
    }

    regression_results: list[dict] = []
    trained_regressors: dict[str, Pipeline] = {}
    for name, estimator in regressors.items():
        pipe = Pipeline(
            steps=[("preprocessor", build_preprocessor()), ("model", estimator)]
        )
        pipe.fit(X_train, y_marks_train)
        preds = np.clip(pipe.predict(X_test), 0, 100)
        mae = float(mean_absolute_error(y_marks_test, preds))
        rmse = float(root_mean_squared_error(y_marks_test, preds))
        r2 = float(r2_score(y_marks_test, preds))
        regression_results.append(
            {
                "model": name,
                "mae": round(mae, 3),
                "rmse": round(rmse, 3),
                "r2": round(r2, 4),
            }
        )
        trained_regressors[name] = pipe

    best_reg_row = min(regression_results, key=lambda r: r["rmse"])
    best_reg_name = best_reg_row["model"]
    best_reg_pipeline = trained_regressors[best_reg_name]

    # 2. Risk Classification (Separate Target & Metrics)
    classifiers = {
        "Logistic Regression": LogisticRegression(max_iter=1000, random_state=random_state),
        "Decision Tree Classifier": DecisionTreeClassifier(
            max_depth=6, min_samples_leaf=5, random_state=random_state
        ),
        "Random Forest Classifier": RandomForestClassifier(
            n_estimators=200,
            max_depth=10,
            min_samples_leaf=2,
            class_weight="balanced_subsample",
            random_state=random_state,
        ),
    }

    classification_results: list[dict] = []
    trained_classifiers: dict[str, Pipeline] = {}
    confusion_matrices: dict[str, list[list[int]]] = {}
    for name, estimator in classifiers.items():
        pipe = Pipeline(
            steps=[("preprocessor", build_preprocessor()), ("model", estimator)]
        )
        pipe.fit(X_train, y_risk_train)
        preds = pipe.predict(X_test)
        acc = float(accuracy_score(y_risk_test, preds))
        prec = float(precision_score(y_risk_test, preds, average="weighted", zero_division=0))
        rec = float(recall_score(y_risk_test, preds, average="weighted", zero_division=0))
        f1 = float(f1_score(y_risk_test, preds, average="weighted", zero_division=0))
        cm = confusion_matrix(y_risk_test, preds, labels=RISK_LABELS).tolist()
        classification_results.append(
            {
                "model": name,
                "accuracy": round(acc, 4),
                "precision": round(prec, 4),
                "recall": round(rec, 4),
                "f1_score": round(f1, 4),
            }
        )
        trained_classifiers[name] = pipe
        confusion_matrices[name] = cm

    best_clf_row = max(classification_results, key=lambda r: (r["f1_score"], r["accuracy"]))
    best_clf_name = best_clf_row["model"]
    best_clf_pipeline = trained_classifiers[best_clf_name]

    # Feature baseline stats for Explainable AI
    feature_stats = {}
    for col in NUMERIC_FEATURES:
        low_group = cleaned[cleaned[RISK_TARGET] == "Low"][col]
        feature_stats[col] = {
            "mean": round(float(cleaned[col].mean()), 3),
            "std": round(float(cleaned[col].std() or 1.0), 3),
            "low_risk_mean": round(float(low_group.mean()), 3)
            if len(low_group) > 0
            else round(float(cleaned[col].mean()), 3),
        }

    # Persist artifacts
    target_marks_path = marks_model_path or MARKS_MODEL_PATH
    target_risk_path = risk_model_path or RISK_MODEL_PATH
    target_meta_path = metadata_path or METADATA_PATH

    target_marks_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(best_reg_pipeline, target_marks_path)
    joblib.dump(best_clf_pipeline, target_risk_path)

    metadata = {
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset_rows": int(len(cleaned)),
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "best_marks_model": best_reg_name,
        "best_risk_model": best_clf_name,
        "regression_comparison": regression_results,
        "classification_comparison": classification_results,
        "confusion_matrix_labels": RISK_LABELS,
        "best_risk_confusion_matrix": confusion_matrices[best_clf_name],
        "marks_feature_importance": _extract_feature_importances(best_reg_pipeline),
        "risk_feature_importance": _extract_feature_importances(best_clf_pipeline),
        "feature_stats": feature_stats,
    }
    target_meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


if __name__ == "__main__":
    summary = train_and_evaluate()
    print(f"Best Marks Model: {summary['best_marks_model']}")
    print(f"Best Risk Model:  {summary['best_risk_model']}")
    print("Regression comparison:", summary["regression_comparison"])
    print("Classification comparison:", summary["classification_comparison"])
