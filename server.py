"""Starlette REST API and static file server for the HTML/CSS/JS web application."""

from __future__ import annotations

import io
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
from starlette.applications import Starlette
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from src.config import ASSETS_DIR, CSV_PATH, SUBJECTS
from src.data_generator import assign_risk_category
from src.database import (
    delete_student,
    fetch_all_students,
    fetch_prediction_history,
    init_db,
    log_prediction,
    upsert_student,
)
from src.prediction import (
    clear_model_cache,
    ensure_models_trained,
    load_artifacts,
    predict_batch,
    predict_student_performance,
)
from src.preprocessing import clean_student_dataframe
from src.recommendations import (
    generate_recommendations,
    generate_smart_notifications,
    generate_weekly_study_plan,
)
from src.reporting import (
    build_cohort_pdf_report,
    build_student_pdf_report,
    dataframe_to_csv_bytes,
)
from src.train_model import train_and_evaluate


FRONTEND_DIR = PROJECT_ROOT / "frontend"


def _df_to_records(df: pd.DataFrame) -> list[dict]:
    """Convert a DataFrame to JSON-safe Python dicts (replacing NaN/NA with None)."""
    clean = df.astype(object).where(pd.notna(df), None)
    return clean.to_dict(orient="records")


async def index_page(request) -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


async def api_overview(request) -> JSONResponse:
    df = fetch_all_students()
    subject_param = request.query_params.get("subject", "All")
    semester_param = request.query_params.get("semester", "All")

    if subject_param != "All":
        df = df[df["subject"] == subject_param]
    if semester_param != "All":
        df = df[df["semester"] == int(semester_param)]

    if df.empty:
        return JSONResponse(
            {
                "kpis": {
                    "total_students": 0,
                    "avg_attendance": 0.0,
                    "avg_marks": 0.0,
                    "at_risk_count": 0,
                },
                "subject_averages": [],
                "risk_distribution": {"Low": 0, "Medium": 0, "High": 0},
                "top_performers": [],
                "semester_trend": [],
                "notifications": [],
                "subjects": SUBJECTS,
                "semesters": [],
            }
        )

    df_preds = predict_batch(df)
    df_preds["display_score"] = df_preds["final_marks"].fillna(df_preds["predicted_marks"])

    risk_counts = (
        df_preds["predicted_risk"]
        .value_counts()
        .reindex(["Low", "Medium", "High"], fill_value=0)
        .to_dict()
    )

    subject_order = [s for s in SUBJECTS if s in df_preds["subject"].unique()] + [
        s for s in df_preds["subject"].unique() if s not in SUBJECTS
    ]
    subj_means = (
        df_preds.groupby("subject")["display_score"]
        .mean()
        .reindex(subject_order)
        .dropna()
    )

    top_df = (
        df_preds.sort_values("display_score", ascending=False)
        .head(8)[
            [
                "student_id",
                "subject",
                "semester",
                "attendance",
                "midterm_marks",
                "display_score",
                "expected_grade",
                "predicted_risk",
            ]
        ]
    )

    sem_trend_df = (
        df_preds.groupby("semester")[["attendance", "midterm_marks", "predicted_marks"]]
        .mean()
        .round(1)
        .sort_index()
        .reset_index()
    )

    all_df = fetch_all_students()
    return JSONResponse(
        {
            "kpis": {
                "total_students": int(len(df_preds)),
                "avg_attendance": round(float(df_preds["attendance"].mean()), 1),
                "avg_marks": round(float(df_preds["display_score"].mean()), 1),
                "at_risk_count": int(risk_counts.get("High", 0)),
            },
            "subject_averages": [
                {"subject": subj, "avg_marks": round(float(val), 1)}
                for subj, val in subj_means.items()
            ],
            "risk_distribution": {k: int(v) for k, v in risk_counts.items()},
            "top_performers": _df_to_records(top_df),
            "semester_trend": _df_to_records(sem_trend_df),
            "notifications": generate_smart_notifications(df_preds, max_alerts=8),
            "subjects": sorted(all_df["subject"].unique().tolist()),
            "semesters": sorted([int(s) for s in all_df["semester"].unique().tolist()]),
        }
    )


async def api_students_list(request) -> JSONResponse:
    df = fetch_all_students()
    q = request.query_params.get("q", "").strip()
    subject = request.query_params.get("subject", "All")
    risk = request.query_params.get("risk", "All")
    semester = request.query_params.get("semester", "All")

    if q:
        mask_id = df["student_id"].str.contains(q, case=False, na=False)
        mask_name = (
            df["student_name"].str.contains(q, case=False, na=False)
            if "student_name" in df.columns
            else False
        )
        mask_course = (
            df["course_name"].str.contains(q, case=False, na=False)
            if "course_name" in df.columns
            else False
        )
        df = df[mask_id | mask_name | mask_course]
    if subject != "All":
        df = df[df["subject"] == subject]
    if risk != "All":
        df = df[df["risk_category"] == risk]
    if semester != "All":
        df = df[df["semester"] == int(semester)]

    return JSONResponse({"total": int(len(df)), "students": _df_to_records(df)})


