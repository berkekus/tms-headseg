"""Dataset004 E4 (tissues + DK40 cortical regions) adapter around E2's reviewed archive/grid/RAS helpers.

The private module copy leaves E2 behavior unchanged. Archive contents are never code.
Labels: 0 background, 1 skin, 2 skull, 3 CSF, 4 other gray matter, 5 white matter,
6-39 the 34 DK40 cortical regions without hemisphere, 40 ignore (EXP-011).
"""
import csv
import hashlib
import importlib.util
import json
from pathlib import Path

DATASET = "Dataset004_E4Regions"
DATASET_ID = "4"
IGNORE = 40
FIRST_REGION = 6
HERE = Path(__file__).resolve().parent
base_path = HERE / "e2_helpers.py"
if not base_path.is_file():
    base_path = HERE.parent / "e2_training/e2_helpers.py"
spec = importlib.util.spec_from_file_location("_e4_base_helpers", base_path)
_base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(_base)
_base.DATASET, _base.DATASET_ID = DATASET, DATASET_ID
require, sha256 = _base.require, _base.sha256
extract_handoff, write_ras_dataset, install_split = _base.extract_handoff, _base.write_ras_dataset, _base.install_split
dataset_fingerprint = _base.dataset_fingerprint


def verify_sidecar(path, expected):
    fields = Path(path).read_text(encoding="utf-8-sig").split()
    require(fields and fields[0].lower() == expected, "Archive SHA-256 sidecar differs from the reviewed E4 package.")


def check_labels(labels):
    """Consecutive values, ignore last, tissues as E2 with gray matter renamed, 34 regions."""
    require(sorted(labels.values()) == list(range(len(labels))), "E4 labels must be consecutive from 0.")
    require(labels.get("ignore") == IGNORE == max(labels.values()), "E4 ignore must be label 40, the highest.")
    require(labels.get("other_gray_matter") == 4 and labels.get("white_matter") == 5, "E4 tissue labels changed.")
    regions = [name for name, value in labels.items() if FIRST_REGION <= value < IGNORE]
    require(len(regions) == 34 and all(name.startswith("ctx_") for name in regions), "Expected 34 DK40 regions.")


def array_grid_hash(values, image):
    """Decoded values/grid, not platform-specific gzip encoding."""
    import numpy as np
    h = hashlib.sha256()
    h.update(json.dumps({"shape": list(values.shape), "dtype": values.dtype.str,
                         "units": image.header.get_xyzt_units()[0]}, sort_keys=True).encode())
    h.update(np.asarray(image.affine, dtype="<f8").tobytes())
    h.update(values.tobytes(order="C"))
    return h.hexdigest()


def audit(dataset, splits, contract):
    import nibabel as nib
    import numpy as np
    dataset, splits = Path(dataset), Path(splits)
    check_labels(contract["labels"])
    _base.LABELS = contract["labels"]
    report = _base.audit(dataset, splits, contract)  # split, file set, grids, integer labels in range
    split = json.loads(splits.read_text(encoding="utf-8"))[0]
    manifest_path = splits.parent / "e4_manifest.csv"
    if "manifest_sha256" in contract:
        require(sha256(manifest_path) == contract["manifest_sha256"], "E4 manifest hash changed.")
    with manifest_path.open(newline="", encoding="utf-8-sig") as f:
        manifest = {r["case_id"]: r for r in csv.DictReader(f)}
    cases = split["train"] + split["val"]
    require(set(manifest) == set(cases) and len(manifest) == len(cases), "Manifest cases differ from the split.")
    semantic = {}
    for case in cases:
        row = manifest[case]
        require(row["split"] == ("train" if case in split["train"] else "val")
                and row["source"] == ("IXI" if case.startswith("IXI") else "MultiAxial"), f"{case}: manifest identity mismatch.")
        image = nib.load(dataset / "imagesTr" / f"{case}_0000.nii.gz")
        label = nib.load(dataset / "labelsTr" / f"{case}.nii.gz")
        values = np.asanyarray(label.dataobj)
        require(image.header.get_xyzt_units()[0] == "mm" and np.isfinite(image.affine).all()
                and abs(np.linalg.det(image.affine[:3, :3])) > 1e-8, f"{case}: invalid physical geometry.")
        voxel_ml = float(np.prod(label.header.get_zooms()[:3])) / 1000
        for column, mask in (("ignore_ml", values == IGNORE), ("region_ml", (values >= FIRST_REGION) & (values < IGNORE)),
                             ("other_gm_ml", values == 4)):
            require(abs(np.count_nonzero(mask) * voxel_ml - float(row[column])) <= .11, f"{case}: {column} differs from manifest.")
        semantic[case] = [array_grid_hash(np.asanyarray(image.dataobj), image), array_grid_hash(values, label)]
    payload = {"pairs": semantic, "split": split, "metadata": json.loads((dataset / "dataset.json").read_text())}
    report["semantic_dataset_sha256"] = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    report.update({"sampling": "uniform_over_entries", "ignore_label": IGNORE, "regions": 34})
    return report


def preview(dataset, cases, destination):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap
    import nibabel as nib
    import numpy as np
    tissue = [(0, 0, 0, 0), (.99, .65, .52, .35), (1, .94, .70, .4), (.4, .64, 1, .4), (.6, .6, .6, .6), (.9, .9, .9, .3)]
    regions = [(*plt.cm.tab20(i % 20)[:3], .85) if i < 20 else (*plt.cm.tab20b(i % 20)[:3], .85) for i in range(34)]
    colors = ListedColormap(tissue + regions + [(1, 0, 1, 1)])
    fig, axes = plt.subplots(len(cases), 3, figsize=(12, 3.6 * len(cases)), squeeze=False)
    for row, case in enumerate(cases):
        a = np.asanyarray(nib.load(Path(dataset) / "imagesTr" / f"{case}_0000.nii.gz").dataobj)
        b = np.asanyarray(nib.load(Path(dataset) / "labelsTr" / f"{case}.nii.gz").dataobj)
        for axis in range(3):
            index = [slice(None)] * 3;index[axis] = a.shape[axis] // 2
            axes[row, axis].imshow(a[tuple(index)].T, cmap="gray", origin="lower")
            axes[row, axis].imshow(b[tuple(index)].T, cmap=colors, vmin=0, vmax=IGNORE, origin="lower", interpolation="nearest")
            axes[row, axis].set_title(f"{case} / axis {axis}; magenta = ignore")
            axes[row, axis].axis("off")
    fig.tight_layout();fig.savefig(destination, dpi=130);plt.close(fig)


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Dataset004 E4 audit and lossless RAS preparation.")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("audit")
    for name in ("dataset", "splits", "contract", "out"):check.add_argument(name, type=Path)
    ras = commands.add_parser("ras")
    for name in ("dataset", "raw_out", "out"):ras.add_argument(name, type=Path)
    view = commands.add_parser("preview")
    view.add_argument("dataset", type=Path);view.add_argument("out", type=Path);view.add_argument("cases", nargs="+")
    args = parser.parse_args()
    if args.command == "audit":
        report = audit(args.dataset, args.splits, json.loads(args.contract.read_text()))
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"{report['train_count']} train; {report['validation_count']} validation; {report['axis_codes']}")
    elif args.command == "ras":
        changes = write_ras_dataset(args.dataset, args.raw_out)
        args.out.write_text(json.dumps(changes, indent=2) + "\n", encoding="utf-8")
        print(f"RAS preparation complete: {len(changes)} entries.")
    else:
        preview(args.dataset, args.cases, args.out);print(args.out)


if __name__ == "__main__":main()
