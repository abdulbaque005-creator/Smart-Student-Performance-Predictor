"""SQLite database management for student records and prediction alerts."""

from __future__ import annotations

import sqlite3
from pathlib import Path
import pandas as pd

from src.config import CSV_PATH, DB_PATH


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """Open a SQLite connection to the student database."""
    target = db_path or DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_student_columns(conn: sqlite3.Connection) -> None:
    """Ensure newer optional display columns exist on existing SQLite tables."""
    existing = {
        row[1] for row in conn.execute("PRAGMA table_info(students)").fetchall()
    }
    if "student_name" not in existing:
        conn.execute("ALTER TABLE students ADD COLUMN student_name TEXT DEFAULT 'Student'")
    if "course_name" not in existing:
        conn.execute("ALTER TABLE students ADD COLUMN course_name TEXT DEFAULT ''")
    conn.commit()


def init_db(db_path: Path | None = None, csv_path: Path | None = None) -> None:
    """Create tables if needed and seed student records from CSV when empty."""
    conn = get_connection(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS students (
                student_id TEXT PRIMARY KEY,
                student_name TEXT DEFAULT 'Student',
                course_name TEXT DEFAULT '',
                semester INTEGER NOT NULL,
                subject TEXT NOT NULL,
                attendance REAL NOT NULL,
                assignment_score REAL NOT NULL,
                midterm_marks REAL NOT NULL,
                study_hours REAL NOT NULL,
                previous_gpa REAL NOT NULL,
                class_participation REAL NOT NULL,
                final_marks REAL,
                risk_category TEXT
            )
            """
        )
        _ensure_student_columns(conn)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS prediction_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                predicted_marks REAL NOT NULL,
                expected_grade TEXT NOT NULL,
                pass_probability REAL NOT NULL,
                predicted_risk TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()

        count = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        source_csv = csv_path or CSV_PATH
        if count == 0 and source_csv.exists():
            df = pd.read_csv(source_csv)
            if "student_name" not in df.columns:
                df["student_name"] = "Student"
            if "course_name" not in df.columns:
                df["course_name"] = ""
            df.to_sql("students", conn, if_exists="append", index=False)
    finally:
        conn.close()


def fetch_all_students(db_path: Path | None = None) -> pd.DataFrame:
    """Return all student records, placing named profiles first then student_id."""
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        return pd.read_sql_query(
            """
            SELECT * FROM students
            ORDER BY CASE WHEN student_name = 'Ab Baque' THEN 0 ELSE 1 END, student_id
            """,
            conn,
        )
    finally:
        conn.close()


def upsert_student(record: dict, db_path: Path | None = None) -> None:
    """Insert or update a student record in SQLite."""
    init_db(db_path)
    payload = {
        "student_name": record.get("student_name") or "Student",
        "course_name": record.get("course_name") or "",
        **record,
    }
    conn = get_connection(db_path)
    try:
        conn.execute(
            """
            INSERT INTO students (
                student_id, student_name, course_name, semester, subject, attendance,
                assignment_score, midterm_marks, study_hours, previous_gpa,
                class_participation, final_marks, risk_category
            )
            VALUES (
                :student_id, :student_name, :course_name, :semester, :subject, :attendance,
                :assignment_score, :midterm_marks, :study_hours, :previous_gpa,
                :class_participation, :final_marks, :risk_category
            )
            ON CONFLICT(student_id) DO UPDATE SET
                student_name = excluded.student_name,
                course_name = excluded.course_name,
                semester = excluded.semester,
                subject = excluded.subject,
                attendance = excluded.attendance,
                assignment_score = excluded.assignment_score,
                midterm_marks = excluded.midterm_marks,
                study_hours = excluded.study_hours,
                previous_gpa = excluded.previous_gpa,
                class_participation = excluded.class_participation,
                final_marks = excluded.final_marks,
                risk_category = excluded.risk_category
            """,
            payload,
        )
        conn.commit()
    finally:
        conn.close()


def delete_student(student_id: str, db_path: Path | None = None) -> None:
    """Delete a student record by student_id."""
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        conn.execute("DELETE FROM students WHERE student_id = ?", (student_id,))
        conn.commit()
    finally:
        conn.close()


def log_prediction(
    student_id: str,
    predicted_marks: float,
    expected_grade: str,
    pass_probability: float,
    predicted_risk: str,
    db_path: Path | None = None,
) -> None:
    """Store a prediction event in SQLite history."""
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        conn.execute(
            """
            INSERT INTO prediction_history (
                student_id, predicted_marks, expected_grade, pass_probability, predicted_risk
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (student_id, predicted_marks, expected_grade, pass_probability, predicted_risk),
        )
        conn.commit()
    finally:
        conn.close()


def fetch_prediction_history(
    limit: int = 50, db_path: Path | None = None
) -> pd.DataFrame:
    """Fetch recent predictions logged in SQLite."""
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        return pd.read_sql_query(
            "SELECT * FROM prediction_history ORDER BY id DESC LIMIT ?",
            conn,
            params=(limit,),
        )
    finally:
        conn.close()
