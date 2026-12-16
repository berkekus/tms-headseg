"""Build the E5 (Dataset005_E5DKT, E4 fine-tuned to DKT31) Colab notebook.

Same pinned environment as E2-E4 (Python 3.11, nnU-Net 2.8.1, torch 2.6.0+cu124, the E1 lock file). The reviewed
helper sources are embedded in the notebook; nothing from the archive is executed. Needs e5_contract.json from
build_e5_package.py. Rebuild after e5_thresholds.json changes: the 100-epoch run starts only when its state is
"accepted" (thresholds set before training, D-006).

    python tools/e5_training/build_e5_notebook.py
"""
import hashlib
import json
from pathlib import Path
import textwrap

ROOT = Path(__file__).resolve().parent
TOOLS = ROOT.parent
EMBEDDED_FILES = {
    "e2_helpers.py": TOOLS / "e2_training" / "e2_helpers.py",
    "colab_helpers.py": TOOLS / "e1_training" / "colab_helpers.py",
    "requirements-colab.lock.txt": TOOLS / "e1_training" / "requirements-colab.lock.txt",
    "e5_data.py": ROOT / "e5_data.py",
    "e5_helpers.py": ROOT / "e5_helpers.py",
    "trainers_e5.py": ROOT / "trainers_e5.py",
    "e5_contract.json": ROOT / "e5_contract.json",
    "e5_plans.json": ROOT / "e5_plans.json",
    "e5_thresholds.json": ROOT / "e5_thresholds.json",
}

INTRO = """
# E5 · Dataset005_E5DKT / Colab fine-tuning

D-006: the team chose the DKT31 atlas. E5 starts from E4's final weights and learns the tissues **and** the 31 DKT31
cortical regions (E4's output heads are re-initialized because the class count changes).

Data: `handoff_e5.zip` — {cases} cases, all stored in RAS, plus E4's `checkpoint_final.pth`.
Labels: 0 background, 1 skin, 2 skull, 3 CSF, 4 other gray matter, 5 white matter, **6–36 DKT31 regions without
hemisphere** (side comes later from the midline, as in E4), **37 ignore**.

Two folds share one split:
- **Fold 0 (manual):** {f0t} Mindboggle subjects with manual DKT31 labels; validation on {f0v} NKI-TRT-20 subjects.
- **Fold 1 (mixed):** fold 0 plus E4's charm training subjects ({f1t} in total); validation on NKI-TRT-20 plus E4's
  charm validation subjects ({f1v} in total).

The fold is chosen on NKI-TRT-20; the OASIS-TRT-20 test cohort is not in this package and is run once, after a model
is chosen. Mindboggle tissue labels come from E4's own prediction, so tissue Dice on Mindboggle cases only shows
agreement with E4.

Same environment and architecture as E4, seed 42, 100 epochs, checkpoint every epoch.

## How to run

1. Upload `handoff_e5.zip` and `handoff_e5.zip.sha256` to `My Drive/TMS_E5/` or `My Drive/TMS/` and wait until the upload finishes.
2. Open this notebook in Colab: *Runtime → Change runtime type → L4 GPU (or A100)*.
3. *Runtime → Run all*. Allow the Drive access when asked. Nothing else to set.

Run all does, in order: setup, archive check, preview, preprocessing, the five-epoch pilot of fold 0 and fold 1,
then the 100-epoch run of fold 0 and fold 1. Finished steps are skipped and interrupted ones continue from their last
checkpoint, so after a disconnect just *Run all* again. The 100-epoch runs start only if the team's switch thresholds
are accepted in `e5_thresholds.json` (state in this build: **{threshold_state}**); otherwise Run all stops after the
pilots. At the end the GPU runtime is released to save credits; every result is on Drive in
`My Drive/TMS_E5/runs/<EXPERIMENT_ID>/`.
"""

