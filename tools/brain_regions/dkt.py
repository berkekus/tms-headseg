"""DK40 → DKT31 for tissue + region label volumes (D-006).

DKT31 (Klein & Tourville 2012) is DK40 without three regions: the banks of the superior temporal sulcus,
the frontal pole and the temporal pole. Their voxels go to the nearest voxel of a remaining region, so
each piece joins the neighbors it touches. The other regions keep their names and order.

Label layout (E4 and its DKT31 successor): 0–5 tissues, then one value per cortical region ("ctx_…",
without hemisphere), then "ignore" (training only, the highest value).
"""
import numpy as np
from scipy.ndimage import distance_transform_edt

DK_ONLY = ("bankssts", "frontalpole", "temporalpole")
REGION_PREFIX = "ctx_"


def dkt_labels(dk_labels):
    """{name: value} for DKT31 from a DK40 {name: value}: same tissues, regions in the same order without the
    three DK-only regions, ignore last. Values are consecutive."""
    ordered = sorted(dk_labels.items(), key=lambda item: item[1])
    keep = [name for name, _ in ordered
            if name != "ignore" and not (name.startswith(REGION_PREFIX) and name[len(REGION_PREFIX):] in DK_ONLY)]
    labels = {name: value for value, name in enumerate(keep)}
    if "ignore" in dk_labels:
        labels["ignore"] = len(keep)
    return labels


def merge_dk_only(labels, region_names, zooms=(1.0, 1.0, 1.0)):
    """Copy of `labels` where voxels of a DK-only region take the value of the nearest voxel of another region.

    `region_names` is {value: region name without prefix} for the cortical regions of `labels`. Distances are
    in millimetres (`zooms`). Voxels of other values are unchanged."""
    labels = np.asarray(labels)
    drop = [value for value, name in region_names.items() if name in DK_ONLY]
    keep = [value for value, name in region_names.items() if name not in DK_ONLY]
    moving = np.isin(labels, drop)
    out = labels.copy()
    if not moving.any():
        return out
    target = np.isin(labels, keep)
    if not target.any():
        raise ValueError("No DKT31 region voxels to merge the DK-only regions into.")
    _, nearest = distance_transform_edt(~target, sampling=zooms, return_indices=True)
    index = np.nonzero(moving)
    out[index] = labels[tuple(axis[index] for axis in nearest)]
    return out


def convert(labels, dk_labels, zooms=(1.0, 1.0, 1.0)):
    """A DK40 tissue + region volume in DKT31 values, and the DKT31 {name: value}."""
    new_labels = dkt_labels(dk_labels)
    regions = {value: name[len(REGION_PREFIX):] for name, value in dk_labels.items() if name.startswith(REGION_PREFIX)}
    merged = merge_dk_only(labels, regions, zooms)
    lookup = np.full(max(dk_labels.values()) + 1, -1, np.int64)
    for name, value in dk_labels.items():
        if name in new_labels:
            lookup[value] = new_labels[name]
    values = np.asarray(merged).astype(np.int64)
    if values.min() < 0 or values.max() >= len(lookup):
        raise ValueError("The volume has values outside the DK40 label table.")
    out = lookup[values]
    if (out < 0).any():
        raise ValueError("DK-only region voxels remained after merging.")
    return out.astype(np.asarray(labels).dtype), new_labels
