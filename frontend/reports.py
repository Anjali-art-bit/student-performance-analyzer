from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import landscape, A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

def pdf_report(frame, title, subtitle):
    buffer = BytesIO()
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), rightMargin=25, leftMargin=25)
    story = [Paragraph(escape(title), styles['Title']),
             Paragraph(escape(subtitle), styles['Normal']), Spacer(1, 16)]
    cols = ['roll_no', 'name', 'class_name', 'marks', 'max_marks', 'percentage', 'attendance_pct', 'grade']
    labels = ['Roll', 'Student', 'Class', 'Marks', 'Maximum', 'Score %', 'Attendance %', 'Grade']
    values = frame[cols].copy()
    for c in ['marks', 'max_marks', 'percentage', 'attendance_pct']:
        values[c] = values[c].map(lambda x: '-' if x != x else f'{x:.1f}')
    rows = [[Paragraph(x, styles['Normal']) for x in labels]]
    rows += [[Paragraph(escape(str(x)), styles['Normal']) for x in row] for row in values.values]
    table = Table(rows, repeatRows=1, colWidths=[58,150,95,65,65,65,85,55])
    table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8edfc')),
                              ('GRID',(0,0),(-1,-1),.3,colors.HexColor('#d8deeb')),
                              ('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),9)]))
    story += [table, Spacer(1, 12), Paragraph('Weighted score = total earned / total maximum. Missing scores are not zero. Attendance uses selected terms. Synthetic demo data is for learning only.', styles['Normal'])]
    doc.build(story)
    return buffer.getvalue()
