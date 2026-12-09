"""Personalized improvement plans, AI weekly study planner, and smart notifications."""

from __future__ import annotations

import pandas as pd


SUBJECT_STUDY_TIPS = {
    "Maths": "Practice 15-20 daily problem sets and review core formulas before timed drills.",
    "Physics": "Focus on conceptual derivations, free-body/circuit diagrams, and numericals.",
    "Programming": "Write and debug code daily; build small test scripts for weak topics.",
    "AI/ML": "Work through step-by-step model math and implement small datasets in Python.",
}


def generate_recommendations(student: dict, prediction: dict | None = None) -> list[dict]:
    """Generate actionable problem-to-recommendation pairs tailored to the student."""
    attendance = float(student["attendance"])
    assignment = float(student["assignment_score"])
    midterm = float(student["midterm_marks"])
    study_hours = float(student["study_hours"])
    participation = float(student["class_participation"])
    prev_gpa = float(student["previous_gpa"])
    subject = str(student.get("subject", "General"))

    risk = (
        prediction["risk_category"]
        if prediction
        else str(student.get("risk_category", "Medium"))
    )

    recs: list[dict] = []

    if attendance < 75:
        recs.append(
            {
                "priority": "High" if attendance < 62 else "Medium",
                "problem": f"Low attendance ({attendance:.1f}%)",
                "recommendation": "Attend regular classes and labs; target at least 85% attendance over the next 4 weeks.",
            }
        )

    if midterm < 60:
        subject_tip = SUBJECT_STUDY_TIPS.get(
            subject, "Practice daily past-paper questions and review foundational topics."
        )
        recs.append(
            {
                "priority": "High" if midterm < 45 else "Medium",
                "problem": f"Poor {subject} midterm marks ({midterm:.1f}/100)",
                "recommendation": subject_tip,
            }
        )

    if assignment < 65:
        recs.append(
            {
                "priority": "High" if assignment < 50 else "Medium",
                "problem": f"Low assignment scores ({assignment:.1f}/100)",
                "recommendation": "Complete all pending assignments early and review rubric feedback with instructors.",
            }
        )

    if study_hours < 2.5 or (prediction and prediction.get("marks_delta_vs_midterm", 0) < 0):
        recs.append(
            {
                "priority": "Medium",
                "problem": f"Insufficient exam preparation ({study_hours:.1f} hrs/day)",
                "recommendation": "Follow a structured weekly study plan with 45-minute focused study blocks and active recall.",
            }
        )

    if participation < 5.0:
        recs.append(
            {
                "priority": "Low",
                "problem": f"Low class participation ({participation:.1f}/10)",
                "recommendation": "Join tutorial discussions, ask clarifying questions, and attend weekly office hours.",
            }
        )

    if prev_gpa < 5.75:
        recs.append(
            {
                "priority": "Medium",
                "problem": f"Low previous CGPA ({prev_gpa:.2f}/10.0)",
                "recommendation": "Pair with an academic mentor or peer tutor to close prerequisite concept gaps.",
            }
        )

    if risk == "High":
        recs.append(
            {
                "priority": "High",
                "problem": "Classified as High Academic Risk",
                "recommendation": "Schedule immediate academic counselling and bi-weekly progress checkpoints before finals.",
            }
        )

    if not recs:
        recs.append(
            {
                "priority": "Low",
                "problem": "On track for strong performance",
                "recommendation": f"Maintain consistency in {subject}; attempt advanced practice problems and mentor peers.",
            }
        )

    priority_order = {"High": 0, "Medium": 1, "Low": 2}
    recs.sort(key=lambda r: priority_order.get(r["priority"], 3))
    return recs


