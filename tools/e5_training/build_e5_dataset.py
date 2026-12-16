"""Build Dataset005_E5DKT: E4 fine-tuned to DKT31 regions on Mindboggle-101's manual labels (D-006).

Steps (all data outside Git):

1. e4     Run E4 (tools/e1_training/demo.py) on every Mindboggle training and tuning subject. Its tissues
          become those subjects' tissue labels (tools/e5_training/e5_labels.py).
2. build  Write nnUNet_raw/Dataset005_E5DKT in RAS order (axis permutation and flips only, as E2/E4):
          the Mindboggle subjects with E4 tissues + manual DKT31 regions, and E4's 83 charm subjects with
          their DK40 labels converted to DKT31. Also writes the two-fold split and a manifest.

Split (D-006): fold 0 "manual" trains on Mindboggle MMRR-21, NKI-RS-22 and Extra-18 and validates on
NKI-TRT-20; fold 1 "mixed" adds E4's 67 charm training subjects to training and its 16 validation subjects
to validation. NKI-RS-22-3 and NKI-RS-22-14 are the same people as two NKI-TRT-20 subjects (README:
NKI_Rockland 1427581, 3808535) and are left out. OASIS-TRT-20, the test cohort, is never read here.

    python build_e5_dataset.py e4 --volumes MB_ROOT --model E4_MODEL_FOLDER --python NNUNET_PYTHON --out E4_RUNS
    python build_e5_dataset.py build --volumes MB_ROOT --e4-runs E4_RUNS --e4-raw DATASET004_RAS --out NNUNET_RAW
"""
import argparse
import csv
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import e5_labels as el  # noqa: E402

DATASET = "Dataset005_E5DKT"
TRAIN_COHORTS = ("MMRR-21", "NKI-RS-22", "Extra-18")
TUNE_COHORT = "NKI-TRT-20"
TEST_COHORT = "OASIS-TRT-20"
OVERLAP = ("NKI-RS-22-3", "NKI-RS-22-14")
E4_CONTRACT = json.loads((HERE.parent / "e4_training" / "e4_contract.json").read_text(encoding="utf-8"))
DEMO = HERE.parent / "e1_training" / "demo.py"
require = el.require