async def api_students_upsert(request) -> JSONResponse:
    payload = await request.json()
    sid = str(payload.get("student_id", "")).strip().upper()
    if not sid:
        return JSONResponse({"error": "Student ID is required."}, status_code=400)

    attendance = float(payload["attendance"])
    assignment_score = float(payload["assignment_score"])
    midterm_marks = float(payload["midterm_marks"])
    study_hours = float(payload["study_hours"])
    previous_gpa = float(payload["previous_gpa"])
    class_participation = float(payload["class_participation"])
    semester = int(payload.get("semester", 4))
    subject = str(payload.get("subject", "Maths")).strip()
    raw_final = payload.get("final_marks")
    final_marks = float(raw_final) if raw_final not in (None, "", "null") else None

    risk_category = assign_risk_category(
        final_marks if final_marks is not None else midterm_marks,
        attendance,
        midterm_marks,
    )

    record = {
        "student_id": sid,
        "student_name": str(payload.get("student_name") or "Student").strip(),
        "course_name": str(payload.get("course_name") or "").strip(),
        "semester": semester,
        "subject": subject,
        "attendance": attendance,
        "assignment_score": assignment_score,
        "midterm_marks": midterm_marks,
        "study_hours": study_hours,
        "previous_gpa": previous_gpa,
        "class_participation": class_participation,
        "final_marks": final_marks,
        "risk_category": risk_category,
    }
    upsert_student(record)
    fetch_all_students().to_csv(CSV_PATH, index=False)
    return JSONResponse({"status": "saved", "student": record})


async def api_students_delete(request) -> JSONResponse:
    student_id = request.path_params["student_id"]
    delete_student(student_id)
    fetch_all_students().to_csv(CSV_PATH, index=False)
    return JSONResponse({"status": "deleted", "student_id": student_id})


async def api_students_import(request) -> JSONResponse:
    form = await request.form()
    upload = form.get("file")
    if upload is None:
        return JSONResponse({"error": "No CSV file uploaded."}, status_code=400)

    raw_bytes = await upload.read()
    raw_df = pd.read_csv(io.BytesIO(raw_bytes))
    cleaned = clean_student_dataframe(raw_df, require_targets=False)

    imported = 0
    for idx, row in cleaned.iterrows():
        sid = str(row.get("student_id", f"IMP{idx + 1}")).strip()
        final_m = (
            float(row["final_marks"])
            if "final_marks" in row and pd.notna(row["final_marks"])
            else None
        )
        risk_c = (
            str(row["risk_category"])
            if "risk_category" in row and pd.notna(row["risk_category"])
            else assign_risk_category(
                float(final_m if final_m is not None else row["midterm_marks"]),
                float(row["attendance"]),
                float(row["midterm_marks"]),
            )
        )
        upsert_student(
            {
                "student_id": sid,
                "semester": int(row.get("semester", 4)),
                "subject": str(row["subject"]),
                "attendance": float(row["attendance"]),
                "assignment_score": float(row["assignment_score"]),
                "midterm_marks": float(row["midterm_marks"]),
                "study_hours": float(row["study_hours"]),
                "previous_gpa": float(row["previous_gpa"]),
                "class_participation": float(row["class_participation"]),
                "final_marks": final_m,
                "risk_category": risk_c,
            }
        )
        imported += 1

    fetch_all_students().to_csv(CSV_PATH, index=False)
    return JSONResponse({"status": "imported", "count": imported})


async def api_predict(request) -> JSONResponse:
    payload = await request.json()
    student_input = {
        "student_id": str(payload.get("student_id", "CUSTOM")).strip() or "CUSTOM",
        "subject": str(payload["subject"]),
        "attendance": float(payload["attendance"]),
        "assignment_score": float(payload["assignment_score"]),
        "midterm_marks": float(payload["midterm_marks"]),
        "study_hours": float(payload["study_hours"]),
        "previous_gpa": float(payload["previous_gpa"]),
        "class_participation": float(payload["class_participation"]),
    }

    prediction = predict_student_performance(student_input)
    recommendations = generate_recommendations(student_input, prediction)
    study_plan = generate_weekly_study_plan(
        student_input,
        target_hours_per_day=payload.get("target_study_hours"),
    )

    if payload.get("save_history", False):
        log_prediction(
            student_id=student_input["student_id"],
            predicted_marks=prediction["expected_marks"],
            expected_grade=prediction["expected_grade"],
            pass_probability=prediction["pass_probability"],
            predicted_risk=prediction["risk_category"],
        )

    return JSONResponse(
        {
            "student": student_input,
            "prediction": prediction,
            "recommendations": recommendations,
            "study_plan": _df_to_records(study_plan),
        }
    )