def generate_weekly_study_plan(student: dict, target_hours_per_day: float | None = None) -> pd.DataFrame:
    """Create a tailored 7-day weekly study schedule emphasizing the student's weak areas."""
    subject = str(student.get("subject", "Core Subject"))
    current_hours = float(student.get("study_hours", 2.0))
    recommended_hours = target_hours_per_day or round(min(5.5, max(2.5, current_hours + 1.5)), 1)

    weak_areas: list[str] = []
    if float(student.get("midterm_marks", 70)) < 65:
        weak_areas.append(f"{subject} Core Concepts & Exam Drills")
    if float(student.get("assignment_score", 70)) < 70:
        weak_areas.append("Pending Assignments & Lab Practice")
    if float(student.get("attendance", 80)) < 75:
        weak_areas.append("Missed Lecture Catch-up Notes")
    if not weak_areas:
        weak_areas.append(f"{subject} Advanced Problem Solving")

    primary_focus = weak_areas[0]
    secondary_focus = weak_areas[1] if len(weak_areas) > 1 else f"{subject} Mock Practice"

    plan_rows = [
        {
            "Day": "Monday",
            "Focus Area": primary_focus,
            "Duration (hrs)": recommended_hours,
            "Action Plan": f"Review lecture notes and solve 10 targeted {subject} problems.",
        },
        {
            "Day": "Tuesday",
            "Focus Area": secondary_focus,
            "Duration (hrs)": recommended_hours,
            "Action Plan": "Complete assignment tasks and flag difficult questions for office hours.",
        },
        {
            "Day": "Wednesday",
            "Focus Area": f"{subject} Active Recall",
            "Duration (hrs)": max(2.0, round(recommended_hours - 0.5, 1)),
            "Action Plan": "Summarize key formulas/algorithms from memory and verify gaps.",
        },
        {
            "Day": "Thursday",
            "Focus Area": primary_focus,
            "Duration (hrs)": recommended_hours,
            "Action Plan": "Attend instructor office hours or peer group study session.",
        },
        {
            "Day": "Friday",
            "Focus Area": "Timed Practice Quiz",
            "Duration (hrs)": max(2.0, round(recommended_hours - 0.5, 1)),
            "Action Plan": f"Take a 45-minute timed mini-test on {subject} and review errors.",
        },
        {
            "Day": "Saturday",
            "Focus Area": "Full-Length Revision",
            "Duration (hrs)": round(recommended_hours + 0.5, 1),
            "Action Plan": "Solve one full past-exam section under realistic exam conditions.",
        },
        {
            "Day": "Sunday",
            "Focus Area": "Light Review & Planning",
            "Duration (hrs)": 1.5,
            "Action Plan": "Review error log from the week and set targets for next week.",
        },
    ]
    return pd.DataFrame(plan_rows)


def generate_smart_notifications(df_with_preds: pd.DataFrame, max_alerts: int = 12) -> list[dict]:
    """Identify students requiring immediate alerts due to high risk or performance drops."""
    alerts: list[dict] = []
    for _, row in df_with_preds.iterrows():
        sid = str(row["student_id"])
        subject = str(row["subject"])
        attendance = float(row["attendance"])
        midterm = float(row["midterm_marks"])
        pred_marks = float(row["predicted_marks"])
        pred_risk = str(row["predicted_risk"])
        change = float(row.get("predicted_change", pred_marks - midterm))

        if pred_risk == "High":
            alerts.append(
                {
                    "severity": "Critical",
                    "student_id": sid,
                    "subject": subject,
                    "message": (
                        f"{sid} ({subject}) flagged HIGH RISK — predicted {pred_marks:.1f}/100, "
                        f"attendance {attendance:.0f}%, midterm {midterm:.0f}/100."
                    ),
                }
            )
        elif change <= -5.0 or attendance < 65:
            alerts.append(
                {
                    "severity": "Warning",
                    "student_id": sid,
                    "subject": subject,
                    "message": (
                        f"{sid} ({subject}) shows performance drop risk — "
                        f"attendance {attendance:.0f}%, expected change {change:+.1f} pts."
                    ),
                }
            )

    severity_rank = {"Critical": 0, "Warning": 1}
    alerts.sort(key=lambda a: severity_rank.get(a["severity"], 2))
    return alerts[:max_alerts]
