from datetime import date, datetime
from io import BytesIO
import os
import pandas as pd
import plotly.express as px
import matplotlib.pyplot as plt
import streamlit as st
from api import API, APIError
from analytics import performance, subject_summary
from reports import pdf_report
from upload_analysis import read_upload, validate, summarize, safe_preview, filterable_extra_columns

st.set_page_config(page_title='ScholarScope · Student Performance', page_icon='🎓', layout='wide')
st.markdown('''<style>
.block-container {padding-top:2rem;max-width:1500px}
h1,h2,h3 {letter-spacing:-.035em}
[data-testid="stSidebar"] {background:#15223c}
[data-testid="stSidebar"] * {color:#f1f4ff}
[data-testid="stSidebar"] [data-baseweb="select"] * {color:#15223c}
[data-testid="stMetric"] {background:white;border:1px solid #e3e8f3;border-radius:16px;padding:22px}
[data-testid="stMetricLabel"] {color:#64748b}
[data-testid="stMetricValue"] {color:#17233c}
div.stButton>button[kind="primary"] {border-radius:9px}
.hero {background:linear-gradient(115deg,#192d51,#364d89);padding:28px 32px;border-radius:18px;color:white;margin-bottom:24px}
.hero h1 {font-size:2.15rem;color:white;margin:8px 0}
.hero p {color:#d6dff5;margin:0}
.eyebrow {color:#abbfff;font-size:12px;letter-spacing:2px;font-weight:700}
</style>''', unsafe_allow_html=True)


def api():
    return API(st.session_state.get('token'))


def error(exc):
    if isinstance(exc, APIError) and exc.status == 401:
        st.session_state.pop('token', None)
        st.session_state.pop('user', None)
        st.warning(str(exc))
        if st.button('Return to sign in'):
            st.rerun()
        st.stop()
    st.error(str(exc))


def request(method, path, data=None, params=None):
    try:
        return api().call(method, path, data, params)
    except APIError as exc:
        error(exc)
        st.stop()


def mutate(method, path, data=None):
    try:
        api().call(method, path, data)
        st.session_state['notice'] = 'Changes saved successfully.'
        st.rerun()
    except APIError as exc:
        error(exc)


def login():
    st.markdown('<div class="hero"><span class="eyebrow">SCHOLARSCOPE / ACADEMIC INSIGHTS</span><h1>Every score tells a story.</h1><p>A clearer view of progress, attendance and opportunities to improve.</p></div>', unsafe_allow_html=True)
    left, right = st.columns([1.3, 1], gap='large')
    with left:
        st.subheader('From records to understanding')
        st.write('Explore subject performance, compare terms, and keep your academic records in one place.')
        st.markdown('• Live performance dashboard\n\n• Clear student and subject insights\n\n• Validated imports and downloadable reports')
        st.info('Local demo: use admin@demo.local, teacher@demo.local or student@demo.local. Password is the DEMO_PASSWORD value in your .env file.')
    with right:
        with st.container(border=True):
            st.subheader('Welcome back')
            st.caption('Sign in with your institution account')
            with st.form('login'):
                email = st.text_input('Email', placeholder='name@institution.edu')
                password = st.text_input('Password', type='password')
                submit = st.form_submit_button('Sign in →', type='primary', width='stretch')
            if submit:
                try:
                    result = API().call('POST', '/login', {'email': email, 'password': password})
                    st.session_state.update(token=result['token'], user=result['user'])
                    st.rerun()
                except APIError as exc:
                    st.error(str(exc))


