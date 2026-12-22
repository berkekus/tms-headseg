"""Build the E5 tuning notebook: predict NKI-TRT-20 with each finished E5 fold and score it (D-006).

Same pinned environment as E2-E5. The reviewed sources (predict_e5.py, mindboggle_score.py and what they import) are
embedded; the data package holds NKI-TRT-20 images and labels only, and the checkpoints are read from the training
run's Drive folder after a SHA-256 check. The OASIS-TRT-20 test cohort is not part of this notebook. Needs
e5_tuning_contract.json from build_e5_tuning_package.py.

    python tools/e5_training/build_e5_tuning_notebook.py
"""
import hashlib
import json
from pathlib import Path
import textwrap

ROOT = Path(__file__).resolve().parent
TOOLS = ROOT.parent
# name in the notebook -> source file; folders under tools/ are kept so predict_e5.py finds its imports.
EMBEDDED_FILES = {
    "colab_helpers.py": TOOLS / "e1_training" / "colab_helpers.py",
    "requirements-colab.lock.txt": TOOLS / "e1_training" / "requirements-colab.lock.txt",
    "tools/headmodel/__init__.py": TOOLS / "headmodel" / "__init__.py",
    "tools/headmodel/export.py": TOOLS / "headmodel" / "export.py",
    "tools/headmodel/frames.py": TOOLS / "headmodel" / "frames.py",
    "tools/headmodel/images.py": TOOLS / "headmodel" / "images.py",
    "tools/headmodel/labels.py": TOOLS / "headmodel" / "labels.py",
    "tools/headmodel/model_io.py": TOOLS / "headmodel" / "model_io.py",
    "tools/headmodel/reversible.py": TOOLS / "headmodel" / "reversible.py",
    "tools/headmodel/surfaces.py": TOOLS / "headmodel" / "surfaces.py",
    "tools/nnunet_prep/head_crop.py": TOOLS / "nnunet_prep" / "head_crop.py",
    "tools/brain_regions/dkt.py": TOOLS / "brain_regions" / "dkt.py",
    "tools/brain_regions/regions.py": TOOLS / "brain_regions" / "regions.py",
    "tools/brain_regions/volume_regions.py": TOOLS / "brain_regions" / "volume_regions.py",
    "tools/brain_regions/mindboggle_score.py": TOOLS / "brain_regions" / "mindboggle_score.py",
    "tools/e5_training/predict_e5.py": ROOT / "predict_e5.py",
    "e5_plans.json": ROOT / "e5_plans.json",
    "e5_tuning_contract.json": ROOT / "e5_tuning_contract.json",
}

INTRO = """
# E5 · tuning on NKI-TRT-20 (both folds) / Colab

The 100-epoch E5 training is finished (fold 0 "manual", fold 1 "mixed"). This notebook predicts the {subjects}
NKI-TRT-20 subjects with each fold and scores the cortical regions against the manual DKT31 labels, with the left and
right side restored from the midline (`predict_e5.py` + `tools/brain_regions/mindboggle_score.py`). The fold is chosen
on this cohort; the OASIS-TRT-20 test cohort is **not** here and is run once, afterwards, for the chosen fold only.

## How to run

1. Upload `e5_tuning_data.zip` and `e5_tuning_data.zip.sha256` (about 200 MB) to `My Drive/TMS_E5/` or `My Drive/TMS/`
   and wait until the upload finishes. The two checkpoints are already on Drive in the training run folder.
2. Open this notebook in Colab: *Runtime → Change runtime type → L4 GPU (or A100)*.
3. *Runtime → Run all*. Allow the Drive access when asked. Nothing else to set.

Finished folds are skipped, so after a disconnect just *Run all* again. Results go to
`My Drive/TMS_E5/tuning/<EXPERIMENT_ID>/` (`scores_fold0.json`, `scores_fold1.json`, predictions, logs). At the end the
GPU runtime is released.
"""

