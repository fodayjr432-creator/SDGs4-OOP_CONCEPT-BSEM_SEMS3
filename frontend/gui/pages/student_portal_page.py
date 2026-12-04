from PyQt6.QtWidgets import (
    QFormLayout,
    QFrame,
    QLabel,
    QTabWidget,
    QVBoxLayout,
    QWidget,
    QMessageBox,
)

from api_client import ApiError
from gui.api_worker import ApiWorker
from gui.components.data_table import DataTable
from gui.styles.theme import palette, theme_signal


class StudentPortalPage(QWidget):
    def __init__(self, state):
        super().__init__()
        self.state = state
        self._worker = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 24)
        layout.setSpacing(14)

        self.heading = QLabel("My Academic Dashboard")
        layout.addWidget(self.heading)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_overview_tab(), "Overview")
        self.tabs.addTab(self._build_examinations_tab(), "Examinations")
        self.tabs.addTab(self._build_results_tab(), "Results and Grades")
        self.tabs.addTab(self._build_report_tab(), "Performance")
        self.tabs.addTab(self._build_credentials_tab(), "Credentials")
        layout.addWidget(self.tabs, 1)
        theme_signal.changed.connect(self._refresh_styles)
        self._refresh_styles()
        self.refresh()

    def _refresh_styles(self, _name=None):
        self.heading.setStyleSheet(
            f"font-size: 22px; font-weight: 700; color: {palette()['text']};"
        )

    def _build_overview_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(12, 14, 12, 12)
        profile = QFrame()
        profile.setObjectName("card")
        form = QFormLayout(profile)
        self.name_value = QLabel("Loading...")
        self.id_value = QLabel("Loading...")
        self.programme_value = QLabel("Loading...")
        self.status_value = QLabel("Loading...")
        form.addRow("Full name", self.name_value)
        form.addRow("Student ID", self.id_value)
        form.addRow("Programme", self.programme_value)
        form.addRow("Account status", self.status_value)
        layout.addWidget(profile)

        summary = QFrame()
        summary.setObjectName("card")
        summary_layout = QVBoxLayout(summary)
        self.summary_value = QLabel("Loading academic summary...")
        self.summary_value.setWordWrap(True)
        summary_layout.addWidget(QLabel("Academic summary"))
        summary_layout.addWidget(self.summary_value)
        layout.addWidget(summary)
        layout.addStretch()
        return tab

    def _build_examinations_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(12, 14, 12, 12)
        self.examinations_table = DataTable(
            ("Code", "Examination", "Module", "Academic Year", "Semester", "Date", "Status")
        )
        layout.addWidget(self.examinations_table)
        return tab

    def _build_results_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(12, 14, 12, 12)
        self.results_table = DataTable(
            ("Academic Year", "Semester", "Examination", "Module", "Score", "Maximum", "Grade", "Remarks")
        )
        layout.addWidget(self.results_table)
        return tab

    def _build_report_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(12, 14, 12, 12)
        self.report_heading = QLabel("Loading individual performance report...")
        self.report_heading.setWordWrap(True)
        layout.addWidget(self.report_heading)
        self.report_table = DataTable(
            ("Academic Year", "Semester", "Examination", "Score", "Maximum", "Grade")
        )
        layout.addWidget(self.report_table)
        return tab

    def _build_credentials_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(12, 14, 12, 12)
        self.credentials_table = DataTable(
            ("Type", "Title", "Reference", "Issue Date", "Status")
        )
        layout.addWidget(self.credentials_table)
        return tab

    def refresh(self):
        if self._worker is not None:
            return
        self._worker = ApiWorker(self._load_data, self)
        self._worker.succeeded.connect(self._show_data)
        self._worker.failed.connect(self._show_error)
        self._worker.finished.connect(self._worker_finished)
        self._worker.start()

    def _load_data(self):
        return {
            "profile": self.state.load_student_profile(),
            "examinations": self.state.load_student_examinations(),
            "results": self.state.load_student_results(),
            "dashboard": self.state.load_dashboard(),
            "report": self.state.load_reports(),
            "credentials": self.state.load_student_credentials(),
        }

    def _show_data(self, data):
        profile = data["profile"]
        self.name_value.setText(
            f'{profile.get("first_name", "")} {profile.get("last_name", "")}'.strip()
        )
        self.id_value.setText(profile.get("admission_number", ""))
        self.programme_value.setText(
            f'{profile.get("programme_code", "")} - {profile.get("programme_name", "")}'
        )
        self.status_value.setText("Active" if profile.get("is_active") else "Inactive")

        dashboard = data["dashboard"]
        self.summary_value.setText(
            f'Results recorded: {dashboard.get("result_count", 0)}  |  '
            f'Examinations: {dashboard.get("examination_count", 0)}  |  '
            f'Average: {dashboard.get("average_percentage", "0.00")}%  |  '
            f'Overall grade: {dashboard.get("overall_grade", "F")}'
        )
        self.examinations_table.populate(
            [
                (
                    item.get("examination_code", ""),
                    item.get("examination_title", ""),
                    f'{item.get("module_code", "")} - {item.get("module_name", "")}',
                    item.get("academic_year", ""),
                    item.get("semester", ""),
                    item.get("examination_date") or "Not scheduled",
                    item.get("status", ""),
                )
                for item in data["examinations"]
            ]
        )
        result_rows = [
            (
                item.get("academic_year", ""),
                item.get("semester", ""),
                item.get("examination_title", ""),
                item.get("module_code", ""),
                item.get("score", ""),
                item.get("maximum_score", ""),
                item.get("grade", ""),
                item.get("remarks") or "",
            )
            for item in data["results"]
        ]
        self.results_table.populate(result_rows)
        report = data["report"]
        self.report_heading.setText(
            f'Average percentage: {report.get("average_percentage", "0.00")}%  |  '
            f'Overall grade: {report.get("overall_grade", "F")}  |  '
            f'Total score: {report.get("total_score", "0")}'
        )
        self.report_table.populate(
            [
                (
                    item.get("academic_year", ""),
                    item.get("semester", ""),
                    item.get("examination_title", ""),
                    item.get("score", ""),
                    item.get("maximum_score", ""),
                    item.get("grade", ""),
                )
                for item in report.get("results", [])
            ]
        )
        self.credentials_table.populate(
            [
                (
                    item.get("credential_type", ""),
                    item.get("title", ""),
                    item.get("reference_number", ""),
                    item.get("issue_date") or "",
                    item.get("status", ""),
                )
                for item in data.get("credentials", [])
            ]
        )

    def _show_error(self, message):
        QMessageBox.critical(self, "My Academics", str(message))

    def _worker_finished(self):
        worker = self._worker
        self._worker = None
        if worker is not None:
            worker.deleteLater()