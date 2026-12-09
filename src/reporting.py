"""CSV and PDF report generators for cohort and individual student summaries."""

from __future__ import annotations

from datetime import datetime
import pandas as pd
from fpdf import FPDF
from fpdf.enums import XPos, YPos


def _ascii_safe(text: str) -> str:
    """Normalize punctuation for standard PDF core fonts."""
    return (
        str(text)
        .replace("—", "-")
        .replace("–", "-")
        .replace("→", "->")
        .replace("’", "'")
        .replace("“", '"')
        .replace("”", '"')
        .encode("latin-1", errors="replace")
        .decode("latin-1")
    )


def _line(pdf: FPDF, height: float, text: str, border: int = 0, width: float = 0) -> None:
    """Write a full-width or fixed-width cell and advance to the left margin of next line."""
    pdf.cell(
        width,
        height,
        _ascii_safe(text),
        border=border,
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Serialize a dataframe to UTF-8 CSV bytes."""
    return df.to_csv(index=False).encode("utf-8")


def build_cohort_pdf_report(df_preds: pd.DataFrame, metadata: dict) -> bytes:
    """Generate a formatted PDF summary report for the student cohort."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 18)
    _line(pdf, 10, "Smart Student Performance Predictor - Cohort Report")

    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(100, 100, 100)
    _line(
        pdf,
        6,
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')} | Records: {len(df_preds)}",
    )
    pdf.set_text_color(0, 0, 0)
    pdf.ln(4)

    total = len(df_preds)
    avg_att = df_preds["attendance"].mean() if total else 0.0
    avg_pred = df_preds["predicted_marks"].mean() if total else 0.0
    high_risk_count = int((df_preds["predicted_risk"] == "High").sum()) if total else 0
    med_risk_count = int((df_preds["predicted_risk"] == "Medium").sum()) if total else 0
    low_risk_count = int((df_preds["predicted_risk"] == "Low").sum()) if total else 0

    pdf.set_font("Helvetica", "B", 13)
    _line(pdf, 8, "1. University Overview")
    pdf.set_font("Helvetica", "", 11)
    _line(pdf, 7, f"- Total Students Analysed: {total}")
    _line(pdf, 7, f"- Average Attendance: {avg_att:.1f}%")
    _line(pdf, 7, f"- Average Predicted Marks: {avg_pred:.1f} / 100")
    _line(
        pdf,
        7,
        f"- Risk Distribution: Low = {low_risk_count} | Medium = {med_risk_count} | High = {high_risk_count}",
    )
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 13)
    _line(pdf, 8, "2. Subject-wise Average Predicted Performance")
    pdf.set_font("Helvetica", "", 11)
    if total:
        subj_summary = (
            df_preds.groupby("subject")[["attendance", "midterm_marks", "predicted_marks"]]
            .mean()
            .round(1)
        )
        for subject, row in subj_summary.iterrows():
            _line(
                pdf,
                7,
                f"- {subject}: Attendance {row['attendance']:.1f}%, "
                f"Midterm {row['midterm_marks']:.1f}, Predicted Final {row['predicted_marks']:.1f}/100",
            )
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 13)
    _line(pdf, 8, "3. ML Model Summary")
    pdf.set_font("Helvetica", "", 11)
    _line(pdf, 7, f"- Best Marks Regressor: {metadata.get('best_marks_model', 'N/A')}")
    _line(pdf, 7, f"- Best Risk Classifier: {metadata.get('best_risk_model', 'N/A')}")
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 13)
    _line(pdf, 8, "4. Priority High-Risk Students (Top 15)")
    high_df = df_preds[df_preds["predicted_risk"] == "High"].sort_values("predicted_marks").head(15)

    if high_df.empty:
        pdf.set_font("Helvetica", "", 11)
        _line(pdf, 7, "No high-risk students found in the current selection.")
    else:
        pdf.set_font("Helvetica", "B", 10)
        headers = ["Student ID", "Subject", "Attend%", "Midterm", "Pred Marks", "Grade"]
        widths = [30, 38, 25, 25, 30, 22]
        for h, w in zip(headers, widths):
            pdf.cell(w, 7, h, border=1)
        pdf.ln()

        pdf.set_font("Helvetica", "", 10)
        for _, row in high_df.iterrows():
            vals = [
                str(row["student_id"]),
                str(row["subject"]),
                f"{row['attendance']:.0f}%",
                f"{row['midterm_marks']:.0f}",
                f"{row['predicted_marks']:.1f}",
                str(row["expected_grade"]),
            ]
            for val, w in zip(vals, widths):
                pdf.cell(w, 7, _ascii_safe(val), border=1)
            pdf.ln()

    return bytes(pdf.output())


def build_student_pdf_report(
    student: dict, prediction: dict, recommendations: list[dict]
) -> bytes:
    """Generate a personalized PDF report for an individual student."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 17)
    display_name = student.get("student_name")
    title_who = f"{display_name} ({student.get('student_id', 'Custom')})" if display_name and display_name != "Student" else str(student.get("student_id", "Custom"))
    _line(pdf, 10, f"Student Performance Report - {title_who}")

    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(100, 100, 100)
    course_str = f" ({student['course_name']})" if student.get("course_name") else ""
    _line(
        pdf,
        6,
        f"Subject: {student['subject']}{course_str} | Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
    )
    pdf.set_text_color(0, 0, 0)
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 13)
    _line(pdf, 8, "Academic Input Snapshot")
    pdf.set_font("Helvetica", "", 11)
    _line(pdf, 7, f"- Attendance: {student['attendance']:.1f}%")
    _line(pdf, 7, f"- Assignment Score: {student['assignment_score']:.1f} / 100")
    _line(pdf, 7, f"- Midterm Marks: {student['midterm_marks']:.1f} / 100")
    _line(pdf, 7, f"- Study Hours/Day: {student['study_hours']:.1f} hrs")
    _line(pdf, 7, f"- Previous CGPA: {student['previous_gpa']:.2f} / 10.0")
    _line(pdf, 7, f"- Class Participation: {student['class_participation']:.1f} / 10")
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 13)
    _line(pdf, 8, "ML Prediction & Risk Assessment")
    pdf.set_font("Helvetica", "", 11)
    _line(
        pdf,
        7,
        f"- Expected Final Marks: {prediction['expected_marks']:.1f} / 100 (Grade {prediction['expected_grade']})",
    )
    _line(pdf, 7, f"- Probability of Passing: {prediction['pass_probability']:.1f}%")
    _line(
        pdf,
        7,
        f"- Risk Category: {prediction['risk_category']} | Trend: {prediction['performance_trend']} ({prediction['marks_delta_vs_midterm']:+.1f} pts vs midterm)",
    )
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 13)
    _line(pdf, 8, "Explainable AI - Key Factors")
    pdf.set_font("Helvetica", "", 10)
    for item in prediction["explanations"][:5]:
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            pdf.epw,
            6,
            _ascii_safe(f"[{item['status']}] {item['summary']}"),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 13)
    _line(pdf, 8, "Personalized Improvement Recommendations")
    pdf.set_font("Helvetica", "", 10)
    for rec in recommendations:
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            pdf.epw,
            6,
            _ascii_safe(
                f"[{rec['priority']} Priority] {rec['problem']} -> {rec['recommendation']}"
            ),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

    return bytes(pdf.output())
