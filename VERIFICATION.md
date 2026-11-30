# Delivery verification

Verified locally on 26 October 2026 with real Docker services (PHP 8.3, MySQL 8.4, Python 3.12 / Streamlit 1.66.1).

## Passed

- Python source compilation.
- PHP syntax checks for router, bootstrap and seed script.
- 12 calculation/report unit tests: weighted student score, weighted attendance, normalized subject averages, missing scores, all seven grade boundaries, empty dataset and PDF generation with escaped user text.
- Database-connected health endpoint and three seeded role logins.
- Unauthenticated access rejection, teacher/admin permissions and student data isolation for student/assessment/attendance records.
- Student/subject/assessment/attendance create, update and delete flows using real HTTP requests and MySQL persistence.
- Invalid marks/attendance rejection and duplicate key handling.
- Atomic import rollback when a later row conflicts; successful valid import.
- Admin creation of a linked student account, incorrect current password rejection, password change, session revocation, new password login and logout token revocation. Temporary account removed through student cleanup.
- Streamlit AppTest: login, charts and PDF download preparation, admin navigation through all screens, student navigation restriction and one-student dashboard count.
- In-app browser: actual administrator login, visible live dashboard metrics, charts, record table and narrow layout. Screenshot: preview.png.

## Practical limits

- Browser checks used the available narrow in-app panel; a full cross-browser/device matrix was not run.
- This is a local academic application, not an internet deployment. Five-second polling is near-real-time while the dashboard is open.
- Load testing, penetration testing, production backups/monitoring and external institutional integrations are not included.
- No end-to-end browser file-picker/upload or browser download round-trip was automated. Import transaction behavior is covered by HTTP integration tests, and PDF bytes by unit tests.

## Repeat

From the project folder with dependencies installed and services running:

```sh
python -m pytest tests -q
python scripts/smoke_test.py
python scripts/check_ui.py
```
