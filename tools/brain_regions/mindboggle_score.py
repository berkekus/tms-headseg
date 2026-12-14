"""Score predicted cortical regions against Mindboggle-101's manually edited DKT31 labels (EXP-011, D-005).

Predictions are E4-style run folders (`prediction_regions.nii.gz` + `region_labels.json`, regions without
hemisphere; the side comes from the brain's symmetry plane) or charm region volumes from volume_labels.py.
`--merge-dk-only` first gives the voxels of DK40's three extra regions to their nearest DKT31 region, so a
DK40 model is scored on the same 31 regions as a DKT31 model.

Per subject: Dice per hemisphere and region (only regions present in the reference or prediction), cortex
Dice, and for each manual cortex voxel the nearest predicted region voxel within 3 mm (coverage, side and
region agreement, overall and per region).

    python tools/brain_regions/mindboggle_score.py VOLUMES RUNS OUT.json [--kind e4|charm] [--merge-dk-only]
"""
import argparse
import json
import sys
from pathlib import Path

import nibabel as nib
import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dkt  # noqa: E402
import volume_regions as vr  # noqa: E402

# FreeSurfer cortical codes (1000 + index left, 2000 + index right); DKT31 leaves out 1, 4, 32 and 33.
FS = {1: "bankssts", 2: "caudalanteriorcingulate", 3: "caudalmiddlefrontal", 4: "corpuscallosum", 5: "cuneus",
      6: "entorhinal", 7: "fusiform", 8: "inferiorparietal", 9: "inferiortemporal", 10: "isthmuscingulate",
      11: "lateraloccipital", 12: "lateralorbitofrontal", 13: "lingual", 14: "medialorbitofrontal",
      15: "middletemporal", 16: "parahippocampal", 17: "paracentral", 18: "parsopercularis", 19: "parsorbitalis",
      20: "parstriangularis", 21: "pericalcarine", 22: "postcentral", 23: "posteriorcingulate", 24: "precentral",
      25: "precuneus", 26: "rostralanteriorcingulate", 27: "rostralmiddlefrontal", 28: "superiorfrontal",
      29: "superiorparietal", 30: "superiortemporal", 31: "supramarginal", 32: "frontalpole", 33: "temporalpole",
      34: "transversetemporal", 35: "insula"}
DKT31 = sorted(set(FS.values()) - set(dkt.DK_ONLY) - {"corpuscallosum"})
NEAR_MM = 3.0


def reference(volumes, subject):
    """(affine, side 0/1 left/2 right, region name) of a subject's manual DKT31 cortex."""
    image = nib.load(str(Path(volumes) / subject / "labels.DKT31.manual.nii.gz"))
    codes = np.asarray(image.dataobj).astype(np.int32)
    side = np.where(codes >= 2000, 2, np.where(codes >= 1000, 1, 0)).astype(np.int8)
    name = np.full(codes.shape, "", object)
    for code in np.unique(codes[codes > 0]):
        name[codes == code] = FS[int(code) % 1000]
    return image.affine, side, name


def predicted_e4(run, merge_dk_only=False):
    """(affine, side, region name) from an E4-style run folder."""
    run = Path(run)
    image = nib.load(str(run / "prediction_regions.nii.gz"))
    labels = np.asarray(image.dataobj).astype(np.int64)
    names = {int(v): n for n, v in json.loads((run / "region_labels.json").read_text())["labels"].items()}
    values, region_names = vr.region_values(names)
    if merge_dk_only:
        labels = dkt.merge_dk_only(labels, dict(zip(values, region_names)), image.header.get_zooms()[:3])
    brain = np.isin(labels, vr.gray_matter_values(names) + [v for v, n in names.items() if n == "white_matter"])
    world = nib.affines.apply_affine(image.affine, np.argwhere(brain))
    normal, offset = vr.symmetry_plane(world)
    side = np.zeros(labels.shape, np.int8)
    side[brain] = np.where(vr.right_side(world, normal, offset), 2, 1)
    name = np.full(labels.shape, "", object)
    for value, region in zip(values, region_names):
        name[labels == value] = region
    side[name == ""] = 0
    return image.affine, side, name


