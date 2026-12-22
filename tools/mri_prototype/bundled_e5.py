"""Resolve the standard installer relative to the executable, including after a move."""
from hashlib import file_digest
from pathlib import Path
import sys


FILES = {
    "dataset.json": "d2d630f371217ae91281ee0c8896cc3c41d39da044cde21f239ed5133019f52d",
    "plans.json": "2cb0970f3f3fd349437d62f68e171361b01ba792928fad9b3574405aac1d3973",
    "fold_1/checkpoint_final.pth": "99d9878cc5242efe23098fcdfb3a352ac2a94834642f5681145d7b7c2907483c",
}


def verify_model(folder):
    for name, digest in FILES.items():
        with (folder / name).open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"E5 integrity check failed for {name}. Reinstall MRI Workbench.")


def runtime(root):
    return root / "runtime" / ("python.exe" if sys.platform == "win32" else "bin/python3.11")


def standard_root():
    if not getattr(sys, "frozen", False) or not (Path(sys._MEIPASS) / "standard.marker").is_file():
        return None
    base = Path(sys.executable).resolve().parent
    return (base.parent / "Resources" if sys.platform == "darwin" else base) / "E5"


def with_standard_model(settings, root):
    if root is None:
        return settings
    data = dict(settings or {})
    models = dict(data.get("models", {}))
    models["E5"] = str(root / "model")
    data["models"] = models
    if data.get("experiment", "E5") == "E5":
        data.update(experiment="E5", python=str(runtime(root)), device="cpu", tta=False)
    return data
