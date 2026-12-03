from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from api_client import ApiClient
from gui.api_worker import ApiWorker
from gui.app_state import AppState
from gui.styles.theme import PALETTES, input_palette, palette, theme_signal
from gui.windows.login_window import AcademicIllustration, BrandMark

_LIGHT = PALETTES["Light"]
BG_LEFT = _LIGHT["brand_panel_bg"]
BG_RIGHT = _LIGHT["card"]
CARD_SURFACE = _LIGHT["card"]
BORDER = _LIGHT["border"]
INPUT_BORDER = _LIGHT["border"]
PRIMARY = _LIGHT["primary"]
PRIMARY_HOVER = _LIGHT["primary_hover"]
PRIMARY_PRESSED = _LIGHT["primary_pressed"]
TEXT_DARK = _LIGHT["text"]
TEXT_DARK2 = _LIGHT["text"]
MUTED = _LIGHT["muted"]
LABEL_COLOR = _LIGHT["text"]
ILLUSTRATION_BG = _LIGHT["tint_bg"]
GREEN = _LIGHT["success"]
ERROR = _LIGHT["danger"]


_STUDENT_LOGIN_QSS = f"""
QWidget#studentLoginWindow {{
    background: {BG_LEFT};
    color: {TEXT_DARK};
}}
QWidget#studentLoginBrand {{
    background: {BG_LEFT};
}}
QWidget#studentLoginSurface {{
    background: {BG_RIGHT};
    border-left: 1px solid {BORDER};
}}
QLabel#brandName {{
    color: {TEXT_DARK};
    font-size: 15px;
    font-weight: 700;
}}
QLabel#brandCaption {{
    color: {MUTED};
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 1px;
}}
QLabel#loginHeadline {{
    color: {TEXT_DARK2};
    font-size: 34px;
    font-weight: 700;
}}
QLabel#supportingCopy {{
    color: {MUTED};
    font-size: 15px;
}}
QLabel#brandFooter {{
    color: {MUTED};
    font-size: 12px;
}}
QFrame#loginCard {{
    background: {CARD_SURFACE};
    border: 1px solid {BORDER};
    border-radius: 16px;
}}
QLabel#cardHeading {{
    color: {TEXT_DARK2};
    font-size: 26px;
    font-weight: 700;
}}
QLabel#cardSubtitle {{
    color: {MUTED};
    font-size: 14px;
}}
QLabel#fieldLabel {{
    color: {LABEL_COLOR};
    font-size: 13px;
    font-weight: 600;
}}
QLineEdit#usernameInput {{
    background: {CARD_SURFACE};
    border: 1px solid {INPUT_BORDER};
    border-radius: 9px;
    color: {TEXT_DARK2};
    padding: 0 13px;
    min-height: 46px;
    selection-background-color: {PRIMARY};
}}
QLineEdit#usernameInput:focus {{
    border: 2px solid {PRIMARY};
}}
QLineEdit#usernameInput[invalid="true"] {{
    border: 1px solid {ERROR};
}}
QLineEdit#usernameInput::placeholder {{
    color: {MUTED};
}}
QPushButton#loginSubmit {{
    background: {PRIMARY};
    border: none;
    border-radius: 9px;
    color: #FFFFFF;
    font-size: 15px;
    font-weight: 600;
    min-height: 48px;
}}
QPushButton#loginSubmit:hover {{ background: {PRIMARY_HOVER}; }}
QPushButton#loginSubmit:pressed {{ background: {PRIMARY_PRESSED}; }}
QPushButton#loginSubmit:disabled {{
    background: #94A3B8;
    color: #FFFFFF;
}}
QPushButton#staffLoginLink {{
    background: transparent;
    border: none;
    color: {PRIMARY};
    font-size: 13px;
    font-weight: 600;
    padding: 8px;
}}
QPushButton#staffLoginLink:hover {{ color: {PRIMARY_HOVER}; }}
QLabel#loginStatus {{
    color: {MUTED};
    font-size: 13px;
}}
QLabel#loginStatus[feedback="error"] {{ color: {ERROR}; }}
QLabel#loginStatus[feedback="success"] {{ color: {GREEN}; }}
QLabel#versionFooter {{
    color: {MUTED};
    font-size: 12px;
}}
"""