def file_analyzer():
    st.markdown('<div class="hero"><span class="eyebrow">PRIVATE FILE ANALYSIS</span><h1>Understand your class data.</h1><p>Files are analyzed in this session and are not saved to a database.</p></div>', unsafe_allow_html=True)
    st.write('Upload a CSV or Excel file, or try the synthetic sample. This tool describes the data; it does not make decisions about students.')
    st.warning('Use synthetic or anonymized data only. Do not upload student names, roll numbers, email addresses, or other identifying details. Uploaded data is processed in app memory and is not stored by this analyzer.')
    sample = pd.read_csv('sample_data/analysis_demo.csv')
    st.download_button('Download synthetic sample CSV', sample.to_csv(index=False).encode('utf-8'), 'student_performance_sample.csv', 'text/csv')
    upload = st.file_uploader('Choose a CSV or Excel file (up to 10 MB)', type=['csv', 'xlsx', 'xls'], key='analysis_upload')
    source = None
    if upload is not None:
        try:
            source = read_upload(upload.name, upload.getvalue())
        except ValueError as exc:
            st.error(str(exc))
    elif st.button('Explore the synthetic sample', type='primary'):
        st.session_state['use_sample'] = True
    if source is None and st.session_state.pop('use_sample', False):
        source = sample
    if source is None:
        st.subheader('Expected columns')
        st.code('student_id, subject, marks, max_marks, class, attendance_pct\nS001, Mathematics, 82, 100, Class 10-A, 94')
        st.caption('Required: student_id, subject, marks. Optional: max_marks (defaults to 100), class, attendance_pct (0–100). Additional columns can be used as filters.')
        st.info('Choose a file or explore the sample to see the dashboard.')
        return
    data, errors, warnings = validate(source)
    st.subheader('File preview')
    st.caption(f'{len(source):,} rows · {len(source.columns)} columns')
    st.dataframe(safe_preview(source), hide_index=True, width='stretch')
    for warning in warnings:
        st.warning(warning)
    if errors:
        st.error('Please fix these data issues before viewing results:')
        for issue in errors:
            st.markdown(f'- {issue}')
        return

    st.success('The required data checks passed. Blank attendance is retained as unavailable; no marks are imputed.')
    filters = st.columns(3)
    subject_options = ['All subjects'] + sorted(data.subject.unique().tolist())
    subject_pick = filters[0].selectbox('Subject', subject_options, key='file_subject_filter')
    class_options = ['All classes'] + sorted(data['class'].unique().tolist())
    class_pick = filters[1].selectbox('Class', class_options, key='file_class_filter')
    extra_candidates = [c for c in source.columns if c not in {'student_id','subject','marks','max_marks','attendance_pct','class'}]
    extra, hidden = filterable_extra_columns(extra_candidates)
    if hidden:
        st.warning('Potentially identifying columns are hidden from previews and filters: ' + ', '.join(hidden))
    extra_pick, extra_value = None, None
    if extra:
        extra_pick = filters[2].selectbox('Other column', ['No extra filter'] + extra, key='extra_col')
        if extra_pick != 'No extra filter':
            vals = ['All values'] + sorted(data[extra_pick].astype(str).unique().tolist())
            extra_value = filters[2].selectbox('Value', vals, key='extra_val')
    view = data.copy()
    if subject_pick != 'All subjects': view = view[view.subject == subject_pick]
    if class_pick != 'All classes': view = view[view['class'] == class_pick]
    if extra_pick and extra_pick != 'No extra filter' and extra_value != 'All values':
        view = view[view[extra_pick].astype(str) == extra_value]
    if view.empty:
        st.info('No records match these filters.')
        return
    student_summary, subject_summary = summarize(view)
    mean_score = student_summary.average_pct.mean()
    mean_attendance = student_summary.attendance_pct.mean()
    k = st.columns(4)
    k[0].metric('Students in view', f'{student_summary.student_id.nunique():,}')
    k[1].metric('Average student score', f'{mean_score:.1f}%')
    k[2].metric('Total marks earned', f'{view.marks_num.sum():,.1f}')
    k[3].metric('Average attendance', '—' if pd.isna(mean_attendance) else f'{mean_attendance:.1f}%')
    st.caption('Student score = total marks ÷ total possible marks × 100. Overall average is the mean of available student scores. Attendance is averaged across available student entries.')
    left, right = st.columns(2)
    with left:
        st.subheader('Average by subject')
        st.caption('Mean of each assessment’s percentage; all subjects are normalized to their maximum marks.')
        bar = px.bar(subject_summary, x='average_pct', y='subject', orientation='h', text_auto='.1f', range_x=[0,100], labels={'average_pct':'Average marks (%)','subject':''}, color_discrete_sequence=['#6172eb'])
        st.plotly_chart(bar, width='stretch')
        fig, ax = plt.subplots(figsize=(7, 3.5))
        ax.barh(subject_summary.subject, subject_summary.average_pct, color='#6172eb')
        ax.set_xlim(0, 100); ax.set_xlabel('Average marks (%)'); ax.set_title('Average marks by subject'); fig.tight_layout()
        image = BytesIO(); fig.savefig(image, format='png', dpi=150); plt.close(fig)
        st.download_button('Download subject chart PNG', image.getvalue(), 'subject_averages.png', 'image/png')
    with right:
        st.subheader('Student score distribution')
        st.caption('Histogram of each student’s combined marks percentage. It shows spread, not future outcomes.')
        hist = px.histogram(student_summary, x='average_pct', nbins=10, range_x=[0,100], labels={'average_pct':'Student score (%)'}, color_discrete_sequence=['#58b5ad'])
        st.plotly_chart(hist, width='stretch')
    st.subheader('Subject summary')
    st.dataframe(subject_summary.round(2), hide_index=True, width='stretch')
    st.subheader('Student summary')
    st.caption('Student IDs are replaced with temporary labels in this view and the summary download.')
    st.dataframe(student_summary.round(2), hide_index=True, width='stretch')
    st.download_button('Download summary CSV', student_summary.round(2).to_csv(index=False).encode('utf-8'), 'student_summary.csv', 'text/csv')


