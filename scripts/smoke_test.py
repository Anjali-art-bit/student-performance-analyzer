"""Run against a seeded LOCAL instance. Creates temporary records then cleans up."""
import json
import os
import sys
import uuid
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

# Load simple local environment without installing dotenv.
env_path=Path(__file__).resolve().parents[1]/'.env'
if env_path.exists():
    for line in env_path.read_text().splitlines():
        if line.strip() and not line.lstrip().startswith('#') and '=' in line:
            key,value=line.split('=',1);os.environ.setdefault(key.strip(),value.strip())
BASE=os.getenv('API_TEST_URL','http://127.0.0.1:8000/api').rstrip('/')
PASSWORD=os.getenv('DEMO_PASSWORD')
if not PASSWORD:
    sys.exit('Set DEMO_PASSWORD or create .env before running.')

def call(method,path,data=None,token=None,expected=200):
    headers={'Content-Type':'application/json'}
    if token:headers['Authorization']='Bearer '+token
    req=Request(BASE+path,data=json.dumps(data).encode() if data is not None else None,headers=headers,method=method)
    try:
        with urlopen(req,timeout=20) as response:
            status=response.status;body=json.load(response)
    except HTTPError as exc:
        status=exc.code;body=json.load(exc)
    assert status==expected,(method,path,status,body)
    return body.get('data',body)

def login(email):return call('POST','/login',{'email':email,'password':PASSWORD})['token']

admin=teacher=student=None
created=[]
try:
    assert call('GET','/health')['database']=='connected'
    call('GET','/students',expected=401)
    call('POST','/login',{'email':'admin@demo.local','password':'wrong'},expected=401)
    admin=login('admin@demo.local');teacher=login('teacher@demo.local');student=login('student@demo.local')
    me=call('GET','/me',token=student)
    mine=call('GET','/students',token=student)
    assert len(mine)==1 and int(mine[0]['id'])==int(me['student_id'])
    assert all(int(x['student_id'])==int(me['student_id']) for x in call('GET','/assessments',token=student))
    call('POST','/students',{'roll_no':'DENIED','name':'Denied','class_name':'Test'},token=student,expected=403)
    call('GET','/users',token=teacher,expected=403)
    suffix=uuid.uuid4().hex[:10]
    sid=int(call('POST','/students',{'roll_no':'TEST-'+suffix,'name':'API Test','class_name':'Test'},admin,201)['id']);created.append(('students',sid))
    sub=int(call('POST','/subjects',{'code':'T-'+suffix,'name':'Test Subject'},admin,201)['id']);created.append(('subjects',sub))
    call('PUT',f'/subjects/{sub}',{'code':'T-'+suffix,'name':'Updated Test Subject'},admin)
    call('PUT',f'/students/{sid}',{'roll_no':'TEST-'+suffix,'name':'Updated API Test','class_name':'Test'},teacher)
    mark={'student_id':sid,'subject_id':sub,'term':'Test','assessment_type':'Exam','marks':35,'max_marks':50,'assessment_date':'2026-10-26'}
    mid=int(call('POST','/assessments',mark,teacher,201)['id']);created.append(('assessments',mid))
    call('POST','/assessments',mark,teacher,409)
    call('PUT',f'/assessments/{mid}',dict(mark,marks=45),teacher)
    records=call('GET','/assessments?term=Test',token=teacher)
    assert float(next(x for x in records if int(x['id'])==mid)['marks'])==45
    call('POST','/assessments',dict(mark,marks=51),teacher,422)
    call('POST','/attendance',{'student_id':sid,'term':'Test','attended':11,'total':10},teacher,422)
    aid=int(call('POST','/attendance',{'student_id':sid,'term':'Test','attended':9,'total':10},teacher,201)['id']);created.append(('attendance',aid))
    call('PUT',f'/attendance/{aid}',{'student_id':sid,'term':'Test','attended':8,'total':10},teacher)
    valid=dict(mark,assessment_type='Import rollback check')
    # Second row duplicates an existing key: the first row must roll back too.
    call('POST','/import/assessments',{'rows':[valid,mark]},teacher,409)
    assert not any(x['assessment_type']=='Import rollback check' for x in call('GET','/assessments?term=Test',token=teacher))
    call('POST','/import/assessments',{'rows':[dict(valid,marks=-1)]},teacher,422)
    call('POST','/import/assessments',{'rows':[valid]},teacher,201)
    imported=[x for x in call('GET','/assessments?term=Test',token=teacher) if x['assessment_type']=='Import rollback check' and int(x['student_id'])==sid]
    assert len(imported)==1
    created.append(('assessments',int(imported[0]['id'])))
    assert not any(int(x['id'])==sid for x in call('GET','/students',token=student))
    assert not any(int(x['student_id'])==sid for x in call('GET','/attendance',token=student))
    call('DELETE',f'/students/{sid}',token=teacher,expected=403)
    email='student-'+suffix+'@demo.local'
    call('POST','/users',{'name':'Temporary Student','email':email,'role':'student','student_id':sid,'password':PASSWORD},admin,201)
    temp=login(email)
    assert len(call('GET','/students',token=temp))==1
    call('POST','/password',{'current_password':'incorrect','new_password':PASSWORD+'new'},temp,403)
    call('POST','/password',{'current_password':PASSWORD,'new_password':PASSWORD+'new'},temp)
    call('GET','/me',token=temp,expected=401)
    temp=call('POST','/login',{'email':email,'password':PASSWORD+'new'})['token']
    call('POST','/logout',{},temp)
    call('GET','/me',token=temp,expected=401)
    print('PASS: health, login/logout, account creation, password change/session revocation, role permissions, CRUD, validation, student isolation, atomic CSV import.')
finally:
    if admin:
        # Delete child rows first, then subject/student. Ignore already-removed records.
        for resource,identity in reversed(created):
            try:call('DELETE',f'/{resource}/{identity}',token=admin)
            except Exception as exc: print('Cleanup warning:',exc,file=sys.stderr)
    for token in [admin,teacher,student]:
        if token:
            try:call('POST','/logout',{},token)
            except Exception:pass
