"""Central configuration, constants, and paths for Smart Student Performance Predictor."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"
ASSETS_DIR = BASE_DIR / "assets"

CSV_PATH = DATA_DIR / "students.csv"
DB_PATH = DATA_DIR / "students.db"
MARKS_MODEL_PATH = MODELS_DIR / "marks_model.pkl"
RISK_MODEL_PATH = MODELS_DIR / "risk_model.pkl"
METADATA_PATH = MODELS_DIR / "model_metadata.json"
LOGO_PATH = ASSETS_DIR / "logo.png"

SUBJECTS = ["Maths", "Physics", "Programming", "AI/ML"]

NUMERIC_FEATURES = [
    "attendance",
    "assignment_score",
    "midterm_marks",
    "study_hours",
    "previous_gpa",
    "class_participation",
]
CATEGORICAL_FEATURES = ["subject"]
FEATURE_COLUMNS = NUMERIC_FEATURES + CATEGORICAL_FEATURES

MARKS_TARGET = "final_marks"
RISK_TARGET = "risk_category"
RISK_LABELS = ["Low", "Medium", "High"]

PASS_THRESHOLD = 40.0

FEATURE_DISPLAY_NAMES = {
    "attendance": "Attendance (%)",
    "assignment_score": "Assignment Score",
    "midterm_marks": "Midterm Marks",
    "study_hours": "Daily Study Hours",
    "previous_gpa": "Previous CGPA (0-10)",
    "class_participation": "Class Participation (1-10)",
    "subject": "Subject",
}


def marks_to_grade(marks: float) -> str:
    """Convert numerical marks (0-100) to a letter grade."""
    if marks >= 90:
        return "A+"
    if marks >= 80:
        return "A"
    if marks >= 70:
        return "B+"
    if marks >= 60:
        return "B"
    if marks >= 50:
        return "C"
    if marks >= 40:
        return "D"
    return "F"
