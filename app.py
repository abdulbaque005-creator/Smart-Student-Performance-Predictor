"""Main entry point for the Smart Student Performance Predictor Streamlit application."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st

from src.config import LOGO_PATH
from src.database import init_db
from src.prediction import ensure_models_trained
from src.ui_theme import apply_custom_css


st.set_page_config(
    page_title="Smart Student Performance Predictor",
    page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else "🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_custom_css()
init_db()
ensure_models_trained()

with st.sidebar:
    if LOGO_PATH.exists():
        st.image(str(LOGO_PATH), width=72)
    st.markdown("### Smart Student Predictor")
    st.caption("AI + ML Academic Early-Warning & Analytics")

pages = [
    st.Page("pages/dashboard.py", title="Dashboard", icon="📊", default=True),
    st.Page("pages/student_records.py", title="Student Records", icon="🗂️"),
    st.Page("pages/prediction.py", title="Performance Prediction", icon="🔮"),
    st.Page("pages/risk_analysis.py", title="Risk Analysis", icon="⚠️"),
    st.Page("pages/improvement_plans.py", title="Improvement Plans", icon="🧭"),
    st.Page("pages/reports.py", title="Reports & Models", icon="📄"),
]

nav = st.navigation(pages)
nav.run()