SETTINGS = '''
# Settings. Keep the same experiment ID to continue; both folds go in the same experiment folder.
from pathlib import Path
import json, os, re, shutil, subprocess, sys, time

# handoff_e5.zip and handoff_e5.zip.sha256 may sit in either Drive folder.
ARCHIVE_FOLDERS = [Path("/content/drive/MyDrive/TMS_E5"), Path("/content/drive/MyDrive/TMS")]
RESULTS_BASE = Path("/content/drive/MyDrive/TMS_E5/runs")
EXPERIMENT_ID = "E5_Dataset005_001"
FOLDS = (0, 1)  # 0 = manual Mindboggle only, 1 = manual + charm
RELEASE_RUNTIME_WHEN_DONE = True  # Release the GPU when Run all finishes (results stay on Drive).
CU_PER_HOUR = 0.0  # Optional: compute units per hour shown for this runtime, for the cost estimate.
AUGMENTATION_WORKERS = 4
PREPROCESS_WORKERS = 2
assert re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", EXPERIMENT_ID)
assert set(FOLDS) <= {0, 1} and 1 <= AUGMENTATION_WORKERS <= 4 and 1 <= PREPROCESS_WORKERS <= 4 and CU_PER_HOUR >= 0
WORK = Path("/content/e5_dataset005_work")
TOOLS = Path("/content/e5_tools")
VENV = Path("/content/e5-dataset005-venv")
PYTHON = VENV / "bin/python"
DATA = WORK / "handoff"
RAW = DATA / "nnUNet_raw"
PREPROCESSED = WORK / "nnUNet_preprocessed"
RESULTS = RESULTS_BASE / EXPERIMENT_ID
'''

DRIVE = '''
assert sys.platform == "linux", "Open this notebook in a Google Colab Linux runtime."
from google.colab import drive
drive.mount("/content/drive")
assert os.path.ismount("/content/drive"), "Drive is not mounted."
found = [folder / "handoff_e5.zip" for folder in ARCHIVE_FOLDERS if (folder / "handoff_e5.zip").is_file()]
assert found, ("handoff_e5.zip not found in My Drive/TMS_E5 or My Drive/TMS. If it is still uploading, "
               "wait until Drive shows the upload as finished (2.3 GB), then run all again.")
ARCHIVE = found[0]
ARCHIVE_SHA256_FILE = Path(str(ARCHIVE) + ".sha256")
assert ARCHIVE_SHA256_FILE.is_file(), f"Put handoff_e5.zip.sha256 next to {ARCHIVE}."
print("Package:", ARCHIVE)
WORK.mkdir(parents=True, exist_ok=True)
TOOLS.mkdir(parents=True, exist_ok=True)
RESULTS.mkdir(parents=True, exist_ok=True)
assert shutil.disk_usage("/content").free > 40 * 1024**3, "At least 40 GiB free disk is needed for setup, data and preprocessing."
'''

EMBED_TAIL = '''
for name, source in EMBEDDED.items():
    (TOOLS / name).write_text(source, encoding="utf-8")
sys.path.insert(0, str(TOOLS))
for module_name in ("e5_data", "e5_helpers", "colab_helpers"):
    sys.modules.pop(module_name, None)  # Reload this notebook's embedded versions.
import hashlib
from e5_data import extract_handoff, install_split, require, sha256, verify_sidecar, DATASET, DATASET_ID
from e5_helpers import training_command, validation_complete, validation_metrics
from colab_helpers import record_run, run_logged
CONTRACT = json.loads(EMBEDDED["e5_contract.json"])
THRESHOLDS = json.loads(EMBEDDED["e5_thresholds.json"])
LABEL_NAMES = {str(v): k for k, v in CONTRACT["labels"].items()}
LOCK_SHA256 = sha256(TOOLS / "requirements-colab.lock.txt")
TRAINER_SHA256 = sha256(TOOLS / "trainers_e5.py")
CONTRACT_SHA256 = sha256(TOOLS / "e5_contract.json")
require(LOCK_SHA256 == CONTRACT["lock_sha256"], "Pinned dependency lock changed.")
verify_sidecar(ARCHIVE_SHA256_FILE, CONTRACT["archive_sha256"])
for fold in FOLDS:
    print(f"Fold {fold} ({CONTRACT['fold_names'][fold]}): {len(CONTRACT['folds'][fold]['train'])} train / "
          f"{len(CONTRACT['folds'][fold]['val'])} validation")
print(f"5 tissues + 31 regions; ignore=37. Switch thresholds: {THRESHOLDS['state']}.")
'''

