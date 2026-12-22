"""Build from a local, verified model archive on a native Apple Silicon or x64 Windows host."""
import argparse
import hashlib
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile

from payload import HERE, prepare, runtime, verify_model
from freeze import NAME, MAC


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def check(app, version):
    mac = sys.platform == "darwin"
    root = (app / "Contents/Resources" if mac else app) / "E5"
    executable = app / ("Contents/MacOS/" + NAME if mac else NAME + ".exe")
    verify_model(root / "model")
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV")}
    env["WORKBENCH_EXPECTED_VERSION"] = version
    env["QT_QPA_PLATFORM"] = "offscreen"
    if mac:
        env["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin"
    else:
        env["PATH"] = os.environ["SystemRoot"] + r"\System32;" + os.environ["SystemRoot"]
    with tempfile.TemporaryDirectory() as tmp:
        run(runtime(root), "-I", "-B", root / "worker.py", "--check", cwd=tmp, env=env)
        run(executable, "--smoke-test", cwd=tmp, env=env, timeout=150)


def mac_image(app, version):
    plist = app / "Contents/Info.plist"
    for key in ("CFBundleShortVersionString", "CFBundleVersion"):
        run("plutil", "-replace", key, "-string", version, plist)
    run("codesign", "--force", "--sign", "-", app)
    run("swift", MAC / "Installer.swift", version, "standard")
    shutil.copy(HERE.parent / "assets/Workbench.icns", "Workbench.icns")
    image = Path(f"Workbench-E5-{version}-arm64.dmg")
    run(sys.executable, "-m", "dmgbuild", "-s", MAC / "layout.py", "-D", f"name={NAME}", NAME, image)
    run("hdiutil", "verify", image)
    with tempfile.TemporaryDirectory() as mount:
        run("hdiutil", "attach", "-readonly", "-nobrowse", "-mountpoint", mount, image)
        try:
            installed = Path(mount) / app.name
            run("codesign", "--verify", "--deep", "--strict", installed)
            check(installed, version)
        finally:
            run("hdiutil", "detach", mount)
    return image


def check_windows_restart(installer, installed):
    """Use only the disposable runner installation. Never close other Workbench processes."""
    with subprocess.Popen([sys.executable, "-c", "import time; time.sleep(2)"]) as previous:
        run(installer, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/NOCLOSEAPPLICATIONS",
            "/NOICONS", f"/DIR={installed}", f"/WORKBENCHPID={previous.pid}", timeout=420)
    env = dict(os.environ, WORKBENCH_TEST_EXE=str(installed / (NAME + ".exe")))
    run("powershell.exe", "-NoProfile", "-NonInteractive", "-Command", """
        $ErrorActionPreference = 'Stop'
        for ($i=0; $i -lt 30; $i++) {
            $apps = Get-Process -Name 'MRI Workbench Standard' -ErrorAction SilentlyContinue |
                Where-Object { $_.Path -eq $env:WORKBENCH_TEST_EXE }
            if ($apps) {
                Write-Host 'Updated Workbench restarted from the expected folder'
                $apps | Stop-Process -Force
                exit 0
            }
            Start-Sleep -Seconds 1
        }
        throw 'Installer did not relaunch Workbench'
    """, env=env, timeout=60)


def windows_installer(app, version):
    iscc = shutil.which("iscc") or Path(os.environ["ProgramFiles(x86)"]) / "Inno Setup 6/ISCC.exe"
    run(iscc, f"/DSourceDir={app}", f"/DVersion={version}", f"/O{Path.cwd()}", HERE / "standard.iss")
    installer = Path.cwd() / f"Workbench-E5-{version}-x64.exe"
    if os.environ.get("GITHUB_ACTIONS") != "true":
        # Do not install or uninstall over an operator's existing workstation.
        check(app, version)
        return installer
    with tempfile.TemporaryDirectory() as temp:
        installed = Path(temp) / NAME
        run(installer, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/NOICONS", f"/DIR={installed}")
        try:
            check(installed, version)
            check_windows_restart(installer, installed)
            check(installed, version)
        finally:
            run(installed / "unins000.exe", "/VERYSILENT", "/NORESTART")
    return installer


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("--version", default="0.2.3")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", args.version):
        parser.error("Expected a numeric version like 0.2.0")
    mac = sys.platform == "darwin"
    if (sys.platform, platform.machine().lower()) not in {("darwin", "arm64"), ("win32", "amd64")}:
        parser.error("Use Apple Silicon macOS or x64 Windows")
    archive = args.archive.resolve()
    output = HERE.parents[1] / "outputs/standard"
    output.mkdir(parents=True, exist_ok=True)
    os.chdir(tempfile.mkdtemp(dir=output))
    run(sys.executable, HERE / "freeze.py", args.version)
    app = Path.cwd() / "dist" / (NAME + ".app" if mac else NAME)
    prepare(archive, (app / "Contents/Resources" if mac else app) / "E5")
    artifact = (mac_image if mac else windows_installer)(app, args.version)
    with artifact.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    artifact.replace(output / artifact.name)
    (output / (artifact.name + ".sha256")).write_text(f"{digest}  {artifact.name}\n")
    print(output / artifact.name)
