from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import connection
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from apps.academics.models import AcademicYear, Module, Programme, ProgrammeModule
from apps.accounts.models import Institution, StudentAccount, UserProfile
from apps.examinations.models import Examination
from apps.results.models import ExamResult
from apps.students.models import Student


TEST_MODELS = (
    AcademicYear,
    Programme,
    Module,
    ProgrammeModule,
    Student,
    Examination,
    ExamResult,
)


class AuthAndStudentApiTests(TestCase):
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
        self.user = get_user_model().objects.create_user(
            username="student-api-test",
            password="test-only-password",
        )
        institution = Institution.objects.create(name="Test Institution")
        UserProfile.objects.create(
            user=self.user,
            institution=institution,
            administrator_name="Student API Test",
            email="student-api-test@example.test",
            role=UserProfile.Role.INSTITUTION_ADMIN,
        )
        self.programme = Programme.objects.create(
            programme_code="TST",
            programme_name="Test Programme",
            is_active=True,
        )
        self.client = APIClient()

    def login(self):
        response = self.client.post(
            "/api/auth/login/",
            {
                "username": "student-api-test",
                "password": "test-only-password",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        token = response.data["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        return token

    def student_payload(self, **overrides):
        return {
            "admission_number": "TEST-001",
            "first_name": "Test",
            "last_name": "Student",
            "age": 20,
            "programme_id": self.programme.pk,
            **overrides,
        }

    def test_login_success_invalid_credentials_and_protected_access(self):
        unauthenticated = self.client.get("/api/students/")
        self.assertEqual(unauthenticated.status_code, 401)

        invalid = self.client.post(
            "/api/auth/login/",
            {"username": "student-api-test", "password": "incorrect"},
            format="json",
        )
        self.assertEqual(invalid.status_code, 401)

        self.login()
        self.assertEqual(self.client.get("/api/students/").status_code, 200)

    def test_student_create_retrieve_search_and_update(self):
        self.login()
        created = self.client.post(
            "/api/students/",
            self.student_payload(),
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)
        student_id = created.data["student_id"]
        self.assertEqual(created.data["admission_number"], "TEST-001")

        retrieved = self.client.get(f"/api/students/{student_id}/")
        self.assertEqual(retrieved.status_code, 200)
        self.assertEqual(retrieved.data["first_name"], "Test")

        searched = self.client.get("/api/students/?search=TEST-001")
        self.assertEqual(searched.status_code, 200)
        self.assertEqual(len(searched.data), 1)

        updated = self.client.put(
            f"/api/students/{student_id}/",
            self.student_payload(first_name="Updated"),
            format="json",
        )
        self.assertEqual(updated.status_code, 200, updated.data)
        self.assertEqual(updated.data["first_name"], "Updated")
        self.assertEqual(
            Student.objects.get(pk=student_id).first_name,
            "Updated",
        )

    def test_student_rejects_duplicate_and_invalid_values(self):
        self.login()
        first = self.client.post(
            "/api/students/", self.student_payload(), format="json"
        )
        self.assertEqual(first.status_code, 201, first.data)

        duplicate = self.client.post(
            "/api/students/",
            self.student_payload(first_name="Other"),
            format="json",
        )
        self.assertEqual(duplicate.status_code, 400)

        invalid_age = self.client.post(
            "/api/students/",
            self.student_payload(admission_number="TEST-002", age=121),
            format="json",
        )
        self.assertEqual(invalid_age.status_code, 400)

        missing_name = self.client.post(
            "/api/students/",
            self.student_payload(admission_number="TEST-003", last_name=""),
            format="json",
        )
        self.assertEqual(missing_name.status_code, 400)

    def test_student_delete_without_results(self):
        self.login()
        student = self.client.post(
            "/api/students/", self.student_payload(), format="json"
        )
        self.assertEqual(student.status_code, 201, student.data)
        student_id = student.data["student_id"]

        response = self.client.delete(f"/api/students/{student_id}/")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Student.objects.filter(pk=student_id).exists())

    def test_student_with_results_cannot_be_deleted(self):
        self.login()
        student = self.client.post(
            "/api/students/", self.student_payload(), format="json"
        )
        self.assertEqual(student.status_code, 201, student.data)
        student_id = student.data["student_id"]
        academic_year = AcademicYear.objects.create(
            year_name="2099/2100",
            start_date="2099-01-01",
            end_date="2100-01-01",
            is_current=False,
        )
        module = Module.objects.create(
            module_code="TST101",
            module_name="Test Module",
        )
        examination = Examination.objects.create(
            examination_code="TST-EXAM",
            examination_title="Test Exam",
            module=module,
            academic_year=academic_year,
            examination_type=Examination.ExaminationType.FINAL,
        )
        ExamResult.objects.create(
            student_id=student_id,
            examination=examination,
            score=75,
            grade="A",
        )

        response = self.client.delete(f"/api/students/{student_id}/")
        self.assertEqual(response.status_code, 409)
        self.assertTrue(Student.objects.filter(pk=student_id).exists())

    def test_dashboard_returns_counts_and_recent_student_averages(self):
        self.login()
        student_response = self.client.post(
            "/api/students/",
            self.student_payload(),
            format="json",
        )
        self.assertEqual(student_response.status_code, 201, student_response.data)
        student_id = student_response.data["student_id"]
        academic_year = AcademicYear.objects.create(
            year_name="2098/2099",
            start_date="2098-01-01",
            end_date="2099-01-01",
            is_current=False,
        )
        module = Module.objects.create(
            module_code="DASH101",
            module_name="Dashboard Test Module",
        )
        examination = Examination.objects.create(
            examination_code="DASH-EXAM",
            examination_title="Dashboard Test Exam",
            module=module,
            academic_year=academic_year,
            examination_type=Examination.ExaminationType.FINAL,
        )
        ExamResult.objects.create(
            student_id=student_id,
            examination=examination,
            score=80,
            grade="A",
        )

        response = self.client.get("/api/dashboard/")

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(
            response.data["counts"],
            {
                "students": 1,
                "programmes": 1,
                "modules": 1,
                "examinations": 1,
                "results": 1,
            },
        )
        self.assertEqual(
            response.data["recent_results"],
            [
                {
                    "name": "Test Student",
                    "programme": "TST",
                    "average_score": 80.0,
                    "overall_grade": "A",
                }
            ],
        )
        reports = self.client.get("/api/reports/")
        self.assertEqual(reports.status_code, 200, reports.data)
        self.assertEqual(reports.data["total_students"], 1)
        self.assertEqual(
            reports.data["student_reports"],
            [
                {
                    "student_id": "TEST-001",
                    "name": "Test Student",
                    "programme": "TST",
                    "total_score": 80.0,
                    "average_score": 80.0,
                    "overall_grade": "A",
                }
            ],
        )

    def test_logout_revokes_token_and_clears_client_credentials(self):
        token = self.login()
        logout = self.client.post("/api/auth/logout/")
        self.assertEqual(logout.status_code, 200)
        self.assertEqual(self.client.get("/api/students/").status_code, 401)
        self.assertTrue(token)

    def test_student_login_is_linked_and_student_endpoints_are_isolated(self):
        self.login()
        first = self.client.post(
            "/api/students/",
            self.student_payload(),
            format="json",
        )
        second = self.client.post(
            "/api/students/",
            self.student_payload(
                admission_number="TEST-002",
                first_name="Other",
                last_name="Student",
            ),
            format="json",
        )
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(second.status_code, 201, second.data)
        first_id = first.data["student_id"]
        second_id = second.data["student_id"]

        for student_id in (first_id, second_id):
            provisioned = self.client.post(
                f"/api/students/{student_id}/account/",
                {},
                format="json",
            )
            self.assertEqual(provisioned.status_code, 201, provisioned.data)
            student_user = get_user_model().objects.get(
                username=f"derms-student-{student_id}"
            )
            self.assertFalse(student_user.has_usable_password())

        year = AcademicYear.objects.create(
            year_name="2097/2098",
            start_date="2097-01-01",
            end_date="2098-01-01",
            is_current=False,
        )
        module = Module.objects.create(
            module_code="OWN101",
            module_name="Ownership Test Module",
        )
        ProgrammeModule.objects.create(programme=self.programme, module=module)
        examination = Examination.objects.create(
            examination_code="OWN-EXAM",
            examination_title="Ownership Test",
            module=module,
            academic_year=year,
            examination_type=Examination.ExaminationType.FINAL,
            status=Examination.Status.COMPLETED,
        )
        draft_examination = Examination.objects.create(
            examination_code="OWN-DRAFT",
            examination_title="Draft Test",
            module=module,
            academic_year=year,
            examination_type=Examination.ExaminationType.FINAL,
            status=Examination.Status.DRAFT,
        )
        ExamResult.objects.create(
            student_id=first_id,
            examination=examination,
            score=80,
            grade="A",
        )
        ExamResult.objects.create(
            student_id=second_id,
            examination=examination,
            score=45,
            grade="D",
        )

        bad_name = self.client.post(
            "/api/auth/student-login/",
            {
                "full_name": "Wrong Student",
                "student_id": "TEST-001",
            },
            format="json",
        )
        self.assertEqual(bad_name.status_code, 401)
        bad_id = self.client.post(
            "/api/auth/student-login/",
            {
                "full_name": "Test Student",
                "student_id": "TEST-999",
            },
            format="json",
        )
        self.assertEqual(bad_id.status_code, 401)
        mismatched_pair = self.client.post(
            "/api/auth/student-login/",
            {
                "full_name": "Test Student",
                "student_id": "TEST-002",
            },
            format="json",
        )
        self.assertEqual(mismatched_pair.status_code, 401)

        password_payload = self.client.post(
            "/api/auth/student-login/",
            {
                "full_name": "Test Student",
                "student_id": "TEST-001",
                "password": "must-not-be-used",
            },
            format="json",
        )
        self.assertEqual(password_payload.status_code, 401)

        login = self.client.post(
            "/api/auth/student-login/",
            {
                "full_name": " Test   Student ",
                "student_id": "test-001",
            },
            format="json",
        )
        self.assertEqual(login.status_code, 200, login.data)
        self.assertEqual(login.data["role"], "student")
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {login.data['token']}"
        )

        own_profile = self.client.get("/api/student/profile/?student_id=2")
        self.assertEqual(own_profile.status_code, 200, own_profile.data)
        self.assertEqual(own_profile.data["admission_number"], "TEST-001")
        own_results = self.client.get("/api/student/results/?student=2")
        self.assertEqual(own_results.status_code, 200, own_results.data)
        self.assertEqual(len(own_results.data), 1)
        self.assertEqual(own_results.data[0]["score"], "80.00")
        self.assertEqual(own_results.data[0]["semester"], "1")
        examinations = self.client.get("/api/student/examinations/")
        self.assertEqual(examinations.status_code, 200, examinations.data)
        self.assertEqual(
            [item["examination_id"] for item in examinations.data],
            [examination.pk],
        )
        self.assertEqual(examinations.data[0]["semester"], "1")
        dashboard = self.client.get("/api/student/dashboard/")
        self.assertEqual(dashboard.status_code, 200, dashboard.data)
        self.assertEqual(dashboard.data["result_count"], 1)
        self.assertEqual(dashboard.data["recent_results"][0]["result_id"], ExamResult.objects.get(student_id=first_id).pk)
        report = self.client.get("/api/student/reports/")
        self.assertEqual(report.status_code, 200, report.data)
        self.assertEqual(report.data["student_id"], "TEST-001")
        self.assertEqual(len(report.data["results"]), 1)

        self.assertEqual(self.client.get(f"/api/students/{second_id}/").status_code, 403)
        self.assertEqual(self.client.get("/api/results/?student=2").status_code, 403)
        self.assertEqual(self.client.get("/api/reports/").status_code, 403)
        self.assertEqual(self.client.get("/api/audit-logs/").status_code, 403)
        self.assertEqual(self.client.get("/api/programmes/").status_code, 403)
        self.assertEqual(self.client.get("/api/examinations/").status_code, 403)
        self.assertEqual(self.client.get("/api/auth/staff/").status_code, 403)
        self.assertEqual(
            self.client.patch(
                "/api/auth/institution/",
                {"institution_name": "Unauthorized"},
                format="json",
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/api/results/",
                {"student_id": second_id, "examination_id": examination.pk, "score": 99},
                format="json",
            ).status_code,
            403,
        )

        student_logout = self.client.post("/api/auth/logout/")
        self.assertEqual(student_logout.status_code, 200)
        self.assertEqual(self.client.get("/api/student/profile/").status_code, 401)

        self.client.credentials()
        self.login()
        third = self.client.post(
            "/api/students/",
            self.student_payload(admission_number="TEST-003"),
            format="json",
        )
        self.assertEqual(third.status_code, 201, third.data)
        third_id = third.data["student_id"]
        third_account = self.client.post(
            f"/api/students/{third_id}/account/",
            {},
            format="json",
        )
        self.assertEqual(third_account.status_code, 201, third_account.data)
        third_user = get_user_model().objects.get(username=f"derms-student-{third_id}")
        third_token = Token.objects.create(user=third_user)
        blocked_delete = self.client.delete(f"/api/students/{third_id}/")
        self.assertEqual(blocked_delete.status_code, 409)
        revoked = self.client.delete(f"/api/students/{third_id}/account/")
        self.assertEqual(revoked.status_code, 204)
        self.assertFalse(StudentAccount.objects.filter(student_id=third_id).exists())
        self.assertFalse(Token.objects.filter(key=third_token.key).exists())
        deleted = self.client.delete(f"/api/students/{third_id}/")
        self.assertEqual(deleted.status_code, 204)

        cache.clear()
        user = get_user_model().objects.get(username=f"derms-student-{first_id}")
        user.is_active = False
        user.save(update_fields=["is_active"])
        inactive = self.client.post(
            "/api/auth/student-login/",
            {
                "full_name": "Test Student",
                "student_id": "TEST-001",
            },
            format="json",
        )
        self.assertEqual(inactive.status_code, 401)

    def test_student_login_rate_limits_repeated_identity_attempts(self):
        payload = {
            "full_name": "Unknown Student",
            "student_id": "UNKNOWN-001",
        }
        for _ in range(5):
            response = self.client.post(
                "/api/auth/student-login/",
                payload,
                format="json",
            )
            self.assertEqual(response.status_code, 401)

        limited = self.client.post(
            "/api/auth/student-login/",
            payload,
            format="json",
        )
        self.assertEqual(limited.status_code, 429)