SETTINGS = '''
from pathlib import Path
import json, os, re, shutil, subprocess, sys, time

# e5_tuning_data.zip and e5_tuning_data.zip.sha256 may sit in either Drive folder.
ARCHIVE_FOLDERS = [Path("/content/drive/MyDrive/TMS_E5"), Path("/content/drive/MyDrive/TMS")]
DRIVE_ROOT = Path("/content/drive/MyDrive/TMS_E5")  # the training run folder "runs/..." is below this
RESULTS_BASE = DRIVE_ROOT / "tuning"
EXPERIMENT_ID = "E5_Dataset005_tuning_001"
FOLDS = (0, 1)
RELEASE_RUNTIME_WHEN_DONE = True
assert re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", EXPERIMENT_ID) and set(FOLDS) <= {0, 1}
WORK = Path("/content/e5_tuning_work")
TOOLS = Path("/content/e5_tuning_tools")
VENV = Path("/content/e5-tuning-venv")
PYTHON = VENV / "bin/python"
RESULTS = RESULTS_BASE / EXPERIMENT_ID
'''

DRIVE = '''
assert sys.platform == "linux", "Open this notebook in a Google Colab Linux runtime."
from google.colab import drive
drive.mount("/content/drive")
assert os.path.ismount("/content/drive"), "Drive is not mounted."
found = [folder / "e5_tuning_data.zip" for folder in ARCHIVE_FOLDERS if (folder / "e5_tuning_data.zip").is_file()]
assert found, ("e5_tuning_data.zip not found in My Drive/TMS_E5 or My Drive/TMS. If it is still uploading, "
               "wait until Drive shows the upload as finished, then run all again.")
ARCHIVE = found[0]
ARCHIVE_SHA256_FILE = Path(str(ARCHIVE) + ".sha256")
assert ARCHIVE_SHA256_FILE.is_file(), f"Put e5_tuning_data.zip.sha256 next to {ARCHIVE}."
print("Data package:", ARCHIVE)
for folder in (WORK, TOOLS, RESULTS):
    folder.mkdir(parents=True, exist_ok=True)
assert shutil.disk_usage("/content").free > 15 * 1024**3, "At least 15 GiB free disk is needed."
'''

EMBED_TAIL = '''
for name, source in EMBEDDED.items():
    target = TOOLS / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(source, encoding="utf-8")
sys.path.insert(0, str(TOOLS))
sys.modules.pop("colab_helpers", None)
import hashlib
from colab_helpers import run_logged, require, sha256
CONTRACT = json.loads(EMBEDDED["e5_tuning_contract.json"])
LOCK_SHA256 = sha256(TOOLS / "requirements-colab.lock.txt")
PLANS_SHA256 = sha256(TOOLS / "e5_plans.json")
require(PLANS_SHA256 == CONTRACT["plans_sha256"], "E5 plan hash changed.")
require(CONTRACT["cohort"] == "NKI-TRT-20" and CONTRACT["test_cohort_excluded"] == "OASIS-TRT-20", "Unexpected tuning contract.")
print(f"Tuning cohort {CONTRACT['cohort']}: {len(CONTRACT['subjects'])} subjects; folds {list(FOLDS)}.")
'''

ENVIRONMENT = '''
subprocess.run([sys.executable, "-m", "pip", "install", "uv==0.11.8"], check=True)
uv = [sys.executable, "-m", "uv"]
if not PYTHON.is_file():
    subprocess.run(uv + ["venv", str(VENV), "--python", "3.11"], check=True)
subprocess.run(uv + ["pip", "install", "--python", str(PYTHON), "--torch-backend", "cu124",
                     "-r", str(TOOLS / "requirements-colab.lock.txt")], check=True)
subprocess.run(uv + ["pip", "check", "--python", str(PYTHON)], check=True)
ENV = os.environ.copy()
ENV.update({"nnUNet_raw": str(WORK / "nnUNet_raw"), "nnUNet_preprocessed": str(WORK / "nnUNet_preprocessed"),
            "nnUNet_results": str(WORK / "nnUNet_results"), "nnUNet_compile": "false", "PYTHONHASHSEED": "42",
            "MPLBACKEND": "Agg", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"})
require(subprocess.check_output([str(PYTHON), "-c", "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"], text=True).strip() == "3.11", "Python must be 3.11.")
gpu = json.loads(subprocess.check_output([str(PYTHON), "-c",
    "import sys,json; sys.path.insert(0, '/content/e5_tuning_tools'); from colab_helpers import gpu_probe; print(json.dumps(gpu_probe()))"], env=ENV, text=True))
print(json.dumps(gpu, indent=2))
session_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
(RESULTS / f"session_{session_id}.json").write_text(json.dumps({**gpu, "folds": list(FOLDS)}, indent=2))
(RESULTS / f"environment_{session_id}.txt").write_text(subprocess.check_output(uv + ["pip", "freeze", "--python", str(PYTHON)], text=True))
'''

