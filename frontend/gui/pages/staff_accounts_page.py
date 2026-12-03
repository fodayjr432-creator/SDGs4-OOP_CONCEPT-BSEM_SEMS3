from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from api_client import ApiError
from gui.components.data_table import DataTable


CAPABILITIES = (
    ("view_students", "View students"),
    ("manage_students", "Create and update students"),
    ("delete_students", "Delete students"),
    ("view_results", "View results"),
    ("manage_results", "Create and update results"),
    ("delete_results", "Delete results"),
    ("view_programmes", "View programmes"),
    ("view_academics", "View academic configuration"),
    ("manage_programmes", "Manage programmes"),
    ("manage_modules", "Manage modules"),
    ("manage_examinations", "Manage examinations"),
    ("manage_questions", "Manage examination questions"),
    ("manage_student_accounts", "Manage student accounts"),
    ("view_reports", "View reports"),
    ("view_dashboard", "View dashboard"),
    ("view_audit_logs", "View audit logs"),
)


class StaffAccountDialog(QDialog):
    def __init__(self, account=None, parent=None):
        super().__init__(parent)
        self.account = account
        self.setWindowTitle("Create Staff Account" if account is None else "Staff Permissions")
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.name = QLineEdit()
        self.username = QLineEdit()
        self.email = QLineEdit()
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm_password = QLineEdit()
        self.confirm_password.setEchoMode(QLineEdit.EchoMode.Password)
        if account is None:
            form.addRow("Full name", self.name)
            form.addRow("Username", self.username)
            form.addRow("Email", self.email)
            form.addRow("Password", self.password)
            form.addRow("Confirm password", self.confirm_password)
        else:
            self.name.setText(account["administrator_name"])
            self.username.setText(account["username"])
            self.username.setReadOnly(True)
            form.addRow("Staff member", self.name)
            form.addRow("Username", self.username)
        layout.addLayout(form)

        self.checkboxes = {}
        for key, label in CAPABILITIES:
            checkbox = QCheckBox(label)
            checkbox.setChecked(key in (account or {}).get("permissions", []))
            layout.addWidget(checkbox)
            self.checkboxes[key] = checkbox
        self.active = QCheckBox("Account active")
        self.active.setChecked((account or {}).get("is_active", True))
        if account is not None:
            layout.addWidget(self.active)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self):
        permissions = [
            key for key, checkbox in self.checkboxes.items() if checkbox.isChecked()
        ]
        if self.account is not None:
            return {"permissions": permissions, "is_active": self.active.isChecked()}
        return {
            "administrator_name": self.name.text().strip(),
            "username": self.username.text().strip(),
            "email": self.email.text().strip(),
            "password": self.password.text(),
            "confirm_password": self.confirm_password.text(),
            "permissions": permissions,
        }


class StaffAccountsPage(QWidget):
    def __init__(self, state):
        super().__init__()
        self.state = state
        self._staff = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 24)
        toolbar = QVBoxLayout()
        self.add_button = QPushButton("Create Staff Account")
        self.add_button.clicked.connect(self.create_staff)
        self.edit_button = QPushButton("Permissions and Status")
        self.edit_button.setObjectName("secondary")
        self.edit_button.clicked.connect(self.edit_staff)
        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.clicked.connect(self.refresh)
        toolbar.addWidget(self.add_button)
        toolbar.addWidget(self.edit_button)
        toolbar.addWidget(self.refresh_button)
        layout.addLayout(toolbar)
        self.table = DataTable(("Name", "Username", "Email", "Permissions", "Status"))
        layout.addWidget(self.table)
        self.refresh()

    def refresh(self):
        try:
            self._staff = self.state.api.list_staff()
            self.table.populate(
                [
                    (
                        account["administrator_name"],
                        account["username"],
                        account["email"],
                        ", ".join(account.get("permissions", [])),
                        "Active" if account["is_active"] else "Inactive",
                    )
                    for account in self._staff
                ]
            )
        except ApiError as error:
            QMessageBox.critical(self, "Staff Accounts", str(error))

    def create_staff(self):
        dialog = StaffAccountDialog(parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.state.api.create_staff(dialog.values())
            self.refresh()
        except ApiError as error:
            QMessageBox.critical(self, "Staff Accounts", str(error))

    def edit_staff(self):
        row = self.table.selected_row()
        if row < 0:
            QMessageBox.warning(self, "Staff Accounts", "Select a staff account.")
            return
        account = self._staff[row]
        dialog = StaffAccountDialog(account, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.state.api.update_staff(account["id"], dialog.values())
            self.refresh()
        except ApiError as error:
            QMessageBox.critical(self, "Staff Accounts", str(error))