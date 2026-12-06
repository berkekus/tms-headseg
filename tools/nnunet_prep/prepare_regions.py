"""Training labels with tissues and cortical regions (proposal "Yol 2", EXP-011; dataset name provisional).

For each E2 subject (train/validation only) whose charm surfaces are on this machine:

1. Tissues. E2's charm-based labels (Dataset002, with all E2 rules applied), unchanged by default, so the
   model keeps one gray-matter convention. `--reference` (not recommended) instead takes the MultiAxial
   brain from the semi-manual reference (Dataset001): it changed a median 285 mL per MultiAxial subject,
   mostly a different gray-matter convention rather than the stroke lesions it was meant to fix (EXP-011).
2. Regions. Gray matter within MAX_MM of charm's cortical surfaces takes its DK40 region, without the
   hemisphere: nnU-Net mirrors left and right during training, so the side is recovered later from the
   midline. Gray matter farther away stays "other gray matter" when charm's detailed labeling calls it
   cerebellum, deep gray matter or brainstem, and becomes IGNORE otherwise (cortex the surfaces missed).

Labels: 0 background, 1 skin, 2 skull, 3 CSF, 4 other gray matter, 5 white matter,
6.. one per DK40 cortical region, then ignore (training only; nnU-Net needs it to be the highest label).

Outputs (keep them outside Git): labelsTr/, dataset.json, manifest.csv, qc/. Images are not copied;
they are E2's imagesTr, unchanged.

    python tools/nnunet_prep/prepare_regions.py --e2 E2_RAW_DATASET --reference MA_RAW_DATASET \
        --charm-root TMS_DATA --out OUT [--subjects GU008 IXI028]
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

import nibabel as nib
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "brain_regions"))
import regions as rg  # noqa: E402
import volume_labels as vl  # noqa: E402

BACKGROUND, SKIN, SKULL, CSF, GM, WM = range(6)
FIRST_REGION = 6
ATLAS = "DK40"
MAX_MM = vl.MAX_MM
FAR = np.iinfo(np.uint16).max
CONTRACT = HERE.parent / "e2_training" / "e2_contract.json"
GEOMETRY_ATOL = 1e-3
# charm segmentation/labeling.nii.gz (FreeSurfer LUT): gray matter that is not cerebral cortex.
NONCORTICAL_GM = (7, 8, 10, 11, 12, 13, 16, 17, 18, 26, 28,      # left cerebellum, deep gray matter, brainstem
                  46, 47, 49, 50, 51, 52, 53, 54, 58, 60)         # right side
IGNORE_COLOR = (255, 0, 255)


def cortical_regions(atlas=ATLAS):
    """Cortical region names (same in both hemispheres), their colors, and atlas index -> class lookup."""
    found = {}
    for hemi in rg.HEMISPHERES:
        _, _, names, colors = rg.load_template(hemi, atlas)
        found[hemi] = (names, colors)
    names, colors = found["lh"]
    if found["rh"][0] != names:
        raise ValueError("The atlas lists different regions for the two hemispheres.")
    keep = [i for i, name in enumerate(names) if name not in rg.NOT_CORTEX]
    lookup = np.full(len(names), -1, np.int64)
    lookup[keep] = np.arange(len(keep))
    return [names[i] for i in keep], [tuple(int(c) for c in colors[i]) for i in keep], lookup


def ignore_label(region_count):
    return FIRST_REGION + region_count


def label_map(region_names):
    labels = {"background": BACKGROUND, "skin": SKIN, "skull": SKULL, "csf": CSF,
              "other_gray_matter": GM, "white_matter": WM}
    labels.update({f"ctx_{name}": FIRST_REGION + i for i, name in enumerate(region_names)})
    labels["ignore"] = ignore_label(len(region_names))
    return labels


def hybrid_tissues(e2, reference=None):
    """E2 tissues; with a reference, its gray and white matter replace charm's brain."""
    out = e2.astype(np.uint8).copy()
    if reference is None:
        return out
    ref_brain = np.isin(reference, (GM, WM)) & (e2 != BACKGROUND)
    out[np.isin(e2, (GM, WM)) & ~ref_brain] = CSF
    out[ref_brain] = reference[ref_brain]
    return out


