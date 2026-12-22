"""Disposable profiles and an in-memory credential store, never real user accounts."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QMessageBox

import remembered_session as session
from prototype import WorkspaceSession
from workspace_store import WorkspaceStore


class Vault:
    def __init__(self):
        self.items = {}

    def get_password(self, name, key):
        return self.items.get((name, key))

    def set_password(self, name, key, value):
        self.items[name, key] = value

    def delete_password(self, name, key):
        self.items.pop((name, key), None)


class RememberedSessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = WorkspaceStore(Path(tmp.name))
        self.password = "temporary test password"
        self.user = self.store.create_account("operator", self.password, "technical")
        self.vault = Vault()
        backend = patch.object(session, "native_vault", return_value=self.vault)
        self.backend = backend.start()
        self.addCleanup(backend.stop)
        self.addCleanup(self.app.setQuitOnLastWindowClosed, self.app.quitOnLastWindowClosed())

    def test_password_not_stored_and_expiry_is_fixed(self):
        with patch.object(session.time, "time", return_value=1000):
            session.remember(self.store, self.user)
        value, = self.vault.items.values()
        self.assertNotEqual(value, self.password)
        self.assertNotIn(value.encode(), self.store.path.read_bytes())
        reopened = WorkspaceStore(self.store.directory)
        with patch.object(session.time, "time", return_value=1000 + 7 * 86400 - 1):
            self.assertEqual(session.restore(reopened), self.user)
        with patch.object(session.time, "time", return_value=1000 + 7 * 86400):
            self.assertIsNone(session.restore(reopened))
        self.assertFalse(self.vault.items)

    def test_account_changes_revoke_session(self):
        for column, new in (("role", "physician"), ("password_hash", b"changed")):
            session.remember(self.store, self.user)
            with self.store.connection() as db:
                original = db.execute(f"SELECT {column} FROM accounts").fetchone()[0]
                db.execute(f"UPDATE accounts SET {column}=?", (new,))
            self.assertIsNone(session.restore(self.store))
            with self.store.connection() as db:
                db.execute(f"UPDATE accounts SET {column}=?", (original,))
            self.assertIsNone(session.restore(self.store))

    def test_locked_vault_cannot_restore_or_prevent_revocation(self):
        session.remember(self.store, self.user)
        with patch.object(session, "native_vault", side_effect=OSError("locked")):
            self.assertIsNone(session.restore(self.store))
            session.forget(self.store)
        self.assertIsNone(session.restore(self.store))

    def test_default_sign_in_does_not_use_vault(self):
        controller = WorkspaceSession(self.app, self.store)
        controller.open_sign_in("technical")
        dialog = controller.dialog
        self.assertFalse(dialog.remember.isChecked())
        dialog.remember.setChecked(True)
        dialog.choose_role("physician")
        self.assertFalse(dialog.remember.isChecked())
        dialog.choose_role("technical")
        dialog.username.setText(self.user.username)
        dialog.password.setText(self.password)
        with patch.object(controller, "open_workspace") as opened:
            dialog.submit.click()
            opened.assert_called_once()
        self.assertIsNone(session.restore(self.store))
        self.backend.assert_not_called()

    def test_close_reopen_and_explicit_sign_out(self):
        controller = WorkspaceSession(self.app, self.store)
        controller.open_sign_in("technical")
        dialog = controller.dialog
        dialog.remember.setChecked(True)
        dialog.username.setText(self.user.username)
        dialog.password.setText(self.password)
        dialog.submit.click()
        self.assertEqual(controller.window.account, self.user)
        controller.window.session_closed.disconnect(controller.finish_workspace)
        controller.window.close()
        self.app.processEvents()
        reopened = WorkspaceSession(self.app, WorkspaceStore(self.store.directory))
        reopened.start()
        self.assertIsNone(reopened.dialog)
        self.assertEqual(reopened.window.account, self.user)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
            reopened.window.switch_account("signin")
        self.assertEqual(session.restore(self.store), self.user)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            reopened.window.switch_account("signin")
        self.app.processEvents()
        self.assertIsNone(session.restore(self.store))
        self.assertFalse(reopened.dialog.remember.isChecked())
        reopened.dialog.finished.disconnect(reopened.finish_sign_in)
        reopened.dialog.close()

    def test_technical_launch_does_not_elevate_physician(self):
        user = self.store.create_account("doctor", self.password, "physician")
        session.remember(self.store, user)
        controller = WorkspaceSession(self.app, self.store, ["--batch"])
        with patch.object(controller, "open_sign_in") as prompt:
            controller.start()
            prompt.assert_called_once_with("technical", animate=True)
        self.assertIsNone(controller.window)
