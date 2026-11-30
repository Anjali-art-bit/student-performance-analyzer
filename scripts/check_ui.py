"""Streamlit application checks against a running local PHP/MySQL API."""
import os
import sys
from pathlib import Path
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'frontend'))
for line in (ROOT/'.env').read_text().splitlines():
    if '=' in line and not line.startswith('#'):
        k,v=line.split('=',1);os.environ.setdefault(k,v)

def assert_clean(app):
    assert not list(app.exception),[(x.message) for x in app.exception]
    assert not list(app.error),[(x.value) for x in app.error]

def sign_in(email):
    app=AppTest.from_file(str(ROOT/'frontend/app.py'),default_timeout=30).run()
    assert_clean(app)
    app.text_input[0].set_value(email)
    app.text_input[1].set_value(os.environ['DEMO_PASSWORD'])
    app.button[0].click().run()
    assert_clean(app)
    return app

admin=sign_in('admin@demo.local')
for page in ['Students','Subjects','Assessments','Attendance','Import CSV','User accounts','My account','Dashboard']:
    admin.sidebar.radio[0].set_value(page).run()
    assert_clean(admin)
print('PASS: admin login, dashboard charts, forms, import page, accounts, settings.')
student=sign_in('student@demo.local')
assert student.sidebar.radio[0].options==['Dashboard','My account']
assert int(student.metric[0].value)==1
print('PASS: student dashboard shows one student and only authorized navigation.')
