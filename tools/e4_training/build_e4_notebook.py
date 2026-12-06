"""Build the Dataset004 E4 (tissues + cortical regions) notebook from the E2 Colab workflow, as E3 does."""
import hashlib
import importlib.util
import json
from pathlib import Path
import textwrap

ROOT = Path(__file__).resolve().parent
E2 = ROOT.parent / "e2_training"
OWN = ("e4_data.py", "e4_helpers.py", "trainers_e4.py", "e4_contract.json", "e4_plans.json")


def build():
    spec = importlib.util.spec_from_file_location("e4_base_notebook", E2 / "build_e2_notebook.py")
    module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    notebook = module.build()
    sources = {name: p.read_text(encoding="utf-8") for name, p in module.EMBEDDED_FILES.items()
               if name not in ("trainers_e2.py", "e2_contract.json")}
    for name in OWN:
        sources[name] = (ROOT / name).read_text(encoding="utf-8")
    contract = json.loads(sources["e4_contract.json"])
    cases = len(contract["train"]) + len(contract["val"])

    for cell in notebook["cells"]:
        s = cell["source"]
        if cell["cell_type"] == "markdown":
            continue
        s = s.replace("ACKNOWLEDGE_E2_DATA", "ACKNOWLEDGE_E4_DATA")
        s = s.replace("nnUNetTrainer_E2Smoke", "nnUNetTrainer_E4Smoke").replace("nnUNetTrainer_E2Preliminary", "nnUNetTrainer_E4Preliminary")
        s = s.replace("/content/e2_tools", "/content/e4_tools")
        if "EXPERIMENT_ID = " in s:
            s = s.replace('ARCHIVE = Path("/content/drive/MyDrive/TMS_E2/handoff_k2_e2.zip")',
                          'ARCHIVE = Path("/content/drive/MyDrive/TMS_E4/handoff_e4.zip")\nARCHIVE_SHA256_FILE = Path(str(ARCHIVE) + ".sha256")')
            s = s.replace('"/content/drive/MyDrive/TMS_E2/runs"', '"/content/drive/MyDrive/TMS_E4/runs"')
            s = s.replace('"E2_L4_001"', '"E4_Dataset004_001"').replace('"/content/e2_work"', '"/content/e4_dataset004_work"')
            s = s.replace('"/content/e2-venv"', '"/content/e4-dataset004-venv"').replace('AUGMENTATION_WORKERS = 2', 'AUGMENTATION_WORKERS = 4')
            s += '\nassert CANONICALIZE_TO_RAS, "Keep E2-compatible RAS preparation enabled."\n'
        elif s.startswith('assert sys.platform'):
            s = s.replace('handoff_k2_e2.zip', 'handoff_e4.zip').replace('TMS_E2', 'TMS_E4')
            s += '\nassert ARCHIVE_SHA256_FILE.is_file(), "Wait for both ZIP and .sha256 to finish uploading."\n'
        elif s.startswith('# Gömülü, sürümlü yardımcılar.'):
            s = ("# Reviewed embedded sources; no archive file is executed.\n" + f"EMBEDDED = {sources!r}\n" + textwrap.dedent('''
                import hashlib
                for name, source in EMBEDDED.items():
                    (TOOLS / name).write_text(source, encoding="utf-8")
                sys.path.insert(0, str(TOOLS))
                for module_name in ("e4_data", "e4_helpers", "colab_helpers"):
                    sys.modules.pop(module_name, None)  # Reload this notebook's embedded helper versions.
                from e4_data import extract_handoff, install_split, require, sha256, verify_sidecar, DATASET, DATASET_ID
                from e4_helpers import training_command, validation_complete, subgroup_metrics
                from colab_helpers import record_run, run_logged
                CONTRACT = json.loads(EMBEDDED["e4_contract.json"])
                LABEL_NAMES = {str(v): k for k, v in CONTRACT["labels"].items()}
                LOCK_SHA256 = sha256(TOOLS / "requirements-colab.lock.txt")
                TRAINER_SHA256 = sha256(TOOLS / "trainers_e4.py")
                CONTRACT_SHA256 = sha256(TOOLS / "e4_contract.json")
                require(LOCK_SHA256 == CONTRACT["lock_sha256"], "Pinned dependency lock changed.")
                verify_sidecar(ARCHIVE_SHA256_FILE, CONTRACT["archive_sha256"])
                print(f"Dataset004: {len(CONTRACT['train'])} train / {len(CONTRACT['val'])} validation; 5 tissues + 34 regions; ignore=40.")
            ''').lstrip())
        elif 'trainer_path = Path(' in s:
            start, end = s.index('trainer_path = Path('), s.index('ENV = os.environ.copy()')
            s = s[:start] + textwrap.dedent('''
                trainer_path = Path(subprocess.check_output([str(PYTHON), "-c",
                    "from pathlib import Path; import nnunetv2; print(Path(nnunetv2.__file__).parent / 'training/nnUNetTrainer/variants/training_length/nnUNetTrainer_E4.py')"], text=True).strip().splitlines()[-1])
                if trainer_path.exists():
                    require(trainer_path.read_text(encoding="utf-8") == EMBEDDED["trainers_e4.py"], "Installed trainer differs; use a fresh E4 environment.")
                else:
                    trainer_path.write_text(EMBEDDED["trainers_e4.py"], encoding="utf-8")
            ''').lstrip() + s[end:]
        elif s.startswith('layout = extract_handoff'):
            s = textwrap.dedent(f'''
                verify_sidecar(ARCHIVE_SHA256_FILE, CONTRACT["archive_sha256"])
                local_archive = WORK / CONTRACT["archive"]
                if not local_archive.is_file():
                    partial = local_archive.with_suffix(".partial")
                    print("Copying uploaded E4 archive to local Colab disk...", flush=True)
                    shutil.copyfile(ARCHIVE, partial)
                    require(sha256(partial) == CONTRACT["archive_sha256"], "Uploaded ZIP incomplete or different; checksum failed.")
                    partial.replace(local_archive)
                layout = extract_handoff(local_archive, DATA, CONTRACT["archive_sha256"])
                contract_path = TOOLS / "e4_contract.json"
                stamp = str(time.time_ns())
                run_logged([str(PYTHON), str(TOOLS / "e4_data.py"), "audit", str(layout["dataset"]), str(layout["splits"]),
                            str(contract_path), str(WORK / "audit_source.json")], RESULTS / "logs" / f"audit_source_{{stamp}}.log", ENV)
                source_report = json.loads((WORK / "audit_source.json").read_text())
                require(source_report["dataset_sha256"] == CONTRACT["source_dataset_sha256"], "Source E4 dataset fingerprint changed.")
                require(source_report["split_sha256"] == CONTRACT["split_sha256"], "Fixed E4 split changed.")
                shutil.copyfile(WORK / "audit_source.json", RESULTS / f"audit_source_{{stamp}}.json")
                if not (RAS_RAW / DATASET).exists():
                    run_logged([str(PYTHON), str(TOOLS / "e4_data.py"), "ras", str(layout["dataset"]), str(RAS_RAW),
                                str(WORK / "orientation_changes.json")], RESULTS / "logs" / f"ras_{{stamp}}.log", ENV)
                TRAIN_DATASET = RAS_RAW / DATASET
                shutil.copyfile(WORK / "orientation_changes.json", RESULTS / f"orientation_changes_{{stamp}}.json")
                run_logged([str(PYTHON), str(TOOLS / "e4_data.py"), "audit", str(TRAIN_DATASET), str(layout["splits"]),
                            str(contract_path), str(WORK / "audit_train.json")], RESULTS / "logs" / f"audit_train_{{stamp}}.log", ENV)
                report = json.loads((WORK / "audit_train.json").read_text())
                require(report["semantic_dataset_sha256"] == CONTRACT["ras_semantic_sha256"], "Prepared RAS values/grid differ from reviewed E4 data.")
                require(report["axis_codes"] == {{"RAS": {cases}}}, "Every E4 entry must be RAS.")
                shutil.copyfile(WORK / "audit_train.json", RESULTS / f"audit_train_{{stamp}}.json")
                print("All E4 split/grid/label/manifest checks passed:", report["axis_codes"])
            ''').lstrip()
        elif 'train_ids = CONTRACT["train"]' in s:
            s = s.replace('"e2_label_review.png"', '"e4_label_review.png"').replace('"e2_helpers.py"', '"e4_data.py"')
        elif s.startswith('require(ACKNOWLEDGE_E4_DATA'):
            s = textwrap.dedent('''
                require(ACKNOWLEDGE_E4_DATA, "Review the source notes and preview, then set ACKNOWLEDGE_E4_DATA = True.")
                frozen_plan = TOOLS / "e4_plans.json"
                require(sha256(frozen_plan) == CONTRACT["plans_sha256"], "E4 plan hash changed.")
                marker = PREPROCESSED / ".e4_dataset004_input_sha256"
                preprocessing_key = hashlib.sha256((report["semantic_dataset_sha256"] + LOCK_SHA256 + sha256(frozen_plan)).encode()).hexdigest()
                plan_path = PREPROCESSED / DATASET / "nnUNetPlans.json"
                if marker.is_file():
                    require(marker.read_text().strip() == preprocessing_key and sha256(plan_path) == CONTRACT["plans_sha256"], "Cached preprocessing differs.")
                else:
                    run_logged([str(VENV / "bin/nnUNetv2_extract_fingerprint"), "-d", DATASET_ID, "--verify_dataset_integrity", "-np", "1"],
                               RESULTS / "logs" / f"fingerprint_{time.time_ns()}.log", ENV)
                    plan_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(TRAIN_DATASET / "dataset.json", plan_path.parent / "dataset.json")
                    shutil.copyfile(frozen_plan, plan_path)
                    run_logged([str(VENV / "bin/nnUNetv2_preprocess"), "-d", DATASET_ID, "-c", "3d_fullres", "-np", "1"],
                               RESULTS / "logs" / f"preprocess_{time.time_ns()}.log", ENV)
                    marker.write_text(preprocessing_key + "\\n")
                split_hash = install_split(layout["splits"], PREPROCESSED)
                require(split_hash == CONTRACT["split_sha256"], "Installed fixed split changed.")
                plans = json.loads(plan_path.read_text())
                print(json.dumps(plans["configurations"]["3d_fullres"], indent=2))
                contract = {"experiment": "E4", "dataset": DATASET, "initialization": "random_seed_42",
                    "archive_sha256": CONTRACT["archive_sha256"], "source_dataset_sha256": source_report["dataset_sha256"],
                    "dataset_sha256": report["semantic_dataset_sha256"], "fingerprint_kind": "decoded_values_and_grid",
                    "split_sha256": split_hash, "plans_sha256": sha256(plan_path),
                    "lock_sha256": LOCK_SHA256, "trainer_sha256": TRAINER_SHA256, "e4_contract_sha256": CONTRACT_SHA256,
                    "data_helpers_sha256": sha256(TOOLS / "e4_data.py"), "run_helpers_sha256": sha256(TOOLS / "e4_helpers.py"),
                    "base_helpers_sha256": sha256(TOOLS / "e2_helpers.py"), "sampling": "uniform_over_entries", "ignore_label": 40,
                    "tissue_labels": 5, "region_labels": 34, "regions_without_hemisphere": True,
                    "train_entries": len(CONTRACT["train"]), "validation_subjects": len(CONTRACT["val"]), "canonicalized_to_ras": True,
                    "configuration": "3d_fullres", "fold": 0, "nnunetv2": "2.8.1", "torch": "2.6.0+cu124", "seed": 42,
                    "augmentation_workers": AUGMENTATION_WORKERS, "torch_compile": False, "preliminary_only": True,
                    "test_accessed": False}
                record_run(RESULTS / "experiment_contract.json", contract)
                for path in (plan_path, PREPROCESSED / DATASET / "dataset_fingerprint.json", TRAIN_DATASET / "dataset.json", layout["splits"],
                             layout["splits"].parent / "e4_manifest.csv", *[TOOLS / n for n in EMBEDDED]):
                    target = RESULTS / path.name
                    if target.exists():
                        require(sha256(target) == sha256(path), f"Saved evidence changed: {path.name}; use a new experiment ID.")
                    else:
                        shutil.copyfile(path, target)
            ''').lstrip()
        elif s.startswith('def train_stage'):
            anchor = '    record_run(RESULTS / "experiment_contract.json", contract)'
            if s.count(anchor) != 1:
                raise ValueError("E2 stage changed; review pilot guard adapter.")
            s = s.replace(anchor, textwrap.indent(textwrap.dedent('''
                if trainer == "nnUNetTrainer_E4Preliminary" and not resume:
                    pilot = RESULTS / DATASET / "nnUNetTrainer_E4Smoke__nnUNetPlans__3d_fullres/fold_0"
                    require(validation_complete(pilot, CONTRACT["val"]) and (pilot / "checkpoint_final.pth").is_file(),
                            "Complete the E4 five-epoch pilot before the fresh 100-epoch run.")
                record_run(RESULTS / "experiment_contract.json", contract)
            ''').strip(), '    '))
        elif s.startswith('final_folder = train_stage'):
            s = textwrap.dedent('''
                final_folder = train_stage("nnUNetTrainer_E4Preliminary", RUN_100_EPOCH_PRELIMINARY, RESUME_PRELIMINARY)
                if final_folder is not None:
                    checkpoint = final_folder / "checkpoint_final.pth"
                    require(checkpoint.is_file() and checkpoint.stat().st_size > 0, "Final checkpoint missing; runtime left active.")
                    require(validation_complete(final_folder, CONTRACT["val"]), "Final validation identities/metrics incomplete; runtime left active.")
                    metrics = json.loads((final_folder / "validation/summary.json").read_text())
                    groups = subgroup_metrics(metrics, CONTRACT["val"], LABEL_NAMES)
                    (RESULTS / "validation_subgroups.json").write_text(json.dumps(groups, indent=2) + "\\n")
                    (RESULTS / "run_success.json").write_text(json.dumps({"experiment": "E4", "dataset": DATASET,
                        "checkpoint": str(checkpoint), "validation_cases": len(CONTRACT["val"]), "foreground_mean": metrics["foreground_mean"],
                        "runtime_release_requested": RELEASE_RUNTIME_WHEN_DONE}, indent=2) + "\\n")
                    print("Raw E4 validation saved:", metrics["foreground_mean"], json.dumps(groups, indent=2), flush=True)
                    if RELEASE_RUNTIME_WHEN_DONE:
                        from google.colab import runtime
                        runtime.unassign()
            ''').lstrip()
        elif s.startswith('folder = RESULTS / DATASET'):
            s = s.replace('validation_complete(folder, 16)', 'validation_complete(folder, CONTRACT["val"])')
            s = s.replace('metrics = json.loads((folder / "validation/summary.json").read_text())',
                          'metrics = json.loads((folder / "validation/summary.json").read_text())\n    print(json.dumps(subgroup_metrics(metrics, CONTRACT["val"], LABEL_NAMES), indent=2))')
        cell["source"] = s

    headings = {
        1: "Drive connection\n\nWait for both uploads, then mount the account containing `TMS_E4/handoff_e4.zip` and `.sha256`.",
        2: "Pinned training environment\n\nSame Python 3.11, nnU-Net 2.8.1 and torch 2.6.0+cu124 as E2/E3. Embedded sources are reviewed code; archive contents are data only.",
        3: "Verify the E4 archive and prepare RAS\n\nChecks cover the checksum, the fixed E2 split, integer labels 0–40, aligned grids and the per-case region/ignore volumes in the manifest. The ZIP is copied locally before extraction. Every image and label is losslessly reoriented to RAS.",
        4: "Preprocess with the E2 architecture and fixed split\n\nReview the preview and run `ACKNOWLEDGE_E4_DATA = True` first. The saved E2/E3 plan is reused with only its dataset name changed to Dataset004: 1 mm, patch 160×128×112, batch 2. Label 40 (ignore) is excluded by standard nnU-Net loss; the network predicts 40 channels: background, 5 tissues and 34 regions.",
        5: "Required five-epoch GPU pilot\n\nSet `RUN_5_EPOCH_PILOT = True`, run the next cell and wait for all five epochs plus all 16 validation outputs. Check finite losses and a final checkpoint. Pilot weights do not initialize the main run.",
        6: "Pilot timing estimate\n\nThe median post-first-epoch time estimates the 100-epoch loop. More output channels than E2 can make epochs slightly longer.",
        7: "Main 100-epoch E4 run\n\nSet `RUN_5_EPOCH_PILOT = False`, `RUN_100_EPOCH_PRELIMINARY = True`, and run this cell after pilot completion. Optional `RELEASE_RUNTIME_WHEN_DONE = True` requests runtime release after verified success. For the same interrupted run, keep the experiment ID and set `RESUME_PRELIMINARY = True`.",
        8: "Final validation and delivery\n\nUse full-volume final Dice, not epoch pseudo-Dice. References are charm-derived (E2 tissues, charm surface regions), not independent truth. `validation_subgroups.json` reports tissues, other gray matter and region Dice per source. Preserve the whole run folder.",
    }
    for cell in notebook["cells"]:
        if cell["cell_type"] != "markdown":
            continue
        s = cell["source"]
        if s.startswith('# E2'):
            s = """# E4 · Dataset004_E4Regions / Colab training

Proposal "Yol 2" (EXP-011): one model predicts the tissues **and** the 34 DK40 cortical regions.

Data: `handoff_e4.zip`, the 83 E2 subjects with **E2's fixed 67/16 split** and unchanged E2 images.
Labels: 0 background, 1 skin, 2 skull, 3 CSF, 4 other gray matter, 5 white matter, **6–39 cortical regions
without hemisphere** (nnU-Net mirrors left/right; the side is recovered later from the midline), **40 ignore**
(gray matter that charm's surfaces did not reach). No test or calibration data is included.

Same E2 environment, architecture, seed 42, 100 epochs, batch 2, four augmentation workers, checkpoint every
epoch, random initialization. **All training switches start off.**

1. Upload ZIP + SHA to `My Drive/TMS_E4/`.
2. Upload this notebook to Colab, choose NVIDIA L4/A100 and run setup/audit/preview.
3. Acknowledge the data, preprocess, complete the five-epoch pilot, then enable the main run.
4. Results: `My Drive/TMS_E4/runs/E4_Dataset004_001/`.

Known limitation: in MultiAxial stroke cases charm's left cortex is thin, and the labels keep it (EXP-011).
Colab setup/idle time also consumes GPU credits.
"""
        elif s.startswith('## '):
            section = int(s[3])
            s = f"## {section} · {headings[section]}\n"
        elif s.startswith('**Veri inceleme'):
            s = "**Data acknowledgement.** The preview shows tissues, regions in color and ignore in magenta. References are charm-based, not independent manual truth. Inspect the notes and preview, then run `ACKNOWLEDGE_E4_DATA = True`. This does not constitute anatomical acceptance.\n"
        elif s.startswith('Kaynaklar:'):
            s = "Sources: E2 workflow `tools/e2_training`; labels `tools/nnunet_prep/prepare_regions.py`; package `tools/e4_training/build_e4_package.py`; generator `tools/e4_training/build_e4_notebook.py`.\n"
        cell["source"] = s
    notebook["metadata"]["colab"]["name"] = "E4_Dataset004_Colab.ipynb"
    notebook["metadata"].pop("e2_embedded_sha256", None)
    notebook["metadata"]["e4_embedded_sha256"] = {n: hashlib.sha256(s.encode()).hexdigest() for n, s in sources.items()}
    for i, cell in enumerate(notebook["cells"]):
        cell["id"] = f"e4-d004-{i:02d}"
    return notebook


if __name__ == "__main__":
    notebook = build()
    for c in notebook["cells"]:
        if c["cell_type"] == "code":
            compile(c["source"], c["id"], "exec")
    path = ROOT / "E4_Colab.ipynb"
    path.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(path)
