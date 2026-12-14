"""Fine-tune E4 to DKT31 regions (E5, Dataset005_E5DKT) on the local Windows GPU (D-005).

    python run_e5_local.py prepare --root NNUNET_FOLDER
    python run_e5_local.py train --root NNUNET_FOLDER --e4-root E4_NNUNET_FOLDER --fold 0|1 --stage pilot|main [--resume]

NNUNET_FOLDER/nnUNet_raw/Dataset005_E5DKT and NNUNET_FOLDER/nnUNet_raw/e5_splits_final.json come from
build_e5_dataset.py. prepare: fingerprint, E4's plan with the dataset name changed, preprocessing with one
process, the two-fold split and the trainer. train: starts from E4's final weights (output heads excepted);
fold 0 trains on manual labels only, fold 1 on manual + charm. The 100-epoch run needs a finished pilot on
the same fold and accepted switch thresholds in e5_thresholds.json (written before training, per the team's
rule). Run with the nnU-Net environment's python.
"""
import argparse
import datetime
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "e4_training"))
sys.path.insert(0, str(HERE))
import run_e4_local as e4run  # noqa: E402  (environment, tool and logging helpers)
import e4_helpers  # noqa: E402

DATASET, DATASET_ID = "Dataset005_E5DKT", "5"
TRAINERS = {"pilot": "nnUNetTrainer_E5Smoke", "main": "nnUNetTrainer_E5FineTune"}
E4_CHECKPOINT = Path("nnUNet_results/Dataset004_E4Regions/nnUNetTrainer_E4Preliminary__nnUNetPlans__3d_fullres"
                     "/fold_0/checkpoint_final.pth")
THRESHOLDS = HERE / "e5_thresholds.json"
require = e4run.require


def write_plans(pre):
    plans = json.loads((HERE.parent / "e4_training" / "e4_plans.json").read_text(encoding="utf-8"))
    plans["dataset_name"] = DATASET
    target = pre / DATASET / "nnUNetPlans.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(plans, indent=2) + "\n", encoding="utf-8")


def install_trainer():
    import nnunetv2
    target = Path(nnunetv2.__file__).parent / "training/nnUNetTrainer/variants/training_length/nnUNetTrainer_E5.py"
    source = (HERE / "trainers_e5.py").read_text(encoding="utf-8")
    if target.exists():
        require(target.read_text(encoding="utf-8") == source, f"{target} differs from trainers_e5.py.")
    else:
        target.write_text(source, encoding="utf-8")
    return target


def folds(root):
    return json.loads((Path(root) / "nnUNet_raw" / "e5_splits_final.json").read_text(encoding="utf-8"))


def prepare(root):
    p = e4run.paths(root)
    env = e4run.environment(p)
    dataset = p["raw"] / DATASET
    require((dataset / "dataset.json").is_file(), f"{dataset} not found; run build_e5_dataset.py build first.")
    labels = json.loads((dataset / "dataset.json").read_text())["labels"]
    require(labels.get("ignore") == 37 and len([n for n in labels if n.startswith("ctx_")]) == 31, "Expected DKT31 labels.")
    split = folds(root)
    require(len(split) == 2, "Expected two folds (manual, mixed).")
    cases = {p.name[:-len("_0000.nii.gz")] for p in (dataset / "imagesTr").glob("*_0000.nii.gz")}
    require(set().union(*(set(f["train"]) | set(f["val"]) for f in split)) == cases, "Split cases differ from the dataset.")
    log = p["work"] / "prepare.log"
    p["work"].mkdir(parents=True, exist_ok=True)
    if not (p["pre"] / DATASET / "dataset_fingerprint.json").is_file():
        e4run.run([e4run.tool("nnUNetv2_extract_fingerprint"), "-d", DATASET_ID, "--verify_dataset_integrity", "-np", "1"],
                  log, env)
    write_plans(p["pre"])
    shutil.copyfile(dataset / "dataset.json", p["pre"] / DATASET / "dataset.json")
    if not (p["pre"] / DATASET / "nnUNetPlans_3d_fullres").is_dir():
        e4run.run([e4run.tool("nnUNetv2_preprocess"), "-d", DATASET_ID, "-c", "3d_fullres", "-np", "1"], log, env)
    target = p["pre"] / DATASET / "splits_final.json"
    if target.exists():
        require(json.loads(target.read_text()) == split, "Installed split differs; not overwriting.")
    else:
        target.write_text(json.dumps(split, indent=2) + "\n", encoding="utf-8")
    print("Trainer:", install_trainer())
    print(f"Prepared {len(cases)} cases. Next: train --fold 0 --stage pilot", flush=True)


def thresholds_accepted():
    if not THRESHOLDS.is_file():
        return False
    return json.loads(THRESHOLDS.read_text(encoding="utf-8")).get("state") == "accepted"


def train(root, fold, stage, resume, e4_root):
    p = e4run.paths(root)
    env = e4run.environment(p)
    install_trainer()
    trainer = TRAINERS[stage]
    val = folds(root)[fold]["val"]
    run_dir = p["results"] / DATASET / f"{trainer}__nnUNetPlans__3d_fullres"
    folder = run_dir / f"fold_{fold}"
    if stage == "main" and not resume:
        require(thresholds_accepted(), f"Write the team's switch thresholds in {THRESHOLDS.name} (state: accepted) first.")
        pilot = p["results"] / DATASET / f"{TRAINERS['pilot']}__nnUNetPlans__3d_fullres/fold_{fold}"
        require(e4_helpers.validation_complete(pilot, val), "Finish the five-epoch pilot on this fold first.")
    command = [e4run.tool("nnUNetv2_train"), DATASET_ID, "3d_fullres", str(fold), "-tr", trainer, "-device", "cuda"]
    if resume:
        require(any((folder / f"checkpoint_{n}.pth").is_file() for n in ("final", "latest", "best")), "No checkpoint to resume.")
        command.append("--c")
    else:
        require(not folder.exists(), f"{folder} exists; use --resume.")
        checkpoint = Path(e4_root) / E4_CHECKPOINT
        require(checkpoint.is_file(), f"E4 weights not found: {checkpoint}")
        command += ["-pretrained_weights", str(checkpoint)]
    record = {"stage": stage, "fold": fold, "trainer": trainer, "resume": resume, "workers": e4run.WORKERS,
              "started": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
              "pretrained": None if resume else str(Path(e4_root) / E4_CHECKPOINT)}
    e4run.run(command, p["work"] / f"train_{stage}_fold{fold}.log", env)
    record["finished"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    require(e4_helpers.validation_complete(folder, val), "Validation incomplete after training.")
    summary = json.loads((folder / "validation/summary.json").read_text(encoding="utf-8"))
    record["foreground_mean_dice"] = summary["foreground_mean"]["Dice"]
    (run_dir / f"run_record_{stage}_fold{fold}.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, indent=2), flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("prepare")
    prep.add_argument("--root", type=Path, required=True)
    tr = commands.add_parser("train")
    tr.add_argument("--root", type=Path, required=True)
    tr.add_argument("--fold", type=int, choices=(0, 1), required=True)
    tr.add_argument("--stage", choices=sorted(TRAINERS), required=True)
    tr.add_argument("--resume", action="store_true")
    tr.add_argument("--e4-root", type=Path, required=True, help="E4's nnU-Net folder (holds nnUNet_results)")
    args = parser.parse_args(argv)
    if args.command == "prepare":
        prepare(args.root)
    else:
        train(args.root, args.fold, args.stage, args.resume, args.e4_root)
    return 0


if __name__ == "__main__":
    sys.exit(main())