def analyzer_only_mode():
    """Hide the local PHP/MySQL sign-in on a standalone hosted analyzer."""
    try:
        mode = st.secrets.get('DEPLOYMENT_MODE', os.getenv('DEPLOYMENT_MODE', 'local'))
    except Exception:
        mode = os.getenv('DEPLOYMENT_MODE', 'local')
    return str(mode).strip().lower() == 'analyzer'


def table(records):
    if records:
        st.dataframe(pd.DataFrame(records), hide_index=True, width='stretch')
    else:
        st.info('No records yet. Add a record to get started.')


def student_picker(students, key='student_id'):
    lookup = {int(x['id']): f"{x['roll_no']} · {x['name']}" for x in students}
    return st.selectbox('Student', list(lookup), format_func=lookup.get, key=key)


def dashboard(students, subjects):
    st.markdown('<div class="hero"><span class="eyebrow">PERFORMANCE WORKSPACE</span><h1>A clearer picture of progress.</h1><p>Explore your academic data. Turn patterns into thoughtful action.</p></div>', unsafe_allow_html=True)
    assessments = request('GET', '/assessments')
    attendance = request('GET', '/attendance')
    c1, c2, c3 = st.columns([1, 1, 1.1])
    terms = sorted({x['term'] for x in assessments + attendance})
    term = c1.selectbox('Reporting period', ['All terms'] + terms)
    classes = sorted({s['class_name'] for s in students})
    class_name = c2.selectbox('Class / section', ['All classes'] + classes)
    c3.caption('● LIVE SYNC · refreshes every 5 seconds while this page is open')
    if c3.button('Refresh filters & data', width='stretch'):
        st.rerun()
    live_dashboard(term, class_name)