ENVIRONMENT = '''
subprocess.run([sys.executable, "-m", "pip", "install", "uv==0.11.8"], check=True)
uv = [sys.executable, "-m", "uv"]
if not PYTHON.is_file():
    subprocess.run(uv + ["venv", str(VENV), "--python", "3.11"], check=True)
subprocess.run(uv + ["pip", "install", "--python", str(PYTHON), "--torch-backend", "cu124",
                     "-r", str(TOOLS / "requirements-colab.lock.txt")], check=True)
subprocess.run(uv + ["pip", "check", "--python", str(PYTHON)], check=True)
trainer_path = Path(subprocess.check_output([str(PYTHON), "-c",
    "from pathlib import Path; import nnunetv2; print(Path(nnunetv2.__file__).parent / 'training/nnUNetTrainer/variants/training_length/nnUNetTrainer_E5.py')"], text=True).strip().splitlines()[-1])
if trainer_path.exists():
    require(trainer_path.read_text(encoding="utf-8") == EMBEDDED["trainers_e5.py"], "Installed trainer differs; use a fresh E5 environment.")
else:
    trainer_path.write_text(EMBEDDED["trainers_e5.py"], encoding="utf-8")
ENV = os.environ.copy()
ENV.update({"nnUNet_raw": str(RAW), "nnUNet_preprocessed": str(PREPROCESSED),
            "nnUNet_results": str(RESULTS), "nnUNet_n_proc_DA": str(AUGMENTATION_WORKERS),
            "nnUNet_compile": "false", "PYTHONHASHSEED": "42", "MPLBACKEND": "Agg",
            "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"})
require(subprocess.check_output([str(PYTHON), "-c", "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"], text=True).strip() == "3.11", "Python must be 3.11.")
gpu = json.loads(subprocess.check_output([str(PYTHON), "-c",
    "import sys,json; sys.path.insert(0, '/content/e5_tools'); from colab_helpers import gpu_probe; print(json.dumps(gpu_probe()))"], env=ENV, text=True))
print(json.dumps(gpu, indent=2))
session_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
(RESULTS / f"session_{session_id}.json").write_text(json.dumps({**gpu, "cu_per_hour": CU_PER_HOUR, "folds": list(FOLDS)}, indent=2))
(RESULTS / f"environment_{session_id}.txt").write_text(subprocess.check_output(uv + ["pip", "freeze", "--python", str(PYTHON)], text=True))
'''

ARCHIVE_CHECK = '''
verify_sidecar(ARCHIVE_SHA256_FILE, CONTRACT["archive_sha256"])
local_archive = WORK / CONTRACT["archive"]
if not local_archive.is_file():
    partial = local_archive.with_suffix(".partial")
    print("Copying the uploaded E5 archive to the local Colab disk...", flush=True)
    shutil.copyfile(ARCHIVE, partial)
    require(sha256(partial) == CONTRACT["archive_sha256"], "Uploaded ZIP incomplete or different; checksum failed.")
    partial.replace(local_archive)
layout = extract_handoff(local_archive, DATA, CONTRACT["archive_sha256"])
require(layout["raw"] == RAW, f"Unexpected archive layout: {layout['raw']}")
TRAIN_DATASET = layout["dataset"]
PRETRAINED = DATA / CONTRACT["pretrained"]
require(sha256(PRETRAINED) == CONTRACT["pretrained_sha256"], "E4 starting checkpoint differs from the reviewed package.")
stamp = str(time.time_ns())
run_logged([str(PYTHON), str(TOOLS / "e5_data.py"), "audit", str(TRAIN_DATASET), str(layout["splits"]),
            str(TOOLS / "e5_contract.json"), str(WORK / "audit.json")], RESULTS / "logs" / f"audit_{stamp}.log", ENV)
report = json.loads((WORK / "audit.json").read_text())
require(report["dataset_sha256"] == CONTRACT["source_dataset_sha256"], "E5 dataset fingerprint changed.")
require(report["semantic_dataset_sha256"] == CONTRACT["semantic_dataset_sha256"], "E5 values/grids differ from the reviewed package.")
require(report["split_sha256"] == CONTRACT["split_sha256"], "Two-fold split changed.")
require(report["axis_codes"] == {"RAS": len(CONTRACT["sources"])}, "Every E5 entry must be RAS.")
shutil.copyfile(WORK / "audit.json", RESULTS / f"audit_{stamp}.json")
print("All E5 split/grid/label/manifest checks passed:", report["axis_codes"], report["sources"])
'''

