"""Geometry and file checks for model-bound anatomy reviews."""
from hashlib import sha256
import json
from pathlib import Path

import numpy as np


def atlas_metrics(regions):
    """Allocate a third of each triangle area to each corner, including unlabeled ones."""
    digest = sha256()
    areas = {}
    pairs = {}
    for hemi in regions.hemispheres:
        for array, dtype in ((hemi.points, "<f8"), (hemi.triangles, "<i8"), (hemi.labels, "<i8")):
            digest.update(str(array.shape).encode())
            digest.update(np.ascontiguousarray(array, dtype=dtype))
        digest.update(json.dumps([hemi.name, list(map(str, hemi.names))]).encode())
        triangles = hemi.triangles
        a, b, c = np.asarray(hemi.points, float)[triangles].transpose(1, 0, 2)
        thirds = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 6
        weights = np.bincount(triangles.ravel(), np.repeat(thirds, 3), minlength=len(hemi.points))
        valid = hemi.labels >= 0
        sums = np.bincount(hemi.labels[valid], weights[valid])
        for label in np.unique(hemi.labels[valid]):
            key = (hemi.name, int(label))
            areas[key] = float(sums[label])
            # Compare only unambiguous names in the same atlas.
            name = str(hemi.names[label])
            if regions.atlas == "HCP_MMP1":
                name = name.removeprefix("L_" if hemi.name == "lh" else "R_")
            pairs.setdefault(name, []).append(key)
    opposite = {}
    for keys in pairs.values():
        if len(keys) == 2 and keys[0][0] != keys[1][0]:
            a, b = keys
            opposite[a], opposite[b] = areas[b], areas[a]
    return digest.hexdigest(), areas, opposite


def model_key(metrics, model):
    digest = sha256(metrics[0].encode())
    if model is not None:
        volume = model.volume
        digest.update(np.asarray(volume.source_affine, "<f8").tobytes())
        digest.update(np.asarray(volume.source_shape, "<i8").tobytes())
    return digest.hexdigest()


def read_entries(path, view):
    """Rebuild labels and measurements from the active model, never from the report."""
    path = Path(path)
    if path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("Review file is too large.")
    data = json.loads(path.read_text(encoding="utf-8"))
    return validated_entries(data, view)


def validated_entries(data, view):
    if not isinstance(data, dict) or data.get("schema") != "anatomy-review-v3":
        raise ValueError("Open a review saved with model verification (v3).")
    if (view.regions is None or data.get("atlas") != view.regions.atlas
            or data.get("model_key") != view.review_key or data.get("source") != view.review_source
            or data.get("units_assumed") is not bool(getattr(view.model, "units_assumed", False))):
        raise ValueError("Open the original model and atlas before importing this review.")
    rows = data.get("entries")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 1000:
        raise ValueError("A review must contain 1 to 1000 entries.")
    result = []
    means = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid entry.")
        side, label = row.get("hemisphere"), row.get("label_index")
        key = side, label
        note, xyz, method = row.get("note"), row.get("ras_mm"), row.get("method")
        if (side not in ("lh", "rh") or type(label) is not int or key not in view.region_items
                or not isinstance(note, str) or len(note) > 500
                or not isinstance(xyz, list) or len(xyz) != 3
                or not all(type(n) in (int, float) and abs(n) < 1e6 for n in xyz)):
            raise ValueError("Invalid region, note or position.")
        if method == "vertex_mean":
            if key not in means:
                means[key] = view.region_mean(key)
            if not np.allclose(xyz, means[key], atol=1e-5, rtol=0):
                raise ValueError("Region mean does not match this model.")
        elif method == "surface_click":
            nearest = view.nearest_region(xyz, include_hidden=True)
            if not nearest or nearest[0] != key:
                raise ValueError("The point does not match its surface label.")
        else:
            raise ValueError("Unknown measurement method.")
        entry = view.make_entry(key, method, xyz, note)
        if "study_example" in row:
            from study_guide import add_study_reference
            add_study_reference(entry, view, row["study_example"])
        result.append(entry)
    return result
