"""Dataset005 E5 (tissues + DKT31 cortical regions) archive checks, used by the package builder and the Colab notebook.

Reuses E2's reviewed archive extraction (hash first, safe paths) through a private module copy; archive contents
are data only. Labels: 0 background, 1 skin, 2 skull, 3 CSF, 4 other gray matter, 5 white matter, 6-36 the 31 DKT31
regions without hemisphere, 37 ignore (D-005). The split has two folds: 0 manual Mindboggle labels, 1 manual + charm.
Every image and label is stored in RAS by build_e5_dataset.py, so no reorientation happens here.
"""
import csv
import hashlib
import importlib.util
import json
from pathlib import Path

DATASET = "Dataset005_E5DKT"
DATASET_ID = "5"
IGNORE = 37
FIRST_REGION = 6
REGIONS = 31
TEST_PREFIX = "OASIS-TRT-20"
GRID_ATOL_MM = 1e-3
HERE = Path(__file__).resolve().parent
base_path = HERE / "e2_helpers.py"
if not base_path.is_file():
    base_path = HERE.parent / "e2_training/e2_helpers.py"
spec = importlib.util.spec_from_file_location("_e5_base_helpers", base_path)
_base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(_base)
_base.DATASET, _base.DATASET_ID = DATASET, DATASET_ID
require, sha256 = _base.require, _base.sha256
extract_handoff, install_split, dataset_fingerprint = _base.extract_handoff, _base.install_split, _base.dataset_fingerprint


def verify_sidecar(path, expected):
    fields = Path(path).read_text(encoding="utf-8-sig").split()
    require(fields and fields[0].lower() == expected, "Archive SHA-256 sidecar differs from the reviewed E5 package.")


def check_labels(labels):
    """Consecutive values, ignore last, E4's tissue values, 31 regions."""
    require(sorted(labels.values()) == list(range(len(labels))), "E5 labels must be consecutive from 0.")
    require(labels.get("ignore") == IGNORE == max(labels.values()), "E5 ignore must be label 37, the highest.")
    require(labels.get("other_gray_matter") == 4 and labels.get("white_matter") == 5, "E5 tissue labels changed.")
    regions = [name for name, value in labels.items() if FIRST_REGION <= value < IGNORE]
    require(len(regions) == REGIONS and all(name.startswith("ctx_") for name in regions), "Expected 31 DKT31 regions.")


def check_folds(folds):
    require(isinstance(folds, list) and len(folds) == 2, "Expected two folds (0 manual, 1 manual + charm).")
    for number, fold in enumerate(folds):
        require(set(fold) == {"train", "val"}, f"Fold {number} must have exactly train and val.")
        require(not set(fold["train"]) & set(fold["val"]), f"Fold {number}: a case is in both train and val.")
        require(len(fold["train"]) == len(set(fold["train"])) and len(fold["val"]) == len(set(fold["val"])),
                f"Fold {number}: duplicate case.")
    cases = set().union(*(set(f["train"]) | set(f["val"]) for f in folds))
    require(not any(case.startswith(TEST_PREFIX) for case in cases), "The OASIS-TRT-20 test cohort must stay out of training.")
    return cases


def array_grid_hash(values, image):
    """Decoded values and grid, independent of gzip encoding."""
    import numpy as np
    h = hashlib.sha256()
    h.update(json.dumps({"shape": list(values.shape), "dtype": values.dtype.str,
                         "units": image.header.get_xyzt_units()[0]}, sort_keys=True).encode())
    h.update(np.asarray(image.affine, dtype="<f8").tobytes())
    h.update(values.tobytes(order="C"))
    return h.hexdigest()


