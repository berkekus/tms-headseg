"""Prepare a relocatable CPU worker and the three reviewed E5 assets."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1] / "tools"
sys.path.insert(0, str(TOOLS / "mri_prototype"))
from bundled_e5 import FILES, runtime, verify_model


def model_archive(source, destination):
    verify_model(source)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(destination, "x") as archive:
        for name in FILES:
            archive.write(source / name, name)


def stage_model(archive, model):
    with ZipFile(archive) as source:
        if sorted(source.namelist()) != sorted(FILES):
            raise ValueError("Unexpected E5 asset list")
        for name in FILES:
            if source.getinfo(name).file_size > 260_000_000:
                raise ValueError("Oversized E5 asset")
            source.extract(name, model)
    verify_model(model)


def prepare(archive, target):
    target.mkdir(parents=True)
    stage_model(archive, target / "model")
    for src in (HERE / "worker.py", TOOLS / "mri_prototype/bundled_e5.py"):
        shutil.copy(src, target)
    modules = {
        "headmodel": ("__init__.py", "model_io.py", "export.py", "images.py", "labels.py",
                      "reversible.py", "frames.py", "surfaces.py"),
        "nnunet_prep": ("head_crop.py",),
        "e1_training": ("demo.py", "surface_view.py", "surface_controls.js"),
    }
    for module, names in modules.items():
        dst = target / "tools" / module
        dst.mkdir(parents=True)
        for name in names:
            shutil.copy(TOOLS / module / name, dst)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["uv", "python", "install", "3.11.15", "--install-dir", tmp, "--no-bin"], check=True)
        folder, = Path(tmp).glob("cpython-3.11.15-*")
        shutil.copytree(folder, target / "runtime", symlinks=True)
    site = "Lib/site-packages" if sys.platform == "win32" else "lib/python3.11/site-packages"
    subprocess.run(["uv", "pip", "install", "--python", runtime(target), "--link-mode", "copy",
                    "--target", target / "runtime" / site, "-r", HERE / "requirements.txt"], check=True)
    subprocess.run([runtime(target), "-I", "-B", target / "worker.py", "--check"], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--archive", action="store_true")
    args = parser.parse_args()
    if args.archive:
        model_archive(args.source, args.destination)
    else:
        prepare(args.source, args.destination)
