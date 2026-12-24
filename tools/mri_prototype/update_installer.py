"""Verify publisher-approved releases and hand them to the platform after a clean close."""
from base64 import b64decode
from dataclasses import dataclass
from hashlib import file_digest, sha256
import os
from pathlib import Path
import re
import subprocess
import sys

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from PySide6.QtCore import QObject, QTemporaryDir, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from visual_theme import ASSETS


@dataclass(frozen=True)
class Installer:
    url: str
    size: int
    digest: str

    @property
    def name(self):
        return self.url.rsplit("/", 1)[-1]


def signed_installer(data, url):
    """url is the canonical version/platform URL from available_release."""
    name = url.rsplit("/", 1)[-1]
    asset = next(a for a in data["assets"] if isinstance(a, dict) and a.get("browser_download_url") == url
                 and a.get("name") == name and a.get("state") == "uploaded")
    digest = re.fullmatch(r"sha256:([0-9a-f]{64})", asset.get("digest") or "")
    signature = re.search(r"<!-- workbench-signature " + re.escape(name) + r" ([A-Za-z0-9+/]{86}==) -->",
                          data.get("body") or "")
    if not digest or not signature or not 0 < asset["size"] <= 2**31:
        return None
    try:
        public = b64decode((ASSETS / "update-key.pub").read_text().strip(), validate=True)
        key = Ed25519PublicKey.from_public_bytes(public)
        key.verify(b64decode(signature[1], validate=True), f"{name} {digest[1]}".encode("ascii"))
    except (InvalidSignature, OSError, ValueError):
        return None
    return Installer(url, asset["size"], digest[1])


class InstallerDownload(QObject):
    progress = Signal(int)
    ready = Signal()
    failed = Signal(str)

    def __init__(self, parent, installer):
        super().__init__(parent)
        self.installer = installer
        self.manager = QNetworkAccessManager(self)
        self.folder = QTemporaryDir()
        if not self.folder.isValid():
            raise OSError("No temporary directory")
        self.path = Path(self.folder.path()) / installer.name
        self.file = self.path.open("xb")
        self.hash = sha256()
        self.received = 0
        self.verified = False
        self.reply = None
        self.percent = -1

    def start(self):
        request = QNetworkRequest(QUrl(self.installer.url))
        request.setRawHeader(b"User-Agent", b"MRI-Workbench")
        request.setRawHeader(b"Accept-Encoding", b"identity")
        request.setTransferTimeout(60000)
        request.setMaximumRedirectsAllowed(4)
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                             QNetworkRequest.RedirectPolicy.UserVerifiedRedirectPolicy)
        self.reply = self.manager.get(request)
        self.reply.setReadBufferSize(1024 * 1024)
        self.reply.redirected.connect(self.redirect)
        self.reply.readyRead.connect(self.read_chunk)
        self.reply.finished.connect(self.finish)

    def redirect(self, url):
        if (url.scheme() == "https" and url.host() in {"github.com", "release-assets.githubusercontent.com",
                "objects.githubusercontent.com"} and not url.userInfo() and url.port(443) == 443):
            self.reply.redirectAllowed.emit()
        else:
            self.cancel("Unexpected download location.")

    def read_chunk(self):
        if not self.reply or self.reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute) != 200:
            return
        chunk = bytes(self.reply.readAll())
        self.received += len(chunk)
        if self.received > self.installer.size:
            self.cancel("Unexpected download size.")
            return
        try:
            self.file.write(chunk)
        except OSError:
            self.cancel("Could not save the update. Check available disk space.")
            return
        self.hash.update(chunk)
        percent = min(99, self.received * 100 // self.installer.size)
        if percent != self.percent:
            self.percent = percent
            self.progress.emit(percent)

    def finish(self):
        if not self.reply:
            return
        if (self.reply.error() != QNetworkReply.NetworkError.NoError
                or self.reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute) != 200):
            self.cancel("Download interrupted. Check your connection and try again.")
            return
        self.read_chunk()
        if not self.reply:
            return
        try:
            self.file.close()
        except OSError:
            self.cancel("Could not save the update.")
            return
        if self.received != self.installer.size or self.hash.hexdigest() != self.installer.digest:
            self.cancel("Update verification failed. The installer was discarded.")
            return
        self.verified = True
        self.ready.emit()

    def cancel(self, reason=""):
        reply, self.reply = self.reply, None
        if reply and reply.isRunning():
            reply.abort()
        self.verified = False
        try:
            self.file.close()
        except OSError:
            pass
        self.folder.remove()
        self.failed.emit(reason)

    def launch(self, version):
        from installation import external_environment, external_runtime
        if not self.verified or not getattr(sys, "frozen", False):
            raise ValueError("Restart from the installed MRI Workbench Standard application.")
        executable = Path(sys.executable).resolve()
        if sys.platform == "darwin":
            app = executable.parents[2]
            if (app.name != "MRI Workbench Standard.app" or not os.access(app.parent, os.W_OK)
                    or str(app).startswith("/Volumes/") or "AppTranslocation" in app.parts):
                raise ValueError("Move MRI Workbench Standard to a writable Applications folder first.")
            command = ["/bin/sh", str(ASSETS / "install-update.sh"), str(os.getpid()), str(app),
                       str(self.path), version, self.installer.digest]
        elif sys.platform == "win32":
            # The user may have left the verified download waiting for hours.
            with self.path.open("rb") as stream:
                if file_digest(stream, "sha256").hexdigest() != self.installer.digest:
                    raise ValueError("The downloaded installer has changed. Discard it and try again.")
            command = [str(self.path), "/SILENT", "/NORESTART", "/NOCLOSEAPPLICATIONS",
                       f"/DIR={executable.parent}", f"/WORKBENCHPID={os.getpid()}"]
        else:
            raise ValueError("Unsupported platform.")
        with external_runtime():
            subprocess.Popen(command, cwd=self.folder.path(), env=external_environment(),
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=sys.platform == "darwin")
        self.folder.setAutoRemove(False)
