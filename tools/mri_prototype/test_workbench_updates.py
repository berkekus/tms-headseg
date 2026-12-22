import json
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from PySide6.QtCore import QSettings, QUrl
from PySide6.QtNetwork import QNetworkReply
from PySide6.QtWidgets import QApplication, QMenu, QWidget

import workbench_updates as updates


def release(version="0.10.0"):
    tag = "workbench-standard-v" + version
    assets = []
    for suffix in ("arm64.dmg", "x64.exe"):
        name = f"Workbench-E5-{version}-{suffix}"
        assets.append(dict(name=name, size=123, state="uploaded",
                           browser_download_url=f"{updates.RELEASES}/download/{tag}/{name}"))
    return dict(tag_name=tag, assets=assets, draft=False, prerelease=False)


class Releases(unittest.TestCase):
    def test_platform_and_numeric_version(self):
        for platform, suffix in (("darwin", "arm64.dmg"), ("win32", "x64.exe")):
            version, url, notes = updates.available_release(release(), "0.9.5", platform)
            self.assertEqual(version, "0.10.0")
            self.assertTrue(url.endswith(suffix))
            self.assertTrue(notes.endswith("/tag/workbench-standard-v0.10.0"))
            for current in ("0.10.0", "0.11.0", "1.0.0"):
                self.assertIsNone(updates.available_release(release(), current, platform))

    def test_incomplete_or_foreign_assets(self):
        for change in (dict(size=0), dict(state="starter"), dict(browser_download_url="https://example.org")):
            data = release()
            data["assets"][1].update(change)
            self.assertIsNone(updates.available_release(data, "0.2.0", "win32"))

    def test_previews_and_unrelated_tags(self):
        for change in (dict(draft=True), dict(prerelease=True), dict(tag_name="v3.0.0")):
            with self.assertRaises(ValueError):
                updates.available_release(release() | change, "0.2.0", "darwin")


class UpdateNotifications(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.settings = QSettings(str(Path(tmp.name) / "test.ini"), QSettings.Format.IniFormat)
        self.settings.setValue("updates/automatic", False)
        self.window = QWidget()
        self.addCleanup(self.window.deleteLater)
        self.button = updates.UpdateButton(self.window, QMenu(self.window), "0.2.1", self.settings)
        self.button.message = Mock()
        self.button.network.get = Mock(return_value=Mock())

    def deliver(self, data, manual=False):
        self.button.check(manual)
        reply = self.button.reply
        reply.error.return_value = QNetworkReply.NetworkError.NoError
        reply.attribute.return_value = 200
        reply.bytesAvailable.return_value = 123
        reply.readAll.return_value = json.dumps(data).encode()
        with patch.object(updates.sys, "platform", "win32"):
            self.button.finished(reply)

    @patch.object(updates.QTimer, "singleShot")
    def test_manual_opt_out_and_dismissal(self, _):
        self.button.check()
        self.button.network.get.assert_not_called()
        self.deliver(release(), manual=True)
        request = self.button.network.get.call_args.args[0]
        self.assertEqual(request.url(), QUrl(updates.API))
        self.assertFalse(self.button.isHidden())
        with patch.object(updates.QDesktopServices, "openUrl") as browser:
            self.button.options.actions()[0].trigger()
            browser.assert_called_once_with(QUrl(release()["assets"][1]["browser_download_url"]))
        self.button.options.actions()[-1].trigger()
        self.assertTrue(self.button.isHidden())
        self.button.automatic.setChecked(True)
        self.assertTrue(self.button.timer.isActive())
        self.deliver(release())
        self.assertTrue(self.button.isHidden())
        self.deliver(release("0.11.0"))
        self.assertFalse(self.button.isHidden())
        self.button.automatic.setChecked(False)
        self.assertFalse(self.button.timer.isActive())

    @patch.object(updates.QTimer, "singleShot")
    def test_quiet_failure_and_manual_feedback(self, _):
        self.button.automatic.setChecked(True)
        self.deliver({})
        self.button.message.assert_not_called()
        self.deliver(release("0.2.1"), manual=True)
        self.button.message.assert_called_once()
        self.assertTrue(self.button.manual.isEnabled())