async def api_prediction_history(request) -> JSONResponse:
    hist = fetch_prediction_history(limit=20)
    return JSONResponse({"history": _df_to_records(hist)})


async def api_risk_analysis(request) -> JSONResponse:
    df = fetch_all_students()
    df_preds = predict_batch(df)
    _, _, metadata = load_artifacts()

    risk_counts = (
        df_preds["predicted_risk"]
        .value_counts()
        .reindex(["Low", "Medium", "High"], fill_value=0)
        .to_dict()
    )

    triage = df_preds.sort_values(
        ["high_risk_probability", "predicted_marks"], ascending=[False, True]
    )

    scatter = triage[
        [
            "student_id",
            "subject",
            "attendance",
            "midterm_marks",
            "predicted_marks",
            "predicted_risk",
        ]
    ]

    return JSONResponse(
        {
            "summary": {
                "high": int(risk_counts.get("High", 0)),
                "medium": int(risk_counts.get("Medium", 0)),
                "low": int(risk_counts.get("Low", 0)),
                "avg_pass_prob": round(float(df_preds["pass_probability"].mean()), 1)
                if len(df_preds)
                else 0.0,
            },
            "feature_importance": metadata.get("risk_feature_importance", {}),
            "scatter": _df_to_records(scatter),
            "triage": _df_to_records(triage),
            "notifications": generate_smart_notifications(df_preds, max_alerts=15),
        }
    )


async def api_improvement_plan(request) -> JSONResponse:
    student_id = request.path_params["student_id"]
    target_hours = request.query_params.get("target_hours")
    target_hours_val = float(target_hours) if target_hours else None

    df = fetch_all_students()
    row = df[df["student_id"] == student_id]
    if row.empty:
        return JSONResponse({"error": "Student not found."}, status_code=404)

    student = _df_to_records(row)[0]
    prediction = predict_student_performance(student)
    recommendations = generate_recommendations(student, prediction)
    study_plan = generate_weekly_study_plan(student, target_hours_per_day=target_hours_val)

    return JSONResponse(
        {
            "student": student,
            "prediction": prediction,
            "recommendations": recommendations,
            "study_plan": _df_to_records(study_plan),
        }
    )


async def api_model_metrics(request) -> JSONResponse:
    _, _, metadata = load_artifacts()
    return JSONResponse(metadata)


async def api_model_retrain(request) -> JSONResponse:
    df = fetch_all_students()
    metadata = train_and_evaluate(df)
    clear_model_cache()
    return JSONResponse(metadata)


async def api_report_cohort_csv(request) -> Response:
    df_preds = predict_batch(fetch_all_students())
    data = dataframe_to_csv_bytes(df_preds)
    return Response(
        content=data,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="student_performance_cohort.csv"'},
    )


async def api_report_cohort_pdf(request) -> Response:
    df_preds = predict_batch(fetch_all_students())
    _, _, metadata = load_artifacts()
    pdf_bytes = build_cohort_pdf_report(df_preds, metadata)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="student_performance_cohort.pdf"'},
    )


async def api_report_student_pdf(request) -> Response:
    student_id = request.path_params["student_id"]
    df = fetch_all_students()
    row = df[df["student_id"] == student_id]
    if row.empty:
        return JSONResponse({"error": "Student not found."}, status_code=404)

    student = _df_to_records(row)[0]
    prediction = predict_student_performance(student)
    recommendations = generate_recommendations(student, prediction)
    pdf_bytes = build_student_pdf_report(student, prediction, recommendations)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{student_id}_performance_report.pdf"'
        },
    )


def create_app() -> Starlette:
    init_db()
    ensure_models_trained()
    routes = [
        Route("/", index_page),
        Route("/api/overview", api_overview),
        Route("/api/students", api_students_list, methods=["GET"]),
        Route("/api/students", api_students_upsert, methods=["POST"]),
        Route("/api/students/import", api_students_import, methods=["POST"]),
        Route("/api/students/{student_id}", api_students_delete, methods=["DELETE"]),
        Route("/api/predict", api_predict, methods=["POST"]),
        Route("/api/predictions/history", api_prediction_history),
        Route("/api/risk-analysis", api_risk_analysis),
        Route("/api/improvement-plan/{student_id}", api_improvement_plan),
        Route("/api/models/metrics", api_model_metrics),
        Route("/api/models/retrain", api_model_retrain, methods=["POST"]),
        Route("/api/reports/cohort.csv", api_report_cohort_csv),
        Route("/api/reports/cohort.pdf", api_report_cohort_pdf),
        Route("/api/reports/student/{student_id}.pdf", api_report_student_pdf),
        Mount("/css", StaticFiles(directory=str(FRONTEND_DIR / "css")), name="css"),
        Mount("/js", StaticFiles(directory=str(FRONTEND_DIR / "js")), name="js"),
        Mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static"),
        Mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets"),
    ]
    return Starlette(routes=routes)


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
