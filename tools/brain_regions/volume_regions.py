"""Brain regions from a tissue + region label volume (E4), without charm's surfaces.

E4 predicts the 34 DK40 cortical regions without a hemisphere: nnU-Net mirrors left and right during
training. Here the side comes from the brain's mirror-symmetry plane, fitted to the prediction itself, and
each hemisphere's outer brain surface takes the region of the nearest predicted gray-matter voxel on the
same side. The result is a regions.CortexRegions, so MRI Workbench draws, lists and picks it like charm's
atlas layer.

On the 16 E4 validation subjects the symmetry plane put 99.56% of region voxels on the side charm's
surfaces give; a plane along the image x axis put 96.5% (knowledge/experiments/region-volume-labels.md).

    python tools/brain_regions/volume_regions.py prediction.nii.gz dataset.json
"""
import argparse
import json
import sys
import time
from pathlib import Path

import nibabel as nib
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.optimize import minimize
from scipy.spatial import cKDTree

try:  # as brain_regions.volume_regions (Workbench): share regions' classes and constants
    from . import regions as rg
except ImportError:  # as a script or from this folder's tests
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import regions as rg  # noqa: E402

REGION_PREFIX = "ctx_"
ATLAS = "DK40"
TISSUE_CODES = {"skin": 1, "skull": 2, "csf": 3, "other_gray_matter": 4, "white_matter": 5}  # E1/E2 values
GRAY_MATTER = 4
NEAREST_MM = 3.0         # a surface vertex farther than this from any gray matter stays unlabeled
PLANE_SAMPLE = 30_000    # brain points used to fit the symmetry plane
GRID_MM = 2.0
MIN_PART = 0.05          # drop disconnected brain pieces smaller than this share of the largest piece


def read_label_names(dataset_json):
    """{value: name} from an nnU-Net dataset.json ({"labels": {name: value}})."""
    labels = json.loads(Path(dataset_json).read_text(encoding="utf-8"))["labels"]
    return {int(value): str(name) for name, value in labels.items()}


def region_values(names):
    """Values and cortical names of the cortical regions, in label order."""
    found = sorted((value, name[len(REGION_PREFIX):]) for value, name in names.items() if name.startswith(REGION_PREFIX))
    if not found:
        raise ValueError(f"The label names have no cortical regions ('{REGION_PREFIX}…').")
    return [value for value, _ in found], [name for _, name in found]


def predicted_atlas(names):
    values, _ = region_values(names)
    return "DKT31" if values == list(range(6, 37)) and names.get(37) == "ignore" else "DK40"


def gray_matter_values(names):
    """Values that are gray matter: other gray matter, the regions and the training-only ignore label."""
    return sorted(value for value, name in names.items()
                  if name.startswith(REGION_PREFIX) or name in ("other_gray_matter", "ignore"))


def to_tissues(labels, names):
    """The five tissues (E1/E2 values 0–5) of a tissue + region label volume."""
    out = np.zeros(labels.shape, np.uint8)
    gray = set(gray_matter_values(names))
    for value, name in names.items():
        out[labels == value] = GRAY_MATTER if value in gray else TISSUE_CODES.get(name, 0)
    return out


def plane_normal(yaw, roll):
    """The image x axis turned by yaw (about z) and roll (about y), in degrees."""
    y, r = np.radians([yaw, roll])
    return np.array([np.cos(y) * np.cos(r), np.sin(y), np.sin(r) * np.cos(y)])


def symmetry_plane(points, sample=PLANE_SAMPLE, seed=0):
    """Plane (normal, offset) that best mirrors the brain onto itself; normal.x > 0, so normal·p > offset is
    the subject's right in RAS world coordinates. Starts from the plane along the image x axis."""
    points = np.asarray(points, float)
    if len(points) > sample:
        points = points[np.random.default_rng(seed).choice(len(points), sample, replace=False)]
    center = points.mean(0)
    local = points - center
    low = local.min(0) - 4 * GRID_MM
    shape = np.ceil((local.max(0) - low) / GRID_MM).astype(int) + 8
    grid = np.zeros(shape, np.float32)
    np.add.at(grid, tuple(np.floor((local - low) / GRID_MM).astype(int).T), 1.0)
    density = gaussian_filter(grid, 1.0)

    def cost(params):
        normal = plane_normal(params[0], params[1])
        mirrored = local - 2 * ((local @ normal) - params[2])[:, None] * normal
        return -map_coordinates(density, ((mirrored - low) / GRID_MM).T, order=1).mean()

    best = minimize(cost, [0.0, 0.0, 0.0], method="Powell")
    normal = plane_normal(best.x[0], best.x[1])
    return normal, float(best.x[2] + normal @ center)