def add_regions(tissues, affine, points, codes, labeling, lookup, region_count, max_mm=MAX_MM):
    """Split gray matter into cortical regions; unreachable cortex becomes ignore."""
    gm = tissues == GM
    nearest = vl.label_volume(gm, affine, points, codes, max_mm, far=FAR)
    out = tissues.copy()
    regional = gm & (nearest != FAR) & (nearest != vl.OTHER_GM)
    atlas_index = (nearest[regional] % 1000).astype(np.int64) - 1
    classes = lookup[atlas_index]
    if (classes < 0).any():
        raise ValueError("A surface code points to a non-cortical atlas entry.")
    out[regional] = FIRST_REGION + classes
    far = gm & (nearest == FAR)
    out[far & ~np.isin(labeling, NONCORTICAL_GM)] = ignore_label(region_count)
    return out


def left_right_gm(labels, affine, gm_values):
    """Left/right gray-matter volume ratio, split at the median world x of the brain."""
    gm = np.isin(labels, gm_values)
    brain = gm | (labels == WM)
    if not brain.any():
        return float("nan")
    world_x = lambda mask: nib.affines.apply_affine(affine, np.argwhere(mask))[:, 0]
    midline = np.median(world_x(brain))
    x = world_x(gm)
    right = (x >= midline).sum()
    return float((x < midline).sum() / right) if right else float("nan")


def find_m2m(root, subject):
    found = [p for p in sorted(Path(root).glob(f"**/m2m_{subject}"))
             if p.is_dir() and rg.has_cortex(p) and (p / "segmentation" / "labeling.nii.gz").is_file()]
    return found[0] if found else None


def same_grid(a, b):
    return a.shape[:3] == b.shape[:3] and np.allclose(a.affine, b.affine, atol=GEOMETRY_ATOL)


def read_labels(image):
    data = np.asanyarray(image.dataobj)
    if data.ndim == 4 and data.shape[3] == 1:
        data = data[..., 0]
    return np.rint(data).astype(np.int16)