PREVIEW = '''
# Training cases only; voxel-plane preview. All should look the same way round.
train_ids = CONTRACT["folds"][1]["train"]
mindboggle = [c for c in train_ids if CONTRACT["sources"][c] not in ("IXI", "MultiAxial")]
charm = [c for c in train_ids if CONTRACT["sources"][c] in ("IXI", "MultiAxial")]
preview = RESULTS / "e5_label_review.png"
subprocess.run([str(PYTHON), str(TOOLS / "e5_data.py"), "preview", str(TRAIN_DATASET), str(preview),
                *mindboggle[:2], *charm[:2]], check=True, env=ENV)
from IPython.display import display, Image
display(Image(filename=str(preview)))
'''

PREPROCESS = '''
frozen_plan = TOOLS / "e5_plans.json"
require(sha256(frozen_plan) == CONTRACT["plans_sha256"], "E5 plan hash changed.")
marker = PREPROCESSED / ".e5_dataset005_input_sha256"
preprocessing_key = hashlib.sha256((report["semantic_dataset_sha256"] + LOCK_SHA256 + sha256(frozen_plan)).encode()).hexdigest()
plan_path = PREPROCESSED / DATASET / "nnUNetPlans.json"
if marker.is_file():
    require(marker.read_text().strip() == preprocessing_key and sha256(plan_path) == CONTRACT["plans_sha256"], "Cached preprocessing differs.")
else:
    run_logged([str(VENV / "bin/nnUNetv2_extract_fingerprint"), "-d", DATASET_ID, "--verify_dataset_integrity", "-np", str(PREPROCESS_WORKERS)],
               RESULTS / "logs" / f"fingerprint_{time.time_ns()}.log", ENV)
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(TRAIN_DATASET / "dataset.json", plan_path.parent / "dataset.json")
    shutil.copyfile(frozen_plan, plan_path)
    run_logged([str(VENV / "bin/nnUNetv2_preprocess"), "-d", DATASET_ID, "-c", "3d_fullres", "-np", str(PREPROCESS_WORKERS)],
               RESULTS / "logs" / f"preprocess_{time.time_ns()}.log", ENV)
    marker.write_text(preprocessing_key + "\\n")
split_hash = install_split(layout["splits"], PREPROCESSED)
require(split_hash == CONTRACT["split_sha256"], "Installed two-fold split changed.")
plans = json.loads(plan_path.read_text())
print(json.dumps(plans["configurations"]["3d_fullres"], indent=2))
contract = {"experiment": "E5", "dataset": DATASET, "initialization": CONTRACT["initialization"],
    "pretrained_sha256": CONTRACT["pretrained_sha256"], "archive_sha256": CONTRACT["archive_sha256"],
    "dataset_sha256": report["dataset_sha256"], "semantic_dataset_sha256": report["semantic_dataset_sha256"],
    "split_sha256": split_hash, "plans_sha256": sha256(plan_path), "lock_sha256": LOCK_SHA256,
    "trainer_sha256": TRAINER_SHA256, "e5_contract_sha256": CONTRACT_SHA256,
    "data_helpers_sha256": sha256(TOOLS / "e5_data.py"), "run_helpers_sha256": sha256(TOOLS / "e5_helpers.py"),
    "base_helpers_sha256": sha256(TOOLS / "e2_helpers.py"), "sampling": "uniform_over_entries", "ignore_label": 37,
    "tissue_labels": 5, "region_labels": 31, "regions_without_hemisphere": True, "folds": CONTRACT["fold_names"],
    "configuration": "3d_fullres", "nnunetv2": "2.8.1", "torch": "2.6.0+cu124", "seed": 42,
    "augmentation_workers": AUGMENTATION_WORKERS, "torch_compile": False, "test_accessed": False}
record_run(RESULTS / "experiment_contract.json", contract)
for path in (plan_path, PREPROCESSED / DATASET / "dataset_fingerprint.json", TRAIN_DATASET / "dataset.json", layout["splits"],
             layout["splits"].parent / "e5_manifest.csv", *[TOOLS / n for n in EMBEDDED if n != "e5_thresholds.json"]):
    target = RESULTS / path.name
    if target.exists():
        require(sha256(target) == sha256(path), f"Saved evidence changed: {path.name}; use a new experiment ID.")
    else:
        shutil.copyfile(path, target)
# The thresholds change state (proposed -> accepted) during one experiment; keep one copy per state.
shutil.copyfile(TOOLS / "e5_thresholds.json", RESULTS / f"e5_thresholds_{THRESHOLDS['state']}.json")
'''

