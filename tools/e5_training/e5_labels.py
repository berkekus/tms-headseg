"""Training labels for E5: E4's tissues with DKT31 cortical regions (D-005).

Two sources, one label layout (0–5 tissues, 6–36 the 31 DKT31 regions without hemisphere, 37 ignore):

- **Mindboggle-101 subjects.** Tissues come from E4's prediction on the subject, so the gray-matter
  convention stays the one E4 learned from charm. Each voxel E4 calls cortex takes the DKT31 region of the
  nearest manually labeled cortex voxel within NEAR_MM; cortex with no manual label that close becomes
  ignore. Voxels E4 calls other gray matter but the manual labels call cortex also become ignore.
- **E4's charm subjects.** Their DK40 labels become DKT31 with tools/brain_regions/dkt.py.
"""
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brain_regions"))
import dkt  # noqa: E402

NEAR_MM = 3.0
OTHER_GM, FIRST_REGION = 4, 6
# FreeSurfer cortical index (code % 1000) → DKT31 name; Mindboggle's manual labels use these.
FS_CORTEX = {2: "caudalanteriorcingulate", 3: "caudalmiddlefrontal", 5: "cuneus", 6: "entorhinal", 7: "fusiform",
             8: "inferiorparietal", 9: "inferiortemporal", 10: "isthmuscingulate", 11: "lateraloccipital",
             12: "lateralorbitofrontal", 13: "lingual", 14: "medialorbitofrontal", 15: "middletemporal",
             16: "parahippocampal", 17: "paracentral", 18: "parsopercularis", 19: "parsorbitalis",
             20: "parstriangularis", 21: "pericalcarine", 22: "postcentral", 23: "posteriorcingulate",
             24: "precentral", 25: "precuneus", 26: "rostralanteriorcingulate", 27: "rostralmiddlefrontal",
             28: "superiorfrontal", 29: "superiorparietal", 30: "superiortemporal", 31: "supramarginal",
             34: "transversetemporal", 35: "insula"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def manual_regions(codes, labels):
    """DKT31 value per voxel of Mindboggle's manual cortex (codes 1002–1035 left, 2002–2035 right), 0 elsewhere."""
    codes = np.asarray(codes).astype(np.int64)
    out = np.zeros(codes.shape, np.int16)
    cortex = (codes > 1000) & (codes < 3000) & (codes % 1000 != 0)  # x000 = "unknown" cortex
    unknown = sorted(set(np.unique(codes[cortex] % 1000).tolist()) - set(FS_CORTEX))
    require(not unknown, f"Cortical codes outside DKT31: {unknown}")
    for index, name in FS_CORTEX.items():
        out[cortex & (codes % 1000 == index)] = labels["ctx_" + name]
    return out


def mindboggle_labels(e4_prediction, e4_labels, manual_codes, labels, affine, near_mm=NEAR_MM):
    """E5 labels for one Mindboggle subject, and counts for the manifest.

    `e4_prediction` uses E4's values (`e4_labels`, DK40); `manual_codes` is labels.DKT31.manual on the
    same grid; `labels` is the E5 {name: value} table."""
    import nibabel as nib
    pred = np.asarray(e4_prediction).astype(np.int64)
    ignore = labels["ignore"]
    region_values = [v for n, v in e4_labels.items() if n.startswith(dkt.REGION_PREFIX)]
    e4_cortex = np.isin(pred, region_values)
    manual = manual_regions(manual_codes, labels)
    out = np.where(e4_cortex, 0, pred)  # tissues and other gray matter keep E4's values
    require(out.max() < FIRST_REGION, "E4 tissue values must be 0–5.")
    out = out.astype(np.uint8)
    manual_index = np.argwhere(manual > 0)
    target = np.argwhere(e4_cortex)
    require(len(manual_index) > 0, "No manual cortex labels.")
    manual_world = nib.affines.apply_affine(affine, manual_index)
    target_world = nib.affines.apply_affine(affine, target)
    distance, nearest = cKDTree(manual_world).query(target_world, distance_upper_bound=near_mm + 1e-6)
    close = np.isfinite(distance)
    values = np.full(len(target), ignore, np.int64)
    values[close] = manual[tuple(manual_index[nearest[close]].T)]
    out[tuple(target.T)] = values
    conflict = (pred == OTHER_GM) & (manual > 0)
    out[conflict] = ignore
    # Share of manual cortex with an E4 cortex voxel within near_mm (how well the two cortices agree).
    manual_covered = 0.0
    if len(target):
        d, _ = cKDTree(target_world).query(manual_world, distance_upper_bound=near_mm + 1e-6)
        manual_covered = float(np.isfinite(d).mean())
    counts = {"region_voxels": int(close.sum()), "ignore_voxels": int((out == ignore).sum()),
              "conflict_voxels": int(conflict.sum()), "other_gm_voxels": int((out == OTHER_GM).sum()),
              "manual_covered": manual_covered}
    return out, counts


def charm_labels(dk_volume, dk_labels, zooms):
    """E4's DK40 training labels in DKT31 values, and the DKT31 table."""
    return dkt.convert(dk_volume, dk_labels, zooms)
