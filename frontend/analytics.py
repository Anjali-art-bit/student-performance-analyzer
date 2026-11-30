"""Pure presentation-side analytics of authorized records returned by PHP."""
import pandas as pd

def performance(assessments, students, attendance):
    people = pd.DataFrame(students)
    if people.empty:
        return pd.DataFrame()
    result = people[['id', 'roll_no', 'name', 'class_name']].rename(columns={'id': 'student_id'})
    marks = pd.DataFrame(assessments)
    if not marks.empty:
        marks[['marks', 'max_marks']] = marks[['marks', 'max_marks']].astype(float)
        totals = marks.groupby('student_id', as_index=False).agg(
            marks=('marks', 'sum'), max_marks=('max_marks', 'sum'), assessments=('id', 'count'))
        totals['percentage'] = totals['marks'] / totals['max_marks'] * 100
        result = result.merge(totals, on='student_id', how='left')
    else:
        for c in ['marks', 'max_marks', 'assessments', 'percentage']:
            result[c] = float('nan')
    att = pd.DataFrame(attendance)
    if not att.empty:
        att[['attended', 'total']] = att[['attended', 'total']].astype(int)
        att = att.groupby('student_id', as_index=False)[['attended', 'total']].sum()
        att['attendance_pct'] = att['attended'] / att['total'] * 100
        result = result.merge(att[['student_id', 'attendance_pct']], on='student_id', how='left')
    else:
        result['attendance_pct'] = float('nan')
    result['grade'] = result['percentage'].map(grade)
    return result

def grade(value):
    if pd.isna(value):
        return 'No data'
    for cutoff, label in [(90, 'A+'), (80, 'A'), (70, 'B'), (60, 'C'), (50, 'D'), (40, 'E')]:
        if value >= cutoff:
            return label
    return 'F'

def subject_summary(assessments):
    frame = pd.DataFrame(assessments)
    if frame.empty:
        return frame
    frame[['marks', 'max_marks']] = frame[['marks', 'max_marks']].astype(float)
    frame['percentage'] = frame.marks / frame.max_marks * 100
    return frame.groupby('subject_name', as_index=False).agg(
        percentage=('percentage', 'mean'), records=('id', 'count'))