TRAIN_STAGE = '''
def run_stage(trainer, fold):
    """Skip a finished stage, continue an interrupted one from its own checkpoint, or start fresh from E4's weights."""
    require((RESULTS / "experiment_contract.json").is_file(), "Run the preprocessing cell first.")
    require(os.path.ismount("/content/drive"), "Checkpoints must go to the mounted Drive.")
    require(ENV["nnUNet_results"] == str(RESULTS) and ENV["nnUNet_n_proc_DA"] == str(AUGMENTATION_WORKERS),
            "Settings changed; rerun the environment, data and preprocessing cells.")
    val = CONTRACT["folds"][fold]["val"]
    folder = RESULTS / DATASET / f"{trainer}__nnUNetPlans__3d_fullres" / f"fold_{fold}"
    if validation_complete(folder, val) and (folder / "checkpoint_final.pth").is_file():
        print(f"{trainer} fold {fold}: already finished, skipped.")
        return folder
    if trainer == "nnUNetTrainer_E5FineTune":
        require(THRESHOLDS["state"] == "accepted",
                "The team's switch thresholds (e5_thresholds.json) must be accepted before the 100-epoch run; rebuild the notebook after.")
        pilot = RESULTS / DATASET / f"nnUNetTrainer_E5Smoke__nnUNetPlans__3d_fullres/fold_{fold}"
        require(validation_complete(pilot, val), f"Complete the five-epoch pilot on fold {fold} first.")
    record_run(RESULTS / "experiment_contract.json", contract)
    resume = folder.exists()
    pretrained = None
    if not resume:
        require(sha256(PRETRAINED) == CONTRACT["pretrained_sha256"], "E4 starting checkpoint changed.")
        pretrained = PRETRAINED
    print(f"{trainer} fold {fold}: {'continuing from its last checkpoint' if resume else 'starting from E4 weights'}.", flush=True)
    command = training_command(VENV / "bin/nnUNetv2_train", trainer, fold, folder, resume, pretrained)
    log = RESULTS / "logs" / f"{trainer}_fold{fold}_{time.time_ns()}.log"
    result = run_logged(command, log, ENV)
    log.with_suffix(".json").write_text(json.dumps({**result, "fold": fold, "resume": resume,
        "pretrained_sha256": None if resume else CONTRACT["pretrained_sha256"]}, indent=2))
    print(f"Done: {result['elapsed_seconds']/60:.1f} minutes. Log: {log}")
    require(validation_complete(folder, val) and (folder / "checkpoint_final.pth").is_file(),
            f"{trainer} fold {fold}: checkpoint or validation incomplete.")
    return folder

for fold in FOLDS:
    pilot_folder = run_stage("nnUNetTrainer_E5Smoke", fold)
    pilot_metrics = json.loads((pilot_folder / "validation/summary.json").read_text())
    print(f"Pilot fold {fold}:", json.dumps(validation_metrics(pilot_metrics, CONTRACT["folds"][fold]["val"], CONTRACT["sources"], LABEL_NAMES), indent=2))
'''

