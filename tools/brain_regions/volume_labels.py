"""Atlas regions as a volume: each gray-matter voxel takes the region of the nearest cortical surface point.

Feasibility step for a model that predicts regions directly from the MRI (proposal "Yol 2"). charm writes
the white, central and pial surface of each hemisphere with one vertex order, so `regions.py`'s per-vertex
labels apply to all three. A gray-matter voxel in charm's `final_tissues` takes the code of the nearest
point on any of these surfaces, in either hemisphere. Voxels farther than `MAX_MM` from the cortex
(cerebellum, deep gray matter) and voxels nearest an unlabeled vertex (medial wall) become OTHER_GM.

Codes: 0 not gray matter, 1 other gray matter, 1001+ left regions, 2001+ right regions (atlas index + 1).

    python tools/brain_regions/volume_labels.py m2m_SUBJECT --out DIR [--atlas DK40] [--max-mm 3]
"""
import argparse
import json
import sys
from pathlib import Path

import nibabel as nib
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import regions as rg  # noqa: E402

CHARM_GM = 2
OTHER_GM = 1
HEMI_OFFSET = {"lh": 1000, "rh": 2000}
LAYERS = ("white", "central", "pial")
MAX_MM = 3.0


def label_volume(gm, affine, points, codes, max_mm=MAX_MM, far=OTHER_GM):
    """Code of the nearest surface point (world mm) for each voxel in `gm`; `far` beyond `max_mm`."""
    out = np.zeros(gm.shape, np.uint16)
    ijk = np.argwhere(gm)
    if not len(ijk):
        return out
    bound = np.nextafter(max_mm, np.inf)  # cKDTree's bound is strict; include voxels exactly max_mm away
    distance, nearest = cKDTree(points).query(nib.affines.apply_affine(affine, ijk), distance_upper_bound=bound)
    values = np.full(len(ijk), far, np.uint16)
    close = np.isfinite(distance)
    values[close] = codes[nearest[close]]
    out[tuple(ijk.T)] = values
    return out


def cortex_points(m2m, atlas="DK40"):
    """Points of all three surfaces of both hemispheres, their codes, and {code: (name, rgb)}."""
    result = rg.subject_regions(m2m, atlas)
    points, codes = [], []
    table = {OTHER_GM: ("Other gray matter", tuple(rg.UNLABELED_COLOR))}
    for hemi in result.hemispheres:
        known = hemi.labels != rg.UNKNOWN
        hemi_codes = np.full(len(hemi.labels), OTHER_GM, np.uint16)
        hemi_codes[known] = HEMI_OFFSET[hemi.name] + hemi.labels[known] + 1
        for layer in LAYERS:
            layer_points, _ = rg.read_surface(Path(m2m) / "surfaces" / f"{hemi.name}.{layer}.gii")
            if len(layer_points) != len(hemi_codes):
                raise ValueError(f"{hemi.name}.{layer} and the pial surface have different vertex counts.")
            points.append(layer_points)
            codes.append(hemi_codes)
        for label in np.unique(hemi.labels[known]):
            table[int(HEMI_OFFSET[hemi.name] + label + 1)] = (rg.display_name(hemi, int(label)),
                                                             tuple(int(c) for c in hemi.colors[label]))
    return np.vstack(points), np.concatenate(codes), table


def read_tissues(m2m):
    image = nib.load(str(Path(m2m) / "final_tissues.nii.gz"))
    data = np.asanyarray(image.dataobj)
    if data.ndim == 4 and data.shape[3] == 1:  # charm writes a trailing size-1 axis
        data = data[..., 0]
    return np.rint(data).astype(np.int16), image.affine


def summarize(labels, affine, table):
    """Volume and the share of the largest connected part, per code present."""
    voxel_ml = abs(np.linalg.det(affine[:3, :3])) / 1000.0
    boxes = ndimage.find_objects(labels)
    rows = {}
    for code, (name, rgb) in sorted(table.items()):
        box = boxes[code - 1] if code - 1 < len(boxes) else None
        if box is None:
            continue
        mask = labels[box] == code
        parts, count = ndimage.label(mask, structure=ndimage.generate_binary_structure(3, 3))
        largest = np.bincount(parts.ravel())[1:].max() / mask.sum() if count else 0.0
        rows[str(code)] = {"name": name, "rgb": list(rgb), "ml": round(float(mask.sum() * voxel_ml), 2),
                           "parts": int(count), "largest_part": round(float(largest), 4)}
    return rows


