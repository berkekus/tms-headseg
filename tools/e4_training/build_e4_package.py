"""Build the E4 Colab handoff (Dataset004_E4Regions) and its reviewed contract.

Inputs (outside Git): E2's raw Dataset002 (images, unchanged) and the tissue + region labels from
tools/nnunet_prep/prepare_regions.py (EXP-011). The split is E2's fixed 67/16 split.

The archive is then checked here exactly as the Colab notebook will check it: extraction with the
published hash, source audit, lossless RAS copy and RAS audit. The resulting hashes go into the contract.

    python tools/e4_training/build_e4_package.py --e2 E2_RAW_DATASET --labels REGION_LABELS --out NEW_FOLDER
"""
import argparse
import csv
import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import e4_data  # noqa: E402

ARCHIVE = "handoff_e4.zip"
E2_CONTRACT = HERE.parent / "e2_training" / "e2_contract.json"
E3_CONTRACT = HERE.parent / "e3_training" / "e3_contract.json"
E3_PLANS = HERE.parent / "e3_training" / "e3_plans.json"
PLANS = HERE / "e4_plans.json"


def write_plans():
    plans = json.loads(E3_PLANS.read_text(encoding="utf-8"))
    plans["dataset_name"] = e4_data.DATASET
    text = json.dumps(plans, indent=2) + "\n"
    if not PLANS.is_file() or PLANS.read_text(encoding="utf-8") != text:
        PLANS.write_text(text, encoding="utf-8")
    return e4_data.sha256(PLANS)


def stage(e2_dataset, labels_dir, staging, train, val):
    """Write the archive tree; returns the dataset labels."""
    import nibabel as nib
    import numpy as np
    raw = staging / "nnUNet_raw" / e4_data.DATASET
    pre = staging / "nnUNet_preprocessed" / e4_data.DATASET
    for folder in (raw / "imagesTr", raw / "labelsTr", pre):
        folder.mkdir(parents=True)
    with (labels_dir / "manifest.csv").open(encoding="utf-8") as f:
        rows = {r["subject"]: r for r in csv.DictReader(f)}
    cases = train + val
    e4_data.require(set(rows) == set(cases), f"Labels cover {len(rows)} subjects, not the 83 E2 subjects.")
    for case in cases:
        image = e2_dataset / "imagesTr" / f"{case}_0000.nii.gz"
        label = labels_dir / "labelsTr" / f"{case}.nii.gz"
        a, b = nib.load(str(image)), nib.load(str(label))
        e4_data.require(a.shape == b.shape and np.allclose(a.affine, b.affine, atol=1e-3), f"{case}: image and labels differ in grid.")
        shutil.copyfile(image, raw / "imagesTr" / image.name)
        shutil.copyfile(label, raw / "labelsTr" / label.name)
    metadata = json.loads((labels_dir / "dataset.json").read_text(encoding="utf-8"))
    labels = metadata["labels"]
    e4_data.check_labels(labels)
    (raw / "dataset.json").write_text(json.dumps({"channel_names": {"0": "T1"}, "labels": labels, "numTraining": len(cases),
                                                  "file_ending": ".nii.gz"}, indent=2) + "\n", encoding="utf-8")
    (pre / "splits_final.json").write_text(json.dumps([{"train": train, "val": val}], indent=2) + "\n", encoding="utf-8")
    with (pre / "e4_manifest.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["case_id", "split", "source", "region_ml", "other_gm_ml", "ignore_ml"])
        for case in cases:
            r = rows[case]
            writer.writerow([case, "train" if case in train else "val", r["cohort"], r["region_ml"], r["other_gm_ml"], r["ignore_ml"]])
    return labels


def write_zip(staging, archive):
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_STORED) as z:
        for path in sorted(p for p in staging.rglob("*") if p.is_file()):
            z.write(path, path.relative_to(staging).as_posix())
    digest = e4_data.sha256(archive)
    Path(str(archive) + ".sha256").write_text(f"{digest}  {archive.name}\n", encoding="utf-8")
    return digest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--e2", type=Path, required=True, help="E2 raw dataset folder (Dataset002_E2Charm)")
    parser.add_argument("--labels", type=Path, required=True, help="prepare_regions.py output with all 83 subjects")
    parser.add_argument("--out", type=Path, required=True, help="New, empty folder outside Git")
    parser.add_argument("--contract-out", type=Path, default=HERE / "e4_contract.json")
    args = parser.parse_args(argv)
    if args.out.exists() and any(args.out.iterdir()):
        raise SystemExit(f"{args.out} is not empty; choose a new folder.")
    args.out.mkdir(parents=True, exist_ok=True)
    e2 = json.loads(E2_CONTRACT.read_text(encoding="utf-8"))
    train, val = list(e2["train"]), list(e2["val"])
    plans_sha = write_plans()

    staging = args.out / "staging"
    labels = stage(args.e2, args.labels, staging, train, val)
    archive = args.out / ARCHIVE
    digest = write_zip(staging, archive)
    split_path = staging / "nnUNet_preprocessed" / e4_data.DATASET / "splits_final.json"
    contract = {"experiment": "E4", "dataset": e4_data.DATASET, "archive": ARCHIVE, "archive_sha256": digest,
                "labels": labels, "train": train, "val": val, "sampling": "uniform_over_entries",
                "initialization": "random_seed_42", "epochs": 100,
                "manifest_sha256": e4_data.sha256(split_path.parent / "e4_manifest.csv"),
                "split_sha256": e4_data.sha256(split_path), "plans_sha256": plans_sha,
                "lock_sha256": json.loads(E3_CONTRACT.read_text(encoding="utf-8"))["lock_sha256"]}

    # Same checks as the notebook: extract by hash, audit the source, RAS copy, audit RAS.
    with tempfile.TemporaryDirectory(dir=args.out) as work:
        work = Path(work)
        layout = e4_data.extract_handoff(archive, work / "data", digest)
        source = e4_data.audit(layout["dataset"], layout["splits"], contract)
        e4_data.write_ras_dataset(layout["dataset"], work / "ras")
        ras = e4_data.audit(work / "ras" / e4_data.DATASET, layout["splits"], contract)
        e4_data.require(ras["axis_codes"] == {"RAS": len(train) + len(val)}, f"RAS copy is not all RAS: {ras['axis_codes']}")
    contract.update({"source_dataset_sha256": source["dataset_sha256"], "ras_semantic_sha256": ras["semantic_dataset_sha256"]})
    args.contract_out.write_text(json.dumps(contract, indent=2) + "\n", encoding="utf-8")
    shutil.rmtree(staging)
    print(f"{archive} ({archive.stat().st_size / 1e9:.2f} GB), SHA-256 {digest}")
    print(f"Source axes {source['axis_codes']}; RAS {ras['axis_codes']}; contract {args.contract_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
