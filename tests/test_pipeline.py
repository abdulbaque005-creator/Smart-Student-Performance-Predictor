"""Automated tests for preprocessing, ML training, prediction, DB, and reporting."""

from __future__ import annotations

import pandas as pd

from src.config import BASE_DIR, FEATURE_COLUMNS
from src.data_generator import generate_student_dataset
from src.database import fetch_all_students, init_db, log_prediction, upsert_student
from src.prediction import predict_batch, predict_student_performance
from src.preprocessing import clean_student_dataframe, extract_features
from src.recommendations import (
    generate_recommendations,
    generate_smart_notifications,
    generate_weekly_study_plan,
)
from src.reporting import build_cohort_pdf_report, build_student_pdf_report
from src.train_model import train_and_evaluate


def test_percentage_parsing_and_no_leakage():
    raw = pd.DataFrame(
        [
            {
                "Student ID": "STU999",
                "Subject": "Maths",
                "Attendance": "85%",
                "Assignment": 80,
                "Midterm": 74,
                "Study hours": 3.5,
                "Previous semester GPA": 8.0,
                "Class participation": 7.5,
                "Final examination marks": 82,
                "risk_category": "Low",
            }
        ]
    )
    cleaned = clean_student_dataframe(raw, require_targets=True)
    assert cleaned.loc[0, "attendance"] == 85.0
    features = extract_features(cleaned)
    assert list(features.columns) == FEATURE_COLUMNS
    assert "final_marks" not in features.columns
    assert "risk_category" not in features.columns


def test_train_predict_explain_and_reports(tmp_path):
    csv_file = tmp_path / "students.csv"
    db_file = tmp_path / "students.db"
    marks_pkl = tmp_path / "marks_model.pkl"
    risk_pkl = tmp_path / "risk_model.pkl"
    meta_json = tmp_path / "model_metadata.json"

    df = generate_student_dataset(n_students=120, seed=7, output_path=csv_file)
    assert len(df) == 120

    init_db(db_path=db_file, csv_path=csv_file)
    loaded_df = fetch_all_students(db_path=db_file)
    assert len(loaded_df) == 120

    meta = train_and_evaluate(
        df=loaded_df,
        marks_model_path=marks_pkl,
        risk_model_path=risk_pkl,
        metadata_path=meta_json,
    )
    assert len(meta["regression_comparison"]) == 3
    assert len(meta["classification_comparison"]) == 3
    assert marks_pkl.exists() and risk_pkl.exists() and meta_json.exists()

    high_risk_input = {
        "student_id": "STU102",
        "subject": "Maths",
        "attendance": 52.0,
        "assignment_score": 40.0,
        "midterm_marks": 38.0,
        "study_hours": 1.0,
        "previous_gpa": 4.90,
        "class_participation": 3.5,
    }
    pred = predict_student_performance(high_risk_input)
    assert 0.0 <= pred["expected_marks"] <= 100.0
    assert pred["risk_category"] == "High"
    assert len(pred["explanations"]) == 6
    assert len(pred["forecast"]) == 4

    recs = generate_recommendations(high_risk_input, pred)
    assert len(recs) >= 3
    plan = generate_weekly_study_plan(high_risk_input)
    assert len(plan) == 7

    batch_preds = predict_batch(loaded_df.head(20))
    assert "predicted_marks" in batch_preds.columns
    assert "predicted_risk" in batch_preds.columns
    alerts = generate_smart_notifications(batch_preds)
    assert isinstance(alerts, list)

    cohort_pdf = build_cohort_pdf_report(batch_preds, meta)
    student_pdf = build_student_pdf_report(high_risk_input, pred, recs)
    assert cohort_pdf.startswith(b"%PDF")
    assert student_pdf.startswith(b"%PDF")

    # Test upsert & prediction logging in SQLite
    upsert_student(
        {
            "student_id": "STU900",
            "semester": 5,
            "subject": "AI/ML",
            "attendance": 90.0,
            "assignment_score": 88.0,
            "midterm_marks": 85.0,
            "study_hours": 4.0,
            "previous_gpa": 9.0,
            "class_participation": 8.0,
            "final_marks": 89.0,
            "risk_category": "Low",
        },
        db_path=db_file,
    )
    log_prediction("STU900", 88.5, "A", 99.9, "Low", db_path=db_file)
    assert len(fetch_all_students(db_path=db_file)) == 121


