from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget, QLabel,
    QMessageBox,
)

from api_client import ApiError
from gui.components.sidebar import Sidebar
from gui.components.header import Header


class MainWindow(QMainWindow):
    def __init__(self, state):
        super().__init__()
        self.state = state
        self.setWindowTitle("SDG 4 Quality Education")
        self.resize(1280, 760)
        self.setObjectName("root")

        root = QWidget()
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        navigation = self._navigation_for_account()
        self.sidebar = Sidebar(navigation)
        self.sidebar.setObjectName("sidebar")
        root_layout.addWidget(self.sidebar)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        self.header = Header(
            state.username,
            state.account.get("institution"),
        )
        self.header.setObjectName("header")
        content_layout.addWidget(self.header)

        self.stack = QStackedWidget()
        content_layout.addWidget(self.stack)
        root_layout.addWidget(content)
        self.setCentralWidget(root)

        self.sidebar.page_requested.connect(self.navigate)
        self.sidebar.logout_requested.connect(self.logout)

        self.pages = {}
        if state.is_student:
            from gui.pages.student_portal_page import StudentPortalPage

            self.pages["My Academics"] = StudentPortalPage(state)
        else:
            from gui.pages.dashboard_page import DashboardPage
            from gui.pages.students_page import StudentsPage
            from gui.pages.programmes_page import ProgrammesPage
            from gui.pages.modules_page import ModulesPage
            from gui.pages.examinations_page import ExaminationsPage
            from gui.pages.results_page import ResultsPage
            from gui.pages.reports_page import ReportsPage
            from gui.pages.credentials_page import CredentialsPage
            from gui.pages.audit_logs_page import AuditLogsPage
            from gui.pages.staff_accounts_page import StaffAccountsPage

            factories = {
                "Dashboard": DashboardPage,
                "Students": StudentsPage,
                "Staff Accounts": StaffAccountsPage,
                "Programmes": ProgrammesPage,
                "Modules": ModulesPage,
                "Examinations": ExaminationsPage,
                "Results": ResultsPage,
                "Reports": ReportsPage,
                "Credentials": CredentialsPage,
                "Audit Logs": AuditLogsPage,
            }
            self.pages = {
                name: factories[name](state)
                for name in navigation
                if name in factories
            }
        for page in self.pages.values():
            self.stack.addWidget(page)
        dashboard = self.pages.get("Dashboard")
        if dashboard is not None:
            dashboard.action_requested.connect(self.navigate)
            dashboard.institution_name_changed.connect(self.header.set_institution)

        if navigation:
            self.navigate(navigation[0])
        else:
            self.pages["Access"] = QLabel("No system features are assigned to this account.")
            self.stack.addWidget(self.pages["Access"])
            self.navigate("Access")

    def _navigation_for_account(self):
        if self.state.is_student:
            return ["My Academics"]
        if self.state.is_admin:
            return [
                "Dashboard",
                "Students",
                "Staff Accounts",
                "Programmes",
                "Modules",
                "Examinations",
                "Results",
                "Reports",
                "Credentials",
                "Audit Logs",
            ]
        navigation = []
        if self.state.has_capability("view_dashboard"):
            navigation.append("Dashboard")
        if any(self.state.has_capability(item) for item in ("view_students", "manage_students", "manage_student_accounts")):
            navigation.append("Students")
        if any(self.state.has_capability(item) for item in ("view_academics", "manage_programmes")):
            navigation.append("Programmes")
        if any(self.state.has_capability(item) for item in ("view_academics", "manage_modules")):
            navigation.append("Modules")
        if any(self.state.has_capability(item) for item in ("view_academics", "manage_examinations")):
            navigation.append("Examinations")
        if self.state.has_capability("view_results") or self.state.has_capability("manage_results"):
            navigation.append("Results")
        if self.state.has_capability("view_reports"):
            navigation.append("Reports")
        if self.state.has_capability("view_audit_logs"):
            navigation.append("Audit Logs")
        return navigation

    def navigate(self, name):
        page = self.pages.get(name)
        if page is None:
            return
        self.stack.setCurrentWidget(page)
        self.header.set_title(name)
        if hasattr(page, "refresh"):
            page.refresh()


    def logout(self):
        from gui.windows.login_window import LoginWindow

        logout_error = None
        try:
            self.state.api.logout()
        except ApiError as error:
            logout_error = error
        self.close()
        self.login_window = LoginWindow()
        self.login_window.show()
        if logout_error:
            QMessageBox.warning(
                self.login_window, "Logout", f"Could not revoke the server session: {logout_error}"
            )
