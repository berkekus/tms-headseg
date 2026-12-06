"""Dataset004 E4 experiment guards and validation summary; importing this never starts training."""

import json
import math
from pathlib import Path
import zipfile

TRAINERS = ("nnUNetTrainer_E4Smoke", "nnUNetTrainer_E4Preliminary")
TISSUES = {"1": "skin", "2": "skull", "3": "csf", "5": "white_matter"}
OTHER_GM = "4"
REGIONS = [str(label) for label in range(6, 40)]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def training_command(executable, trainer, fold_directory, resume=False):
    require(trainer in TRAINERS, "Expected an E4 trainer.")
    folder = Path(fold_directory)
    if resume:
        checkpoint = next((folder / f"checkpoint_{name}.pth" for name in ("final", "latest", "best")
                           if (folder / f"checkpoint_{name}.pth").is_file()), None)
        require(checkpoint is not None, "No checkpoint to resume; refusing a silent fresh run.")
        require(not (folder / "validation/summary.json").exists(), "Validation already exists; inspect it before resuming.")
        require(zipfile.is_zipfile(checkpoint), "Checkpoint container is incomplete.")
        with zipfile.ZipFile(checkpoint) as archive:
            require(archive.testzip() is None, "Checkpoint CRC failed.")
    else:
        require(not folder.exists(), "Run folder exists; use resume or a new experiment ID.")
    return [str(executable), "4", "3d_fullres", "0", "-tr", trainer, "-device", "cuda"] + (["--c"] if resume else [])


def validation_rows(summary, expected_cases):
    rows = summary["metric_per_case"]
    cases = []
    for row in rows:
        names = [str(row[key]).replace("\\", "/").rsplit("/", 1)[-1] for key in ("prediction_file", "reference_file")]
        require(names[0] == names[1] and names[0].endswith(".nii.gz"), "Validation image identities differ.")
        cases.append(names[0][:-7])
    require(len(cases) == len(set(cases)) == len(expected_cases) and set(cases) == set(expected_cases),
            "Final validation must cover exactly the fixed E2 validation subjects.")
    return list(zip(cases, rows))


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


def subgroup_metrics(summary, expected_cases, region_names=None):
    """Per source group: tissue Dice, other gray matter, and the mean and lowest region Dice."""
    rows = validation_rows(summary, expected_cases)
    result = {}
    for group, is_ixi in (("IXI", True), ("MultiAxial", False)):
        selected = [row for case, row in rows if case.startswith("IXI") == is_ixi]
        require(selected, f"No {group} validation cases.")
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
    parser = argparse.ArgumentParser()
    parser.add_argument("summary", type=Path)
    parser.add_argument("contract", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    contract = json.loads(args.contract.read_text())
    names = {str(v): k for k, v in contract["labels"].items()}
    output = subgroup_metrics(json.loads(args.summary.read_text()), contract["val"], names)
    args.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output, indent=2))