def _e2_helpers():
    spec = importlib.util.spec_from_file_location("_e5_e2_helpers", HERE.parent / "e2_training" / "e2_helpers.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def subjects(volumes, cohorts):
    """[(cohort, subject, folder)] with a T1 and manual labels, without the two overlap subjects."""
    require(TEST_COHORT not in cohorts, "The test cohort is not used for training data.")
    found = []
    for cohort in cohorts:
        root = Path(volumes) / f"{cohort}_volumes"
        require(root.is_dir(), f"{root} not found.")
        folders = sorted((p for p in root.iterdir() if p.is_dir()), key=lambda p: (len(p.name), p.name))
        for folder in folders:
            if folder.name in OVERLAP:
                continue
            require((folder / "t1weighted.nii.gz").is_file() and (folder / "labels.DKT31.manual.nii.gz").is_file(),
                    f"{folder}: T1 or manual labels missing.")
            found.append((cohort, folder.name, folder))
    return found


def splits(mindboggle, charm_train, charm_val):
    """Fold 0 manual, fold 1 mixed; `mindboggle` is [(cohort, case)]."""
    train = [s for c, s in mindboggle if c in TRAIN_COHORTS and s not in OVERLAP]
    tune = [s for c, s in mindboggle if c == TUNE_COHORT]
    require(train and tune, "Training and tuning cohorts are both required.")
    require(not set(train) & set(tune), "A case is in both training and tuning.")
    return [{"train": train, "val": tune},
            {"train": train + list(charm_train), "val": tune + list(charm_val)}]


def run_e4(volumes, model, python, out, cohorts=TRAIN_COHORTS + (TUNE_COHORT,)):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for cohort, subject, folder in subjects(volumes, cohorts):
        run = out / subject
        status = run / "status.json"
        if status.is_file() and json.loads(status.read_text()).get("state") == "completed":
            continue
        require(not run.exists(), f"{run} exists but did not complete; remove it or choose a new folder.")
        with (out / f"{subject}.log").open("w", encoding="utf-8") as log:
            code = subprocess.call([str(python), str(DEMO), "predict", "--mri", str(folder / "t1weighted.nii.gz"),
                                    "--out", str(run), "--experiment", "E4", "--model", str(model), "--device", "cuda"],
                                   stdout=log, stderr=subprocess.STDOUT)
        require(code == 0, f"E4 failed on {subject}; see {out / (subject + '.log')}.")
        print(f"E4 {subject}", flush=True)


def _save(values, reference, path):
    import nibabel as nib
    image = nib.Nifti1Image(values.astype(np.uint8), reference.affine, reference.header)
    image.set_data_dtype(np.uint8)
    image.header.set_slope_inter(1, 0)
    path.parent.mkdir(parents=True, exist_ok=True)
    nib.save(image, str(path))


def build(volumes, e4_runs, e4_raw, out):
    import nibabel as nib
    helpers = _e2_helpers()
    target = Path(out) / DATASET
    require(not target.exists(), f"{target} already exists; choose a new folder.")
    partial = Path(out) / f".partial_{DATASET}"
    require(not partial.exists(), f"{partial} is left from an interrupted run; remove it first.")
    labels = el.dkt.dkt_labels(E4_CONTRACT["labels"])
    e4_labels = E4_CONTRACT["labels"]
    rows, mindboggle = [], []
    for cohort, subject, folder in subjects(volumes, TRAIN_COHORTS + (TUNE_COHORT,)):
        mindboggle.append((cohort, subject))
        run = Path(e4_runs) / subject
        t1 = nib.load(str(folder / "t1weighted.nii.gz"))
        manual = nib.load(str(folder / "labels.DKT31.manual.nii.gz"))
        pred_image = nib.load(str(run / "prediction_regions.nii.gz"))
        run_labels = json.loads((run / "region_labels.json").read_text())["labels"]
        require(run_labels == e4_labels, f"{subject}: E4 run labels differ from the E4 contract.")
        for other in (manual, pred_image):
            require(other.shape == t1.shape and np.allclose(other.affine, t1.affine, atol=1e-3), f"{subject}: grids differ.")
        values, counts = el.mindboggle_labels(np.asarray(pred_image.dataobj), e4_labels, np.asarray(manual.dataobj),
                                              labels, t1.affine)
        source = partial / "source" / f"{subject}.nii.gz"
        _save(values, t1, source)
        image_codes, transform = helpers._to_ras(folder / "t1weighted.nii.gz", partial / "imagesTr" / f"{subject}_0000.nii.gz")
        label_codes, label_transform = helpers._to_ras(source, partial / "labelsTr" / f"{subject}.nii.gz")
        require(image_codes == label_codes and transform == label_transform, f"{subject}: image and labels moved differently.")
        source.unlink()
        rows.append({"case_id": subject, "source": "Mindboggle", "cohort": cohort, "axis_codes": image_codes, **counts})
        print(f"{subject}: manual cortex covered {counts['manual_covered']:.3f}", flush=True)
    raw = Path(e4_raw)
    for case in E4_CONTRACT["train"] + E4_CONTRACT["val"]:
        label_image = nib.load(str(raw / "labelsTr" / f"{case}.nii.gz"))
        image_path = raw / "imagesTr" / f"{case}_0000.nii.gz"
        require("".join(nib.aff2axcodes(label_image.affine)) == "RAS", f"{case}: E4 raw labels are not RAS.")
        values, _ = el.charm_labels(np.asarray(label_image.dataobj), e4_labels, label_image.header.get_zooms()[:3])
        _save(values, label_image, partial / "labelsTr" / f"{case}.nii.gz")
        (partial / "imagesTr" / image_path.name).write_bytes(image_path.read_bytes())
        rows.append({"case_id": case, "source": "charm (E4)", "cohort": "IXI" if case.startswith("IXI") else "MultiAxial",
                     "axis_codes": "RAS", "ignore_voxels": int((values == labels["ignore"]).sum())})
        print(f"{case}: DK40 -> DKT31", flush=True)
    folds = splits(mindboggle, E4_CONTRACT["train"], E4_CONTRACT["val"])
    cases = sorted({c for fold in folds for part in fold.values() for c in part})
    require(cases == sorted(r["case_id"] for r in rows), "Split cases differ from the written cases.")
    if (partial / "source").exists():
        (partial / "source").rmdir()
    (partial / "dataset.json").write_text(json.dumps({"channel_names": {"0": "T1"}, "labels": labels,
                                                      "numTraining": len(rows), "file_ending": ".nii.gz"}, indent=2) + "\n")
    partial.rename(target)
    (Path(out) / "e5_splits_final.json").write_text(json.dumps(folds, indent=2) + "\n", encoding="utf-8")
    fields = sorted({key for row in rows for key in row}, key=lambda k: (k != "case_id", k))
    with (Path(out) / "e5_manifest.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"{target}: {len(rows)} cases; fold 0 {len(folds[0]['train'])}/{len(folds[0]['val'])}, "
          f"fold 1 {len(folds[1]['train'])}/{len(folds[1]['val'])} (train/val)")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    e4 = commands.add_parser("e4")
    e4.add_argument("--volumes", type=Path, required=True, help="Folder holding <cohort>_volumes folders")
    e4.add_argument("--model", type=Path, required=True, help="E4 model folder (trainer__plans__3d_fullres)")
    e4.add_argument("--python", type=Path, required=True, help="The nnU-Net environment's python")
    e4.add_argument("--out", type=Path, required=True)
    b = commands.add_parser("build")
    b.add_argument("--volumes", type=Path, required=True)
    b.add_argument("--e4-runs", type=Path, required=True)
    b.add_argument("--e4-raw", type=Path, required=True, help="E4's RAS nnUNet_raw/Dataset004_E4Regions")
    b.add_argument("--out", type=Path, required=True, help="nnUNet_raw folder for Dataset005")
    args = parser.parse_args(argv)
    if args.command == "e4":
        run_e4(args.volumes, args.model, args.python, args.out)
    else:
        build(args.volumes, args.e4_runs, args.e4_raw, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