def convert(subject, e2_dir, reference_dir, m2m, out_dir, region_names, region_colors, lookup):
    start = time.perf_counter()
    e2_image = nib.load(str(e2_dir / "labelsTr" / f"{subject}.nii.gz"))
    e2 = read_labels(e2_image)
    reference = None
    ref_path = reference_dir / "labelsTr" / f"{subject}.nii.gz" if reference_dir else None
    if ref_path is not None and ref_path.is_file():
        ref_image = nib.load(str(ref_path))
        if not same_grid(ref_image, e2_image):
            raise ValueError(f"{subject}: reference and E2 labels are on different grids.")
        reference = read_labels(ref_image)
    labeling_image = nib.load(str(m2m / "segmentation" / "labeling.nii.gz"))
    if not same_grid(labeling_image, e2_image):
        raise ValueError(f"{subject}: charm's labeling and E2 labels are on different grids.")

    tissues = hybrid_tissues(e2, reference)
    points, codes, _ = vl.cortex_points(m2m, ATLAS)
    labels = add_regions(tissues, e2_image.affine, points, codes, read_labels(labeling_image), lookup,
                         len(region_names))
    image = nib.Nifti1Image(labels.astype(np.uint8), e2_image.affine, e2_image.header)
    image.set_data_dtype(np.uint8)
    nib.save(image, str(out_dir / "labelsTr" / f"{subject}.nii.gz"))

    voxel_ml = abs(np.linalg.det(e2_image.affine[:3, :3])) / 1000.0
    ignore = ignore_label(len(region_names))
    regions_present = np.unique(labels[(labels >= FIRST_REGION) & (labels < ignore)])
    table = {GM: ("Other gray matter", tuple(rg.UNLABELED_COLOR)), ignore: ("Ignore", IGNORE_COLOR)}
    table.update({FIRST_REGION + i: (name, region_colors[i]) for i, name in enumerate(region_names)})
    precentral = FIRST_REGION + region_names.index("precentral")
    if same_grid(nib.load(str(m2m / "T1.nii.gz")), e2_image):
        vl.qc_figure(m2m, labels, table, out_dir / "qc" / f"{subject}.png", precentral, left_only=True)
    return {"subject": subject, "cohort": "IXI" if subject.startswith("IXI") else "MultiAxial",
            "tissues": "reference brain" if reference is not None else "E2",
            "lr_gm_e2": round(left_right_gm(e2, e2_image.affine, (GM,)), 3),
            "lr_gm_new": round(left_right_gm(tissues, e2_image.affine, (GM,)), 3),
            "changed_ml": round(float((tissues != e2).sum() * voxel_ml), 1),
            "region_ml": round(float(((labels >= FIRST_REGION) & (labels < ignore)).sum() * voxel_ml), 1),
            "other_gm_ml": round(float((labels == GM).sum() * voxel_ml), 1),
            "ignore_ml": round(float((labels == ignore).sum() * voxel_ml), 1),
            "regions": int(len(regions_present)), "seconds": round(time.perf_counter() - start, 1)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--e2", type=Path, required=True, help="E2 nnU-Net raw dataset (Dataset002_E2Charm)")
    parser.add_argument("--reference", type=Path,
                        help="Not recommended: take MultiAxial brain tissues from this Dataset001 (mixes conventions)")
    parser.add_argument("--charm-root", type=Path, required=True, help="Folder searched for m2m_<subject>")
    parser.add_argument("--out", type=Path, required=True, help="New output folder, outside Git")
    parser.add_argument("--subjects", nargs="*", help="Default: every E2 train/validation subject")
    args = parser.parse_args(argv)
    if args.out.exists() and any(args.out.iterdir()):
        raise SystemExit(f"{args.out} is not empty; choose a new folder so label versions never mix.")
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    split = {s: "train" for s in contract["train"]} | {s: "val" for s in contract["val"]}
    subjects = args.subjects or sorted(split)
    outside = [s for s in subjects if s not in split]
    if outside:
        raise SystemExit(f"Not E2 train/validation subjects (test and calibration stay closed): {outside}")
    for folder in ("labelsTr", "qc"):
        (args.out / folder).mkdir(parents=True, exist_ok=True)

    region_names, region_colors, lookup = cortical_regions()
    rows, missing = [], []
    for subject in subjects:
        m2m = find_m2m(args.charm_root, subject)
        if m2m is None:
            missing.append(subject)
            continue
        row = convert(subject, args.e2, args.reference, m2m, args.out, region_names, region_colors, lookup)
        row["split"] = split[subject]
        rows.append(row)
        print(f"{subject}: L/R gray matter {row['lr_gm_e2']} -> {row['lr_gm_new']}, "
              f"ignore {row['ignore_ml']} mL, {row['regions']} regions, {row['seconds']} s", flush=True)

    labels = label_map(region_names)
    (args.out / "dataset.json").write_text(json.dumps({
        "channel_names": {"0": "T1"}, "labels": labels, "numTraining": len(rows), "file_ending": ".nii.gz",
        "note": "Provisional tissue + DK40 region labels (EXP-011). Images: E2 imagesTr, unchanged. "
                f"Subjects without local charm surfaces were skipped: {missing}"}, indent=2), encoding="utf-8")
    if rows:
        columns = ["subject", "split", "cohort", "tissues", "lr_gm_e2", "lr_gm_new", "changed_ml", "region_ml",
                   "other_gm_ml", "ignore_ml", "regions", "seconds"]
        with open(args.out / "manifest.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=columns)
            writer.writeheader()
            writer.writerows(rows)
    print(f"Wrote {len(rows)} subjects; {len(missing)} without local charm surfaces.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