@st.fragment(run_every='5s')
def live_dashboard(term, class_name):
    # Fetch inside the fragment: no cross-user cache and no stale in-memory marks.
    students = request('GET', '/students')
    params = {'term': term} if term != 'All terms' else None
    marks = request('GET', '/assessments', params=params)
    attendance = request('GET', '/attendance', params=params)
    students = [s for s in students if class_name == 'All classes' or s['class_name'] == class_name]
    ids = {int(s['id']) for s in students}
    marks = [x for x in marks if int(x['student_id']) in ids]
    attendance = [x for x in attendance if int(x['student_id']) in ids]
    frame = performance(marks, students, attendance)
    if frame.empty:
        st.info('No students match the current filters.')
        return
    scored = frame.dropna(subset=['percentage'])
    mean = scored.percentage.mean()
    attendance_mean = frame.attendance_pct.mean()
    needs_support = int((scored.percentage < 40).sum())
    c = st.columns(4)
    c[0].metric('Students in view', len(frame))
    c[1].metric('Average student score', '—' if pd.isna(mean) else f'{mean:.1f}%')
    c[2].metric('Average attendance', '—' if pd.isna(attendance_mean) else f'{attendance_mean:.1f}%')
    c[3].metric('Below pass threshold', needs_support)
    st.caption(f'Last synced {datetime.now().strftime("%H:%M:%S")} (server time) · {len(marks)} assessment records · {len(scored)} students with scores. Pass threshold: 40%.')
    overview, detail, reports = st.tabs(['Overview', 'Student explorer', 'Reports & downloads'])
    with overview:
        left, right = st.columns([1.4, 1])
        summary = subject_summary(marks)
        if not summary.empty:
            with left:
                st.subheader('Subject performance')
                fig = px.bar(summary, x='percentage', y='subject_name', orientation='h', text_auto='.1f', color_discrete_sequence=['#6172eb'], range_x=[0, 100], labels={'percentage':'Mean assessment score (%)','subject_name':''})
                fig.update_layout(height=330, margin=dict(l=0,r=20,t=10,b=0), paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)')
                st.plotly_chart(fig, width='stretch')
            with right:
                st.subheader('Grade distribution')
                grades = scored.groupby('grade', as_index=False).size()
                fig = px.pie(grades, values='size', names='grade', hole=.65, color_discrete_sequence=px.colors.qualitative.Pastel)
                fig.update_layout(height=330, margin=dict(l=0,r=0,t=10,b=0), paper_bgcolor='rgba(0,0,0,0)')
                st.plotly_chart(fig, width='stretch')
            a, b = st.columns(2)
            with a:
                st.subheader('Score distribution')
                st.plotly_chart(px.histogram(scored, x='percentage', nbins=10, range_x=[0,100], color_discrete_sequence=['#58b5ad'], labels={'percentage':'Student score (%)'}), width='stretch')
            with b:
                st.subheader('Attendance and performance')
                valid = scored.dropna(subset=['attendance_pct'])
                if valid.empty:
                    st.info('Add attendance records to view this comparison.')
                else:
                    st.plotly_chart(px.scatter(valid, x='attendance_pct', y='percentage', hover_name='name', color='class_name', range_x=[0,100], range_y=[0,100], labels={'attendance_pct':'Attendance (%)','percentage':'Score (%)','class_name':'Class'}), width='stretch')
                st.caption('This comparison shows association; it does not establish cause.')
        else:
            st.info('No assessment records for this selection. Add marks or choose another period.')
        st.subheader('Class performance register')
        st.dataframe(frame.round(2), hide_index=True, width='stretch')
        missing = int(frame.percentage.isna().sum())
        if missing:
            st.caption(f'{missing} student(s) have no marks in this selection. Missing scores are excluded from score averages.')
    with detail:
        selected = student_picker(students, 'explorer_student')
        individual = [x for x in marks if int(x['student_id']) == selected]
        if individual:
            df = pd.DataFrame(individual)
            df[['marks','max_marks']] = df[['marks','max_marks']].astype(float)
            df['percentage'] = df.marks / df.max_marks * 100
            fig = px.line(df.sort_values('assessment_date'), x='assessment_date', y='percentage', color='subject_name', markers=True, range_y=[0,100], labels={'assessment_date':'Assessment date','percentage':'Score (%)','subject_name':'Subject'})
            st.plotly_chart(fig, width='stretch')
            table(individual)
        else:
            st.info('No marks recorded for this student in the selected period.')
    with reports:
        st.subheader('Take your insights with you')
        st.write('Reports use the current period and class filters, and respect your account permissions.')
        st.download_button('Download summary CSV', frame.round(2).to_csv(index=False).encode(), 'performance_summary.csv', 'text/csv', key='summary_download')
        st.download_button('Download PDF report', pdf_report(frame, 'ScholarScope · Performance Report', f'{term} | {class_name}'), 'performance_report.pdf', 'application/pdf', key='pdf_download')
        st.download_button('Download assessment records', pd.DataFrame(marks).to_csv(index=False).encode(), 'assessments.csv', 'text/csv', key='marks_download')