DATA = '''
import stat, zipfile
from pathlib import PurePosixPath
expected = CONTRACT["archive_sha256"]
side = ARCHIVE_SHA256_FILE.read_text().split()
require(len(side) >= 1 and side[0] == expected, "The .sha256 file differs from the reviewed contract.")
local_zip = WORK / CONTRACT["archive"]
if not local_zip.is_file():
    partial = local_zip.with_suffix(".partial")
    shutil.copyfile(ARCHIVE, partial)
    require(sha256(partial) == expected, "Uploaded ZIP incomplete or different; checksum failed.")
    partial.replace(local_zip)
DATA_DIR = WORK / "data"
if not (DATA_DIR / ".ok").is_file():
    shutil.rmtree(DATA_DIR, ignore_errors=True)
    with zipfile.ZipFile(local_zip) as z:
        names = z.namelist()
        require(len(names) == len(set(names)) and set(names) == set(CONTRACT["files"]), "Package holds other files than the reviewed list.")
        for info in z.infolist():
            path = PurePosixPath(info.filename)
            require(not path.is_absolute() and ".." not in path.parts and not info.is_dir()
                    and not stat.S_ISLNK(info.external_attr >> 16), "Unsafe archive path.")
            require("OASIS" not in info.filename.upper(), "The test cohort must not be here.")
        z.extractall(DATA_DIR)
    for relative, digest in CONTRACT["files"].items():
        require(sha256(DATA_DIR / relative) == digest, f"Checksum mismatch: {relative}")
    (DATA_DIR / ".ok").write_text("ok\\n")
VOLUMES = DATA_DIR / f"{CONTRACT['cohort']}_volumes"
require(sorted(p.name for p in VOLUMES.iterdir() if p.is_dir()) == sorted(CONTRACT["subjects"]), "Subjects differ from the contract.")

# Model folder as predict_e5.py expects it: plans.json, dataset.json, fold_N/checkpoint_final.pth.
MODEL = WORK / "model"
MODEL.mkdir(exist_ok=True)
shutil.copyfile(TOOLS / "e5_plans.json", MODEL / "plans.json")
shutil.copyfile(DATA_DIR / "dataset.json", MODEL / "dataset.json")
for fold in FOLDS:
    target = MODEL / f"fold_{fold}" / "checkpoint_final.pth"
    if not target.is_file():
        source = DRIVE_ROOT / CONTRACT["checkpoints"][str(fold)]["drive_path"]
        require(source.is_file(), f"Fold {fold} checkpoint not found on Drive: {source}")
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(source, target.with_suffix(".partial"))
        require(sha256(target.with_suffix(".partial")) == CONTRACT["checkpoints"][str(fold)]["sha256"],
                f"Fold {fold} checkpoint differs from the reviewed one.")
        target.with_suffix(".partial").replace(target)
    print(f"Fold {fold}: checkpoint verified.")
print("Data, plan and checkpoints verified.")
'''

PREDICT_SCORE = '''
def run_fold(fold):
    scores = RESULTS / f"scores_fold{fold}.json"
    if scores.is_file():
        print(f"Fold {fold}: already scored, skipped.")
        return json.loads(scores.read_text())
    runs = WORK / f"runs_fold{fold}"
    for folder in (runs.iterdir() if runs.exists() else []):
        if folder.is_dir() and not (folder / "region_labels.json").is_file():
            shutil.rmtree(folder)  # an interrupted subject; finished subjects are kept and skipped
    log = RESULTS / "logs" / f"predict_fold{fold}_{time.time_ns()}.log"
    result = run_logged([str(PYTHON), "-P", str(TOOLS / "tools/e5_training/predict_e5.py"), "--model", str(MODEL),
                         "--fold", str(fold), "--volumes", str(VOLUMES), "--out", str(runs), "--device", "cuda"], log, ENV)
    print(f"Fold {fold}: predicted in {result['elapsed_seconds'] / 60:.1f} minutes.", flush=True)
    log = RESULTS / "logs" / f"score_fold{fold}_{time.time_ns()}.log"
    run_logged([str(PYTHON), "-P", str(TOOLS / "tools/brain_regions/mindboggle_score.py"), str(VOLUMES), str(runs), str(WORK / f"scores_fold{fold}.json")], log, ENV)
    kept = RESULTS / f"predictions_fold{fold}"
    if kept.exists():
        shutil.rmtree(kept)
    shutil.copytree(runs, kept)
    shutil.copyfile(WORK / f"scores_fold{fold}.json", scores)
    return json.loads(scores.read_text())

all_scores = {fold: run_fold(fold) for fold in FOLDS}
'''

