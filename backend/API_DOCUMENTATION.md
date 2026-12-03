# API Documentation

All protected endpoints use `Authorization: Token <token>`. Administrators have full access. Staff access is controlled by individual capabilities; existing staff retain the legacy bundle until an administrator explicitly changes it. Student endpoints only return data belonging to the authenticated student.

## Authentication

| Method | Endpoint | Purpose | Authentication |
|---|---|---|---|
| GET | `/api/auth/registration-status/` | Check whether initial registration is open | Public |
| POST | `/api/auth/register/` | Register the first institution administrator | Public |
| POST | `/api/auth/login/` | Obtain an account token | Public |
| POST | `/api/auth/student-login/` | Obtain a student token using only registered full name and student ID | Public, throttled |
| POST | `/api/auth/logout/` | Revoke the current token | Authenticated |
| GET | `/api/auth/me/` | Retrieve the current account and institution | Authenticated |
| PATCH | `/api/auth/institution/` | Update the institution name | Institution administrator |
| GET/POST | `/api/auth/admins/` | List or provision administrators | Institution administrator |
| PATCH | `/api/auth/admins/<user_id>/` | Activate or deactivate an administrator | Institution administrator |
| GET/POST | `/api/auth/staff/` | List or create staff accounts | Institution administrator |
| PATCH | `/api/auth/staff/<user_id>/` | Assign capabilities or activate/deactivate staff | Institution administrator |
| GET/POST | `/api/students/<student_id>/account/` | Inspect or provision a login for an existing student | Administrator or staff with `manage_student_accounts` |
| DELETE | `/api/students/<student_id>/account/` | Revoke a student login without deleting the student | Institution administrator |

Student account provisioning creates a Django user with an unusable password and a one-to-one mapping to the existing external student primary key. It never creates or modifies an academic student row and requires no password. Student login accepts only `full_name` and `student_id`; passwords in these requests are rejected. Login checks the active student record and mapping, then issues the existing expiring DRF token. Attempts are rate-limited per IP and failed student identifier; repeated failures are counted in the existing audit table.

New staff accounts default to no capabilities unless `permissions` is supplied. Existing staff profiles retain the documented legacy bundle until an administrator explicitly configures them.

Tokens expire after 12 hours.

## Academic records

| Method | Endpoint | Access |
|---|---|---|
| GET/POST | `/api/students/` | `view_students` / `manage_students`; administrators always allowed |
| GET/PUT/DELETE | `/api/students/<student_id>/` | Matching student capabilities; `delete_students` for DELETE |
| GET/POST | `/api/programmes/` | `view_programmes` / `manage_programmes` |
| GET/PUT/DELETE | `/api/programmes/<programme_id>/` | Matching programme capabilities |
| GET/POST | `/api/modules/` | `view_academics` / `manage_modules` |
| GET/PUT/DELETE | `/api/modules/<module_id>/` | Matching module capabilities |
| GET/POST | `/api/examinations/` | `view_academics` / `manage_examinations` |
| GET/PUT/DELETE | `/api/examinations/<examination_id>/` | Matching examination capabilities |
| GET/POST | `/api/examinations/<examination_id>/questions/` | `view_academics` / `manage_questions` |
| GET/PUT/DELETE | `/api/questions/<question_id>/` | Matching question capabilities |
| GET/POST | `/api/results/` | `view_results` / `manage_results` |
| GET/PUT/DELETE | `/api/results/<result_id>/` | Matching result capabilities; `delete_results` for DELETE |
| GET | `/api/reports/` | `view_reports`; institution-wide report |
| GET | `/api/dashboard/` | `view_dashboard`; institution-wide dashboard |
| GET/POST | `/api/credentials/` | Institution staff/administrator read; institution administrator write. Optional `?student=<student_id>` filter |
| GET/PUT/DELETE | `/api/credentials/<credential_id>/` | Institution administrator; staff read-only |
| GET | `/api/student/profile/` | Linked student; own profile only |
| GET | `/api/student/examinations/` | Linked student; scheduled/completed exams for own programme modules |
| GET | `/api/student/results/` | Linked student; own results only |
| GET | `/api/student/reports/` | Linked student; own performance report only |
| GET | `/api/student/dashboard/` | Linked student; own summary only |
| GET | `/api/student/credentials/` | Linked student; own issued credentials only |

Staff capability keys are `view_students`, `manage_students`, `delete_students`, `view_results`, `manage_results`, `delete_results`, `view_programmes`, `view_academics`, `manage_programmes`, `manage_modules`, `manage_examinations`, `manage_questions`, `manage_student_accounts`, `view_reports`, `view_dashboard`, and `view_audit_logs`. Management capabilities imply only the read access needed for their resource; student management provides programme lookup but not module/examination access. The legacy staff bundle is view/manage students, view/manage results, view academics, view reports, and view dashboard.

Student routes derive the student primary key from the authenticated account mapping. They do not accept a student ID parameter. Draft examination content, questions, and answer keys are not returned. Student examination and result rows include the module `semester` alongside the academic year so results are organised by semester and academic year.

Academic credentials/certificates are stored in the Django-managed `credentials` table (`apps.credentials`). Administrators create, edit, and revoke credential records for existing students; students only view their own issued credentials. The table references the external student primary key by integer (no academic student row is created or modified), and a student with credentials cannot be deleted until they are revoked.

## Student request body

```json
{
  "admission_number": "ADM-001",
  "first_name": "Ada",
  "last_name": "Example",
  "age": 20,
  "gender": "Female",
  "programme_id": 1
}
```

`gender` may be `Male`, `Female`, `Other`, or null.

## Institution update request body

```json
{
  "institution_name": "Limkokwing University"
}
```

An empty name is rejected with HTTP 400.
An unauthenticated request is rejected with HTTP 401.
A non-administrator request is rejected with HTTP 403.

Question types are accepted as `mcq`, `true_false`, or `short_answer` (the
database stores `MCQ`, `TRUE_FALSE`, or `SHORT_ANSWER`). Examination reads
include their questions; only institution administrators receive the
`correct_answer` field.

Result grades are based on the score as a percentage of the examination's
`maximum_score`. PostgreSQL triggers calculate the stored grade and write
audit rows when a result is updated or deleted.
