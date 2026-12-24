import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
import sys
from unittest.mock import Mock, patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from PySide6.QtCore import QSettings, QUrl
from PySide6.QtNetwork import QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import QApplication, QMenu, QWidget

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "charm_gui"))
from update_installer import Installer, InstallerDownload, signed_installer
from workbench_updates import UpdateButton, RELEASES


NAME = "Workbench-E5-0.3.0-x64.exe"
URL = RELEASES + "/download/workbench-standard-v0.3.0/" + NAME
DIGEST = sha256(b"installer").hexdigest()


class InstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = QWidget()
        self.addCleanup(self.window.deleteLater)
        self.installer = Installer(URL, 9, DIGEST)

    def test_publisher_binds_filename_and_digest(self):
        key = Ed25519PrivateKey.generate()
        signature = b64encode(key.sign(f"{NAME} {DIGEST}".encode())).decode()
        asset = dict(name=NAME, size=9, digest="sha256:" + DIGEST, state="uploaded", browser_download_url=URL)
        data = dict(body=f"<!-- workbench-signature {NAME} {signature} -->", assets=[asset])
        with tempfile.TemporaryDirectory() as tmp, patch("update_installer.ASSETS", Path(tmp)):
            (Path(tmp) / "update-key.pub").write_bytes(b64encode(key.public_key().public_bytes_raw()))
            self.assertEqual(signed_installer(data, URL), self.installer)
            self.assertIsNone(signed_installer(dict(data, body=""), URL))
            asset["digest"] = "sha256:" + "1" * 64
            self.assertIsNone(signed_installer(data, URL))
            asset["digest"] = "sha256:" + DIGEST
            (Path(tmp) / "update-key.pub").write_bytes(b64encode(Ed25519PrivateKey.generate().public_key().public_bytes_raw()))
            self.assertIsNone(signed_installer(data, URL))

    def transfer(self, content):
        transfer = InstallerDownload(self.window, self.installer)
        self.addCleanup(transfer.folder.remove)
        reply = transfer.reply = Mock()
        reply.readAll.side_effect = [content, b""]
        reply.attribute.return_value = 200
        reply.error.return_value = QNetworkReply.NetworkError.NoError
        return transfer

    def test_verified_download_and_progress(self):
        transfer = self.transfer(b"installer")
        progress = []
        transfer.progress.connect(progress.append)
        transfer.read_chunk()
        transfer.finish()
        self.assertEqual(progress, [99])
        self.assertTrue(transfer.verified)
        self.assertEqual(transfer.path.read_bytes(), b"installer")

    def test_bad_files_cancel_and_network_errors(self):
        for content in (b"", b"abc", b"bogusdata", b"too many bytes"):
            transfer = self.transfer(content)
            transfer.finish()
            self.assertFalse(transfer.verified)
            self.assertFalse(transfer.path.exists())
        transfer = self.transfer(b"installer")
        transfer.reply.error.return_value = QNetworkReply.NetworkError.TimeoutError
        transfer.finish()
        self.assertFalse(transfer.path.exists())
        transfer = self.transfer(b"installer")
        transfer.cancel()
        transfer.finish()
        self.assertFalse(transfer.verified)
        self.assertFalse(transfer.path.exists())

    def test_redirects(self):
        transfer = InstallerDownload(self.window, self.installer)
        self.addCleanup(transfer.folder.remove)
        # Use the real PySide signal. A Mock also accepts an invalid direct call.
        reply = transfer.reply = transfer.manager.get(QNetworkRequest(QUrl("data:,test")))
        allowed = Mock()
        reply.redirectAllowed.connect(allowed)
        transfer.redirect(QUrl("https://release-assets.githubusercontent.com/value"))
        allowed.assert_called_once_with()
        transfer.redirect(QUrl("https://github.com.example.org/file"))
        self.assertIsNone(transfer.reply)
        self.assertFalse(transfer.path.exists())

    def test_busy_and_cancelled_close_never_launch(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings = QSettings(tmp + "/settings.ini", QSettings.Format.IniFormat)
            settings.setValue("updates/automatic", False)
            button = UpdateButton(self.window, QMenu(self.window), "0.2.2", settings)
            button.message = Mock()
            button.transfer = Mock()
            self.window.busy = True
            self.window.close = Mock(return_value=False)
            button.restart()
            self.window.close.assert_not_called()
            self.window.busy = False
            button.restart()
            self.assertFalse(button.install_requested)
            button.transfer.launch.assert_not_called()
            button.release = ("0.3.0", URL, "")
            button.install_requested = True
            button.transfer.launch.side_effect = OSError("Cannot start")
            self.assertFalse(button.before_close())
            button.transfer.launch.side_effect = None
            self.assertTrue(button.before_close())

    def test_platform_commands_are_detached_from_study_data(self):
        with (patch("update_installer.sys.frozen", True, create=True),
              patch("update_installer.subprocess.Popen") as launch,
              patch("installation.external_runtime"), patch("installation.external_environment", return_value={})):
            for platform in ("win32", "darwin"):
                transfer = self.transfer(b"installer")
                transfer.finish()
                path = transfer.path.parent / "MRI Workbench Standard.app/Contents/MacOS/MRI Workbench Standard"
                with patch("update_installer.sys.platform", platform), patch("update_installer.sys.executable", str(path)):
                    transfer.launch("0.3.0")
                command = launch.call_args.args[0]
                self.assertIn(str(transfer.path), command)
                if platform == "win32":
                    self.assertIn("/NORESTART", command)
                    self.assertIn("/SILENT", command)
                else:
                    self.assertEqual(command[0], "/bin/sh")
                    self.assertIn(DIGEST, command)
