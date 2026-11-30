# ScholarScope — Student Performance Analysis and Visualization

Python frontend · PHP REST backend · MySQL SQL database. Designed to open as one folder in VS Code.

The landing page also includes a privacy-first file analyzer that works without an account or database. It accepts CSV and Excel files, checks data quality, shows summaries and charts, and processes the uploaded file in memory. For the hosted demo, this standalone analyzer is the deployable entry point; the PHP/MySQL record-management workspace remains a local Docker app unless you arrange separate PHP hosting and a managed database.

## Try the file analyzer

From the project root, install Python 3.11+ and run:

```sh
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run frontend/app.py
```

Open **Analyze a file**. Choose [sample_data/analysis_demo.csv](sample_data/analysis_demo.csv) or click **Explore the synthetic sample**. Uploads are not written to a database or file. Use synthetic or anonymized data; do not upload identifying student information.

Input columns: `student_id`, `subject`, and `marks` are required. `max_marks` (defaults to 100), `class`, and `attendance_pct` (0–100) are optional. Other columns can be selected as filters. Blank marks, non-numeric scores, duplicate rows, and marks outside 0–max_marks stop analysis and show an error. Blank attendance remains unavailable and is never imputed. Limits: 10 MB and 20,000 rows.

Student total marks add the recorded marks across selected records; average score is total marks divided by total possible marks. The overall student average is the mean of available student scores. Subject average is the mean assessment percentage. Attendance is averaged across available student entries. These descriptions do not predict outcomes or decide admission, promotion, discipline, or other important matters.

## Deploy the standalone analyzer (Streamlit Community Cloud)

Streamlit Community Cloud is free and deploys an app from a GitHub repository. It cannot run this project's PHP/MySQL services, so this public deployment exposes the file analyzer only. The local Docker setup below runs the full records workspace. The analyzer uses no external database, account system, or API keys.

