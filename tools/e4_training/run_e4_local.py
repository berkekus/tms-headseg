"""Run E4 on a local Windows GPU with the same checks as E4_Colab.ipynb (when Colab has no L4/A100).

    python run_e4_local.py prepare --archive handoff_e4.zip --root NNUNET_FOLDER
    python run_e4_local.py train --root NNUNET_FOLDER --stage pilot|main [--resume]

prepare: verify the archive hash, extract, audit, lossless RAS copy, audit again (hashes must match
e4_contract.json), fingerprint, install the frozen E4 plan, preprocess with one process, install the fixed
split and the E4 trainer. train: the five-epoch pilot, then the 100-epoch run, which requires a finished
pilot. Run this with the nnU-Net environment's python. Local deviation from the notebook: fewer data
augmentation workers (WORKERS) to fit 16 GB RAM.
"""
import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import e4_data  # noqa: E402
import e4_helpers  # noqa: E402

CONTRACT = json.loads((HERE / "e4_contract.json").read_text(encoding="utf-8"))
WORKERS = 3
TRAINERS = {"pilot": "nnUNetTrainer_E4Smoke", "main": "nnUNetTrainer_E4Preliminary"}
require = e4_data.require


def paths(root):
    root = Path(root)
    return {"root": root, "raw": root / "nnUNet_raw", "pre": root / "nnUNet_preprocessed",
            "results": root / "nnUNet_results", "work": root / "work"}


def environment(p):
    env = os.environ.copy()
    env.update({"nnUNet_raw": str(p["raw"]), "nnUNet_preprocessed": str(p["pre"]), "nnUNet_results": str(p["results"]),
                "nnUNet_n_proc_DA": str(WORKERS), "nnUNet_compile": "false", "PYTHONUTF8": "1",
                # One export process: each validation case resamples 40 class maps (~3 GB in float64);
                # nnU-Net's default of several parallel exports ran out of 16 GB RAM in the pilot.
                "nnUNet_def_n_proc": "1"})
    return env


def tool(name):
    exe = Path(sys.executable).parent / f"{name}.exe"
    require(exe.is_file(), f"{exe} not found; run with the nnU-Net environment's python.")
    return str(exe)


def run(command, log, env):
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as f:
        f.write(f"\n$ {' '.join(command)}\n")
        f.flush()
        code = subprocess.call(command, stdout=f, stderr=subprocess.STDOUT, env=env)
    require(code == 0, f"{Path(command[0]).name} failed (exit {code}); see {log}.")


def install_trainer():
    import nnunetv2
    target = Path(nnunetv2.__file__).parent / "training/nnUNetTrainer/variants/training_length/nnUNetTrainer_E4.py"
    source = (HERE / "trainers_e4.py").read_text(encoding="utf-8")
    if target.exists():
        require(target.read_text(encoding="utf-8") == source, f"{target} differs from trainers_e4.py.")
    else:
        target.write_text(source, encoding="utf-8")
    return target


def prepare(archive, root):
    p = paths(root)
    env = environment(p)
    for key in ("raw", "pre", "results", "work"):
        p[key].mkdir(parents=True, exist_ok=True)
    e4_data.verify_sidecar(Path(str(archive) + ".sha256"), CONTRACT["archive_sha256"])
    layout = e4_data.extract_handoff(archive, p["work"] / "data", CONTRACT["archive_sha256"])
    source = e4_data.audit(layout["dataset"], layout["splits"], CONTRACT)
    require(source["dataset_sha256"] == CONTRACT["source_dataset_sha256"], "Source E4 dataset fingerprint changed.")
    require(source["split_sha256"] == CONTRACT["split_sha256"], "Fixed E4 split changed.")
    dataset = p["raw"] / e4_data.DATASET
    if not dataset.exists():
        e4_data.write_ras_dataset(layout["dataset"], p["raw"])
    ras = e4_data.audit(dataset, layout["splits"], CONTRACT)
    require(ras["semantic_dataset_sha256"] == CONTRACT["ras_semantic_sha256"], "Prepared RAS values/grid differ from the contract.")
    cases = len(CONTRACT["train"]) + len(CONTRACT["val"])
    require(ras["axis_codes"] == {"RAS": cases}, f"Every E4 entry must be RAS: {ras['axis_codes']}")
    print(f"Archive, split, labels, manifest and RAS checks passed ({cases} subjects).", flush=True)

    plan = HERE / "e4_plans.json"
    require(e4_data.sha256(plan) == CONTRACT["plans_sha256"], "E4 plan hash changed.")
    plan_path = p["pre"] / e4_data.DATASET / "nnUNetPlans.json"
    log = p["work"] / "prepare.log"
    if not (p["pre"] / e4_data.DATASET / "dataset_fingerprint.json").is_file():
        run([tool("nnUNetv2_extract_fingerprint"), "-d", e4_data.DATASET_ID, "--verify_dataset_integrity", "-np", "1"], log, env)
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(dataset / "dataset.json", plan_path.parent / "dataset.json")
    shutil.copyfile(plan, plan_path)
    if not (p["pre"] / e4_data.DATASET / "nnUNetPlans_3d_fullres").is_dir():
        run([tool("nnUNetv2_preprocess"), "-d", e4_data.DATASET_ID, "-c", "3d_fullres", "-np", "1"], log, env)
    require(e4_data.install_split(layout["splits"], p["pre"]) == CONTRACT["split_sha256"], "Installed fixed split changed.")
    print("Trainer:", install_trainer())
    print("Prepared. Next: train --stage pilot", flush=True)


