import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'frontend'))
from analytics import performance, subject_summary, grade
from reports import pdf_report

STUDENTS=[{'id':1,'roll_no':'S1','name':'A & B <Student>','class_name':'A'}, {'id':2,'roll_no':'S2','name':'Missing','class_name':'A'}]
MARKS=[{'id':1,'student_id':1,'marks':'40','max_marks':'50','subject_name':'Python'}, {'id':2,'student_id':1,'marks':'30','max_marks':'100','subject_name':'Python'}]

def test_weighted_percentage_and_missing_are_distinct():
    frame=performance(MARKS,STUDENTS,[])
    assert frame.iloc[0].percentage==pytest.approx(70/150*100)
    assert frame.iloc[0].grade=='E'
    assert frame.iloc[1].grade=='No data'
    assert frame.percentage.count()==1

def test_attendance_uses_weighted_totals():
    frame=performance(MARKS,STUDENTS,[{'student_id':1,'attended':1,'total':2},{'student_id':1,'attended':9,'total':10}])
    assert frame.iloc[0].attendance_pct==pytest.approx(10/12*100)

def test_subject_chart_uses_mean_normalized_assessment_scores():
    assert subject_summary(MARKS).iloc[0].percentage==55

@pytest.mark.parametrize('score,label',[(90,'A+'),(80,'A'),(70,'B'),(60,'C'),(50,'D'),(40,'E'),(39.99,'F')])
def test_grade_boundaries(score,label):
    assert grade(score)==label

def test_pdf_handles_user_text_and_missing_values():
    pdf=pdf_report(performance(MARKS,STUDENTS,[]),'Report <2026>','Term & Class')
    assert pdf.startswith(b'%PDF-')
    assert len(pdf)>1000

def test_empty_students():
    assert performance([],[],[]).empty
