from PyQt6.QtWidgets import (
    QComboBox,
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

CREDENTIAL_TYPES = ("Certificate", "Transcript", "Diploma", "Other")
STATUS_CHOICES = ("Issued", "Revoked")


class CredentialDialog(QDialog):
    def __init__(self, students, credential=None, parent=None):
        super().__init__(parent)
        self.students = students
        self.credential = credential
        self.setWindowTitle(
            "Add Credential" if credential is None else "Edit Credential"
        )
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.student = QComboBox()
        for student in students:
            label = f'{student["student_id"]} - {student["name"]}'
            self.student.addItem(label, student["id"])
        if credential is not None:
            index = self.student.findData(credential["student_id"])
            if index >= 0:
                self.student.setCurrentIndex(index)
        form.addRow("Student", self.student)

        self.credential_type = QComboBox()
        self.credential_type.addItems(CREDENTIAL_TYPES)
        form.addRow("Type", self.credential_type)

        self.title = QLineEdit()
        form.addRow("Title", self.title)

        self.reference_number = QLineEdit()
        form.addRow("Reference number", self.reference_number)

        self.issue_date = QLineEdit()
        self.issue_date.setPlaceholderText("YYYY-MM-DD")
        form.addRow("Issue date", self.issue_date)

        self.status = QComboBox()
        self.status.addItems(STATUS_CHOICES)
        form.addRow("Status", self.status)

        self.notes = QLineEdit()
        form.addRow("Notes", self.notes)

        if credential is not None:
            self.credential_type.setCurrentText(credential["credential_type"])
            self.title.setText(credential["title"])
            self.reference_number.setText(credential["reference_number"])
            self.issue_date.setText(credential.get("issue_date") or "")
            self.status.setCurrentText(credential["status"])
            self.notes.setText(credential.get("notes") or "")

        layout.addLayout(form)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self):
        issue_date = self.issue_date.text().strip()
        return {
            "student_id": self.student.currentData(),
            "credential_type": self.credential_type.currentText(),
            "title": self.title.text().strip(),
            "reference_number": self.reference_number.text().strip(),
            "issue_date": issue_date or None,
            "status": self.status.currentText(),
            "notes": self.notes.text().strip() or None,
        }


class CredentialsPage(QWidget):
    def __init__(self, state):
        super().__init__()
        self.state = state
        self._credentials = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 24)

        toolbar = QVBoxLayout()
        self.add_button = QPushButton("Add Credential")
        self.add_button.clicked.connect(self.add_credential)
        self.edit_button = QPushButton("Edit")
        self.edit_button.setObjectName("secondary")
        self.edit_button.clicked.connect(self.edit_credential)
        self.delete_button = QPushButton("Delete")
        self.delete_button.setObjectName("secondary")
        self.delete_button.clicked.connect(self.delete_credential)
        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.clicked.connect(self.refresh)
        for button in (
            self.add_button,
            self.edit_button,
            self.delete_button,
            self.refresh_button,
        ):
            toolbar.addWidget(button)
        layout.addLayout(toolbar)

        self.table = DataTable(
            ("Student ID", "Type", "Title", "Reference", "Issue Date", "Status")
        )
        layout.addWidget(self.table)

        if not state.is_admin:
            self.add_button.setEnabled(False)
            self.edit_button.setEnabled(False)
            self.delete_button.setEnabled(False)

        self.refresh()

    def refresh(self):
        try:
            self._credentials = self.state.load_credentials()
            self.table.populate(
                [
                    (
                        item["student_id"],
                        item["credential_type"],
                        item["title"],
                        item["reference_number"],
                        item.get("issue_date") or "",
                        item["status"],
                    )
                    for item in self._credentials
                ]
            )
        except ApiError as error:
            QMessageBox.critical(self, "Credentials", str(error))

    def _selected_credential(self):
        row = self.table.selected_row()
        if row < 0:
            QMessageBox.warning(self, "Credentials", "Select a credential.")
            return None
        return self._credentials[row]

    def add_credential(self):
        try:
            students = self.state.load_students()
        except ApiError as error:
            QMessageBox.critical(self, "Credentials", str(error))
            return
        if not students:
            QMessageBox.warning(
                self, "Credentials", "Register a student before adding credentials."
            )
            return
        dialog = CredentialDialog(students, parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.state.create_credential(dialog.values())
            self.refresh()
        except ApiError as error:
            QMessageBox.critical(self, "Credentials", str(error))

    def edit_credential(self):
        credential = self._selected_credential()
        if credential is None:
            return
        try:
            students = self.state.load_students()
        except ApiError as error:
            QMessageBox.critical(self, "Credentials", str(error))
            return
        dialog = CredentialDialog(students, credential, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.state.update_credential(
                credential["credential_id"], dialog.values()
            )
            self.refresh()
        except ApiError as error:
            QMessageBox.critical(self, "Credentials", str(error))

    def delete_credential(self):
        credential = self._selected_credential()
        if credential is None:
            return
        confirm = QMessageBox.question(
            self,
            "Credentials",
            f'Delete credential "{credential["reference_number"]}"?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        try:
            self.state.delete_credential(credential["credential_id"])
            self.refresh()
        except ApiError as error:
            QMessageBox.critical(self, "Credentials", str(error))