def train(root, stage, resume, validate_only=False):
    p = paths(root)
    env = environment(p)
    install_trainer()
    trainer = TRAINERS[stage]
    run_dir = p["results"] / e4_data.DATASET / f"{trainer}__nnUNetPlans__3d_fullres"
    fold = run_dir / "fold_0"
    if stage == "main" and not resume and not validate_only:
        pilot = p["results"] / e4_data.DATASET / f"{TRAINERS['pilot']}__nnUNetPlans__3d_fullres/fold_0"
        require(e4_helpers.validation_complete(pilot, CONTRACT["val"]) and (pilot / "checkpoint_final.pth").is_file(),
                "Finish the five-epoch pilot before the 100-epoch run.")
    if validate_only:  # training finished but its final validation did not
        require((fold / "checkpoint_final.pth").is_file(), "No checkpoint_final.pth; training has not finished.")
        require(not e4_helpers.validation_complete(fold, CONTRACT["val"]), "Validation already complete.")
        command = [tool("nnUNetv2_train"), e4_data.DATASET_ID, "3d_fullres", "0", "-tr", trainer, "-device", "cuda", "--val"]
    else:
        command = e4_helpers.training_command(tool("nnUNetv2_train"), trainer, fold, resume)
    record = {"stage": stage, "trainer": trainer, "resume": resume, "validate_only": validate_only, "workers": WORKERS,
              "started": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
              "contract_archive_sha256": CONTRACT["archive_sha256"]}
    try:
        import torch
        record["gpu"] = torch.cuda.get_device_name(0)
    except Exception:  # recorded only
        record["gpu"] = "unknown"
    run(command, p["work"] / f"{'validate' if validate_only else 'train'}_{stage}.log", env)
    record["finished"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    require(e4_helpers.validation_complete(fold, CONTRACT["val"]), "Validation incomplete after training.")
    summary = json.loads((fold / "validation/summary.json").read_text(encoding="utf-8"))
    names = {str(v): k for k, v in CONTRACT["labels"].items()}
    record["foreground_mean_dice"] = summary["foreground_mean"]["Dice"]
    record["groups"] = e4_helpers.subgroup_metrics(summary, CONTRACT["val"], names)
    (run_dir / f"run_record_{stage}.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, indent=2), flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("prepare")
    prep.add_argument("--archive", type=Path, required=True)
    prep.add_argument("--root", type=Path, required=True)
    tr = commands.add_parser("train")
    tr.add_argument("--root", type=Path, required=True)
    tr.add_argument("--stage", choices=sorted(TRAINERS), required=True)
    tr.add_argument("--resume", action="store_true")
    tr.add_argument("--validate-only", action="store_true", help="Only the final validation of a finished run")
    args = parser.parse_args(argv)
    if args.command == "prepare":
        prepare(args.archive, args.root)
    else:
        train(args.root, args.stage, args.resume, args.validate_only)
    return 0


if __name__ == "__main__":
    sys.exit(main())
