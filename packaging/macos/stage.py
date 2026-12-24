"""Adapt a private copy of the desktop entry points for the flat frozen bundle."""
from pathlib import Path
import sys

source = Path(__file__).resolve().parents[2] / "tools/mri_prototype"
target = Path(sys.argv[1])
target.mkdir()
home = 'Path.home() / "Library/Application Support/MRI Workbench Trial"'
standard = "--standard" in sys.argv
if standard:
    home = 'Path.home() / "MRI Workbench Standard"'
    (target / "standard.marker").write_text("E5 fold 1")
# Only runtime modules belong in either installer. Development tools stay in source.
runtime_modules = (
    "launch", "localization", "turkish", "prototype", "physician_workspace", "workspace_store", "study_inference",
    "bundled_e5", "inference_runner", "time_estimates", "mesh_viewer", "model", "volume",
    "viewer", "visual_theme", "region_review", "review_geometry", "study_guide",
    "update_installer", "workbench_updates",
)
for name in runtime_modules:
    module = source / f"{name}.py"
    code = module.read_text(encoding="utf-8")
    code = code.replace("Path(__file__).resolve().parents[1]", "Path(sys._MEIPASS)")
    code = code.replace("Path(__file__).resolve().parents[3]", home)
    code = code.replace('Path(__file__).resolve().parents[2] / "outputs/workbench/settings.json"',
                        home + ' / "settings.json"')
    if standard and module.name == "workbench_updates.py":
        version = sys.argv[sys.argv.index("--standard") + 1]
        if code.count("INSTALLED_VERSION = None") != 1:
            raise RuntimeError("Missing Standard version placeholder")
        code = code.replace("INSTALLED_VERSION = None", f"INSTALLED_VERSION = {version!r}")
    if module.name == "launch.py":
        code = code.replace("root = here.parents[1]", "root = here")
    if module.name == "prototype.py":
        marker = '    if "--smoke-test" in sys.argv:'
        if marker not in code or 'app.setApplicationName("MRI Workbench")' not in code:
            raise RuntimeError("Review the Workbench startup changes before packaging")
        code = code.replace('app.setApplicationName("MRI Workbench")',
                            'app.setApplicationName("MRI Workbench Trial")')
        code = code.replace(marker, marker + '\n        from bundle_check import check\n        check(app, Window)')
    if standard:
        code = code.replace('app.setApplicationName("MRI Workbench Trial")',
                            'app.setApplicationName("MRI Workbench Standard")')
    if "Path(__file__).resolve().parents[" in code:
        raise RuntimeError(f"Unresolved source tree dependency in {module.name}")
    (target / module.name).write_text(code, encoding="utf-8")
