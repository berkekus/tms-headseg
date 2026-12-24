"""Rebuild the E5 input from the verified Standard macOS installer."""
from hashlib import file_digest
from pathlib import Path
import subprocess
import sys
import tempfile

from payload import FILES, model_archive

IMAGE = "Workbench-E5-0.2.0-arm64.dmg"
DIGEST = "62881f7fb7a4b98fc8ed2c9fb66afa700af13d53fb053d3f7d9da827a820eaf9"
MODEL = "MRI Workbench Standard/MRI Workbench Standard.app/Contents/Resources/E5/model"


def extract(image, destination):
    with image.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != DIGEST:
            raise ValueError("Unexpected Standard DMG digest")
    with tempfile.TemporaryDirectory() as temp:
        if sys.platform == "darwin":
            subprocess.run(["hdiutil", "attach", "-readonly", "-nobrowse", "-mountpoint", temp, image], check=True)
            try:
                model_archive(Path(temp) / MODEL.split("/", 1)[1], destination)
            finally:
                subprocess.run(["hdiutil", "detach", temp], check=True)
            return
        subprocess.run(["7z", "x", str(image), f"-o{temp}", *[f"{MODEL}/{name}" for name in FILES]], check=True)
        model_archive(Path(temp) / MODEL, destination)


if __name__ == "__main__":
    extract(Path(sys.argv[1]) / IMAGE, Path(sys.argv[2]))
