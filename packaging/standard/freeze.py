"""Freeze only the viewer. Keep the scientific Python worker out of Qt's DLL search path."""
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
MAC = HERE.parent / "macos"
TOOLS = HERE.parents[1] / "tools"
NAME = "MRI Workbench Standard"

if __name__ == "__main__":
    subprocess.run([sys.executable, MAC / "stage.py", "staged", "--standard", sys.argv[1]], check=True)
    args = [sys.executable, "-m", "PyInstaller", "--windowed", "--onedir", "--name", NAME,
            "--hidden-import", "brain_regions.volume_regions", "--exclude-module", "tkinter",
            "--exclude-module", "pytest", "--exclude-module", "IPython"]
    if sys.platform == "darwin":
        args.extend(["--icon", HERE.parent / "assets/Workbench.icns",
                     "--osx-bundle-identifier", "local.tms.workbench.standard"])
    for path in ("staged", MAC, TOOLS, TOOLS / "charm_gui", TOOLS / "charm_batch"):
        args.extend(["--paths", path])
    for src, dst in (("mri_prototype/assets", "assets"), ("brain_regions/data", "brain_regions/data"),
                     ("e1_training/demo.py", "e1_training"), ("charm_batch/run_charm_batch.py", "charm_batch"),
                     ("charm_batch/*assignment*.csv", "charm_batch")):
        args.extend(["--add-data", f"{TOOLS / src}:{dst}"])
    subprocess.run(args + ["--add-data", "staged/standard.marker:.", "staged/launch.py"], check=True)
