"""Build the E5 Colab handoff (Dataset005_E5DKT plus E4's starting weights) and its reviewed contract.

Inputs (outside Git): the nnUNet_raw folder written by build_e5_dataset.py (Dataset005_E5DKT, e5_splits_final.json,
e5_manifest.csv) and E4's final checkpoint. The archive is then checked here exactly as the Colab notebook will
check it (extraction by the published hash, then the audit); the resulting hashes go into e5_contract.json.

    python tools/e5_training/build_e5_package.py --raw E5_NNUNET_RAW --e4-checkpoint E4_CHECKPOINT --out NEW_FOLDER

The OASIS-TRT-20 test cohort is never part of the package.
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
import e5_data  # noqa: E402

ARCHIVE = "handoff_e5.zip"
PRETRAINED = "pretrained/e4_checkpoint_final.pth"
E4_CONTRACT = HERE.parent / "e4_training" / "e4_contract.json"
E4_PLANS = HERE.parent / "e4_training" / "e4_plans.json"
PLANS = HERE / "e5_plans.json"
CONTRACT = HERE / "e5_contract.json"


def write_plans():
    """E4's frozen plan with only the dataset name changed (same architecture, so E4 weights fit)."""
    plans = json.loads(E4_PLANS.read_text(encoding="utf-8"))
    plans["dataset_name"] = e5_data.DATASET
    # LF on every platform: the notebook embeds the text and Colab writes it with LF, so the hash must match that.
    data = (json.dumps(plans, indent=2) + "\n").encode("utf-8")
    if not PLANS.is_file() or PLANS.read_bytes() != data:
        PLANS.write_bytes(data)
    return e5_data.sha256(PLANS)


def stage(raw, checkpoint, staging):
    """Write the archive tree; returns (labels, folds, sources)."""
    source = raw / e5_data.DATASET
    metadata = json.loads((source / "dataset.json").read_text(encoding="utf-8"))
    e5_data.check_labels(metadata["labels"])
    folds = json.loads((raw / "e5_splits_final.json").read_text(encoding="utf-8"))
    cases = e5_data.check_folds(folds)
    with (raw / "e5_manifest.csv").open(newline="", encoding="utf-8") as f:
        sources = {row["case_id"]: row["cohort"] for row in csv.DictReader(f)}
    e5_data.require(set(sources) == cases, "Manifest cases differ from the split.")
    target = staging / "nnUNet_raw" / e5_data.DATASET
    pre = staging / "nnUNet_preprocessed" / e5_data.DATASET
    for folder in (target / "imagesTr", target / "labelsTr", pre, staging / Path(PRETRAINED).parent):
        folder.mkdir(parents=True)
    for case in sorted(cases):
        shutil.copyfile(source / "imagesTr" / f"{case}_0000.nii.gz", target / "imagesTr" / f"{case}_0000.nii.gz")
        shutil.copyfile(source / "labelsTr" / f"{case}.nii.gz", target / "labelsTr" / f"{case}.nii.gz")
    shutil.copyfile(source / "dataset.json", target / "dataset.json")
    shutil.copyfile(raw / "e5_splits_final.json", pre / "splits_final.json")
    shutil.copyfile(raw / "e5_manifest.csv", pre / "e5_manifest.csv")
    shutil.copyfile(checkpoint, staging / PRETRAINED)
    return metadata["labels"], folds, sources


def write_zip(staging, archive):
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_STORED) as z:
        for path in sorted(p for p in staging.rglob("*") if p.is_file()):
            z.write(path, path.relative_to(staging).as_posix())
    digest = e5_data.sha256(archive)
    Path(str(archive) + ".sha256").write_text(f"{digest}  {archive.name}\n", encoding="utf-8")
    return digest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw", type=Path, required=True, help="nnUNet_raw folder written by build_e5_dataset.py")
    parser.add_argument("--e4-checkpoint", type=Path, required=True, help="E4 fold_0/checkpoint_final.pth")
    parser.add_argument("--out", type=Path, required=True, help="New, empty folder outside Git")
    parser.add_argument("--contract-out", type=Path, default=CONTRACT)
    args = parser.parse_args(argv)
    if args.out.exists() and any(args.out.iterdir()):
        raise SystemExit(f"{args.out} is not empty; choose a new folder.")
    e5_data.require(args.e4_checkpoint.is_file() and zipfile.is_zipfile(args.e4_checkpoint), "E4 checkpoint missing or incomplete.")
    args.out.mkdir(parents=True, exist_ok=True)
    plans_sha = write_plans()

    staging = args.out / "staging"
    labels, folds, sources = stage(args.raw, args.e4_checkpoint, staging)
    archive = args.out / ARCHIVE
    digest = write_zip(staging, archive)
    split_path = staging / "nnUNet_preprocessed" / e5_data.DATASET / "splits_final.json"
    contract = {"experiment": "E5", "dataset": e5_data.DATASET, "archive": ARCHIVE, "archive_sha256": digest,
                "labels": labels, "folds": folds, "sources": sources,
                "fold_names": ["manual Mindboggle", "manual Mindboggle + charm (E4 cases)"],
                "tuning_cohort": "NKI-TRT-20", "test_cohort_excluded": e5_data.TEST_PREFIX,
                "sampling": "uniform_over_entries", "initialization": "E4 checkpoint_final, output heads re-initialized",
                "epochs": 100, "pretrained": PRETRAINED, "pretrained_sha256": e5_data.sha256(staging / PRETRAINED),
                "manifest_sha256": e5_data.sha256(split_path.parent / "e5_manifest.csv"),
                "split_sha256": e5_data.sha256(split_path), "plans_sha256": plans_sha,
                "lock_sha256": json.loads(E4_CONTRACT.read_text(encoding="utf-8"))["lock_sha256"]}

    # Same checks as the notebook: extract by hash, then audit.
    with tempfile.TemporaryDirectory(dir=args.out) as work:
        layout = e5_data.extract_handoff(archive, Path(work) / "data", digest)
        report = e5_data.audit(layout["dataset"], layout["splits"], contract)
        e5_data.require(report["axis_codes"] == {"RAS": len(sources)}, f"Not all RAS: {report['axis_codes']}")
        e5_data.require(e5_data.sha256(layout["raw"].parent / PRETRAINED) == contract["pretrained_sha256"],
                        "Extracted E4 checkpoint differs.")
    contract.update({"source_dataset_sha256": report["dataset_sha256"], "semantic_dataset_sha256": report["semantic_dataset_sha256"]})
    args.contract_out.write_text(json.dumps(contract, indent=2) + "\n", encoding="utf-8")
    shutil.rmtree(staging)
    print(f"{archive} ({archive.stat().st_size / 1e9:.2f} GB), SHA-256 {digest}")
    print(f"{report['cases']} cases; folds {report['folds']}; sources {report['sources']}; contract {args.contract_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
