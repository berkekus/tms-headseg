"""Build the small data package for the E5 tuning notebook (NKI-TRT-20, both folds) and its reviewed contract.

The package holds, per NKI-TRT-20 subject, the T1 and the manual DKT31 labels (all the tuning step reads), plus
E5's dataset.json. The checkpoints stay on Drive where the training run wrote them; their SHA-256 hashes go into
the contract so the notebook refuses any other file. The OASIS-TRT-20 test cohort is refused here.

    python tools/e5_training/build_e5_tuning_package.py --volumes NKI-TRT-20_volumes --dataset-json DATASET_JSON \
        --fold0 FOLD0_CHECKPOINT --fold1 FOLD1_CHECKPOINT --out NEW_FOLDER
"""
import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARCHIVE = "e5_tuning_data.zip"
CONTRACT = HERE / "e5_tuning_contract.json"
PLANS = HERE / "e5_plans.json"
COHORT = "NKI-TRT-20"
FILES = ("t1weighted.nii.gz", "labels.DKT31.manual.nii.gz")
DRIVE_MODEL = "runs/E5_Dataset005_001/Dataset005_E5DKT/nnUNetTrainer_E5FineTune__nnUNetPlans__3d_fullres"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--volumes", type=Path, required=True, help="Mindboggle NKI-TRT-20_volumes folder")
    parser.add_argument("--dataset-json", type=Path, required=True)
    parser.add_argument("--fold0", type=Path, required=True, help="fold_0/checkpoint_final.pth")
    parser.add_argument("--fold1", type=Path, required=True, help="fold_1/checkpoint_final.pth")
    parser.add_argument("--out", type=Path, required=True, help="New, empty folder outside Git")
    parser.add_argument("--contract-out", type=Path, default=CONTRACT)
    args = parser.parse_args(argv)
    require(args.volumes.name == f"{COHORT}_volumes", f"Only {COHORT}_volumes is the tuning cohort; OASIS-TRT-20 is the test.")
    require(not args.out.exists() or not any(args.out.iterdir()), f"{args.out} is not empty; choose a new folder.")
    require(not any((p / ".git").exists() for p in args.out.resolve().parents), "Keep MRI packages outside Git.")
    subjects = sorted((p.name for p in args.volumes.iterdir() if p.is_dir()), key=lambda n: (len(n), n))
    require(len(subjects) == 20 and all(n.startswith(COHORT) for n in subjects), "Expected the 20 NKI-TRT-20 subjects.")
    args.out.mkdir(parents=True, exist_ok=True)
    archive = args.out / ARCHIVE
    files = {}
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_STORED) as z:
        for subject in subjects:
            for name in FILES:
                source = args.volumes / subject / name
                require(source.is_file(), f"Missing {source}")
                relative = f"{COHORT}_volumes/{subject}/{name}"
                z.write(source, relative)
                files[relative] = sha256(source)
        z.write(args.dataset_json, "dataset.json")
        files["dataset.json"] = sha256(args.dataset_json)
    digest = sha256(archive)
    Path(str(archive) + ".sha256").write_text(f"{digest}  {archive.name}\n", encoding="utf-8")
    contract = {"experiment": "E5", "step": "tuning on NKI-TRT-20", "archive": ARCHIVE, "archive_sha256": digest,
                "cohort": COHORT, "subjects": subjects, "files": files, "plans_sha256": sha256(PLANS),
                "checkpoints": {"0": {"drive_path": f"{DRIVE_MODEL}/fold_0/checkpoint_final.pth", "sha256": sha256(args.fold0)},
                                "1": {"drive_path": f"{DRIVE_MODEL}/fold_1/checkpoint_final.pth", "sha256": sha256(args.fold1)}},
                "test_cohort_excluded": "OASIS-TRT-20"}
    args.contract_out.write_text(json.dumps(contract, indent=2) + "\n", encoding="utf-8")
    print(f"{archive} ({archive.stat().st_size / 1e6:.0f} MB), SHA-256 {digest}")
    print(f"{len(subjects)} subjects; contract {args.contract_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
