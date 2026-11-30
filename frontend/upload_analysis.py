"""Validation and calculations for the privacy-first, in-memory file analyzer."""
from io import BytesIO

import pandas as pd

REQUIRED = {"student_id", "subject", "marks"}
OPTIONAL = {"max_marks", "attendance_pct", "class"}
MAX_ROWS = 20_000
MAX_BYTES = 10_000_000


def read_upload(name: str, contents: bytes) -> pd.DataFrame:
    if len(contents) > MAX_BYTES:
        raise ValueError("File is larger than 10 MB.")
    try:
        if name.lower().endswith(".csv"):
            frame = pd.read_csv(BytesIO(contents), keep_default_na=False)
        elif name.lower().endswith((".xlsx", ".xls")):
            frame = pd.read_excel(BytesIO(contents), keep_default_na=False)
        else:
            raise ValueError("Choose a CSV or Excel file (.xlsx or .xls).")
    except (pd.errors.ParserError, UnicodeDecodeError, ImportError, ValueError) as exc:
        if isinstance(exc, ValueError) and str(exc).startswith("Choose a"):
            raise
        raise ValueError(f"Could not read this file: {exc}") from exc
    if frame.empty:
        raise ValueError("The file has no data rows.")
    if len(frame) > MAX_ROWS:
        raise ValueError(f"Files can contain at most {MAX_ROWS:,} rows.")
    frame.columns = [str(c).strip().lower() for c in frame.columns]
    if len(set(frame.columns)) != len(frame.columns):
        raise ValueError("Column names must be unique after trimming and lowercasing.")
    missing = REQUIRED - set(frame.columns)
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(sorted(missing)))
    return frame


def validate(frame: pd.DataFrame) -> tuple[pd.DataFrame, list[str], list[str]]:
    """Return clean rows, blocking errors, and non-blocking data warnings."""
    data = frame.copy()
    errors: list[str] = []
    warnings: list[str] = []
    duplicated = data.duplicated(keep=False)
    if duplicated.any():
        errors.append(f"{int(duplicated.sum())} row(s) are exact duplicates. Remove duplicate rows.")

    blank_id = data.student_id.astype(str).str.strip().eq("")
    blank_subject = data.subject.astype(str).str.strip().eq("")
    blank_marks = data.marks.astype(str).str.strip().eq("")
    if blank_id.any(): errors.append(f"{int(blank_id.sum())} row(s) have a missing student_id.")
    if blank_subject.any(): errors.append(f"{int(blank_subject.sum())} row(s) have a missing subject.")
    if blank_marks.any(): errors.append(f"{int(blank_marks.sum())} row(s) have missing marks.")

    for col, default in (("max_marks", 100), ("attendance_pct", None)):
        if col not in data:
            data[col] = default
    data["marks_num"] = pd.to_numeric(data.marks, errors="coerce")
    data["max_num"] = pd.to_numeric(data.max_marks, errors="coerce")
    invalid_marks = data.marks_num.isna() & ~blank_marks
    if invalid_marks.any(): errors.append(f"{int(invalid_marks.sum())} row(s) have non-numeric marks.")
    invalid_max = data.max_num.isna()
    if invalid_max.any(): errors.append(f"{int(invalid_max.sum())} row(s) have missing or non-numeric max_marks.")
    valid_max = data.max_num.notna() & (data.max_num <= 0)
    if valid_max.any(): errors.append(f"{int(valid_max.sum())} row(s) have max_marks at or below zero.")
    outside = data.marks_num.notna() & data.max_num.notna() & ((data.marks_num < 0) | (data.marks_num > data.max_num))
    if outside.any(): errors.append(f"{int(outside.sum())} row(s) have marks outside 0 to max_marks.")

    if "attendance_pct" in frame:
        attendance = data.attendance_pct.astype(str).str.strip()
        present = attendance.ne("")
        values = pd.to_numeric(data.attendance_pct, errors="coerce")
        bad = present & (values.isna() | (values < 0) | (values > 100))
        if bad.any(): errors.append(f"{int(bad.sum())} row(s) have attendance_pct that is not a number from 0 to 100.")
        data["attendance_num"] = values
    else:
        data["attendance_num"] = float("nan")

    missing_cells = int(frame.replace("", pd.NA).isna().sum().sum())
    if missing_cells:
        warnings.append(f"There are {missing_cells} blank cell(s). Missing marks block analysis; missing attendance is left unavailable.")
    if "class" not in data:
        data["class"] = "Not provided"
        warnings.append("No class column was found; class filters are unavailable.")
    if data["student_id"].nunique() < 2:
        warnings.append("Only one student_id is present; group comparisons may not be useful.")
    data["student_id"] = data.student_id.astype(str).str.strip()
    data["subject"] = data.subject.astype(str).str.strip()
    data["class"] = data["class"].replace("", "Not provided").astype(str)
    data["score_pct"] = data.marks_num / data.max_num * 100
    return data, errors, warnings


def summarize(data: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per-student and per-subject summaries from already validated rows."""
    students = data.groupby(["student_id", "class"], dropna=False).agg(
        total_marks=("marks_num", "sum"), total_possible=("max_num", "sum"),
        assessments=("subject", "size"), attendance_pct=("attendance_num", "mean"),
    ).reset_index()
    students["average_pct"] = students.total_marks / students.total_possible * 100
    students = students.sort_values(["class", "student_id"], kind="stable").reset_index(drop=True)
    students["student_id"] = [f"Learner {i:03d}" for i in range(1, len(students) + 1)]
    subjects = data.groupby("subject", as_index=False).agg(
        average_pct=("score_pct", "mean"), records=("score_pct", "size"),
    )
    return students, subjects


def safe_preview(frame: pd.DataFrame) -> pd.DataFrame:
    """Show helpful columns while replacing IDs and suppressing likely identifiers."""
    sensitive = ("name", "roll", "email", "phone", "address", "birth", "dob", "student_number")
    visible = [c for c in frame.columns if not any(token in c.lower() for token in sensitive)]
    preview = frame.loc[:, visible].head(12).copy()
    if "student_id" in preview:
        ids = {value: f"Learner {i:03d}" for i, value in enumerate(frame.student_id.drop_duplicates(), 1)}
        preview["student_id"] = preview.student_id.map(ids)
    return preview


def filterable_extra_columns(columns: list[str]) -> tuple[list[str], list[str]]:
    sensitive = ("name", "roll", "email", "phone", "address", "birth", "dob", "student_number")
    hidden = [c for c in columns if any(token in c.lower() for token in sensitive)]
    return [c for c in columns if c not in hidden], hidden