def right_side(points, normal, offset):
    return np.asarray(points) @ normal > offset


def main_parts(mask, keep=MIN_PART):
    """The mask without connected parts smaller than `keep` of its largest part (stray voxels)."""
    from scipy.ndimage import label
    parts, count = label(mask)
    if count < 2:
        return mask
    sizes = np.bincount(parts.ravel())[1:]
    return np.isin(parts, 1 + np.flatnonzero(sizes >= keep * sizes.max()))


def hemisphere_surface(mask, affine, step=1):
    """Outer surface of a voxel mask in world coordinates (marching cubes on the cropped mask)."""
    from skimage.measure import marching_cubes
    index = np.argwhere(mask)
    low, high = index.min(0), index.max(0) + 1
    cropped = np.pad(mask[tuple(slice(a, b) for a, b in zip(low, high))], 1).astype(np.float32)
    vertices, faces, _, _ = marching_cubes(cropped, 0.5, step_size=step, allow_degenerate=False)
    return nib.affines.apply_affine(affine, vertices + low - 1), faces.astype(np.int64)


def regions_from_labels(labels, affine, names, step=1, nearest_mm=NEAREST_MM):
    """CortexRegions (DK40 or DKT31, left and right) from a tissue + region label volume and its {value: name}."""
    labels = np.asarray(labels)
    values, region_names = region_values(names)
    gray = gray_matter_values(names)
    brain = np.isin(labels, gray + [v for v, n in names.items() if n == "white_matter"])
    if not np.isin(labels, values).any():
        raise ValueError("The prediction has no cortical region voxels.")
    world = nib.affines.apply_affine(affine, np.argwhere(brain))
    normal, offset = symmetry_plane(world)
    side = np.zeros(labels.shape, np.int8)  # 1 left, 2 right, 0 outside the brain
    side[brain] = np.where(right_side(world, normal, offset), 2, 1)

    template_names, template_colors = rg.load_template("lh", ATLAS)[2:]
    by_name = {name: tuple(int(c) for c in color) for name, color in zip(template_names, template_colors)}
    colors = np.array([by_name.get(name, rg.UNLABELED_COLOR) for name in region_names], np.uint8)
    index_of = np.full(int(max(labels.max(), max(names))) + 1, rg.UNKNOWN, np.int64)
    index_of[values] = np.arange(len(values))

    hemispheres = []
    for code, hemi in ((1, "lh"), (2, "rh")):
        mask = side == code
        if not mask.any():
            raise ValueError(f"No brain voxels on the {rg.HEMISPHERE_NAMES[hemi].lower()} side.")
        mask = main_parts(mask)
        points, triangles = hemisphere_surface(mask, affine, step)
        gm = np.argwhere(mask & np.isin(labels, gray))
        vertex_labels = np.full(len(points), rg.UNKNOWN, np.int64)
        if len(gm):
            gm_labels = index_of[labels[tuple(gm.T)]]
            distance, nearest = cKDTree(nib.affines.apply_affine(affine, gm)).query(
                points, distance_upper_bound=np.nextafter(nearest_mm, np.inf))
            close = np.isfinite(distance)
            vertex_labels[close] = gm_labels[nearest[close]]
        hemispheres.append(rg.Hemisphere(hemi, points, triangles, vertex_labels, list(region_names), colors))
    return rg.CortexRegions(predicted_atlas(names), hemispheres, surface="predicted brain surface")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("prediction", type=Path, help="Tissue + region labels (NIfTI)")
    parser.add_argument("dataset_json", type=Path, help="The model's dataset.json (label names)")
    parser.add_argument("--step", type=int, default=1, help="Marching-cubes step in voxels")
    args = parser.parse_args(argv)
    image = nib.load(str(args.prediction))
    started = time.perf_counter()
    result = regions_from_labels(np.asarray(image.dataobj).astype(np.int64), image.affine,
                                 read_label_names(args.dataset_json), args.step)
    for hemi in result.hemispheres:
        known = hemi.labels != rg.UNKNOWN
        print(f"{hemi.name}: {len(hemi.points):,} vertices, {len(np.unique(hemi.labels[known]))} regions, "
              f"{100 * (~known).mean():.1f}% unlabeled")
    print(f"{time.perf_counter() - started:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