def qc_figure(m2m, labels, table, path, focus_code, left_only=False):
    """Three slices through the centre of `focus_code` (its left half with `left_only`), cropped to the brain."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    t1_image = nib.load(str(Path(m2m) / "T1.nii.gz"))
    t1 = np.asanyarray(nib.as_closest_canonical(t1_image).dataobj).astype(float)
    lab = np.asanyarray(nib.as_closest_canonical(nib.Nifti1Image(labels, t1_image.affine)).dataobj)
    if t1.shape != lab.shape:
        raise ValueError("T1 and tissue grids differ; the figure needs one grid.")
    lut = np.zeros((int(lab.max()) + 1, 4))
    for code, (_, rgb) in table.items():
        lut[code] = [*np.asarray(rgb) / 255.0, 0.85]
    focus = np.argwhere(lab == focus_code)
    brain = np.argwhere(lab > 0)
    if left_only and len(focus):  # RAS array: the left hemisphere has the lower first index
        focus = focus[focus[:, 0] < np.median(brain[:, 0])]
    centre = focus.mean(axis=0).round().astype(int) if len(focus) else np.array(lab.shape) // 2
    lo = np.maximum(brain.min(axis=0) - 6, 0)
    hi = np.minimum(brain.max(axis=0) + 6, np.array(lab.shape) - 1)
    views = [("Sagittal", np.s_[centre[0], lo[1]:hi[1], lo[2]:hi[2]]),
             ("Coronal", np.s_[lo[0]:hi[0], centre[1], lo[2]:hi[2]]),
             ("Axial", np.s_[lo[0]:hi[0], lo[1]:hi[1], centre[2]])]
    vmax = np.percentile(t1[lab > 0], 99)
    fig, axes = plt.subplots(1, 3, figsize=(15, 5.5))
    for ax, (title, sl) in zip(axes, views):
        ax.imshow(t1[sl].T, cmap="gray", origin="lower", vmin=0, vmax=vmax)
        ax.imshow(lut[lab[sl]].transpose(1, 0, 2), origin="lower", interpolation="nearest")
        ax.set_title(title)
        ax.axis("off")
    fig.suptitle(f"{Path(m2m).name}: slices through {table[focus_code][0]}")
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("m2m", type=Path)
    parser.add_argument("--out", type=Path, required=True, help="Output folder (keep it outside Git)")
    parser.add_argument("--atlas", choices=rg.ATLASES, default="DK40")
    parser.add_argument("--max-mm", type=float, default=MAX_MM)
    args = parser.parse_args(argv)
    subject = args.m2m.name.removeprefix("m2m_")
    args.out.mkdir(parents=True, exist_ok=True)

    tissues, affine = read_tissues(args.m2m)
    points, codes, table = cortex_points(args.m2m, args.atlas)
    labels = label_volume(tissues == CHARM_GM, affine, points, codes, args.max_mm)
    stem = args.out / f"{subject}_regions_{args.atlas}"
    nib.save(nib.Nifti1Image(labels, affine), str(stem) + ".nii.gz")

    rows = summarize(labels, affine, table)
    gm_ml = sum(r["ml"] for r in rows.values())
    cortical = [r for code, r in rows.items() if int(code) != OTHER_GM]
    report = {"subject": subject, "atlas": args.atlas, "max_mm": args.max_mm, "gray_matter_ml": round(gm_ml, 1),
              "cortical_share": round(sum(r["ml"] for r in cortical) / gm_ml, 4) if gm_ml else 0.0,
              "regions": len(cortical),
              "median_largest_part": round(float(np.median([r["largest_part"] for r in cortical])), 4) if cortical else 0.0,
              "codes": rows}
    Path(str(stem) + ".json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    focus = next((c for c, (name, _) in table.items() if name == "Left precentral"), OTHER_GM)
    qc_figure(args.m2m, labels, table, args.out / f"{subject}_qc.png", focus)
    print(f"{subject}: {report['regions']} regions, cortical share {report['cortical_share']:.1%}, "
          f"median largest part {report['median_largest_part']:.1%}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
