import os
import unittest
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from gui.app_state import AppState


class CredentialStateTests(unittest.TestCase):
    def setUp(self):
        self.api = Mock()
        self.api.get.return_value = []
        self.state = AppState(
            username="Administrator",
            api_client=self.api,
            account={"role": "institution_admin"},
        )

    def test_load_credentials_uses_backend_path(self):
        self.api.list_credentials.return_value = []
        self.state.load_credentials()
        self.api.list_credentials.assert_called_once_with(student_id=None)

    def test_student_credentials_use_student_scope(self):
        state = AppState(
            username="Test Student",
            api_client=self.api,
            account={"role": "student", "student_id": 7},
        )
        state.load_student_credentials()
        self.api.student_credentials.assert_called_once_with()

    def test_create_update_and_delete_credentials(self):
        self.state.create_credential({"reference_number": "CERT-001"})
        self.api.create_credential.assert_called_once_with(
            {"reference_number": "CERT-001"}
        )

        self.state.update_credential(3, {"title": "Updated"})
        self.api.update_credential.assert_called_once_with(3, {"title": "Updated"})

        self.state.delete_credential(3)
        self.api.delete_credential.assert_called_once_with(3)


if __name__ == "__main__":
    unittest.main()