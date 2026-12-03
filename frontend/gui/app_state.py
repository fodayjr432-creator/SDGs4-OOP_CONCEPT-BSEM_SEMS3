from api_client import ApiClient, ApiError
from examination import Examination, Question
from programme import Module, Programme
from storage import InstitutionNameStore
from urllib.parse import urlencode


class AppState:
    def __init__(self, username="Administrator", api_client=None, account=None):
        self.username = username
        self.account = account or {"username": username, "role": "admin"}
        self.institution_store = InstitutionNameStore()
        self.api = api_client or ApiClient()
        self.institution_name = (
            self.account.get("institution")
            or "Institution"
        )
        self.programmes = []
        self.modules = []
        self.examinations = []
        self.academic_years = []
        if not self.is_student:
            try:
                self.load_institution_name()
            except (ApiError, KeyError, TypeError, ValueError):
                pass
            if self.has_capability("view_academics") or self.has_capability("view_programmes"):
                self.refresh_reference_data()

    @property
    def is_student(self):
        return getattr(self, "account", {}).get("role") == "student"

    def has_capability(self, capability):
        if self.is_admin:
            return True
        if self.is_student:
            return False
        permissions = getattr(self, "account", {}).get("permissions")
        if permissions is None:
            permissions = {
                "view_students",
                "manage_students",
                "view_results",
                "manage_results",
                "view_academics",
                "view_reports",
                "view_dashboard",
            }
        if capability in permissions:
            return True
        implied_capabilities = {
            "view_students": {"manage_students", "manage_student_accounts"},
            "view_results": {"manage_results"},
            "view_programmes": {
                "manage_students",
                "manage_student_accounts",
                "manage_programmes",
                "view_academics",
            },
            "view_academics": {
                "manage_modules",
                "manage_examinations",
                "manage_questions",
            },
        }
        return bool(implied_capabilities.get(capability, set()).intersection(permissions))

    @property
    def is_admin(self):
        return getattr(self, "account", {}).get("role") in {"admin", "institution_admin"}

    def refresh_reference_data(self):
        if self.is_student:
            self.programmes = []
            self.modules = []
            self.examinations = []
            self.academic_years = []
            return
        if not self.has_capability("view_academics"):
            self.programmes = (
                self._load_programmes()
                if self.has_capability("view_programmes")
                else []
            )
            self.modules = []
            self.examinations = []
            self.academic_years = []
            return
        programme_rows = self.api.get("/api/programmes/")
        module_rows = self.api.get("/api/modules/")
        examination_rows = self.api.get("/api/examinations/")
        academic_year_rows = self.api.get("/api/academic-years/")

        programmes_by_id = {}
        self.programmes = []
        for item in programme_rows:
            programme = Programme(
                item["programme_code"],
                item["programme_name"],
                item["programme_id"],
            )
            programme.description = item["description"]
            programme.active = bool(item["is_active"])
            programmes_by_id[programme.id] = programme
            self.programmes.append(programme)

        self.modules = []
        for item in module_rows:
            module = Module(
                item["module_code"],
                item["module_name"],
                item["level"],
                item["semester"],
                item.get("description") or "",
                item["module_id"],
                None,
            )
            module.active = bool(item["is_active"])
            programme_ids = item.get("programme_ids", [])
            module.programme_id = programme_ids[0] if programme_ids else None
            for programme_id in programme_ids:
                programme = programmes_by_id.get(programme_id)
                if programme is not None:
                    programme.add_module(module)
            self.modules.append(module)

        self.academic_years = []
        for item in academic_year_rows:
            self.academic_years.append({
                "academic_year_id": item["academic_year_id"],
                "year_name": item["year_name"],
                "is_current": item.get("is_current", False),
            })

        self.examinations = []
        for item in examination_rows:
            module = next(
                (
                    candidate
                    for candidate in self.modules
                    if candidate.id == item["module_id"]
                ),
                None,
            )
            examination = Examination(
                item["examination_code"],
                item["examination_title"],
                module.code if module else "",
                float(item["maximum_score"]),
                item["duration_minutes"] or 60,
                item["examination_id"],
                item["module_id"],
            )
            examination.status = item["status"]
            examination.exam_type = item["examination_type"]
            examination.exam_date = item["examination_date"] or ""
            examination.academic_year_id = item["academic_year_id"]
            for question_data in item.get("questions", []):
                examination.add_question(
                    Question(
                        question_data["question_id"],
                        question_data["question_text"],
                        question_data["question_type"],
                        question_data.get("options") or [],
                        question_data.get("correct_answer"),
                        question_data["marks"],
                        question_data["question_id"],
                    )
                )
            self.examinations.append(examination)

    def _load_programmes(self):
        programmes = []
        for item in self.api.get("/api/programmes/"):
            programme = Programme(
                item["programme_code"],
                item["programme_name"],
                item["programme_id"],
            )
            programme.description = item["description"]
            programme.active = bool(item["is_active"])
            programmes.append(programme)
        return programmes

    @staticmethod
    def _student_record(item):
        return {
            "id": item["student_id"],
            "student_id": item["admission_number"],
            "name": f'{item["first_name"]} {item["last_name"]}'.strip(),
            "first_name": item["first_name"],
            "last_name": item["last_name"],
            "age": item["age"],
            "programme_id": item["programme_id"],
            "programme": item.get("programme_code", ""),
            "gender": item.get("gender"),
            "is_active": item["is_active"],
            "results": [],
            "total_score": 0,
            "average_score": 0,
            "result_count": 0,
            "overall_grade": "F",
        }

    def _student_records(self, rows):
        programmes = {item.id: item.code for item in self.programmes}
        records = [self._student_record(row) for row in rows]
        for record in records:
            record["programme"] = programmes.get(
                record["programme_id"], record["programme"]
            )
        return records

    def load_students(self, search="", programme=None):
        rows = self.api.list_students(search=search, programme=programme)
        return self._student_records(rows)

    def load_student(self, student_record_id):
        row = self.api.get_student(student_record_id)
        return self._student_records([row])[0]

    def load_records(self):
        students = self.load_students()
        results = self.api.get("/api/results/")
        by_record_id = {student["id"]: student for student in students}
        examinations = {
            item.id: item for item in self.examinations
        }
        for result in results:
            student = by_record_id.get(result["student_id"])
            if student is not None:
                student["results"].append(
                    {
                        "id": result["result_id"],
                        "exam_id": (
                            examinations[result["examination_id"]].exam_id
                            if result["examination_id"] in examinations
                            else str(result["examination_id"])
                        ),
                        "examination_record_id": result["examination_id"],
                        "subject": (
                            examinations[result["examination_id"]].title
                            if result["examination_id"] in examinations
                            else ""
                        ),
                        "score": result["score"],
                        "grade": result["grade"],
                        "remarks": result["remarks"],
                    }
                )
        for student in students:
            scores = [float(result["score"]) for result in student["results"]]
            student["total_score"] = sum(scores)
            student["result_count"] = len(scores)
            student["average_score"] = (
                round(sum(scores) / len(scores), 2) if scores else 0
            )
        return students

    def load_results(self, student_id=None, examination_id=None):
        params = {}
        if student_id:
            params["student"] = student_id
        if examination_id:
            params["examination"] = examination_id
        path = "/api/results/"
        if params:
            path = f"{path}?{urlencode(params)}"
        result_rows = self.api.get(path)
        students = {
            student["id"]: student
            for student in self.load_students()
        }
        examinations = {
            examination.id: examination
            for examination in self.examinations
        }
        mapped_results = []
        for result in result_rows:
            student = students.get(result["student_id"])
            examination = examinations.get(result["examination_id"])
            if student is None or examination is None:
                raise ApiError(
                    "The backend returned a result with missing related records."
                )
            mapped_results.append(
                {
                    "id": result["result_id"],
                    "student_record_id": result["student_id"],
                    "examination_record_id": result["examination_id"],
                    "student_id": student["student_id"],
                    "name": student["name"],
                    "programme": student["programme"],
                    "subject": examination.title,
                    "score": result["score"],
                    "grade": result["grade"],
                    "remarks": result["remarks"],
                }
            )
        return mapped_results

    def load_reports(self):
        if self.is_student:
            return self.api.student_report()
        response = self.api.get("/api/reports/")
        if not isinstance(response, dict) or not isinstance(
            response.get("student_reports"), list
        ):
            raise ApiError("The backend returned an invalid report response.")
        return response["student_reports"]

    def load_dashboard(self):
        if self.is_student:
            return self.api.student_dashboard()
        return self.api.get("/api/dashboard/")

    def load_student_profile(self):
        return self.api.student_profile()

    def load_student_examinations(self):
        return self.api.student_examinations()

    def load_student_results(self):
        return self.api.student_results()

    def load_student_credentials(self):
        return self.api.student_credentials()

    def load_credentials(self, student_id=None):
        return self.api.list_credentials(student_id=student_id)

    def create_credential(self, values):
        return self.api.create_credential(values)

    def update_credential(self, credential_id, values):
        return self.api.update_credential(credential_id, values)

    def delete_credential(self, credential_id):
        self.api.delete_credential(credential_id)
        return True

    def load_institution_name(self):
        response = self.api.get("/api/auth/me/")
        if not isinstance(response, dict):
            raise ApiError(
                "The backend returned an invalid institution response."
            )
        name = response.get("institution")
        if not isinstance(name, str) or not name.strip():
            raise ApiError(
                "The backend returned an invalid institution response."
            )
        name = name.strip()
        self.institution_name = name
        self.account["institution"] = name
        try:
            self.institution_store.save(name)
        except OSError:
            pass
        return name

    def update_institution_name(self, institution_name):
        name = institution_name.strip()
        if not name:
            raise ValueError("Institution name is required.")
        response = self.api.update_institution_name(name)
        saved_name = (
            response.get("institution")
            if isinstance(response, dict)
            else None
        )
        if not saved_name:
            raise ApiError(
                "The backend returned an invalid institution response."
            )
        try:
            self.institution_store.save(saved_name)
        except OSError:
            pass
        self.institution_name = saved_name
        self.account["institution"] = saved_name
        return saved_name

    def _programme_id(self, code):
        programme = next(
            (item for item in self.programmes if item.code == code), None
        )
        if programme is None:
            raise ValueError("Select an existing programme.")
        return programme.id

    def save_record(self, record):
        first_name = record.get("first_name")
        last_name = record.get("last_name")
        if first_name is None or last_name is None:
            first_name, _, last_name = record["name"].partition(" ")
        payload = {
            "admission_number": record["student_id"],
            "first_name": first_name,
            "last_name": last_name,
            "age": record["age"],
            "gender": record.get("gender"),
            "programme_id": self._programme_id(record["programme"]),
        }
        created = self.api.create_student(payload)
        return created

    def update_student(self, student_record_id, record):
        first_name = record.get("first_name")
        last_name = record.get("last_name")
        if first_name is None or last_name is None:
            first_name, _, last_name = record["name"].partition(" ")
        payload = {
            "admission_number": record["student_id"],
            "first_name": first_name,
            "last_name": last_name,
            "age": record["age"],
            "gender": record.get("gender"),
            "programme_id": self._programme_id(record["programme"]),
        }
        updated = self.api.update_student(student_record_id, payload)
        return updated

    def delete_record(self, student_record_id):
        self.api.delete_student(student_record_id)
        return True

    def save_programmes(self):
        try:
            for programme in self.programmes:
                payload = {
                    "programme_code": programme.code,
                    "programme_name": programme.name,
                    "description": programme.description,
                    "is_active": programme.active,
                }
                if programme.id is None:
                    saved = self.api.post("/api/programmes/", payload)
                    programme.id = saved["programme_id"]
                else:
                    self.api.put(f"/api/programmes/{programme.id}/", payload)
                for module in programme._modules:
                    module_payload = {
                        "programme_id": programme.id,
                        "module_code": module.code,
                        "module_name": module.name,
                        "level": str(module.level),
                        "semester": str(module.semester),
                        "description": module.description,
                        "is_active": module.active,
                    }
                    if module.id is None:
                        saved_module = self.api.post(
                            "/api/modules/", module_payload
                        )
                        module.id = saved_module["module_id"]
                        module.programme_id = programme.id
                    else:
                        self.api.put(
                            f"/api/modules/{module.id}/", module_payload
                        )
                        module.programme_id = programme.id
            self.refresh_reference_data()
        except ApiError:
            self.refresh_reference_data()
            raise

    def save_examinations(self):
        try:
            for examination in self.examinations:
                payload = {
                    "examination_code": examination.exam_id,
                    "examination_title": examination.title,
                    "module_id": examination.module_id,
                    "academic_year_id": getattr(examination, "academic_year_id", None),
                    "examination_type": getattr(examination, "exam_type", "Final"),
                    "examination_date": getattr(examination, "exam_date", "") or None,
                    "maximum_score": examination.total_marks,
                    "duration_minutes": examination.duration_minutes,
                    "status": examination.status,
                }
                # Remove None values for optional fields
                payload = {k: v for k, v in payload.items() if v is not None}
                if examination.id is None:
                    saved = self.api.post("/api/examinations/", payload)
                    examination.id = saved["examination_id"]
                else:
                    self.api.put(
                        f"/api/examinations/{examination.id}/", payload
                    )
                for question in examination.questions:
                    if question.id is not None:
                        continue
                    saved_question = self.api.post(
                        f"/api/examinations/{examination.id}/questions/",
                        {
                            "question_text": question.text,
                            "question_type": question.question_type,
                            "options": question.options,
                            "correct_answer": question.correct_answer,
                            "marks": question.marks,
                            "question_order": question.question_id,
                        },
                    )
                    question.id = saved_question["question_id"]
            self.refresh_reference_data()
        except ApiError:
            self.refresh_reference_data()
            raise

    def add_examination(self, examination):
        if not isinstance(examination, Examination):
            raise TypeError("Expected an Examination instance.")
        self.examinations.append(examination)
        self.save_examinations()

    def add_programme(self, programme):
        if not isinstance(programme, Programme):
            raise TypeError("Expected a Programme instance.")
        self.programmes.append(programme)
        self.save_programmes()

    def save_programme_changes(self):
        self.save_programmes()

    def save_examination_changes(self):
        self.save_examinations()

    def delete_programme(self, programme_id):
        self.api.delete(f"/api/programmes/{programme_id}/")

    def delete_module(self, module_id):
        self.api.delete(f"/api/modules/{module_id}/")

    def delete_examination(self, examination_id):
        self.api.delete(f"/api/examinations/{examination_id}/")

    def create_result(self, values):
        return self.api.post("/api/results/", values)

    def update_result(self, result_id, values):
        return self.api.put(f"/api/results/{result_id}/", values)

    def delete_result(self, result_id):
        self.api.delete(f"/api/results/{result_id}/")
