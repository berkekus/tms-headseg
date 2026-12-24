"""E4 results in Workbench: predicted regions are found next to the prediction and color 3D view.
Synthetic volumes; no inference or native GL."""

import json
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path
import tempfile
import time
import unittest

import nibabel as nib
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

import model
from mesh_viewer import MeshView
from technical import TechnicalWindow as Window

NAMES = {"background": 0, "skin": 1, "skull": 2, "csf": 3, "other_gray_matter": 4, "white_matter": 5,
         "ctx_precentral": 6, "ctx_superiorfrontal": 7, "ignore": 8}


def synthetic_e4(shape=(64, 56, 52)):
    """Two mirrored hemispheres: white matter inside a gray matter shell, precentral in front,
    superior frontal behind, CSF at the midline, skin around. Returns (tissues 0–5, E4 labels)."""
    center = (np.array(shape) - 1) / 2
    grid = np.stack(np.meshgrid(*map(np.arange, shape), indexing="ij"), -1) - center
    radius = np.linalg.norm(np.stack([np.abs(grid[..., 0]) - 11, grid[..., 1] / 1.4, grid[..., 2] / 1.2], -1), axis=-1)
    labels = np.zeros(shape, np.uint8)
    labels[np.linalg.norm(grid, axis=-1) < 25] = 1
    labels[radius < 10] = 6
    labels[(radius < 10) & (grid[..., 1] < 0)] = 7
    labels[radius < 7] = 5
    labels[(radius < 10) & (np.abs(grid[..., 0]) < 1)] = 3
    return np.where(labels >= 6, 4, labels).astype(np.uint8), labels


class E4RegionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.affine = np.eye(4)
        self.affine[:3, 3] = [-31.5, -27.5, -25.5]  # world origin at the volume center
        tissues, self.regions = synthetic_e4()
        self.mri = self.save("T1.nii.gz", tissues.astype(np.float32) * 10)
        self.pred = self.save("prediction.nii.gz", tissues)

    def save(self, name, data, affine=None):
        image = nib.Nifti1Image(data, self.affine if affine is None else affine)
        image.header.set_xyzt_units("mm")
        nib.save(image, self.root / name)
        return self.root / name

    def add_regions(self, affine=None):
        self.save(model.REGION_LABELS, self.regions, affine)
        (self.root / model.REGION_NAMES).write_text(json.dumps({"labels": NAMES}), encoding="utf-8")

    def test_regions_are_found_only_next_to_an_e4_prediction(self):
        self.assertIsNone(model.load_e1_model(self.mri, self.pred).regions_source)
        self.add_regions()
        loaded = model.load_e1_model(self.mri, self.pred)
        self.assertEqual(loaded.regions_source, (self.root / model.REGION_LABELS, self.root / model.REGION_NAMES))
        self.assertEqual(loaded.kind, "e1")

    def test_predicted_regions_are_split_and_smoothed_like_the_tissues(self):
        self.add_regions()
        raw = model.load_predicted_regions(model.load_e1_model(self.mri, self.pred, surface_smoothing=0))
        smooth = model.load_predicted_regions(model.load_e1_model(self.mri, self.pred, surface_smoothing=0.5))
        self.assertEqual(raw.atlas, "DK40")
        self.assertNotEqual(raw.surface, "pial")
        self.assertEqual([hemi.name for hemi in raw.hemispheres], ["lh", "rh"])
        lh, rh = raw.hemispheres
        self.assertLess(lh.points[:, 0].max(), 0.5)
        self.assertGreater(rh.points[:, 0].min(), -0.5)
        names = {name for _, _, name, _ in raw.regions()}
        self.assertTrue({"Left precentral", "Right precentral", "Left superiorfrontal"} <= names)
        self.assertEqual(len(raw.hemispheres[0].points), len(smooth.hemispheres[0].points))
        self.assertFalse(np.allclose(raw.hemispheres[0].points, smooth.hemispheres[0].points))

    def test_region_grid_must_match_the_mri(self):
        shifted = self.affine.copy()
        shifted[0, 3] += 5
        self.add_regions(shifted)
        with self.assertRaisesRegex(ValueError, "source grid"):
            model.load_predicted_regions(model.load_e1_model(self.mri, self.pred))

    def test_dkt31_prediction_is_distinct_from_e4(self):
        from e1_training.demo import E5_LABELS
        self.add_regions()
        (self.root / model.REGION_NAMES).write_text(json.dumps({"labels": E5_LABELS}))
        loaded = model.load_e1_model(self.mri, self.pred)
        view = MeshView()
        self.addCleanup(view.close)
        view.update_region_support(loaded)
        regions = model.load_predicted_regions(loaded)
        self.assertEqual(regions.atlas, "DKT31")
        self.assertEqual(len(regions.hemispheres[0].names), 31)
        view.set_regions(regions)
        self.assertEqual(view.region_atlas.currentData(), "DKT31")
        self.assertIn("E5", view.region_hint.text())
        view.set_regions(None)
        self.add_regions()
        view.update_region_support(loaded)
        self.assertEqual(view.region_atlas.findData("DKT31"), -1)

    def test_e4_result_offers_dk40_only(self):
        self.add_regions()
        view = MeshView()
        self.addCleanup(view.close)
        view.update_region_support(model.load_e1_model(self.mri, self.pred))
        self.assertTrue(view.region_atlas.isEnabled())
        items = {view.region_atlas.itemData(i): view.region_atlas.model().item(i).isEnabled()
                 for i in range(view.region_atlas.count()) if view.region_atlas.itemData(i)}
        self.assertEqual(items, {"DK40": True, "a2009s": False, "HCP_MMP1": False})
        self.assertIn("E4", view.region_hint.text())

    def test_choosing_dk40_colors_an_opened_e4_result(self):
        self.add_regions()
        window = Window()
        self.addCleanup(window.close)
        window.load_e1_prediction(self.mri, self.pred)
        self.wait_idle(window)
        window.change_regions("DK40")
        self.wait_idle(window)
        regions = window.mesh_view.regions
        self.assertIsNotNone(regions)
        self.assertEqual(len(regions.hemispheres), 2)
        self.assertIn("predicted", window.mesh_view.region_hint.text())
        view = window.mesh_view
        item = view.region_list.item(0)
        item.setCheckState(Qt.CheckState.Unchecked)
        hidden = view.hidden_regions.copy()
        window.change_surface_detail(2, 0.2)
        self.wait_idle(window)
        self.assertIsNot(view.regions, regions)
        self.assertEqual(view.hidden_regions, hidden)
        self.assertEqual(view.region_atlas.currentData(), "DK40")
        self.assertFalse(view.checks[4].isEnabled())
        window.change_regions("")
        self.assertTrue(view.checks[4].isEnabled())
        self.assertTrue(view.checks[4].isChecked())
        self.assertIsNone(window.mesh_view.regions)

    def wait_idle(self, window):
        deadline = time.monotonic() + 30
        while window.task is not None and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(.01)
        self.assertIsNone(window.task, window.feedback.text())


if __name__ == "__main__":
    unittest.main()