def manage_students(students, is_admin):
    st.title('Students')
    st.caption('Manage your class register and student profiles.')
    search = st.text_input('Search by name or roll number')
    table([s for s in students if search.lower() in (s['name']+' '+s['roll_no']).lower()])
    options = {0: 'Add new student', **{int(s['id']): f"{s['roll_no']} · {s['name']}" for s in students}}
    selected = st.selectbox('Create or edit', list(options), format_func=options.get)
    record = next((s for s in students if int(s['id']) == selected), {})
    with st.form('student_form'):
        roll = st.text_input('Roll number', record.get('roll_no', ''), max_chars=50)
        name = st.text_input('Full name', record.get('name', ''), max_chars=120)
        cls = st.text_input('Class / section', record.get('class_name', ''), max_chars=50)
        if st.form_submit_button('Save student', type='primary'):
            mutate('PUT' if selected else 'POST', f'/students/{selected}' if selected else '/students', {'roll_no':roll,'name':name,'class_name':cls})
    if selected and is_admin:
        confirm = st.checkbox('Delete this student, their login, marks and attendance permanently', key='delete_student_confirm')
        if st.button('Delete student', disabled=not confirm):
            mutate('DELETE', f'/students/{selected}')


def manage_subjects(subjects):
    st.title('Subjects')
    table(subjects)
    options = {0:'Add new subject', **{int(s['id']):s['name'] for s in subjects}}
    selected = st.selectbox('Create or edit', list(options), format_func=options.get)
    item = next((s for s in subjects if int(s['id']) == selected), {})
    with st.form('subject_form'):
        code = st.text_input('Subject code', item.get('code', ''), max_chars=30)
        name = st.text_input('Subject name', item.get('name', ''), max_chars=100)
        if st.form_submit_button('Save subject', type='primary'):
            mutate('PUT' if selected else 'POST', f'/subjects/{selected}' if selected else '/subjects', {'code':code,'name':name})
    if selected:
        confirm = st.checkbox('Confirm deletion (linked assessments must be removed first)')
        if st.button('Delete subject', disabled=not confirm):
            mutate('DELETE', f'/subjects/{selected}')