TIMING = '''
import statistics
for fold in FOLDS:
    epoch_seconds = []
    for log in sorted((RESULTS / "logs").glob(f"nnUNetTrainer_E5Smoke_fold{fold}_*.log")):
        epoch_seconds.extend(float(value) for value in re.findall(r"Epoch time:\\s*([0-9.]+)", log.read_text()))
    if len(epoch_seconds) >= 2:
        hours = statistics.median(epoch_seconds[1:]) * 100 / 3600
        cost = f"; about {hours * CU_PER_HOUR:.1f} compute units" if CU_PER_HOUR > 0 else ""
        print(f"Fold {fold}: the 100-epoch run takes about {hours:.2f} h on this GPU{cost}.")
    else:
        print(f"Fold {fold}: no pilot epoch times in this experiment's logs.")
'''

MAIN = '''
if THRESHOLDS["state"] != "accepted":
    print("Switch thresholds are not accepted yet (e5_thresholds.json: " + THRESHOLDS["state"] + ").\\n"
          "The pilots are done; the 100-epoch runs start after the team accepts the thresholds and the notebook is rebuilt.")
else:
    for fold in FOLDS:
        final_folder = run_stage("nnUNetTrainer_E5FineTune", fold)
        val = CONTRACT["folds"][fold]["val"]
        metrics = json.loads((final_folder / "validation/summary.json").read_text())
        groups = validation_metrics(metrics, val, CONTRACT["sources"], LABEL_NAMES)
        (RESULTS / f"validation_fold{fold}.json").write_text(json.dumps(groups, indent=2) + "\\n")
        (RESULTS / f"run_success_fold{fold}.json").write_text(json.dumps({"experiment": "E5", "dataset": DATASET, "fold": fold,
            "checkpoint": str(final_folder / "checkpoint_final.pth"), "validation_cases": len(val),
            "foreground_mean": metrics["foreground_mean"]}, indent=2) + "\\n")
        print(f"Fold {fold} validation saved:", metrics["foreground_mean"], flush=True)
'''

SUMMARY = '''
for fold in FOLDS:
    folder = RESULTS / DATASET / f"nnUNetTrainer_E5FineTune__nnUNetPlans__3d_fullres/fold_{fold}"
    if validation_complete(folder, CONTRACT["folds"][fold]["val"]):
        metrics = json.loads((folder / "validation/summary.json").read_text())
        print(f"Fold {fold} ({CONTRACT['fold_names'][fold]}), hemisphere-free validation Dice:")
        print(json.dumps(validation_metrics(metrics, CONTRACT["folds"][fold]["val"], CONTRACT["sources"], LABEL_NAMES), indent=2))
    else:
        print(f"Fold {fold}: no finished 100-epoch validation yet.")
print(f"Everything is on Drive: {RESULTS}")
if RELEASE_RUNTIME_WHEN_DONE:
    print("Releasing the GPU runtime to save credits.", flush=True)
    from google.colab import runtime
    runtime.unassign()
'''


