# Smart Student Performance Predictor

An end-to-end **AI + Machine Learning + Data Science** application built with **Python, Scikit-learn, Pandas, SQLite, and Streamlit** to analyze student academic records, predict final examination performance, detect at-risk students early, explain risk drivers, and generate personalized improvement & weekly study plans.

## Key Features

- **Student Performance Analysis**: Analyzes attendance %, assignment scores, midterm & final exam marks, study hours, previous semester GPA, and class participation across subjects (`Maths`, `Physics`, `Programming`, `AI/ML`).
- **Dual ML Prediction Pipeline (No Target Leakage)**:
  - **Marks Prediction (Regression)**: Compares `Linear Regression`, `Decision Tree Regressor`, and `Random Forest Regressor` using `MAE`, `RMSE`, and `R²`.
  - **At-Risk Detection (Classification)**: Compares `Logistic Regression`, `Decision Tree Classifier`, and `Random Forest Classifier` using `Accuracy`, `Precision`, `Recall`, `F1 Score`, and Confusion Matrix.
- **Explainable AI**: Highlights the exact risk drivers and protective factors behind each student's risk classification.
- **Performance Forecast**: Simulates projected marks trajectories as attendance, assignments, and study habits improve.
- **Personalized Improvement Plans & AI Study Planner**: Maps identified concerns to actionable steps and creates a 7-day weekly study schedule.
- **Smart Notifications & Reports**: Surfaces high-risk / performance-drop alerts and exports cohort & individual reports in CSV and PDF.

## Project Structure

```text
Smart Student Performance Predictor/
├── app.py
├── requirements.txt
├── README.md
├── assets/
│   └── logo.png
├── data/
│   ├── students.csv
│   └── students.db
├── models/
│   ├── marks_model.pkl
│   ├── risk_model.pkl
│   └── model_metadata.json
├── src/
│   ├── config.py
│   ├── data_generator.py
│   ├── database.py
│   ├── preprocessing.py
│   ├── train_model.py
│   ├── prediction.py
│   ├── recommendations.py
│   ├── reporting.py
│   └── ui_theme.py
├── pages/
│   ├── dashboard.py
│   ├── student_records.py
│   ├── prediction.py
│   ├── risk_analysis.py
│   ├── improvement_plans.py
│   └── reports.py
└── tests/
    └── test_pipeline.py
```

## Quick Start

```bash
# Activate the virtual environment
source .venv/bin/activate

# (Optional) Regenerate synthetic data and retrain models
python -m src.data_generator
python -m src.train_model

# Run tests
pytest -v

# Launch the HTML/CSS/JS web application (recommended)
python server.py
# Open http://127.0.0.1:8000 in your browser

# Or launch the Streamlit dashboard
streamlit run app.py
```
