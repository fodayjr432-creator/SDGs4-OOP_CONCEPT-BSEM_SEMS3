# User Guide

## Backend status

The desktop application connects to the existing PostgreSQL database through
the Django REST backend. The backend's `/api/status/` endpoint checks the real
database connection.

Administrators and staff sign in with their assigned username and password on
the staff sign-in screen. Students use the dedicated Student sign-in screen with
only their registered full name and student ID. Administrators or authorized
staff provision the account without setting a student password. Students cannot
create accounts from the login screen. There are no default or demonstration
credentials. The frontend does not connect directly to PostgreSQL.

Do not use the console workflow or its JSON files as a substitute for the
PostgreSQL-backed GUI. Console data is separate and is not imported into the
database.

## Desktop workflow

The desktop shows navigation based on the signed-in account. Students can view
their own profile, programme examinations, results/grades (organised by
semester and academic year), individual performance summary, and their issued
academic credentials. Staff see features allowed by their assigned capabilities;
existing staff retain the prior capability bundle until an administrator changes
it. Administrators retain the full management workspace and can create staff
accounts, assign capabilities, provision student login accounts, and manage
academic credentials. Network work runs through the backend API; student
ownership is enforced server-side.

Academic credentials/certificates are maintained by administrators in the
Credentials page and are stored in the Django-managed `credentials` table.
Students only see their own issued credentials. Student login accounts are
linked to existing records; provisioning does not create duplicate academic
student records. Full name and student ID are identifiers rather than secrets,
so this passwordless flow cannot fully prevent impersonation if both values are
known.

Use only authorized accounts and follow your institution's data-handling
rules. Student records with examination results cannot be deleted. The backend
rejects administrative operations from student sessions and scopes each
student API query to that student's linked account.

## Console workflow

The separate console mode continues to use the frontend's existing JSON-based
workflow. Run it from `frontend/`:

```powershell
python main.py --console
```

Its JSON data is not connected to PostgreSQL. Avoid entering sensitive student
information into the console prototype.
