from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import connection
from django.test import TestCase
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from apps.academics.models import AcademicYear, Module, Programme
from apps.accounts.models import Institution, StudentAccount, UserProfile
from apps.audit.models import AuditEvent, UserSession
from apps.credentials.models import Credential
from apps.examinations.models import Examination
from apps.results.models import ExamResult
from apps.students.models import Student


TEST_MODELS = (
    AcademicYear,
    Programme,
    Module,
    Student,
    Examination,
    ExamResult,
)


class StudentLoginWithoutAccountTests(TestCase):
    @classmethod
    def setUpClass(cls):
        with connection.schema_editor() as editor:
            for model in TEST_MODELS:
                editor.create_model(model)
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        with connection.schema_editor() as editor:
            for model in reversed(TEST_MODELS):
                editor.delete_model(model)

    def setUp(self):
        cache.clear()
        self.programme = Programme.objects.create(
            programme_code="SLN",
            programme_name="Login Programme",
            is_active=True,
        )
        self.student = Student.objects.create(
            admission_number="SLN-001",
            first_name="Ada",
            last_name="Lovelace",
            age=20,
            programme=self.programme,
        )
        self.other = Student.objects.create(
            admission_number="SLN-002",
            first_name="Alan",
            last_name="Turing",
            age=21,
            programme=self.programme,
        )
        self.client = APIClient()

    def login(self, name="Ada Lovelace", student_id="SLN-001"):
        return self.client.post(
            "/api/auth/student-login/",
            {"full_name": name, "student_id": student_id},
            format="json",
        )

    def authenticate_student(self):
        response = self.login()
        self.assertEqual(response.status_code, 200, response.data)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {response.data['token']}"
        )
        return response.data

    def test_login_without_student_account_creates_identity_and_session(self):
        self.assertFalse(
            StudentAccount.objects.filter(student_id=self.student.pk).exists()
        )
        data = self.authenticate_student()

        self.assertEqual(data["role"], "student")
        self.assertEqual(data["student_id"], self.student.pk)
        self.assertEqual(data["admission_number"], "SLN-001")

        user = get_user_model().objects.get(
            username=f"derms-student-{self.student.pk}"
        )
        self.assertFalse(user.has_usable_password())
        # No StudentAccount is created as a side effect of login.
        self.assertFalse(
            StudentAccount.objects.filter(student_id=self.student.pk).exists()
        )
        # Audit and session records are written.
        self.assertTrue(
            AuditEvent.objects.filter(
                username=user.get_username(),
                event_type=AuditEvent.EventType.LOGIN_SUCCESS,
            ).exists()
        )
        self.assertTrue(
            UserSession.objects.filter(
                user=user, status=UserSession.Status.ACTIVE
            ).exists()
        )

    def test_incorrect_name_is_rejected(self):
        response = self.login(name="Wrong Name")
        self.assertEqual(response.status_code, 401)
        self.assertFalse(
            get_user_model().objects.filter(
                username=f"derms-student-{self.student.pk}"
            ).exists()
        )

    def test_incorrect_admission_number_is_rejected(self):
        response = self.login(student_id="SLN-999")
        self.assertEqual(response.status_code, 401)

    def test_mismatched_name_and_id_are_rejected(self):
        response = self.login(name="Ada Lovelace", student_id="SLN-002")
        self.assertEqual(response.status_code, 401)

    def test_inactive_student_cannot_log_in(self):
        self.student.is_active = False
        self.student.save(update_fields=["is_active"])
        self.assertEqual(self.login().status_code, 401)

    def test_student_only_sees_own_information(self):
        year = AcademicYear.objects.create(
            year_name="2097/2098",
            start_date="2097-01-01",
            end_date="2098-01-01",
            is_current=False,
        )
        module = Module.objects.create(
            module_code="OWN101",
            module_name="Ownership Module",
        )
        examination = Examination.objects.create(
            examination_code="OWN-EXAM",
            examination_title="Ownership Exam",
            module=module,
            academic_year=year,
            examination_type=Examination.ExaminationType.FINAL,
            status=Examination.Status.COMPLETED,
        )
        ExamResult.objects.create(
            student_id=self.student.pk,
            examination=examination,
            score=80,
            grade="A",
        )
        ExamResult.objects.create(
            student_id=self.other.pk,
            examination=examination,
            score=40,
            grade="F",
        )

        self.authenticate_student()

        profile = self.client.get(
            f"/api/student/profile/?student_id={self.other.pk}"
        )
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.data["admission_number"], "SLN-001")

        results = self.client.get(
            f"/api/student/results/?student={self.other.pk}"
        )
        self.assertEqual(results.status_code, 200)
        self.assertEqual(len(results.data), 1)
        self.assertEqual(results.data[0]["score"], "80.00")

        # Administrative endpoints remain forbidden.
        self.assertEqual(self.client.get("/api/students/").status_code, 403)
        self.assertEqual(self.client.get("/api/results/").status_code, 403)
        self.assertEqual(self.client.get("/api/credentials/").status_code, 403)

    def test_credentials_are_restricted_to_owner(self):
        Credential.objects.create(
            student_id=self.student.pk,
            credential_type=Credential.CredentialType.CERTIFICATE,
            title="Own Certificate",
            reference_number="OWN-001",
            status=Credential.Status.ISSUED,
        )
        Credential.objects.create(
            student_id=self.other.pk,
            credential_type=Credential.CredentialType.CERTIFICATE,
            title="Other Certificate",
            reference_number="OTHER-001",
            status=Credential.Status.ISSUED,
        )

        self.authenticate_student()
        response = self.client.get("/api/student/credentials/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["reference_number"], "OWN-001")

    def test_logout_revokes_token(self):
        self.authenticate_student()
        self.assertEqual(self.client.post("/api/auth/logout/").status_code, 200)
        self.assertEqual(
            self.client.get("/api/student/profile/").status_code, 401
        )

    def test_expired_token_is_rejected(self):
        data = self.authenticate_student()
        token = Token.objects.get(key=data["token"])
        token.created = timezone.now() - timedelta(hours=13)
        token.save(update_fields=["created"])
        self.assertEqual(
            self.client.get("/api/student/profile/").status_code, 401
        )

    def test_repeated_login_does_not_duplicate_students_or_accounts(self):
        before = Student.objects.count()
        self.login()
        self.login()
        self.assertEqual(Student.objects.count(), before)
        self.assertEqual(StudentAccount.objects.count(), 0)
        self.assertEqual(
            get_user_model().objects.filter(
                username=f"derms-student-{self.student.pk}"
            ).count(),
            1,
        )

    def test_administrator_login_is_unchanged(self):
        admin = get_user_model().objects.create_user(
            username="login-admin",
            password="test-only-password",
        )
        institution = Institution.objects.create(name="Test Institution")
        UserProfile.objects.create(
            user=admin,
            institution=institution,
            administrator_name="Login Admin",
            email="login-admin@example.test",
            role=UserProfile.Role.INSTITUTION_ADMIN,
        )
        response = self.client.post(
            "/api/auth/login/",
            {"username": "login-admin", "password": "test-only-password"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["role"], "institution_admin")