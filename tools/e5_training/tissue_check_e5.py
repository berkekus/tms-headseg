"""Five-tissue Dice of an E5 fold on E4's 16 charm validation subjects (the switch threshold's tissue measure, D-006).

Same definition as E4's reported 0.907 (EXP-011): labels 4 and 6-36 merge into gray matter (the reference's ignore
label 37 counts as gray matter too), then the mean of the per-tissue case-mean Dice of skin, skull, CSF, gray matter
and white matter. A fold that did not validate on these cases (fold 0) is predicted here with the same mirroring
as predict_e5.py; for fold 1 the finished nnU-Net validation predictions can be scored instead (--pred-dir).

    python tissue_check_e5.py --raw NNUNET_RAW --contract e5_contract.json --out OUT.json \
        (--model E5_MODEL_FOLDER --fold 0 --work TEMP_DIR | --pred-dir fold_1/validation)

Only the training/tuning data are read; the OASIS-TRT-20 test cohort is not touched.
"""
import argparse
import json
import os
import sys
from pathlib import Path

import nibabel as nib
import numpy as np

HERE = Path(__file__).resolve().parent
DATASET = "Dataset005_E5DKT"
CHARM_SOURCES = ("IXI", "MultiAxial")
IGNORE = 37


def require(condition, message):
    if not condition:
        raise ValueError(message)


def tissues(labels, reference):
    """Boolean masks for skin, skull, CSF, gray matter, white matter; the reference's ignore counts as gray matter."""
    gray = (labels == 4) | ((labels >= 6) & (labels <= 36))
    if reference:
        gray = gray | (labels == IGNORE)
    return {"skin": labels == 1, "skull": labels == 2, "csf": labels == 3, "gray_matter": gray, "white_matter": labels == 5}


def dice(a, b):
    total = a.sum() + b.sum()
    return float(2 * (a & b).sum() / total) if total else float("nan")


def score(cases, sources, raw, prediction_for):
    per_case = {}
    for case in cases:
        reference = np.asarray(nib.load(str(raw / DATASET / "labelsTr" / f"{case}.nii.gz")).dataobj).astype(np.int16)
        predicted = np.asarray(nib.load(str(prediction_for(case))).dataobj).astype(np.int16)
        require(reference.shape == predicted.shape, f"{case}: grids differ.")
        ref, pred = tissues(reference, True), tissues(predicted, False)
        per_case[case] = {name: dice(ref[name], pred[name]) for name in ref}
    names = list(next(iter(per_case.values())))
    mean = {name: float(np.mean([row[name] for row in per_case.values()])) for name in names}
    groups = {}
    for group in CHARM_SOURCES:
        rows = [per_case[c] for c in cases if sources[c] == group]
        groups[group] = {"cases": len(rows), **{name: float(np.mean([r[name] for r in rows])) for name in names}}
        groups[group]["tissue_mean_dice"] = float(np.mean([groups[group][n] for n in names]))
    return {"cases": len(per_case), "tissue_dice": mean, "tissue_mean_dice": float(np.mean(list(mean.values()))),
            "groups": groups, "per_case": per_case}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw", type=Path, required=True, help="nnUNet_raw folder holding Dataset005_E5DKT")
    parser.add_argument("--contract", type=Path, default=HERE / "e5_contract.json")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--pred-dir", type=Path, help="finished validation predictions (<case>.nii.gz)")
    parser.add_argument("--model", type=Path, help="E5 trainer__plans__3d_fullres folder (plans.json, dataset.json, fold_N)")
    parser.add_argument("--fold", type=int, choices=(0, 1))
    parser.add_argument("--work", type=Path, help="new empty folder for the predictions")
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    args = parser.parse_args(argv)
    contract = json.loads(args.contract.read_text(encoding="utf-8"))
    sources = contract["sources"]
    cases = [c for c in contract["folds"][1]["val"] if sources[c] in CHARM_SOURCES]
    require(len(cases) == 16 and all(not c.startswith("OASIS") for c in cases), "Expected E4's 16 charm validation subjects.")
    if args.pred_dir:
        require(args.model is None, "Use either --pred-dir or --model.")
        predictions = args.pred_dir
        method = f"finished validation predictions {args.pred_dir.parent.name}/{args.pred_dir.name}"
    else:
        require(args.model and args.fold is not None and args.work, "--model, --fold and --work are needed.")
        # A rerun with the same --work continues: nnU-Net (overwrite=False) skips cases already predicted.
        os.environ["nnUNet_compile"] = "false"
        sys.path.insert(0, str(HERE))
        from predict_e5 import load_network
        predictor, _ = load_network(args.model, args.fold, args.device)
        args.work.mkdir(parents=True, exist_ok=True)
        images = [[str(args.raw / DATASET / "imagesTr" / f"{c}_0000.nii.gz")] for c in cases]
        outputs = [str(args.work / f"{c}.nii.gz") for c in cases]
        predictor.predict_from_files(images, outputs, save_probabilities=False, overwrite=False,
                                     num_processes_preprocessing=1, num_processes_segmentation_export=1)
        predictions = args.work
        method = f"fold {args.fold} predicted with mirroring"
    result = score(cases, sources, args.raw, lambda c: predictions / f"{c}.nii.gz")
    result["method"] = method
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "per_case"}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
