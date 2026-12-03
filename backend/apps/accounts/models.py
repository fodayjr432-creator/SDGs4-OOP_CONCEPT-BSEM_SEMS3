from django.conf import settings
from django.db import models
from django.db.models.functions import Lower


class Institution(models.Model):
    name = models.CharField(max_length=255)
    is_singleton = models.BooleanField(default=True, unique=True, editable=False)

    class Meta:
        db_table = "accounts_institution"
        verbose_name = "institution"
        verbose_name_plural = "institutions"

    def __str__(self):
        return self.name


class UserProfile(models.Model):
    class Role(models.TextChoices):
        INSTITUTION_ADMIN = "institution_admin", "Institution administrator"
        STAFF = "staff", "Staff"

    class StaffCapability(models.TextChoices):
        VIEW_STUDENTS = "view_students", "View students"
        MANAGE_STUDENTS = "manage_students", "Create and update students"
        VIEW_RESULTS = "view_results", "View results"
        MANAGE_RESULTS = "manage_results", "Create and update results"
        VIEW_PROGRAMMES = "view_programmes", "View programmes"
        VIEW_ACADEMICS = "view_academics", "View academic configuration"
        MANAGE_PROGRAMMES = "manage_programmes", "Manage programmes"
        MANAGE_MODULES = "manage_modules", "Manage modules"
        MANAGE_EXAMINATIONS = "manage_examinations", "Manage examinations"
        MANAGE_QUESTIONS = "manage_questions", "Manage examination questions"
        DELETE_STUDENTS = "delete_students", "Delete students"
        DELETE_RESULTS = "delete_results", "Delete results"
        MANAGE_STUDENT_ACCOUNTS = "manage_student_accounts", "Manage student accounts"
        VIEW_REPORTS = "view_reports", "View reports"
        VIEW_DASHBOARD = "view_dashboard", "View dashboard"
        VIEW_AUDIT_LOGS = "view_audit_logs", "View audit logs"
        MANAGE_INSTITUTION_SETTINGS = "manage_institution_settings", "Manage institution settings"

    LEGACY_STAFF_CAPABILITIES = (
        StaffCapability.VIEW_STUDENTS,
        StaffCapability.MANAGE_STUDENTS,
        StaffCapability.VIEW_RESULTS,
        StaffCapability.MANAGE_RESULTS,
        StaffCapability.VIEW_ACADEMICS,
        StaffCapability.VIEW_REPORTS,
        StaffCapability.VIEW_DASHBOARD,
    )

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="account_profile",
    )
    institution = models.ForeignKey(
        Institution,
        on_delete=models.PROTECT,
        related_name="user_profiles",
    )
    administrator_name = models.CharField(max_length=255)
    email = models.EmailField(max_length=254)
    role = models.CharField(max_length=32, choices=Role.choices)
    staff_permissions = models.JSONField(default=list, blank=True)
    staff_permissions_configured = models.BooleanField(default=False)

    class Meta:
        db_table = "accounts_userprofile"
        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                name="accounts_userprofile_email_ci_unique",
            )
        ]

    def __str__(self):
        return f"{self.administrator_name} ({self.user.username})"


class StudentAccount(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="student_account",
    )
    student_id = models.PositiveIntegerField(unique=True)


STUDENT_USERNAME_PREFIX = "derms-student-"


def student_username(student_id):
    return f"{STUDENT_USERNAME_PREFIX}{student_id}"


def student_id_for_user(user):
    if user is None:
        return None
    account = getattr(user, "student_account", None)
    if account is not None:
        return account.student_id
    username = getattr(user, "username", "") or ""
    if username.startswith(STUDENT_USERNAME_PREFIX):
        suffix = username[len(STUDENT_USERNAME_PREFIX):]
        if suffix.isdigit():
            return int(suffix)
    return None


def student_for_user(user):
    student_id = student_id_for_user(user)
    if student_id is None:
        return None
    from apps.students.models import Student

    return Student.objects.filter(pk=student_id).first()

    class Meta:
        db_table = "accounts_studentaccount"

    @property
    def student(self):
        from apps.students.models import Student

        return Student.objects.get(pk=self.student_id)

    def __str__(self):
        return f"Student account {self.student_id} ({self.user.username})"
