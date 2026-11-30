# Local REST API

Base URL: `http://127.0.0.1:8000/api`. JSON request bodies. Success envelope: `{"data": ...}`. Errors: `{"error":"message"}`. All endpoints except health/login require `Authorization: Bearer TOKEN`. Tokens expire after eight hours. The frontend makes server-side HTTP requests, so browser CORS headers are unnecessary.

| Method | Path | Access / result |
|---|---|---|
| GET | /health | Public, database connectivity |
| POST | /login | Public; email, password → token and user |
| GET | /me | Authenticated account |
| POST | /logout | Revoke current token |
| POST | /password | current_password, new_password; revoke all user sessions |
| GET | /users | Admin; list accounts without hashes |
| POST | /users | Admin; name, email, password, role, student_id (student role only) |
| GET | /students | Admin/teacher: all; student: own record |
| POST | /students | Admin/teacher; roll_no, name, class_name |
| PUT | /students/{id} | Admin/teacher; same fields |
| DELETE | /students/{id} | Admin; cascades marks, attendance, linked student login |
| GET | /subjects | All signed-in roles |
| POST | /subjects | Admin; code, name |
| PUT | /subjects/{id} | Admin; code, name |
| DELETE | /subjects/{id} | Admin; blocked when assessments reference it |
| GET | /assessments | Role-scoped records; optional ?term=Term%201 |
| POST | /assessments | Admin/teacher; assessment fields below |
| PUT | /assessments/{id} | Admin/teacher; assessment fields below |
| DELETE | /assessments/{id} | Admin/teacher |
| GET | /attendance | Role-scoped records; optional ?term=Term%201 |
| POST | /attendance | Admin/teacher; student_id, term, attended, total |
| PUT | /attendance/{id} | Admin/teacher; same fields |
| DELETE | /attendance/{id} | Admin/teacher |
| POST | /import/assessments | Admin/teacher; {"rows":[assessment,...]}, atomic |

Assessment body:

```json
{"student_id":1,"subject_id":1,"term":"Term 3","assessment_type":"Assignment","marks":42,"max_marks":50,"assessment_date":"2026-10-25"}
```

IDs are positive whole numbers. Maximum marks/total classes must exceed zero. Marks and attendance must be nonnegative and no greater than their maximum. Assessment date must be a real YYYY-MM-DD date. Term/type must be nonempty and at most 50 characters. Duplicate keys and invalid foreign keys return 409. Invalid field values return 422. Imports accept 1–2,000 rows, at most 2 MB encoded JSON. The browser-side file limit is also 2 MB, so files near that size can exceed the JSON limit after conversion; split them into smaller batches.

Reports, visualizations and CSV/PDF downloads are rendered by Python from authorized API records. There are no separate fictional report URLs. Collection GET routes list records; individual GET routes are intentionally unsupported. This academic dataset implementation does not paginate lists; very large institutions would require pagination/server aggregation.
