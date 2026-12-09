"""Data cleaning, validation, and feature preprocessing pipeline."""

from __future__ import annotations

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.config import (
    CATEGORICAL_FEATURES,
    FEATURE_COLUMNS,
    MARKS_TARGET,
    NUMERIC_FEATURES,
    RISK_TARGET,
)


def _parse_percentage(series: pd.Series) -> pd.Series:
    """Convert numeric or percentage-string values (e.g., '92%') to float."""
    cleaned = series.astype(str).str.replace("%", "", regex=False).str.strip()
    return pd.to_numeric(cleaned, errors="coerce")


def clean_student_dataframe(df: pd.DataFrame, require_targets: bool = True) -> pd.DataFrame:
    """Clean raw student records, normalize types, and handle missing values."""
    cleaned = df.copy()
    cleaned.columns = [col.strip().lower().replace(" ", "_") for col in cleaned.columns]

    # Map common alternative header spellings
    alias_map = {
        "assignment": "assignment_score",
        "midterm": "midterm_marks",
        "final_examination_marks": "final_marks",
        "previous_semester_gpa": "previous_gpa",
    }
    cleaned = cleaned.rename(columns={k: v for k, v in alias_map.items() if k in cleaned.columns})

    if "attendance" in cleaned.columns:
        cleaned["attendance"] = _parse_percentage(cleaned["attendance"])

    for col in NUMERIC_FEATURES:
        if col in cleaned.columns:
            cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce")

    if "subject" in cleaned.columns:
        cleaned["subject"] = (
            cleaned["subject"].fillna("Unknown").astype(str).str.strip()
        )

    # Clip physical bounds
    bounds = {
        "attendance": (0.0, 100.0),
        "assignment_score": (0.0, 100.0),
        "midterm_marks": (0.0, 100.0),
        "study_hours": (0.0, 16.0),
        "previous_gpa": (0.0, 10.0),
        "class_participation": (0.0, 10.0),
    }
    for col, (low, high) in bounds.items():
        if col in cleaned.columns:
            cleaned[col] = cleaned[col].clip(lower=low, upper=high)

    # Fill missing numeric features with column median for clean storage/display
    for col in NUMERIC_FEATURES:
        if col in cleaned.columns and cleaned[col].isna().any():
            median_val = cleaned[col].median()
            cleaned[col] = cleaned[col].fillna(0.0 if pd.isna(median_val) else median_val)

    if require_targets:
        if MARKS_TARGET in cleaned.columns:
            cleaned[MARKS_TARGET] = pd.to_numeric(cleaned[MARKS_TARGET], errors="coerce").clip(0, 100)
        if RISK_TARGET in cleaned.columns:
            cleaned[RISK_TARGET] = cleaned[RISK_TARGET].astype(str).str.strip()
        cleaned = cleaned.dropna(subset=[c for c in [MARKS_TARGET, RISK_TARGET] if c in cleaned.columns])

    return cleaned.reset_index(drop=True)


def extract_features(df: pd.DataFrame) -> pd.DataFrame:
    """Return only model input features, preventing any target leakage."""
    cleaned = clean_student_dataframe(df, require_targets=False)
    missing = [col for col in FEATURE_COLUMNS if col not in cleaned.columns]
    if missing:
        raise ValueError(f"Missing required feature columns: {missing}")
    return cleaned[FEATURE_COLUMNS].copy()


def build_preprocessor() -> ColumnTransformer:
    """Build scikit-learn ColumnTransformer for numeric and categorical features."""
    numeric_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    categorical_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )
    return ColumnTransformer(
        transformers=[
            ("num", numeric_pipeline, NUMERIC_FEATURES),
            ("cat", categorical_pipeline, CATEGORICAL_FEATURES),
        ]
    )
