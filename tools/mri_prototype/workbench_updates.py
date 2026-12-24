"""Standard update checks and user-approved installation."""
import json
import re
import sys

from localization import localize, set_ui

from PySide6.QtCore import QSettings, QSize, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import QMenu, QMessageBox, QPushButton

from visual_theme import ASSETS
from update_installer import InstallerDownload, signed_installer

# The Standard staging step substitutes the installer version here.
INSTALLED_VERSION = None
REPO = "berkekus/tms-headseg"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES = f"https://github.com/{REPO}/releases"
SUFFIXES = {"darwin": "arm64.dmg", "win32": "x64.exe"}
MAX_BYTES = 512 * 1024


def available_release(data, installed, platform):
    """Return a newer, published release only when its native installer is ready."""
    if not isinstance(data, dict) or data.get("draft") is not False or data.get("prerelease") is not False:
        raise ValueError("Expected a published release")
    tag = data.get("tag_name")
    match = re.fullmatch(r"workbench-standard-v([0-9]+\.[0-9]+\.[0-9]+)", tag or "")
    if not match or platform not in SUFFIXES:
        raise ValueError("Unrecognized release")
    version = match[1]
    if tuple(map(int, version.split("."))) <= tuple(map(int, installed.split("."))):
        return None
    name = f"Workbench-E5-{version}-{SUFFIXES[platform]}"
    url = f"{RELEASES}/download/{tag}/{name}"
    for asset in data["assets"]:
        if (isinstance(asset, dict) and asset.get("name") == name and asset.get("state") == "uploaded"
                and asset.get("browser_download_url") == url and int(asset.get("size", 0)) > 0):
            return version, url, f"{RELEASES}/tag/{tag}"
    return None