def test_streamlit_app_and_pages_render():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(BASE_DIR / "app.py"), default_timeout=20)
    at.run()
    assert not at.exception, f"Exception in app.py: {at.exception}"

    for page_rel in [
        "pages/dashboard.py",
        "pages/student_records.py",
        "pages/prediction.py",
        "pages/risk_analysis.py",
        "pages/improvement_plans.py",
        "pages/reports.py",
    ]:
        page_at = AppTest.from_file(str(BASE_DIR / page_rel), default_timeout=20)
        page_at.run()
        assert not page_at.exception, f"Exception in {page_rel}: {page_at.exception}"


def _call_asgi(app, method: str, path: str, body: bytes = b"", query: str = "") -> tuple[int, bytes]:
    import asyncio

    async def _run():
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": method,
            "scheme": "http",
            "path": path,
            "raw_path": path.encode("ascii"),
            "query_string": query.encode("ascii"),
            "headers": [(b"content-type", b"application/json")] if body else [],
            "client": ("127.0.0.1", 50000),
            "server": ("127.0.0.1", 8000),
        }
        sent = False
        status_code = 500
        chunks: list[bytes] = []

        async def receive():
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": body, "more_body": False}
            return {"type": "http.disconnect"}

        async def send(message):
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
            elif message["type"] == "http.response.body":
                chunks.append(message.get("body", b""))

        await app(scope, receive, send)
        return status_code, b"".join(chunks)

    return asyncio.run(_run())


def test_web_api_and_frontend_routes():
    import json
    from server import app
    from src.config import BASE_DIR

    # Verify static frontend files exist and reference relative paths (works via http:// and file://)
    index_html = (BASE_DIR / "frontend" / "index.html").read_text(encoding="utf-8")
    assert 'href="css/styles.css"' in index_html
    assert 'src="js/app.js"' in index_html
    assert 'src="../assets/logo.png"' in index_html
    assert (BASE_DIR / "frontend" / "css" / "styles.css").is_file()
    assert (BASE_DIR / "frontend" / "js" / "charts.js").is_file()
    assert (BASE_DIR / "frontend" / "js" / "standalone_engine.js").is_file()
    assert (BASE_DIR / "frontend" / "js" / "standalone_data.js").is_file()

    status, ov_bytes = _call_asgi(app, "GET", "/api/overview")
    assert status == 200
    ov_json = json.loads(ov_bytes)
    assert ov_json["kpis"]["total_students"] >= 500
    assert len(ov_json["subject_averages"]) == 4

    status, stu_bytes = _call_asgi(app, "GET", "/api/students", query="q=STU102")
    assert status == 200
    assert json.loads(stu_bytes)["total"] >= 1

    status, ab_bytes = _call_asgi(app, "GET", "/api/students", query="q=Ab+Baque")
    assert status == 200
    assert json.loads(ab_bytes)["total"] == 8

    assert _call_asgi(app, "GET", "/api/improvement-plan/RK4P25PNA33")[0] == 200
    assert _call_asgi(app, "GET", "/api/reports/student/RK4P25PNA33.pdf")[1].startswith(b"%PDF")

    pred_payload = json.dumps(
        {
            "student_id": "STU102",
            "subject": "Maths",
            "attendance": 52,
            "assignment_score": 40,
            "midterm_marks": 38,
            "study_hours": 1.0,
            "previous_gpa": 4.90,
            "class_participation": 3.5,
            "save_history": False,
        }
    ).encode("utf-8")
    status, pred_bytes = _call_asgi(app, "POST", "/api/predict", body=pred_payload)
    assert status == 200
    assert json.loads(pred_bytes)["prediction"]["risk_category"] == "High"

    assert _call_asgi(app, "GET", "/api/risk-analysis")[0] == 200
    assert _call_asgi(app, "GET", "/api/improvement-plan/STU102")[0] == 200
    assert _call_asgi(app, "GET", "/api/models/metrics")[0] == 200
    assert _call_asgi(app, "GET", "/api/reports/cohort.csv")[0] == 200
    assert _call_asgi(app, "GET", "/api/reports/cohort.pdf")[1].startswith(b"%PDF")
    assert _call_asgi(app, "GET", "/api/reports/student/STU102.pdf")[1].startswith(b"%PDF")