def build():
    sources = {name: path.read_text(encoding="utf-8") for name, path in EMBEDDED_FILES.items()}
    contract = json.loads(sources["e5_contract.json"])
    thresholds = json.loads(sources["e5_thresholds.json"])
    folds = contract["folds"]
    cells = []

    def markdown(text):
        cells.append({"cell_type": "markdown", "metadata": {}, "source": textwrap.dedent(text).strip() + "\n"})

    def code(text):
        cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
                      "source": textwrap.dedent(text).strip() + "\n"})

    markdown(INTRO.format(cases=len(contract["sources"]), f0t=len(folds[0]["train"]), f0v=len(folds[0]["val"]),
                          f1t=len(folds[1]["train"]), f1v=len(folds[1]["val"]), threshold_state=thresholds["state"]))
    code(SETTINGS)
    markdown("## 1 · Drive connection\n\nWait for both uploads, then mount the account holding `TMS_E5/handoff_e5.zip` and its `.sha256`.")
    code(DRIVE)
    markdown("## 2 · Pinned training environment\n\nSame Python 3.11, nnU-Net 2.8.1 and torch 2.6.0+cu124 as E2–E4. "
             "The embedded sources are reviewed code; the archive holds data and E4's weights only.")
    code("# Reviewed embedded sources; no archive file is executed.\n" + f"EMBEDDED = {sources!r}\n" + textwrap.dedent(EMBED_TAIL).strip())
    code(ENVIRONMENT)
    markdown("## 3 · Verify the E5 archive\n\nChecks the checksum, the two-fold split, labels 0–37, aligned RAS grids, "
             "the manifest, the absence of the OASIS test cohort and the E4 starting checkpoint's hash. "
             "The ZIP is copied to local disk before extraction.")
    code(ARCHIVE_CHECK)
    code(PREVIEW)
    markdown("**Preview.** The preview shows tissues, regions in color and ignore in magenta. Mindboggle regions are "
             "manual DKT31 labels moved onto E4's cortex; charm regions are DK40 surface labels converted to DKT31. "
             "Run all continues; look at the saved `e5_label_review.png` on Drive afterwards. This is not an anatomical acceptance.")
    markdown("## 4 · Preprocess with E4's plan and the fixed split\n\nE4's frozen plan is reused with only the dataset name "
             "changed (1 mm, patch 160×128×112, batch 2), so E4's weights fit. Label 37 (ignore) is left out of the loss; "
             "the network predicts 37 channels. Runs once per experiment; both folds use it.")
    code(PREPROCESS)
    markdown("## 5 · Five-epoch pilots (fold 0, then fold 1)\n\nEach pilot starts from E4's weights and ends with the full "
             "validation. Finished pilots are skipped on a rerun. Pilot weights do not initialize the main run.")
    code(TRAIN_STAGE)
    markdown("## 6 · Timing estimate\n\nThe median pilot epoch time (after the first) estimates each 100-epoch run on this GPU.")
    code(TIMING)
    markdown("## 7 · 100-epoch fine-tuning (fold 0, then fold 1)\n\nRuns only when the switch thresholds are accepted. "
             "An interrupted run continues from its own last checkpoint (not E4's) when Run all is started again "
             "with the same experiment ID; finished folds are skipped.")
    code(MAIN)
    markdown("## 8 · Validation and delivery\n\nnnU-Net's validation Dice treats left and right as one region. The fold is chosen "
             "afterwards on NKI-TRT-20 with sides restored (`predict_e5.py` + `tools/brain_regions/mindboggle_score.py`), "
             "and only the chosen model is run once on OASIS-TRT-20. Keep the whole run folder.")
    code(SUMMARY)
    for i, cell in enumerate(cells):
        cell["id"] = f"e5-d005-{i:02d}"
    metadata = {"colab": {"name": "E5_Dataset005_Colab.ipynb", "provenance": []},
                "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                "language_info": {"name": "python"}, "accelerator": "GPU",
                "e5_embedded_sha256": {n: hashlib.sha256(s.encode()).hexdigest() for n, s in sources.items()}}
    return {"cells": cells, "metadata": metadata, "nbformat": 4, "nbformat_minor": 5}


if __name__ == "__main__":
    notebook = build()
    for c in notebook["cells"]:
        if c["cell_type"] == "code":
            compile(c["source"], c["id"], "exec")
    path = ROOT / "E5_Colab.ipynb"
    path.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(path)
