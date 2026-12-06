"""Synthetic checks for volume_regions: label names, tissues, the symmetry plane and the colored surfaces."""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

import regions as rg
import volume_regions as vr

NAMES = {0: "background", 1: "skin", 2: "skull", 3: "csf", 4: "other_gray_matter", 5: "white_matter",
         6: "ctx_precentral", 7: "ctx_superiorfrontal", 8: "ignore"}


def tilted_brain(yaw=0.0, roll=0.0, shape=(80, 72, 64)):
    """Two hemispheres mirrored across a plane through the center turned by yaw/roll; 1 mm voxels.
    White matter inside, a gray matter shell; precentral at the front, superior frontal at the back."""
    center = (np.array(shape) - 1) / 2
    grid = np.stack(np.meshgrid(*map(np.arange, shape), indexing="ij"), -1) - center
    normal = vr.plane_normal(yaw, roll)
    across = grid @ normal                                # signed distance from the midline plane
    along = grid - across[..., None] * normal             # position within the plane
    radius = np.linalg.norm(np.stack([np.abs(across) - 14, along[..., 1] / 1.5, along[..., 2] / 1.2], -1), axis=-1)
    labels = np.zeros(shape, np.int16)
    labels[radius < 13] = 6
    labels[(radius < 13) & (along[..., 1] < 0)] = 7
    labels[radius < 9] = 5
    labels[(radius < 13) & (np.abs(across) < 1)] = 0      # interhemispheric gap
    return labels, np.eye(4), normal


class LabelNameTests(unittest.TestCase):
    def test_reads_dataset_json_and_orders_regions(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "dataset.json"
            path.write_text(json.dumps({"labels": {name: value for value, name in NAMES.items()}}), encoding="utf-8")
            names = vr.read_label_names(path)
        self.assertEqual(names, NAMES)
        self.assertEqual(vr.region_values(names), ([6, 7], ["precentral", "superiorfrontal"]))
        self.assertEqual(vr.gray_matter_values(names), [4, 6, 7, 8])

    def test_no_regions_is_an_error(self):
        with self.assertRaises(ValueError):
            vr.region_values({0: "background", 4: "gray_matter"})

    def test_tissues_merge_regions_into_gray_matter(self):
        labels = np.array([0, 1, 2, 3, 4, 5, 6, 7, 8])
        self.assertEqual(vr.to_tissues(labels, NAMES).tolist(), [0, 1, 2, 3, 4, 5, 4, 4, 4])


class PlaneTests(unittest.TestCase):
    def test_finds_a_tilted_midline(self):
        labels, affine, truth = tilted_brain(yaw=6.0, roll=-4.0)
        points = np.argwhere(labels > 0).astype(float)
        normal, offset = vr.symmetry_plane(points)
        angle = np.degrees(np.arccos(np.clip(abs(normal @ truth), -1, 1)))
        self.assertLess(angle, 1.0)
        self.assertGreater(normal[0], 0)
        center = (np.array(labels.shape) - 1) / 2
        self.assertAlmostEqual(float(normal @ center), offset, delta=0.5)

    def test_right_side_is_positive_x(self):
        normal, offset = np.array([1.0, 0, 0]), 0.0
        self.assertEqual(vr.right_side([[5, 0, 0], [-5, 0, 0]], normal, offset).tolist(), [True, False])


class SurfaceTests(unittest.TestCase):
    def test_both_hemispheres_are_colored_by_region(self):
        labels, affine, _ = tilted_brain(yaw=5.0)
        result = vr.regions_from_labels(labels, affine, NAMES)
        self.assertEqual(result.atlas, "DK40")
        self.assertEqual([hemi.name for hemi in result.hemispheres], ["lh", "rh"])
        center = (np.array(labels.shape) - 1) / 2
        for hemi in result.hemispheres:
            self.assertGreater(len(hemi.triangles), 1000)
            side = np.sign((hemi.points - center) @ vr.plane_normal(5.0, 0.0))
            self.assertTrue(np.all(side == (-1 if hemi.name == "lh" else 1)))
            known = hemi.labels != rg.UNKNOWN
            self.assertGreater(known.mean(), 0.95)
            self.assertEqual(set(np.unique(hemi.labels[known])), {0, 1})
            front = hemi.points[:, 1] > center[1] + 5
            self.assertTrue(np.all(hemi.labels[front & known] == 0))  # precentral
        listed = {(hemi, name) for hemi, _, name, _ in result.regions()}
        self.assertIn(("lh", "Left precentral"), listed)
        self.assertIn(("rh", "Right superiorfrontal"), listed)
        lh = result.hemispheres[0]
        self.assertEqual(result.target_of(lh, 0), "Motor cortex (M1)")
        self.assertEqual(result.vertex_colors(lh).shape, (len(lh.points), 3))

    def test_far_vertices_stay_unlabeled(self):
        labels, affine, _ = tilted_brain()
        labels[(labels == 6) | (labels == 7)] = 5  # no gray matter near the surface
        labels[40, 36, 32] = 7                     # one region voxel deep inside
        result = vr.regions_from_labels(labels, affine, NAMES, nearest_mm=2.0)
        for hemi in result.hemispheres:
            self.assertGreater((hemi.labels == rg.UNKNOWN).mean(), 0.95)

    def test_stray_brain_voxels_add_no_surface(self):
        labels, affine, _ = tilted_brain()
        clean = vr.regions_from_labels(labels, affine, NAMES)
        labels[2:4, 2:4, 2:4] = 6  # a small stray piece far from the brain, on the left
        stray = vr.regions_from_labels(labels, affine, NAMES)
        for a, b in zip(clean.hemispheres, stray.hemispheres):
            self.assertEqual(len(a.points), len(b.points))
            self.assertGreater(b.points.min(0)[0], 5)

    def test_prediction_without_regions_is_an_error(self):
        labels, affine, _ = tilted_brain()
        labels[labels >= 6] = 4
        with self.assertRaises(ValueError):
            vr.regions_from_labels(labels, affine, NAMES)


if __name__ == "__main__":
    unittest.main()