def predicted_charm(run, merge_dk_only=False):
    """(affine, side, region name) from volume_labels.py output (<subject>_regions_DK40.nii.gz + .json)."""
    run = Path(run)
    image = nib.load(str(run / f"{run.name}_regions_DK40.nii.gz"))
    table = json.loads((run / f"{run.name}_regions_DK40.json").read_text())["codes"]
    codes = np.asarray(image.dataobj).astype(np.int32)
    if merge_dk_only:
        regions = {int(code): entry["name"].split(" ", 1)[1] for code, entry in table.items() if int(code) >= 1001}
        for hemi in (1000, 2000):  # merge within each hemisphere
            own = {code: name for code, name in regions.items() if hemi < code < hemi + 1000}
            masked = np.where((codes > hemi) & (codes < hemi + 1000), codes, 0)
            codes = np.where(masked > 0, dkt.merge_dk_only(masked, own, image.header.get_zooms()[:3]), codes)
    side = np.where(codes >= 2001, 2, np.where(codes >= 1001, 1, 0)).astype(np.int8)
    name = np.full(codes.shape, "", object)
    for code in np.unique(codes[codes >= 1001]):
        name[codes == code] = table[str(int(code))]["name"].split(" ", 1)[1]
    side[name == ""] = 0
    return image.affine, side, name


def score(ref, pred, near_mm=NEAR_MM):
    ref_affine, ref_side, ref_name = ref
    affine, side, name = pred
    if not np.allclose(ref_affine, affine, atol=1e-3) or ref_side.shape != side.shape:
        raise ValueError("Reference and prediction grids differ.")
    out = {"dice": {}}
    for hemi, code in (("lh", 1), ("rh", 2)):
        for region in DKT31:
            a = (ref_side == code) & (ref_name == region)
            b = (side == code) & (name == region)
            if a.any() or b.any():
                out["dice"][f"{hemi}.{region}"] = float(2 * (a & b).sum() / (a.sum() + b.sum()))
    out["mean_dice"] = float(np.mean(list(out["dice"].values())))
    ref_ctx, pred_ctx = ref_side > 0, side > 0
    out["cortex_dice"] = float(2 * (ref_ctx & pred_ctx).sum() / (ref_ctx.sum() + pred_ctx.sum()))
    ref_idx, pred_idx = np.argwhere(ref_ctx), np.argwhere(pred_ctx)
    dist, near = cKDTree(nib.affines.apply_affine(affine, pred_idx)).query(
        nib.affines.apply_affine(affine, ref_idx), distance_upper_bound=near_mm + 1e-6)
    covered = np.isfinite(dist)
    got, want = pred_idx[near[covered]], ref_idx[covered]
    got_side, got_name = side[tuple(got.T)], name[tuple(got.T)]
    want_side, want_name = ref_side[tuple(want.T)], ref_name[tuple(want.T)]
    correct = (got_side == want_side) & (got_name == want_name)
    out["covered"] = float(covered.mean())
    out["side_correct"] = float((got_side == want_side).mean())
    out["region_correct"] = float(correct.mean())
    out["to_non_dkt"] = float(np.isin(got_name, list(dkt.DK_ONLY)).mean())
    keep = ~np.isin(got_name, list(dkt.DK_ONLY))
    out["region_correct_dkt_only"] = float(correct[keep].mean())
    out["region_correct_by_region"] = {str(r): float(correct[want_name == r].mean()) for r in np.unique(want_name)}
    return out


def summary(results):
    """Means over subjects of the headline numbers, and precentral Dice (both hemispheres)."""
    keys = ("mean_dice", "cortex_dice", "covered", "side_correct", "region_correct", "region_correct_dkt_only")
    out = {key: float(np.mean([r[key] for r in results.values()])) for key in keys}
    out["precentral_dice"] = float(np.mean([r["dice"][f"{h}.precentral"] for r in results.values() for h in ("lh", "rh")
                                            if f"{h}.precentral" in r["dice"]]))
    out["subjects"] = len(results)
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("volumes", type=Path, help="Mindboggle <cohort>_volumes folder")
    parser.add_argument("runs", type=Path, help="Folder with one prediction folder per subject")
    parser.add_argument("out", type=Path, help="Output JSON")
    parser.add_argument("--kind", choices=("e4", "charm"), default="e4")
    parser.add_argument("--merge-dk-only", action="store_true", help="Merge DK40's three extra regions first")
    args = parser.parse_args(argv)
    results = {}
    runs = sorted((p for p in args.runs.iterdir() if p.is_dir()), key=lambda p: (len(p.name), p.name))
    for run in runs:
        ref = reference(args.volumes, run.name)
        pred = (predicted_e4 if args.kind == "e4" else predicted_charm)(run, args.merge_dk_only)
        r = results[run.name] = score(ref, pred)
        print(f"{run.name}: Dice {r['mean_dice']:.3f}  cortex {r['cortex_dice']:.3f}  region {r['region_correct']:.3f}  "
              f"side {r['side_correct']:.4f}  covered {r['covered']:.3f}", flush=True)
    total = summary(results)
    print(json.dumps(total, indent=1))
    args.out.write_text(json.dumps({"summary": total, "subjects": results,
                                    "options": {"kind": args.kind, "merge_dk_only": args.merge_dk_only}}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