def manage_records(resource, students, subjects):
    st.title('Assessments' if resource == 'assessments' else 'Attendance')
    st.caption('Validated records feed directly into the live dashboard.')
    records = request('GET', '/'+resource)
    table(records)
    if not students or (resource == 'assessments' and not subjects):
        st.info('Add students and subjects before recording performance.')
        return
    options = {0:'Add new record', **{int(x['id']):f"#{x['id']} · {x['student_name']} · {x['term']}" for x in records}}
    selected = st.selectbox('Create or edit record', list(options), format_func=options.get)
    item = next((x for x in records if int(x['id']) == selected), {})
    student_options = {int(s['id']): f"{s['roll_no']} · {s['name']}" for s in students}
    with st.form('records_form'):
        ids = list(student_options)
        sid = st.selectbox('Student', ids, index=ids.index(int(item['student_id'])) if item else 0, format_func=student_options.get)
        term = st.text_input('Term', item.get('term', 'Term 1'), max_chars=50)
        data = {'student_id':sid,'term':term}
        if resource == 'assessments':
            sub_options = {int(s['id']):s['name'] for s in subjects}
            sub_ids = list(sub_options)
            data['subject_id'] = st.selectbox('Subject', sub_ids, index=sub_ids.index(int(item['subject_id'])) if item else 0, format_func=sub_options.get)
            data['assessment_type'] = st.text_input('Assessment type', item.get('assessment_type','Exam'), max_chars=50)
            c1,c2 = st.columns(2)
            data['marks'] = c1.number_input('Marks obtained', min_value=0.0, max_value=1000000.0, value=float(item.get('marks',0)), step=1.0)
            data['max_marks'] = c2.number_input('Maximum marks', min_value=.01, max_value=1000000.0, value=float(item.get('max_marks',100)), step=1.0)
            data['assessment_date'] = str(st.date_input('Assessment date', value=date.fromisoformat(item['assessment_date']) if item else date.today()))
        else:
            c1,c2 = st.columns(2)
            data['attended'] = c1.number_input('Classes attended', min_value=0, max_value=1000000, value=int(item.get('attended',0)))
            data['total'] = c2.number_input('Total classes', min_value=1, max_value=1000000, value=int(item.get('total',50)))
        if st.form_submit_button('Save record', type='primary'):
            mutate('PUT' if selected else 'POST', f'/{resource}/{selected}' if selected else '/'+resource, data)
    if selected:
        confirm = st.checkbox('Confirm permanent deletion of this record')
        if st.button('Delete record', disabled=not confirm):
            mutate('DELETE', f'/{resource}/{selected}')


def import_data(students, subjects):
    st.title('Import assessment data')
    st.caption('Preview first. All rows are saved together, or none are saved if a row is invalid.')
    template = 'student_id,subject_id,term,assessment_type,marks,max_marks,assessment_date\n1,1,Term 3,Assignment,42,50,2026-10-25\n'
    st.download_button('Download CSV template', template, 'assessment_template.csv', 'text/csv')
    with st.expander('Student and subject IDs'):
        table(students)
        table(subjects)
    upload = st.file_uploader('Upload CSV (max 2 MB, 2,000 rows)', type=['csv'])
    if not upload:
        return
    if upload.size > 2_000_000:
        st.error('File exceeds 2 MB.'); return
    try:
        df = pd.read_csv(BytesIO(upload.getvalue()), keep_default_na=False)
        required = ['student_id','subject_id','term','assessment_type','marks','max_marks','assessment_date']
        if set(df.columns) != set(required):
            st.error('CSV headers must exactly match the template.'); return
        if len(df) < 1 or len(df) > 2000:
            st.error('Use 1 to 2,000 rows.'); return
        st.dataframe(df, hide_index=True, width='stretch')
        problems=[]
        student_ids={int(s['id']) for s in students}; subject_ids={int(s['id']) for s in subjects}
        keys=set()
        for index, row in df.iterrows():
            try:
                sid=float(row.student_id); sub=float(row.subject_id)
                if not sid.is_integer() or not sub.is_integer() or int(sid) not in student_ids or int(sub) not in subject_ids:
                    raise ValueError('Unknown or invalid student/subject ID')
                mark=float(row.marks); maximum=float(row.max_marks)
                if not (0 <= mark <= maximum <= 1000000) or maximum <= 0:
                    raise ValueError('Invalid marks range')
                if not str(row.term).strip() or len(str(row.term))>50 or not str(row.assessment_type).strip() or len(str(row.assessment_type))>50:
                    raise ValueError('Invalid term or assessment type')
                date.fromisoformat(str(row.assessment_date))
                key=(int(sid),int(sub),str(row.term).strip(),str(row.assessment_type).strip(),str(row.assessment_date))
                if key in keys:
                    raise ValueError('Duplicate assessment in this file')
                keys.add(key)
            except (ValueError, TypeError) as exc:
                problems.append({'CSV row':index+2,'issue':str(exc)})
        if problems:
            st.error('Correct the following rows before importing. Nothing has been saved.')
            table(problems); return
        st.success(f'{len(df)} rows passed preview checks. The backend also validates every row and checks database duplicates.')
        if st.button(f'Import {len(df)} assessment records', type='primary'):
            mutate('POST','/import/assessments',{'rows':df.to_dict(orient='records')})
    except (ValueError, pd.errors.ParserError, UnicodeDecodeError) as exc:
        st.error(f'Cannot read CSV: {exc}')


