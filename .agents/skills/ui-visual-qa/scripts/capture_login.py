"""Render Workbench login states in a fresh offscreen Qt process."""

import argparse
import json
import os
from pathlib import Path
import platform
import sys
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--width", type=int, default=980)
    parser.add_argument("--height", type=int, default=640)
    parser.add_argument("--scale", type=float, default=1.0)
    args = parser.parse_args()
    if not (1 <= args.width <= 4096 and 1 <= args.height <= 4096
            and 0.5 <= args.scale <= 3 and args.width * args.height * args.scale**2 <= 24_000_000):
        parser.error("Use 1–4096 logical pixels per side, scale 0.5–3 and at most 24 MP.")

    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_SCALE_FACTOR"] = str(args.scale)
    root = Path(__file__).resolve().parents[4]
    sys.path.insert(0, str(root / "tools" / "mri_prototype"))
    from PySide6.QtCore import qVersion
    from PySide6.QtGui import QFontDatabase, QFontInfo, QFontMetrics
    from PySide6.QtWidgets import QApplication
    from visual_theme import apply_light_theme
    from workspace_login import SignIn
    from workspace_store import WorkspaceStore

    app = QApplication([])
    # Windows offscreen Qt can start with an empty font database.
    if sys.platform == "win32" and not QFontDatabase.families():
        fonts = Path(os.environ["WINDIR"]) / "Fonts"
        for filename in ("segoeui.ttf", "seguisb.ttf", "segoeuib.ttf", "seguisym.ttf"):
            QFontDatabase.addApplicationFont(str(fonts / filename))
    if not QFontMetrics(app.font()).inFont("A"):
        raise RuntimeError("No usable Qt font. Set QT_QPA_FONTDIR to a local font directory.")
    apply_light_theme(app)
    out = Path(tempfile.mkdtemp(prefix="workbench-login-"))
    report = {
        "directory": str(out), "os": platform.system(), "qt": qVersion(),
        "font": QFontInfo(app.font()).family(), "requested": vars(args), "screens": {},
    }
    with tempfile.TemporaryDirectory() as store_dir:
        store = WorkspaceStore(store_dir)
        for role in (None, "physician", "technical"):
            name = role or "selection"
            dialog = SignIn(store, role=role, animate=False)
            try:
                dialog.resize(args.width, args.height)
                dialog.show()
                app.processEvents()
                page = dialog.form if role else dialog.selection
                if dialog.stack.currentWidget() is not page or dialog.role != role:
                    raise RuntimeError(f"Unexpected sign-in state for {name}")
                image = dialog.grab()
                path = out / f"{name}.png"
                if image.isNull() or not image.save(str(path), "PNG"):
                    raise RuntimeError(f"Could not save {path}")
                report["screens"][name] = {
                    "file": path.name, "logical": [dialog.width(), dialog.height()],
                    "pixels": [image.width(), image.height()], "scale": image.devicePixelRatio(),
                }
            finally:
                dialog.close()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