1. Push this project folder to a GitHub repository you control. Keep `.env` and `.streamlit/secrets.toml` out of Git; `.gitignore` excludes them. Review the files before making a repository public.
2. Sign in at [share.streamlit.io](https://share.streamlit.io/) with GitHub and select **Create app**.
3. Choose the repository and branch, then set **Main file path** to `frontend/app.py`. Keep the custom subdomain blank or choose an available name.
4. In **Advanced settings → Secrets**, enter `DEPLOYMENT_MODE = "analyzer"`, then deploy. This hides the local login tab, which needs the PHP/MySQL backend.
5. Wait for Streamlit to install `requirements.txt` and start the app. Copy the `https://…streamlit.app` URL shown by the dashboard; the URL is assigned after deployment.

If you don't have GitHub or Community Cloud access, create those accounts and connect the repository first. The app URL cannot be reserved or guessed before deployment. See the [Streamlit deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) and [GitHub connection steps](https://docs.streamlit.io/deploy/streamlit-community-cloud/get-started/connect-your-github-account).

## Quick start (recommended: Docker Desktop)

1. Install and start Docker Desktop. Open this folder in VS Code.
2. Copy `.env.example` to `.env` and replace all three password placeholders with unique values. Keep `.env` private; it is excluded from Git.
3. Open the VS Code terminal in this folder and run:

```sh
docker compose up --build -d
```

4. Wait for the three services to start. Open **http://localhost:8501** for the website. Backend health: **http://localhost:8000/api/health**.
5. Sign in using `admin@demo.local`, `teacher@demo.local` or `student@demo.local` with the `DEMO_PASSWORD` you set.

The first launch creates SQL tables, 12 synthetic students, 5 subjects, 120 assessments, attendance records and three accounts. Seed runs only when the users table is empty. Changing DEMO_PASSWORD later does not reset existing passwords; use My account to change an existing password.

```sh
docker compose ps
docker compose logs -f
# Stop while preserving database records:
docker compose down
# Start again:
docker compose up -d
```

Do not run `docker compose down -v` unless you intend to erase the database volume. Never use that command to troubleshoot without backing up data.

## What works in the source

- Role-based login/logout, eight-hour sessions, password change and admin account creation.
- Admin: student/subject CRUD, marks/attendance CRUD, CSV imports, all reports, user creation.
- Teacher: view all class data, add/edit students, marks/attendance CRUD and CSV imports. Teachers cannot delete students, edit subjects or create users.
- Student: read only their own student record, marks, attendance, dashboard and exports. Backend enforces ownership on every request. All users may see the subject catalog.
- Interactive charts: subject averages, grade distribution, score histogram, attendance/score comparison and individual score history.
- Period/class filters, CSV exports and multi-page PDF summary reports.
- Dashboard polls PHP every five seconds while open. This is near-real-time polling, not WebSockets. New filter options appear after “Refresh filters & data”.
- CSV import: template, ID lookup, preview, row issue list, range/date/duplicate checks, all-or-nothing database transaction. Max 2 MB / 2,000 rows.
- SQL foreign keys, prepared statements, password hashing, hashed random session tokens, backend validation and login throttling.

A student login links to exactly one student record. Create student records before creating their user accounts. Authentication state lives in the current Streamlit session; a new browser session may require signing in again.

## Project layout

```text
frontend/       Python Streamlit UI, file validation, API client, analytics, PDF reports
backend/        PHP router, validation, authentication and seed script
database/       MySQL schema
sample_data/    Synthetic analysis and assessment CSV examples
scripts/        API integration smoke test
tests/         Calculation and PDF tests
.vscode/        Suggested extensions and Docker tasks
.streamlit/     Theme
compose.yaml    Local three-service setup
.env.example    Configuration template
```

## Without Docker (Python 3.11+, PHP 8.3+ with pdo_mysql, MySQL 8+)

Start MySQL, import `database/schema.sql`, and create an application user with access only to `student_performance`. Do not connect the application as root. Set DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD and DEMO_PASSWORD in the PHP process environment (manual PHP does not automatically read `.env`). Set API_BASE_URL in the Python process environment if using a different API port.

```sh
python3 -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows PowerShell instead:
# .venv\Scripts\Activate.ps1
python -m pip install -r frontend/requirements.txt
php backend/seed.php
php -S 127.0.0.1:8000 -t backend/public backend/public/index.php
```

In a second terminal, activate the same Python environment and run from the project root:

```sh
python -m streamlit run frontend/app.py
```

The Python frontend calls the PHP API server-side. It never opens a direct MySQL connection. No third-party API keys are required. All `/api/...` routes are implemented locally; there are no dummy external URLs.

## Validation

```sh
python -m pytest tests -q
# Against a running Docker/local instance, with demo accounts unchanged:
python scripts/smoke_test.py
# Streamlit UI checks against the running API:
python scripts/check_ui.py
```

The smoke test uses Python's standard library, creates uniquely named temporary records, checks permissions/validation/import rollback, and cleans up. It requires the original seeded demo passwords. Unit tests verify weighted calculations, missing values, grade boundaries and PDF generation. UI checks also navigate admin screens and verify the student dashboard scope. See `VERIFICATION.md` for checks actually executed during delivery.

## Data definitions and limits

Student score is `sum(marks) / sum(max_marks) * 100`; assessments contribute according to maximum marks. Dashboard average is the mean of available student scores. Subject charts show mean normalized assessment percentages. Attendance uses summed attended/total classes for the selected period. Grades: A+ 90+, A 80+, B 70+, C 60+, D 50+, E 40+, F below 40. Missing records stay missing. No automatic prediction or promotion decision is made.

An assessment is unique by student + subject + term + type + date. Attendance is one cumulative record per student/term. Edit that record as counts change. Do not add multiple cumulative attendance records for the same period. There is no enrollment model for detecting an expected but missing subject; reports expose record counts rather than assuming complete marks.

This local academic application uses HTTP on loopback. For an internet deployment, use a Python-capable host and a PHP-capable host or container server, a managed MySQL service, HTTPS/reverse proxy, stronger institution identity policy, backups and a production PHP server. The PHP built-in server is for local development. The Sites hosting runtime cannot directly run this Python/PHP/MySQL stack, so this deliverable is local code rather than a hosted Sites URL.

## Troubleshooting

- Backend unreachable: check `docker compose ps` and `docker compose logs backend db`.
- MySQL unhealthy: verify `.env`; first database initialization can take a minute. Existing volumes keep their original credentials even if `.env` changes.
- Port occupied: change the left-hand host port in compose.yaml; update the URL used in your browser/tests. Internal service URLs stay unchanged.
- Login fails: confirm DEMO_PASSWORD used at the first seed and check role email. After ten failed attempts per email and backend client IP, wait 15 minutes.
- Database records survive restarts via a named volume. Back up using MySQL tools before editing schema on an existing installation.
- CSV conflicts: use a new assessment type/date/term, or edit the existing record. Importing the same file twice is rejected.
