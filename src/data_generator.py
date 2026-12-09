"""Synthetic anonymized student dataset generator for Smart Student Performance Predictor."""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

from src.config import CSV_PATH, SUBJECTS


SUBJECT_DIFFICULTY_OFFSET = {
    "Maths": -4.0,
    "Physics": 0.0,
    "Programming": 5.5,
    "AI/ML": 2.5,
}


def assign_risk_category(
    final_marks: float, attendance: float, midterm_marks: float
) -> str:
    """Derive historical risk label from observed outcomes and engagement."""
    composite = 0.55 * final_marks + 0.25 * attendance + 0.20 * midterm_marks
    if final_marks < 48 or attendance < 62 or composite < 54:
        return "High"
    if final_marks < 68 or attendance < 76 or composite < 71:
        return "Medium"
    return "Low"


def generate_student_dataset(
    n_students: int = 500, seed: int = 42, output_path: Path | None = None
) -> pd.DataFrame:
    """Generate a synthetic, anonymized student academic dataset and save to CSV."""
    rng = np.random.default_rng(seed)

    seed_rows = [
        {
            "student_id": "STU101",
            "semester": 4,
            "subject": "AI/ML",
            "attendance": 92.0,
            "assignment_score": 85.0,
            "midterm_marks": 78.0,
            "study_hours": 4.0,
            "previous_gpa": 8.85,
            "class_participation": 8.5,
            "final_marks": 84.0,
            "risk_category": "Low",
        },
        {
            "student_id": "STU102",
            "semester": 4,
            "subject": "Maths",
            "attendance": 52.0,
            "assignment_score": 40.0,
            "midterm_marks": 38.0,
            "study_hours": 1.0,
            "previous_gpa": 4.90,
            "class_participation": 3.5,
            "final_marks": 42.0,
            "risk_category": "High",
        },
        {
            "student_id": "STU103",
            "semester": 6,
            "subject": "Programming",
            "attendance": 85.0,
            "assignment_score": 90.0,
            "midterm_marks": 88.0,
            "study_hours": 5.0,
            "previous_gpa": 9.35,
            "class_participation": 9.0,
            "final_marks": 91.0,
            "risk_category": "Low",
        },
        {
            "student_id": "STU104",
            "semester": 3,
            "subject": "Physics",
            "attendance": 65.0,
            "assignment_score": 55.0,
            "midterm_marks": 48.0,
            "study_hours": 2.0,
            "previous_gpa": 6.00,
            "class_participation": 5.0,
            "final_marks": 54.0,
            "risk_category": "Medium",
        },
    ]

    remaining = max(0, n_students - len(seed_rows))
    rows = list(seed_rows)

    # Generate latent student capability profiles across 3 realistic tiers
    tier_probs = [0.68, 0.24, 0.08]
    tiers = rng.choice(["strong", "moderate", "struggling"], size=remaining, p=tier_probs)

    for idx, tier in enumerate(tiers):
        student_id = f"STU{101 + len(seed_rows) + idx}"
        semester = int(rng.integers(1, 9))
        subject = str(rng.choice(SUBJECTS))
        subj_offset = SUBJECT_DIFFICULTY_OFFSET[subject]

        if tier == "strong":
            attendance = float(np.clip(rng.normal(88.5, 6.5), 72, 100))
            study_hours = float(np.clip(rng.normal(4.2, 1.0), 2.0, 7.5))
            previous_gpa = float(np.clip(rng.normal(8.6, 0.85), 6.5, 10.0))
            class_participation = float(np.clip(rng.normal(8.0, 1.1), 5.0, 10.0))
            assignment_score = float(np.clip(rng.normal(84.0, 7.5), 62, 100))
            midterm_marks = float(np.clip(rng.normal(79.0 + 0.5 * subj_offset, 8.0), 58, 100))
        elif tier == "moderate":
            attendance = float(np.clip(rng.normal(72.0, 7.0), 55, 90))
            study_hours = float(np.clip(rng.normal(2.5, 0.7), 1.0, 4.5))
            previous_gpa = float(np.clip(rng.normal(6.6, 0.85), 4.5, 8.5))
            class_participation = float(np.clip(rng.normal(5.8, 1.2), 3.0, 8.5))
            assignment_score = float(np.clip(rng.normal(66.0, 8.0), 42, 86))
            midterm_marks = float(np.clip(rng.normal(61.0 + 0.5 * subj_offset, 7.5), 40, 82))
        else:
            attendance = float(np.clip(rng.normal(53.0, 7.5), 30, 70))
            study_hours = float(np.clip(rng.normal(1.2, 0.5), 0.3, 2.5))
            previous_gpa = float(np.clip(rng.normal(4.6, 0.75), 2.5, 6.5))
            class_participation = float(np.clip(rng.normal(3.5, 1.1), 1.0, 6.5))
            assignment_score = float(np.clip(rng.normal(44.0, 8.5), 20, 65))
            midterm_marks = float(np.clip(rng.normal(39.0 + 0.5 * subj_offset, 8.0), 18, 60))

        # Ground-truth final marks relationship with realistic noise
        expected_final = (
            0.22 * attendance
            + 0.24 * assignment_score
            + 0.34 * midterm_marks
            + 2.3 * study_hours
            + 1.4 * previous_gpa
            + 0.7 * class_participation
            + 0.35 * subj_offset
            - 5.0
        )
        final_marks = float(np.clip(expected_final + rng.normal(0, 3.2), 15, 100))
        risk_category = assign_risk_category(final_marks, attendance, midterm_marks)

        rows.append(
            {
                "student_id": student_id,
                "semester": semester,
                "subject": subject,
                "attendance": round(attendance, 1),
                "assignment_score": round(assignment_score, 1),
                "midterm_marks": round(midterm_marks, 1),
                "study_hours": round(study_hours, 1),
                "previous_gpa": round(previous_gpa, 2),
                "class_participation": round(class_participation, 1),
                "final_marks": round(final_marks, 1),
                "risk_category": risk_category,
            }
        )

    df = pd.DataFrame(rows)
    target_path = output_path or CSV_PATH
    target_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(target_path, index=False)
    return df


if __name__ == "__main__":
    generated = generate_student_dataset()
    print(f"Generated {len(generated)} student records at {CSV_PATH}")
    print(generated["risk_category"].value_counts())