def audit(dataset, splits, contract):
    """Technical checks against the contract; returns a report. Not an anatomical review."""
    import nibabel as nib
    import numpy as np
    dataset, splits = Path(dataset), Path(splits)
    for name in ("imagesTs", "labelsTs"):
        require(not (dataset / name).exists(), f"No test folder may enter the training package: {name}")
    metadata = json.loads((dataset / "dataset.json").read_text(encoding="utf-8"))
    check_labels(contract["labels"])
    require(metadata.get("labels") == contract["labels"], "dataset.json labels differ from the contract.")
    require(metadata.get("channel_names") == {"0": "T1"} and metadata.get("file_ending") == ".nii.gz",
            "Expected one T1 channel and .nii.gz files.")
    folds = json.loads(splits.read_text(encoding="utf-8"))
    require(folds == contract["folds"], "Split differs from the reviewed two-fold split.")
    cases = check_folds(folds)
    require(metadata.get("numTraining") == len(cases), "dataset.json numTraining differs from the split.")
    images = {p.name for p in (dataset / "imagesTr").iterdir()}
    labels = {p.name for p in (dataset / "labelsTr").iterdir()}
    require(images == {f"{c}_0000.nii.gz" for c in cases}, "imagesTr has missing, extra or misnamed files.")
    require(labels == {f"{c}.nii.gz" for c in cases}, "labelsTr has missing, extra or misnamed files.")
    manifest_path = splits.parent / "e5_manifest.csv"
    if "manifest_sha256" in contract:
        require(sha256(manifest_path) == contract["manifest_sha256"], "E5 manifest hash changed.")
    with manifest_path.open(newline="", encoding="utf-8-sig") as f:
        manifest = {row["case_id"]: row for row in csv.DictReader(f)}
    require(set(manifest) == cases, "Manifest cases differ from the split.")
    report = {"dataset": DATASET, "cases": len(cases), "folds": [{"train": len(f["train"]), "val": len(f["val"])} for f in folds],
              "axis_codes": {}, "sources": {}}
    semantic = {}
    for case in sorted(cases):
        image = nib.load(dataset / "imagesTr" / f"{case}_0000.nii.gz")
        label = nib.load(dataset / "labelsTr" / f"{case}.nii.gz")
        require(image.ndim == 3 and label.shape == image.shape, f"{case}: expected a 3D image and labels of the same shape.")
        require(np.allclose(image.affine, label.affine, rtol=0, atol=GRID_ATOL_MM), f"{case}: image and labels differ in grid.")
        require(image.header.get_xyzt_units()[0] == "mm" and abs(np.linalg.det(image.affine[:3, :3])) > 1e-8,
                f"{case}: invalid physical geometry.")
        image_values = np.asanyarray(image.dataobj)
        values = np.asanyarray(label.dataobj)
        require(np.isfinite(image_values).all(), f"{case}: image has non-finite values.")
        require(np.all(values == np.round(values)), f"{case}: labels are not integers.")
        present = {int(v) for v in np.unique(values)}
        require(present <= set(range(IGNORE + 1)), f"{case}: labels outside 0-37: {sorted(present)}")
        codes = "".join(nib.aff2axcodes(image.affine))
        require(codes == "RAS", f"{case}: stored as {codes}, expected RAS.")
        report["axis_codes"][codes] = report["axis_codes"].get(codes, 0) + 1
        source = manifest[case]["cohort"]
        report["sources"][source] = report["sources"].get(source, 0) + 1
        semantic[case] = [array_grid_hash(image_values, image), array_grid_hash(values, label)]
    payload = {"pairs": semantic, "folds": folds, "metadata": metadata}
    report["semantic_dataset_sha256"] = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    report["dataset_sha256"] = dataset_fingerprint(dataset, splits)
    report["split_sha256"] = sha256(splits)
    report.update({"ignore_label": IGNORE, "regions": REGIONS})
    return report


def preview(dataset, cases, destination):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap
    import nibabel as nib
    import numpy as np
    tissue = [(0, 0, 0, 0), (.99, .65, .52, .35), (1, .94, .70, .4), (.4, .64, 1, .4), (.6, .6, .6, .6), (.9, .9, .9, .3)]
    regions = [(*plt.cm.tab20(i % 20)[:3], .85) if i < 20 else (*plt.cm.tab20b(i % 20)[:3], .85) for i in range(REGIONS)]
    colors = ListedColormap(tissue + regions + [(1, 0, 1, 1)])
    fig, axes = plt.subplots(len(cases), 3, figsize=(12, 3.6 * len(cases)), squeeze=False)
    for row, case in enumerate(cases):
        a = np.asanyarray(nib.load(Path(dataset) / "imagesTr" / f"{case}_0000.nii.gz").dataobj)
        b = np.asanyarray(nib.load(Path(dataset) / "labelsTr" / f"{case}.nii.gz").dataobj)
        for axis in range(3):
            index = [slice(None)] * 3
            index[axis] = a.shape[axis] // 2
            axes[row, axis].imshow(a[tuple(index)].T, cmap="gray", origin="lower")
            axes[row, axis].imshow(b[tuple(index)].T, cmap=colors, vmin=0, vmax=IGNORE, origin="lower", interpolation="nearest")
            axes[row, axis].set_title(f"{case} / axis {axis}; magenta = ignore")
            axes[row, axis].axis("off")
    fig.tight_layout()
    fig.savefig(destination, dpi=130)
    plt.close(fig)


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Dataset005 E5 audit and preview.")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("audit")
    for name in ("dataset", "splits", "contract", "out"):
        check.add_argument(name, type=Path)
    view = commands.add_parser("preview")
    view.add_argument("dataset", type=Path)
    view.add_argument("out", type=Path)
    view.add_argument("cases", nargs="+")
    args = parser.parse_args()
    if args.command == "audit":
        report = audit(args.dataset, args.splits, json.loads(args.contract.read_text(encoding="utf-8")))
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"{report['cases']} cases; folds {report['folds']}; {report['axis_codes']}; sources {report['sources']}")
    else:
        preview(args.dataset, args.cases, args.out)
        print(args.out)


if __name__ == "__main__":
    main()