def accounts(students):
    st.title('User accounts')
    table(request('GET','/users'))
    st.subheader('Create an account')
    role=st.selectbox('Role',['teacher','student','admin'])
    if role=='student' and not students:
        st.info('Create a student first.'); return
    with st.form('account_form'):
        name=st.text_input('Name', max_chars=120)
        email=st.text_input('Email', max_chars=160)
        password=st.text_input('Initial password (10+ characters)',type='password',max_chars=200)
        sid=student_picker(students,'new_account_student') if role=='student' else None
        if st.form_submit_button('Create account',type='primary'):
            mutate('POST','/users',{'name':name,'email':email,'password':password,'role':role,'student_id':sid})


def settings():
    st.title('My account')
    user=st.session_state.user
    st.write(f"{user['name']} · {user['email']} · {user['role'].title()}")
    with st.form('password_form'):
        old=st.text_input('Current password',type='password')
        new=st.text_input('New password (10+ characters)',type='password')
        again=st.text_input('Confirm new password',type='password')
        if st.form_submit_button('Change password',type='primary'):
            if new!=again:
                st.error('New passwords do not match.')
            else:
                try:
                    api().call('POST','/password',{'current_password':old,'new_password':new})
                    st.session_state.clear()
                    st.session_state['notice']='Password changed. Sign in with your new password.'
                    st.rerun()
                except APIError as exc:
                    error(exc)
    st.subheader('How scores are calculated')
    st.write('Student score = sum of marks obtained ÷ sum of maximum marks × 100. Dashboard average is the mean of student scores with available records. Subject charts average each assessment percentage. Attendance combines attended and total classes within the selected period.')
    st.write('Grades: A+ ≥90, A ≥80, B ≥70, C ≥60, D ≥50, E ≥40, F <40. Missing data stays missing. Subject or assessment differences can affect comparisons; use teacher judgment.')


if 'notice' in st.session_state:
    st.success(st.session_state.pop('notice'))
if not st.session_state.get('token'):
    if analyzer_only_mode():
        file_analyzer()
    else:
        analyze_tab, sign_in_tab = st.tabs(['Analyze a file', 'Sign in to record workspace'])
        with analyze_tab:
            file_analyzer()
        with sign_in_tab:
            login()
    st.stop()
# Recheck the role on each full run. PHP rechecks it on every API request too.
st.session_state.user=request('GET','/me')
user=st.session_state.user
is_admin=user['role']=='admin'
can_edit=user['role'] in ['admin','teacher']
students=request('GET','/students')
subjects=request('GET','/subjects')
with st.sidebar:
    st.markdown('## 🎓 ScholarScope')
    st.caption('STUDENT PERFORMANCE SYSTEM')
    pages=['Dashboard']
    if can_edit:
        pages+=['Students','Assessments','Attendance','Import CSV']
    if is_admin:
        pages+=['Subjects','User accounts']
    pages+=['My account']
    page=st.radio('Workspace',pages,label_visibility='collapsed')
    st.divider()
    st.write(user['name'])
    st.caption(user['role'].upper())
    if st.button('Sign out',width='stretch'):
        try:
            api().call('POST','/logout')
        except APIError:
            pass
        st.session_state.clear();st.rerun()
    st.caption('Built for learning. Demo records are synthetic.')
if page=='Dashboard': dashboard(students,subjects)
elif page=='Students': manage_students(students,is_admin)
elif page=='Subjects': manage_subjects(subjects)
elif page=='Assessments': manage_records('assessments',students,subjects)
elif page=='Attendance': manage_records('attendance',students,subjects)
elif page=='Import CSV': import_data(students,subjects)
elif page=='User accounts': accounts(students)
else: settings()