class UpdateButton(QPushButton):
    def __init__(self, parent, settings_menu, installed, settings=None):
        super().__init__("Update available", parent)
        self.setObjectName("primary")
        self.setIcon(QIcon(str(ASSETS / "download.svg")))
        self.setIconSize(QSize(16, 16))
        self.hide()
        self.installed = installed
        self.settings = settings if settings is not None else QSettings()
        self.network = QNetworkAccessManager(self)
        self.network.finished.connect(self.finished)
        self.reply = None
        self.dismissed = None
        self.transfer = None
        self.install_requested = False
        self.options = QMenu(self)
        self.setMenu(self.options)
        self.manual = settings_menu.addAction("Check for updates…", self.check_manual)
        self.automatic = settings_menu.addAction("Automatically check for updates")
        self.automatic.setCheckable(True)
        self.automatic.setChecked(self.settings.value("updates/automatic", True, type=bool))
        self.automatic.toggled.connect(self.toggle)
        settings_menu.addSeparator()
        self.timer = QTimer(self)
        self.timer.setInterval(6 * 60 * 60 * 1000)
        self.timer.timeout.connect(self.check)
        if self.automatic.isChecked():
            self.timer.start()
            QTimer.singleShot(3000, self, self.check)

    def toggle(self, enabled):
        self.settings.setValue("updates/automatic", enabled)
        if enabled:
            self.timer.start()
            self.check()
        else:
            self.timer.stop()
            if self.reply and not self.interactive:
                self.reply.abort()

    def check_manual(self):
        self.check(True)

    def check(self, interactive=False):
        if self.transfer or self.reply or not (interactive or self.automatic.isChecked()):
            return
        self.interactive = interactive
        self.manual.setEnabled(False)
        request = QNetworkRequest(QUrl(API))
        request.setRawHeader(b"User-Agent", b"MRI-Workbench")
        request.setRawHeader(b"Accept", b"application/vnd.github+json")
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                             QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        request.setTransferTimeout(8000)
        reply = self.reply = self.network.get(request)
        reply.setReadBufferSize(MAX_BYTES + 1)
        reply.readyRead.connect(self.check_size)
        QTimer.singleShot(12000, reply, reply.abort)

    def check_size(self):
        if self.reply and self.reply.bytesAvailable() > MAX_BYTES:
            self.reply.abort()

    def finished(self, reply):
        self.reply = None
        self.manual.setEnabled(True)
        reply.deleteLater()
        try:
            if (reply.error() != QNetworkReply.NetworkError.NoError
                    or reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute) != 200
                    or reply.bytesAvailable() > MAX_BYTES):
                raise ValueError("Release check failed")
            data = json.loads(bytes(reply.readAll()))
            release = available_release(data, self.installed, sys.platform)
            installer = signed_installer(data, release[1]) if release else None
        except (KeyError, TypeError, ValueError, OverflowError, RecursionError, StopIteration):
            if self.interactive:
                self.message("Could not check for updates. Try again later.")
            return
        if not release:
            self.hide()
            if self.interactive:
                self.message(f"You have v{self.installed}. No newer installer is available for this computer.")
            return
        version, download, notes = release
        if self.interactive:
            self.dismissed = None
        if version == self.dismissed:
            return
        self.release = release
        self.installer = installer
        self.offer()

    def offer(self):
        version, download, notes = self.release
        set_ui(self, "Update available")
        set_ui(self, f"Update MRI Workbench from v{self.installed} to v{version}", "toolTip")
        self.options.clear()
        if self.installer:
            self.options.addAction(f"Download v{version} in Workbench", self.start_download)
        else:
            self.options.addAction(f"Download v{version} in browser", lambda: self.open_link(download))
        self.options.addAction("Release notes", lambda: self.open_link(notes))
        self.options.addSeparator()
        self.options.addAction("Remind me later", lambda: self.dismiss(version))
        localize(self.options)
        self.manual.setEnabled(True)
        self.show()

    def start_download(self):
        try:
            transfer = InstallerDownload(self, self.installer)
        except OSError:
            self.message("Could not create a temporary download. Check available storage.")
            return
        self.transfer = transfer
        self.manual.setEnabled(False)
        self.options.clear()
        self.options.addAction("Cancel download", lambda: transfer.cancel())
        localize(self.options)
        set_ui(self, "Downloading 0%")
        set_ui(self, "Downloading the update. Click to cancel.", "toolTip")
        transfer.progress.connect(self.progress)
        transfer.failed.connect(self.failed)
        transfer.ready.connect(self.ready)
        transfer.start()

    def progress(self, percent):
        set_ui(self, f"Downloading {percent}%")

    def failed(self, reason):
        self.transfer.deleteLater()
        self.transfer = None
        self.offer()
        if reason:
            self.message(reason)

    def ready(self):
        set_ui(self, "Restart to update")
        set_ui(self, f"v{self.release[0]} is verified and ready to install.", "toolTip")
        self.options.clear()
        self.options.addAction("Install and restart", self.restart)
        self.options.addAction("Release notes", lambda: self.open_link(self.release[2]))
        self.options.addAction("Discard download", lambda: self.transfer.cancel())
        localize(self.options)

    def restart(self):
        window = self.window()
        if window.busy:
            self.message("Finish the current study operation before restarting.")
            return
        self.install_requested = True
        if not window.close():
            self.install_requested = False

    def before_close(self):
        if self.install_requested:
            try:
                self.transfer.launch(self.release[0])
            except (OSError, ValueError) as error:
                self.message(f"Could not start the update. {error}")
                return False
        elif self.transfer:
            self.transfer.cancel()
        return True

    def open_link(self, url):
        if not QDesktopServices.openUrl(QUrl(url)):
            self.message("Could not open the browser. Visit the MRI Workbench GitHub releases page.")

    def dismiss(self, version):
        self.dismissed = version
        self.hide()

    def message(self, text):
        box = QMessageBox(QMessageBox.Icon.Information, "MRI Workbench updates", text, parent=self.window())
        box.finished.connect(box.deleteLater)
        localize(box)
        box.open()
