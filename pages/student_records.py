"""Page 2: Student Records - Search, inspect, add/update, and upload student data."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.config import CSV_PATH, SUBJECTS, marks_to_grade
from src.data_generator import assign_risk_category
from src.database import delete_student, fetch_all_students, upsert_student
from src.preprocessing import clean_student_dataframe
from src.ui_theme import render_risk_badge


st.title("Student Records")
st.caption("Search, inspect, add, update, or import anonymized student academic records in SQLite.")

df = fetch_all_students()

# Search and filter controls
c1, c2, c3, c4 = st.columns((1.5, 1.0, 1.0, 1.0))
with c1:
    search_query = st.text_input("Search by Name or Student ID", placeholder="e.g. Ab Baque or RK4P25PNA33")
with c2:
    subject_filter = st.selectbox("Subject", ["All"] + sorted(df["subject"].unique().tolist()))
with c3:
    risk_filter = st.selectbox("Risk Category", ["All", "Low", "Medium", "High"])
with c4:
    sem_filter = st.selectbox(
        "Semester", ["All"] + [str(s) for s in sorted(df["semester"].unique().tolist())]
    )

view_df = df.copy()
if search_query.strip():
    q = search_query.strip()
    mask = view_df["student_id"].str.contains(q, case=False, na=False)
    if "student_name" in view_df.columns:
        mask = mask | view_df["student_name"].str.contains(q, case=False, na=False)
    if "course_name" in view_df.columns:
        mask = mask | view_df["course_name"].str.contains(q, case=False, na=False)
    view_df = view_df[mask]
if subject_filter != "All":
    view_df = view_df[view_df["subject"] == subject_filter]
if risk_filter != "All":
    view_df = view_df[view_df["risk_category"] == risk_filter]
if sem_filter != "All":
    view_df = view_df[view_df["semester"] == int(sem_filter)]

st.write(f"Showing **{len(view_df)}** of **{len(df)}** student records.")
st.dataframe(view_df, use_container_width=True, hide_index=True)

st.divider()

# Detailed Student Inspector
st.subheader("Student Detail Inspector")
if not view_df.empty:
    selected_id = st.selectbox("Select Student ID to inspect", view_df["student_id"].tolist())
    stu = view_df[view_df["student_id"] == selected_id].iloc[0]

    d1, d2, d3, d4, d5 = st.columns(5)
    d1.metric("Subject", str(stu["subject"]))
    d2.metric("Attendance", f"{stu['attendance']:.1f}%")
    d3.metric("Assignments", f"{stu['assignment_score']:.1f}/100")
    d4.metric("Midterm", f"{stu['midterm_marks']:.1f}/100")
    final_val = stu["final_marks"]
    d5.metric(
        "Final Marks",
        f"{final_val:.1f}/100 ({marks_to_grade(final_val)})" if pd.notna(final_val) else "Pending",
    )

    extra1, extra2, extra3, extra4 = st.columns(4)
    extra1.metric("Study Hours / Day", f"{stu['study_hours']:.1f} hrs")
    extra2.metric("Previous CGPA", f"{stu['previous_gpa']:.2f} / 10.0")
    extra3.metric("Participation", f"{stu['class_participation']:.1f} / 10")
    with extra4:
        st.caption("Recorded Risk Tier")
        st.markdown(render_risk_badge(str(stu["risk_category"])), unsafe_allow_html=True)

st.divider()

# Add / Update Student Record & Batch CSV Import
tab_add, tab_upload, tab_delete = st.tabs(
    ["Add / Update Student", "Import CSV Batch", "Delete Record"]
)

with tab_add:
    with st.form("upsert_student_form"):
        f1, f2, f3 = st.columns(3)
        with f1:
            new_id = st.text_input("Student ID", value=f"STU{101 + len(df)}")
            new_sem = st.number_input("Semester", min_value=1, max_value=8, value=4)
            new_subj = st.selectbox("Subject", SUBJECTS)
            new_att = st.slider("Attendance (%)", 0.0, 100.0, 78.0, 1.0)
        with f2:
            new_assign = st.slider("Assignment Score", 0.0, 100.0, 75.0, 1.0)
            new_mid = st.slider("Midterm Marks", 0.0, 100.0, 72.0, 1.0)
            new_hours = st.slider("Study Hours / Day", 0.0, 12.0, 3.0, 0.5)
        with f3:
            new_gpa = st.slider("Previous CGPA (0-10.0)", 0.0, 10.0, 7.60, 0.05)
            new_part = st.slider("Class Participation (1-10)", 0.0, 10.0, 7.0, 0.5)
            new_final = st.number_input(
                "Actual Final Marks (leave 0 if unknown/pending)", 0.0, 100.0, 76.0, 1.0
            )
            has_final = st.checkbox("Include final marks as historical outcome", value=True)

        submitted = st.form_submit_button("Save Student Record", type="primary")
        if submitted:
            clean_id = new_id.strip().upper()
            if not clean_id:
                st.error("Student ID cannot be empty.")
            else:
                final_marks_val = float(new_final) if has_final else None
                risk_val = (
                    assign_risk_category(final_marks_val, new_att, new_mid)
                    if final_marks_val is not None
                    else assign_risk_category(new_mid, new_att, new_mid)
                )
                upsert_student(
                    {
                        "student_id": clean_id,
                        "semester": int(new_sem),
                        "subject": new_subj,
                        "attendance": float(new_att),
                        "assignment_score": float(new_assign),
                        "midterm_marks": float(new_mid),
                        "study_hours": float(new_hours),
                        "previous_gpa": float(new_gpa),
                        "class_participation": float(new_part),
                        "final_marks": final_marks_val,
                        "risk_category": risk_val,
                    }
                )
                fetch_all_students().to_csv(CSV_PATH, index=False)
                st.success(f"Saved record for {clean_id}.")
                st.rerun()

with tab_upload:
    st.markdown(
        "Upload a CSV containing columns: `student_id`, `subject`, `attendance`, "
        "`assignment_score`, `midterm_marks`, `study_hours`, `previous_gpa`, `class_participation` "
        "(optional: `semester`, `final_marks`, `risk_category`)."
    )
    uploaded_file = st.file_uploader("Choose CSV file", type=["csv"])
    if uploaded_file is not None:
        raw_upload = pd.read_csv(uploaded_file)
        cleaned_upload = clean_student_dataframe(raw_upload, require_targets=False)
        st.dataframe(cleaned_upload.head(10), use_container_width=True, hide_index=True)
        if st.button("Import Uploaded Records into Database"):
            count = 0
            for idx, row in cleaned_upload.iterrows():
                sid = str(row.get("student_id", f"IMP{idx + 1}")).strip()
                final_m = row["final_marks"] if "final_marks" in row and pd.notna(row["final_marks"]) else None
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
                        "final_marks": float(final_m) if final_m is not None else None,
                        "risk_category": risk_c,
                    }
                )
                count += 1
            fetch_all_students().to_csv(CSV_PATH, index=False)
            st.success(f"Imported {count} records into SQLite.")
            st.rerun()

with tab_delete:
    if not df.empty:
        del_id = st.selectbox("Select Student ID to remove", df["student_id"].tolist(), key="del_sid")
        if st.button("Delete Selected Record", type="secondary"):
            delete_student(del_id)
            fetch_all_students().to_csv(CSV_PATH, index=False)
            st.warning(f"Deleted {del_id}.")
            st.rerun()
