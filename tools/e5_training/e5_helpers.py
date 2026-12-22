"""Dataset005 E5 run guards and validation summary; importing this never starts training."""

import json
import math
from pathlib import Path
import zipfile

TRAINERS = ("nnUNetTrainer_E5Smoke", "nnUNetTrainer_E5FineTune")
TISSUES = {"1": "skin", "2": "skull", "3": "csf", "5": "white_matter"}
OTHER_GM = "4"
REGIONS = [str(label) for label in range(6, 37)]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def training_command(executable, trainer, fold, fold_directory, resume=False, pretrained=None):
    """nnU-Net command; a fresh run must start from E4's weights, a resumed run must not."""
    require(trainer in TRAINERS, "Expected an E5 trainer.")
    require(fold in (0, 1), "E5 has folds 0 and 1 only.")
    folder = Path(fold_directory)
    command = [str(executable), "5", "3d_fullres", str(fold), "-tr", trainer, "-device", "cuda"]
    if resume:
        require(pretrained is None, "A resumed run continues its own checkpoint; do not pass E4 weights.")
        checkpoint = next((folder / f"checkpoint_{name}.pth" for name in ("final", "latest", "best")
                           if (folder / f"checkpoint_{name}.pth").is_file()), None)
        require(checkpoint is not None, "No checkpoint to resume; refusing a silent fresh run.")
        require(not (folder / "validation/summary.json").exists(), "Validation already exists; inspect it before resuming.")
        require(zipfile.is_zipfile(checkpoint), "Checkpoint container is incomplete.")
        with zipfile.ZipFile(checkpoint) as archive:
            require(archive.testzip() is None, "Checkpoint CRC failed.")
        return command + ["--c"]
    require(not folder.exists(), "Run folder exists; use resume or a new experiment ID.")
    require(pretrained is not None and Path(pretrained).is_file(), "A fresh E5 run starts from E4's checkpoint.")
    return command + ["-pretrained_weights", str(pretrained)]


def validation_rows(summary, expected_cases):
    cases = []
    for row in summary["metric_per_case"]:
        names = [str(row[key]).replace("\\", "/").rsplit("/", 1)[-1] for key in ("prediction_file", "reference_file")]
        require(names[0] == names[1] and names[0].endswith(".nii.gz"), "Validation image identities differ.")
        cases.append(names[0][:-7])
    require(len(cases) == len(set(cases)) == len(expected_cases) and set(cases) == set(expected_cases),
            "Validation must cover exactly the fold's validation cases.")
    return list(zip(cases, summary["metric_per_case"]))


def validation_complete(fold_directory, expected_cases):
    path = Path(fold_directory) / "validation/summary.json"
    if not path.is_file():
        return False
    try:
        summary = json.loads(path.read_text(encoding="utf-8"))
        validation_rows(summary, expected_cases)
        return math.isfinite(summary["foreground_mean"]["Dice"])
    except (ValueError, KeyError, TypeError):
        return False


def _mean_dice(rows, label):
    scores = [row["metrics"][label]["Dice"] for row in rows if label in row["metrics"]]
    finite = [s for s in scores if isinstance(s, (float, int)) and math.isfinite(s)]
    return sum(finite) / len(finite) if finite else float("nan")


def validation_metrics(summary, expected_cases, sources, region_names=None):
    """Per source (Mindboggle cohort, IXI, MultiAxial): tissue Dice, other gray matter, mean and lowest region Dice.

    Mindboggle tissues come from E4's own prediction, so their tissue Dice measures agreement with E4, not truth."""
    rows = validation_rows(summary, expected_cases)
    groups = {}
    for case, row in rows:
        groups.setdefault(sources[case], []).append(row)
    result = {}
    for group, selected in sorted(groups.items()):
        regions = {label: _mean_dice(selected, label) for label in REGIONS}
        finite = {k: v for k, v in regions.items() if math.isfinite(v)}
        require(finite, f"No finite {group} region Dice.")
        lowest = min(finite, key=finite.get)
        result[group] = {"cases": len(selected),
                         "tissue_dice": {name: _mean_dice(selected, label) for label, name in TISSUES.items()},
                         "other_gray_matter_dice": _mean_dice(selected, OTHER_GM),
                         "region_mean_dice": sum(finite.values()) / len(finite),
                         "region_lowest": {"label": int(lowest), "name": (region_names or {}).get(lowest, lowest),
                                           "dice": finite[lowest]}}
    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Validation summary of one E5 fold, per source.")
    parser.add_argument("summary", type=Path)
    parser.add_argument("contract", type=Path)
    parser.add_argument("fold", type=int, choices=(0, 1))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    contract = json.loads(args.contract.read_text(encoding="utf-8"))
    names = {str(v): k for k, v in contract["labels"].items()}
    output = validation_metrics(json.loads(args.summary.read_text(encoding="utf-8")), contract["folds"][args.fold]["val"],
                                contract["sources"], names)
    args.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output, indent=2))
