from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import connection
from django.test import TestCase
from rest_framework.test import APIClient

from apps.academics.models import AcademicYear, Module, Programme
from apps.accounts.models import Institution, StudentAccount, UserProfile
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


class CredentialApiTests(TestCase):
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
        self.admin = get_user_model().objects.create_user(
            username="credential-admin",
            password="test-only-password",
        )
        self.institution = Institution.objects.create(name="Test Institution")
        UserProfile.objects.create(
            user=self.admin,
            institution=self.institution,
            administrator_name="Credential Admin",
            email="credential-admin@example.test",
            role=UserProfile.Role.INSTITUTION_ADMIN,
        )
        self.programme = Programme.objects.create(
            programme_code="CRD",
            programme_name="Credential Programme",
            is_active=True,
        )
        self.student = Student.objects.create(
            admission_number="CRD-001",
            first_name="Test",
            last_name="Student",
            age=20,
            programme=self.programme,
        )
        self.client = APIClient()

    def login_admin(self):
        response = self.client.post(
            "/api/auth/login/",
            {"username": "credential-admin", "password": "test-only-password"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {response.data['token']}"
        )

    def login_student(self):
        self.client.credentials()
        student_user = get_user_model().objects.create_user(
            username=f"derms-student-{self.student.pk}",
            password=None,
        )
        StudentAccount.objects.create(
            user=student_user, student_id=self.student.pk
        )
        response = self.client.post(
            "/api/auth/student-login/",
            {"full_name": "Test Student", "student_id": "CRD-001"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {response.data['token']}"
        )

    def credential_payload(self, **overrides):
        return {
            "student_id": self.student.pk,
            "credential_type": "Certificate",
            "title": "Completion Certificate",
            "reference_number": "CERT-001",
            "issue_date": "2026-01-15",
            "status": "Issued",
            "notes": "Issued by the examinations office.",
            **overrides,
        }

    def test_administrator_can_manage_credentials(self):
        self.login_admin()
        created = self.client.post(
            "/api/credentials/", self.credential_payload(), format="json"
        )
        self.assertEqual(created.status_code, 201, created.data)
        credential_id = created.data["credential_id"]

        listed = self.client.get("/api/credentials/")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.data), 1)

        updated = self.client.put(
            f"/api/credentials/{credential_id}/",
            self.credential_payload(title="Updated Certificate"),
            format="json",
        )
        self.assertEqual(updated.status_code, 200, updated.data)
        self.assertEqual(updated.data["title"], "Updated Certificate")

        deleted = self.client.delete(f"/api/credentials/{credential_id}/")
        self.assertEqual(deleted.status_code, 204)
        self.assertFalse(
            Credential.objects.filter(pk=credential_id).exists()
        )

    def test_duplicate_reference_is_rejected(self):
        self.login_admin()
        first = self.client.post(
            "/api/credentials/", self.credential_payload(), format="json"
        )
        self.assertEqual(first.status_code, 201, first.data)
        duplicate = self.client.post(
            "/api/credentials/",
            self.credential_payload(title="Duplicate"),
            format="json",
        )
        self.assertEqual(duplicate.status_code, 409)

    def test_student_cannot_reach_admin_credentials(self):
        self.login_student()
        self.assertEqual(
            self.client.get("/api/credentials/").status_code, 403
        )
        self.assertEqual(
            self.client.post(
                "/api/credentials/",
                self.credential_payload(),
                format="json",
            ).status_code,
            403,
        )

    def test_student_only_sees_own_issued_credentials(self):
        other = Student.objects.create(
            admission_number="CRD-002",
            first_name="Other",
            last_name="Student",
            age=21,
            programme=self.programme,
        )
        self.login_admin()
        self.assertEqual(
            self.client.post(
                "/api/credentials/",
                self.credential_payload(),
                format="json",
            ).status_code,
            201,
        )
        self.assertEqual(
            self.client.post(
                "/api/credentials/",
                self.credential_payload(
                    student_id=other.pk,
                    reference_number="CERT-002",
                ),
                format="json",
            ).status_code,
            201,
        )
        revoked = self.client.post(
            "/api/credentials/",
            self.credential_payload(
                reference_number="CERT-003",
                status="Revoked",
            ),
            format="json",
        )
        self.assertEqual(revoked.status_code, 201, revoked.data)

        self.login_student()
        own = self.client.get("/api/student/credentials/")
        self.assertEqual(own.status_code, 200, own.data)
        self.assertEqual(len(own.data), 1)
        self.assertEqual(own.data[0]["reference_number"], "CERT-001")

    def test_student_with_credential_cannot_be_deleted(self):
        self.login_admin()
        self.assertEqual(
            self.client.post(
                "/api/credentials/",
                self.credential_payload(),
                format="json",
            ).status_code,
            201,
        )
        blocked = self.client.delete(
            f"/api/students/{self.student.pk}/"
        )
        self.assertEqual(blocked.status_code, 409)
        self.assertTrue(
            Student.objects.filter(pk=self.student.pk).exists()
        )