COMPARE = '''
rows = [("region_correct", "region_correct"), ("precentral_dice", "precentral_dice"), ("side_correct", "side_correct"),
        ("mean_dice", "mean_dice"), ("cortex_dice", "cortex_dice"), ("covered", "covered")]
print(f"{'NKI-TRT-20 (tuning)':<22}" + "".join(f"{'fold ' + str(f):>12}" for f in FOLDS))
for label, key in rows:
    print(f"{label:<22}" + "".join(f"{all_scores[f]['summary'][key]:>12.4f}" for f in FOLDS))
print("Subjects:", {f: all_scores[f]["summary"]["subjects"] for f in FOLDS})
print("\\nThe accepted switch thresholds apply to OASIS-TRT-20 (region_correct >= 0.8324, precentral Dice >= 0.80, "
      "side >= 0.99), not to this tuning cohort. This notebook does not pick the fold.")
(RESULTS / "tuning_summary.json").write_text(json.dumps({f: all_scores[f]["summary"] for f in FOLDS}, indent=2) + "\\n")
print(f"Everything is on Drive: {RESULTS}")
if RELEASE_RUNTIME_WHEN_DONE:
    print("Releasing the GPU runtime to save credits.", flush=True)
    from google.colab import runtime
    runtime.unassign()
'''


def build():
    sources = {name: path.read_text(encoding="utf-8") for name, path in EMBEDDED_FILES.items()}
    contract = json.loads(sources["e5_tuning_contract.json"])
    cells = []

    def markdown(text):
        cells.append({"cell_type": "markdown", "metadata": {}, "source": textwrap.dedent(text).strip() + "\n"})

    def code(text):
        cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
                      "source": textwrap.dedent(text).strip() + "\n"})

    markdown(INTRO.format(subjects=len(contract["subjects"])))
    code(SETTINGS)
    markdown("## 1 · Drive connection\n\nMount the account that holds `e5_tuning_data.zip` and the E5 training run.")
    code(DRIVE)
    markdown("## 2 · Reviewed sources and pinned environment\n\nSame Python 3.11, nnU-Net 2.8.1 and torch 2.6.0+cu124 as the "
             "training. The sources are embedded here; nothing from the data package is executed.")
    code("# Reviewed embedded sources.\n" + f"EMBEDDED = {sources!r}\n" + textwrap.dedent(EMBED_TAIL).strip())
    code(ENVIRONMENT)
    markdown("## 3 · Verify data and checkpoints\n\nChecks the package checksum and every file, refuses anything from the "
             "OASIS-TRT-20 test cohort, and copies both fold checkpoints from the training run folder after a SHA-256 check.")
    code(DATA)
    markdown("## 4 · Predict and score each fold\n\nPer fold: RAS preparation and head crop, nnU-Net prediction with mirroring, "
             "labels back on the source grid, then the score against the manual DKT31 labels. A finished fold is skipped.")
    code(PREDICT_SCORE)
    markdown("## 5 · Compare the folds\n\nThe numbers below are on the tuning cohort. The fold is chosen from them by the team; "
             "the test is run once afterwards.")
    code(COMPARE)
    for i, cell in enumerate(cells):
        cell["id"] = f"e5-tune-{i:02d}"
    metadata = {"colab": {"name": "E5_Tuning_Colab.ipynb", "provenance": []},
                "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                "language_info": {"name": "python"}, "accelerator": "GPU",
                "e5_embedded_sha256": {n: hashlib.sha256(s.encode()).hexdigest() for n, s in sources.items()}}
    return {"cells": cells, "metadata": metadata, "nbformat": 4, "nbformat_minor": 5}


if __name__ == "__main__":
    notebook = build()
    for c in notebook["cells"]:
        if c["cell_type"] == "code":
            compile(c["source"], c["id"], "exec")
    path = ROOT / "E5_Tuning_Colab.ipynb"
    path.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(path)