class StudentLoginWindow(QWidget):
    login_successful = pyqtSignal(object)
    staff_login_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setObjectName("studentLoginWindow")
        self.setWindowTitle("Student Sign In")
        self.resize(1180, 760)
        self.setMinimumSize(900, 640)
        self._processing = False
        self.api = ApiClient()
        self.account = None
        self.main_window = None
        self._worker = None
        self._authentication_available = False
        self._apply_styles()
        theme_signal.changed.connect(self._apply_styles)
        self._build_ui()

    def _apply_styles(self):
        p = palette()
        ip = input_palette()
        qss = _STUDENT_LOGIN_QSS
        replacements = {
            BG_LEFT: p["brand_panel_bg"],
            BG_RIGHT: p["card"],
            CARD_SURFACE: p["card"],
            BORDER: p["border"],
            INPUT_BORDER: p["border"],
            PRIMARY: p["primary"],
            PRIMARY_HOVER: p["primary_hover"],
            PRIMARY_PRESSED: p["primary_pressed"],
            TEXT_DARK: p["text"],
            TEXT_DARK2: p["text"],
            MUTED: p["muted"],
            LABEL_COLOR: p["text"],
            ILLUSTRATION_BG: p["tint_bg"],
            GREEN: p["success"],
            ERROR: p["danger"],
        }
        for old, new in replacements.items():
            qss = qss.replace(old, new)
        qss += f"""
QLineEdit#usernameInput {{
    background: {ip['background']};
    border: 1px solid {ip['border']};
    color: {ip['text']};
}}
QLineEdit#usernameInput:disabled {{
    background: {ip['disabled']};
    color: {ip['disabled_text']};
}}
QLineEdit#usernameInput::placeholder {{
    color: {ip['placeholder']};
}}
"""
        self.setStyleSheet(qss)

    def _build_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        brand = QWidget()
        brand.setObjectName("studentLoginBrand")
        brand_layout = QVBoxLayout(brand)
        brand_layout.setContentsMargins(52, 38, 48, 30)
        brand_layout.setSpacing(0)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(13)
        brand_row.addWidget(BrandMark())
        brand_text = QVBoxLayout()
        brand_text.setSpacing(3)
        brand_name = QLabel("Digital Examination Results\nManagement System")
        brand_name.setObjectName("brandName")
        brand_text.addWidget(brand_name)
        brand_caption = QLabel("STUDENT PORTAL")
        brand_caption.setObjectName("brandCaption")
        brand_text.addWidget(brand_caption)
        brand_row.addLayout(brand_text, 1)
        brand_layout.addLayout(brand_row)

        brand_layout.addSpacing(36)
        headline = QLabel("View Your Academic Results.")
        headline.setObjectName("loginHeadline")
        headline.setWordWrap(True)
        brand_layout.addWidget(headline)
        brand_layout.addSpacing(15)

        description = QLabel(
            "Sign in with your registered full name and student ID to view "
            "your examinations, results, and grades."
        )
        description.setObjectName("supportingCopy")
        description.setWordWrap(True)
        description.setMaximumWidth(540)
        brand_layout.addWidget(description)
        brand_layout.addStretch(1)

        brand_layout.addWidget(AcademicIllustration())
        brand_layout.addStretch(1)

        brand_footer = QLabel("Read-only access to your own academic information.")
        brand_footer.setObjectName("brandFooter")
        brand_footer.setWordWrap(True)
        brand_layout.addWidget(brand_footer)

        surface = QWidget()
        surface.setObjectName("studentLoginSurface")
        surface_layout = QVBoxLayout(surface)
        surface_layout.setContentsMargins(36, 36, 36, 28)
        surface_layout.addStretch(1)

        card = QFrame()
        card.setObjectName("loginCard")
        card.setMinimumWidth(360)
        card.setMaximumWidth(440)
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        shadow = QGraphicsDropShadowEffect(card)
        shadow.setBlurRadius(30)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(23, 32, 51, 22))
        card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(32, 30, 32, 28)
        card_layout.setSpacing(0)

        welcome = QLabel("Student Sign In")
        welcome.setObjectName("cardHeading")
        card_layout.addWidget(welcome)
        card_layout.addSpacing(7)
        instruction = QLabel("Enter your registered identification details.")
        instruction.setObjectName("cardSubtitle")
        instruction.setWordWrap(True)
        card_layout.addWidget(instruction)
        card_layout.addSpacing(25)

        full_name_label = QLabel("Full Name")
        full_name_label.setObjectName("fieldLabel")
        card_layout.addWidget(full_name_label)
        card_layout.addSpacing(7)
        self.full_name = QLineEdit()
        self.full_name.setObjectName("usernameInput")
        self.full_name.setPlaceholderText("Enter your registered full name")
        self.full_name.setClearButtonEnabled(True)
        self.full_name.setAccessibleName("Full name")
        self.full_name.returnPressed.connect(lambda: self.student_id.setFocus())
        self.full_name.textChanged.connect(self._clear_identity_error)
        card_layout.addWidget(self.full_name)
        card_layout.addSpacing(14)

        student_id_label = QLabel("Student ID")
        student_id_label.setObjectName("fieldLabel")
        card_layout.addWidget(student_id_label)
        card_layout.addSpacing(7)
        self.student_id = QLineEdit()
        self.student_id.setObjectName("usernameInput")
        self.student_id.setPlaceholderText("Enter your student ID / admission number")
        self.student_id.setClearButtonEnabled(True)
        self.student_id.setAccessibleName("Student ID")
        self.student_id.returnPressed.connect(self.login)
        self.student_id.textChanged.connect(self._clear_identity_error)
        card_layout.addWidget(self.student_id)
        card_layout.addSpacing(16)

        self.status = QLabel("")
        self.status.setObjectName("loginStatus")
        self.status.setMinimumHeight(20)
        self.status.setWordWrap(True)
        self.status.setProperty("feedback", "neutral")
        card_layout.addWidget(self.status)
        card_layout.addSpacing(9)

        self.login_button = QPushButton("Sign In")
        self.login_button.setObjectName("loginSubmit")
        self.login_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.login_button.setDefault(True)
        self.login_button.clicked.connect(self.login)
        card_layout.addWidget(self.login_button)
        card_layout.addSpacing(8)

        self.staff_login_button = QPushButton("Staff / administrator sign in")
        self.staff_login_button.setObjectName("staffLoginLink")
        self.staff_login_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.staff_login_button.clicked.connect(self.open_staff_login)
        card_layout.addWidget(
            self.staff_login_button,
            0,
            Qt.AlignmentFlag.AlignHCenter,
        )

        surface_layout.addWidget(card, 0, Qt.AlignmentFlag.AlignHCenter)
        surface_layout.addStretch(1)
        version_footer = QLabel("Digital Examination Results Management System  ·  v1.0")
        version_footer.setObjectName("versionFooter")
        version_footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        version_footer.setWordWrap(True)
        surface_layout.addWidget(version_footer)

        root.addWidget(brand, 1)
        root.addWidget(surface, 1)

        self.login_button.setEnabled(False)
        self._set_status("Checking backend availability…")
        self._start_worker(
            self.api.status,
            self._backend_status_received,
            self._backend_status_failed,
        )

    def _start_worker(self, operation, succeeded, failed):
        worker = ApiWorker(operation, self)
        worker.succeeded.connect(succeeded)
        worker.failed.connect(failed)
        worker.finished.connect(lambda: self._worker_finished(worker))
        self._worker = worker
        worker.start()

    def _worker_finished(self, worker):
        if self._worker is worker:
            self._worker = None
        worker.deleteLater()

    def _backend_status_received(self, status):
        if not status.get("authentication_configured", False):
            self._set_status(
                "The PostgreSQL backend is reachable, but authentication "
                "is not configured. Sign-in is unavailable.",
                "error",
            )
            self.login_button.setEnabled(False)
            return
        self._authentication_available = True
        self.login_button.setEnabled(True)
        self._set_status("")

    def _backend_status_failed(self, message):
        self._authentication_available = True
        self._set_status(str(message), "error")
        self.login_button.setEnabled(True)

    def _set_status(self, message, feedback="neutral"):
        self.status.setText(message)
        self.status.setProperty("feedback", feedback)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def _set_invalid(self, widget, invalid):
        widget.setProperty("invalid", "true" if invalid else "false")
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    def _clear_identity_error(self):
        for field in (self.full_name, self.student_id):
            if field.property("invalid") == "true":
                self._set_invalid(field, False)
        self._set_status("")

    def open_staff_login(self):
        if self._processing:
            return
        self.staff_login_requested.emit()

    def login(self):
        if self._processing:
            return
        if not self._authentication_available:
            self._set_status(
                "The backend does not have authentication available.",
                "error",
            )
            return

        full_name = self.full_name.text().strip()
        student_id = self.student_id.text().strip()
        missing_name = not full_name
        missing_id = not student_id
        self._set_invalid(self.full_name, missing_name)
        self._set_invalid(self.student_id, missing_id)
        if missing_name or missing_id:
            self._set_status("Enter your full name and student ID.", "error")
            (self.full_name if missing_name else self.student_id).setFocus()
            return

        self._processing = True
        self.login_button.setEnabled(False)
        self.login_button.setText("Signing in…")
        self.full_name.setEnabled(False)
        self.student_id.setEnabled(False)
        self._set_status("Checking your sign-in details…")
        self._start_worker(
            lambda: self._authenticate_and_load(full_name, student_id),
            self._login_succeeded,
            self._login_failed,
        )

    def _authenticate_and_load(self, full_name, student_id):
        account = self.api.student_login(full_name, student_id)
        state = AppState(
            username=account["student_name"],
            api_client=self.api,
            account=account,
        )
        return account, state

    def _login_succeeded(self, result):
        self.account, state = result
        self._set_status("Sign-in successful. Opening your workspace…", "success")
        from gui.windows.main_window import MainWindow

        self.main_window = MainWindow(state)
        self.main_window.show()
        self.close()
        self.login_successful.emit(state)

    def _login_failed(self, message):
        self._set_status(str(message), "error")
        self._processing = False
        self.login_button.setEnabled(True)
        self.login_button.setText("Sign In")
        self.full_name.setEnabled(True)
        self.student_id.setEnabled(True)
        self._set_invalid(self.full_name, True)
        self._set_invalid(self.student_id, True)
        self.full_name.setFocus()