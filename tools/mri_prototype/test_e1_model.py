"""E1 volume/display integration; synthetic data, no inference or native GL."""

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import nibabel as nib
import numpy as np
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from mesh_viewer import MeshView

import model
from technical import TechnicalWindow as Window
from volume import load_volume


class E1ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.affine = np.diag([2., 3., 4., 1.])
        self.affine[:3, 3] = [10, 20, 30]
        self.labels = np.zeros((14, 15, 16), np.uint8)
        for label in range(1, 6):
            self.labels[2 * label:2 * label + 2, 3:8, 4:10] = label
        self.mri = self.save("T1.nii.gz", self.labels.astype(np.float32) * 10)
        self.pred = self.save("prediction.nii.gz", self.labels)

    def save(self, name, data, affine=None, units="mm"):
        image = nib.Nifti1Image(data, self.affine if affine is None else affine)
        image.header.set_xyzt_units(units)
        path = self.root / name
        nib.save(image, path)
        return path

    def load(self, mri=None, prediction=None, **kwargs):
        loader = getattr(model, "load_e1_model", None)
        self.assertTrue(callable(loader), "E1 prediction import is missing")
        return loader(mri or self.mri, prediction or self.pred, **kwargs)

    def wait_idle(self, window):
        deadline = time.monotonic() + 12
        while window.task is not None and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(.01)
        self.assertIsNone(window.task, window.feedback.text())

    def test_e1_surfaces_and_labels_retain_source_grid_and_names(self):
        before = [p.read_bytes() for p in (self.mri, self.pred)]
        loaded = self.load()
        self.assertEqual(loaded.kind, "e1")
        self.assertIsNone(loaded.mesh_path)
        self.assertIsNone(loaded.report)
        self.assertEqual([s.tag for s in loaded.surfaces], [1, 2, 3, 4, 5])
        self.assertEqual(loaded.tissues[1][0], "Skin")
        self.assertEqual(loaded.tissues[4][0], "Gray matter")
        np.testing.assert_array_equal(loaded.labels[1], self.labels)
        skin = loaded.surfaces[0]
        # Surface is generated from source voxels, then transformed once to world mm.
        self.assertGreaterEqual(skin.points[:, 0].min(), 11)
        self.assertLessEqual(skin.points[:, 0].max(), 18)
        self.assertLessEqual(sum(len(s.triangles) for s in loaded.surfaces), 360_000)
        self.assertIn("display", loaded.geometry_note.lower())
        self.assertEqual([p.read_bytes() for p in (self.mri, self.pred)], before)

    def test_default_display_uses_one_voxel_and_half_smoothing_with_explicit_overrides(self):
        before = [p.read_bytes() for p in (self.mri, self.pred)]
        loaded = self.load()
        self.assertEqual(loaded.surface_step, 1)
        self.assertEqual(loaded.surface_smoothing, 0.5)
        coarse = self.load(surface_step=4, surface_smoothing=0)
        self.assertEqual(coarse.surface_step, 4)
        self.assertEqual(coarse.surface_smoothing, 0)
        np.testing.assert_array_equal(loaded.labels[1], coarse.labels[1])
        self.assertEqual([p.read_bytes() for p in (self.mri, self.pred)], before)

    def test_unknown_units_require_explicit_opt_in_and_stay_visible(self):
        unknown = self.save("unknown.nii.gz", self.labels.astype(np.float32), units="unknown")
        unknown_pred = self.save("unknown_pred.nii.gz", self.labels, units="unknown")
        before = [p.read_bytes() for p in (unknown, unknown_pred)]
        with self.assertRaisesRegex(ValueError, "units"):
            self.load(mri=unknown, prediction=unknown_pred)
        loaded = self.load(mri=unknown, prediction=unknown_pred, assume_mm=True)
        self.assertTrue(loaded.volume.units_assumed)
        self.assertIn("assumed", loaded.geometry_note.lower())
        with self.assertRaisesRegex(ValueError, "units"):
            load_volume(unknown)
        self.assertEqual([p.read_bytes() for p in (unknown, unknown_pred)], before)

    def test_detail_control_rebuilds_surfaces_preserving_labels_and_tissue_state(self):
        window = Window()
        self.addCleanup(window.close)
        before = [p.read_bytes() for p in (self.mri, self.pred)]
        window.load_e1_prediction(self.mri, self.pred)
        self.wait_idle(window)
        window.change_surface_detail(4, 0)
        self.wait_idle(window)
        view = window.mesh_view
        view.checks[1].setChecked(False)
        view.sliders[4].setValue(63)
        view.detail.setCurrentIndex(view.detail.findData(1))
        view.smoothing.setValue(0.5)
        view.detail_button.click()
        self.assertFalse(view.detail_button.isEnabled())
        self.assertIn("Updating 3D surface", window.activity_label.text())
        self.wait_idle(window)
        self.assertEqual(window.head_model.surface_step, 1)
        self.assertEqual(window.head_model.surface_smoothing, 0.5)
        self.assertIn("1 voxels", window.head_model.geometry_note)
        self.assertFalse(view.checks[1].isChecked())
        self.assertEqual(view.sliders[4].value(), 63)
        self.assertTrue(view.detail_button.isEnabled())
        np.testing.assert_array_equal(window.head_model.labels[1], self.labels)
        self.assertEqual([p.read_bytes() for p in (self.mri, self.pred)], before)

    def test_smoothing_changes_display_vertices_without_changing_labels_or_connectivity(self):
        before = [p.read_bytes() for p in (self.mri, self.pred)]
        raw = self.load(surface_step=1, surface_smoothing=0)
        smooth = self.load(surface_step=1, surface_smoothing=0.5)
        self.assertEqual(smooth.surface_smoothing, 0.5)
        self.assertIn("Slicer surface smoothing 0.50", smooth.geometry_note)
        self.assertTrue(any(not np.array_equal(a.points, b.points) for a, b in zip(raw.surfaces, smooth.surfaces)))
        for a, b in zip(raw.surfaces, smooth.surfaces):
            np.testing.assert_array_equal(a.triangles, b.triangles)
            self.assertTrue(np.isfinite(b.points).all())
        np.testing.assert_array_equal(raw.labels[1], smooth.labels[1])
        self.assertEqual([p.read_bytes() for p in (self.mri, self.pred)], before)
        with self.assertRaisesRegex(ValueError, "between 0 and 1"):
            self.load(surface_smoothing=1.1)

    def test_smoothing_uses_voxel_space_before_anisotropic_world_transform(self):
        surface = self.load(surface_step=1, surface_smoothing=0).surfaces[0]
        a = model.smooth_display_surface(surface, self.affine, 0.5)
        voxel_points = (surface.points - self.affine[:3, 3]) @ np.linalg.inv(self.affine[:3, :3]).T
        voxel_surface = model.Surface(surface.tag, voxel_points, surface.triangles)
        b = model.smooth_display_surface(voxel_surface, np.eye(4), 0.5)
        expected = b.points @ self.affine[:3, :3].T + self.affine[:3, 3]
        np.testing.assert_allclose(a.points, expected, rtol=0, atol=1e-4)

    def test_failed_detail_rebuild_keeps_previous_model(self):
        window = Window()
        self.addCleanup(window.close)
        window.load_e1_prediction(self.mri, self.pred)
        self.wait_idle(window)
        previous = window.head_model
        with patch("prototype.load_e1_model", side_effect=ValueError("geometry exceeds limit")):
            window.change_surface_detail(2)
            self.wait_idle(window)
        self.assertIs(window.head_model, previous)
        self.assertIn("geometry exceeds limit", window.error_message.text())
        self.assertIn("previous preview", window.error_recovery.text())
        self.assertTrue(window.mesh_view.detail_button.isEnabled())
        window.change_surface_detail(4)
        self.wait_idle(window)
        self.assertEqual(window.head_model.surface_step, 4)
        self.assertTrue(window.error_banner.isHidden())

    def test_scrolling_over_controls_moves_the_panel_without_changing_values(self):
        view = MeshView()
        self.addCleanup(view.close)
        view.set_model(self.load())
        view.resize(820, 290)
        view.show()
        self.app.processEvents()
        for tab, widget, read in ((0, view.sliders[1], view.sliders[1].value),
                                  (1, view.detail, view.detail.currentIndex),
                                  (1, view.smoothing, view.smoothing.value)):
            view.inspector.setCurrentIndex(tab)
            scroll = view.inspector.currentWidget()
            scroll.verticalScrollBar().setValue(0)
            self.app.processEvents()
            widget.setFocus()
            self.app.processEvents()
            before, offset = read(), scroll.verticalScrollBar().value()
            pos = widget.mapTo(view, widget.rect().center())
            self.assertIs(view.childAt(pos), widget if widget is not view.smoothing else widget.lineEdit())
            QTest.wheelEvent(view.windowHandle(), pos, QPoint(0, -120))
            self.app.processEvents()
            self.assertEqual(read(), before)
            self.assertGreater(scroll.verticalScrollBar().value(), offset)

    def test_tissue_row_and_track_respond_to_taps_and_keyboard(self):
        view = MeshView()
        self.addCleanup(view.close)
        view.set_model(self.load())
        view.show()
        self.app.processEvents()
        check, slider = view.checks[1], view.sliders[1]
        pos = QPoint(check.width() - 5, check.height() // 2)
        QTest.mouseClick(check, Qt.MouseButton.LeftButton, pos=pos)
        self.assertFalse(check.isChecked())
        self.assertFalse(slider.isEnabled())
        QTest.mouseClick(check, Qt.MouseButton.LeftButton, pos=pos)
        self.assertTrue(slider.isEnabled())
        QTest.mouseClick(slider, Qt.MouseButton.LeftButton, pos=slider.rect().center())
        self.assertAlmostEqual(slider.value(), 50, delta=1)
        previous = slider.value()
        QTest.keyClick(slider, Qt.Key.Key_Right)
        self.assertEqual(slider.value(), previous + 1)
        self.assertFalse(view.inspector.isAncestorOf(view.reset_button))

    def test_surface_and_tissue_controls_remain_reachable_in_a_short_window(self):
        window = Window()
        self.addCleanup(window.close)
        window.load_e1_prediction(self.mri, self.pred)
        self.wait_idle(window)
        window.showNormal()
        window.resize(900, 560)
        # Check sidebar layout without initializing native OpenGL in this suite.
        with patch.object(window.mesh_view, "ensure_renderer"):
            window.tabs.setCurrentIndex(2)
        inspector = window.mesh_view.inspector
        self.app.processEvents()
        for control in (window.mesh_view.detail, window.mesh_view.smoothing,
                        window.mesh_view.detail_button, window.mesh_view.sliders[5]):
            inspector.setCurrentIndex(0 if control is window.mesh_view.sliders[5] else 1)
            self.app.processEvents()
            scroll = inspector.currentWidget()
            scroll.ensureWidgetVisible(control)
            self.app.processEvents()
            point = control.mapTo(scroll.viewport(), control.rect().center())
            self.assertTrue(scroll.viewport().rect().contains(point))

    def test_known_units_do_not_acquire_an_assumption_when_opt_in_enabled(self):
        loaded = self.load(assume_mm=True)
        self.assertFalse(loaded.volume.units_assumed)
        self.assertNotIn("assumed", loaded.geometry_note.lower())

    def test_prediction_only_unknown_units_have_explicit_model_provenance(self):
        pred = self.save("unknown_prediction.nii.gz", self.labels, units="unknown")
        loaded = self.load(prediction=pred, assume_mm=True)
        self.assertTrue(getattr(loaded, "units_assumed", False), "Prediction unit assumption must be recorded independently of MRI units")
        self.assertFalse(loaded.volume.units_assumed)
        self.assertIn("assumed", loaded.geometry_note.lower())

    def test_mixed_meter_and_mm_headers_share_world_coordinates(self):
        affine = self.affine.copy()
        affine[:3] /= 1000
        meters = self.save("meters.nii.gz", self.labels.astype(np.float32), affine, "meter")
        loaded = self.load(mri=meters)
        np.testing.assert_allclose(loaded.volume.source_affine, self.affine, atol=1e-5)
        self.assertEqual(loaded.labels[1].shape, self.labels.shape)

    def test_invalid_labels_and_shifted_prediction_are_rejected(self):
        self.assertTrue(callable(getattr(model, "load_e1_model", None)), "E1 prediction import is missing")
        for name, values in [("invalid", self.labels + 1), ("continuous", self.labels + .25),
                             ("empty", np.zeros_like(self.labels))]:
            path = self.save(name + ".nii.gz", values)
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.load(prediction=path)
        shifted = self.affine.copy()
        shifted[0, 3] += 2
        with self.assertRaisesRegex(ValueError, "grid"):
            self.load(prediction=self.save("shifted.nii.gz", self.labels, shifted))

    def test_source_orientation_can_differ_from_display_without_losing_alignment(self):
        affine = self.affine.copy()
        affine[0, 0] = -2
        mri = self.save("LAS.nii.gz", self.labels.astype(np.float32), affine)
        pred = self.save("LAS_pred.nii.gz", self.labels, affine)
        loaded = self.load(mri=mri, prediction=pred)
        np.testing.assert_array_equal(loaded.labels[1], self.labels[::-1])
        skin = loaded.surfaces[0]
        self.assertLess(skin.points[:, 0].max(), 9)

    def test_ui_uses_e1_presets_and_clears_failed_replacement(self):
        window = Window()
        self.addCleanup(window.close)
        self.assertTrue(hasattr(window, "load_e1_prediction"), "Desktop E1 action is missing")
        window.load_e1_prediction(self.mri, self.pred)
        self.assertFalse(window.open_e1_button.isEnabled())
        self.wait_idle(window)
        self.assertEqual(window.head_model.kind, "e1", window.feedback.text())
        self.assertIsNone(window.runner)
        self.assertFalse(window.existing_report_button.isEnabled())
        self.assertIn("Gray matter (4)", window.legend.text())
        self.assertIn("Skin", window.mesh_view.checks[1].text())
        window.mesh_view.preset(True)
        self.assertTrue(window.mesh_view.checks[4].isChecked())
        self.assertFalse(window.mesh_view.checks[2].isChecked())
        window.mesh_view.preset(False)
        self.assertTrue(window.mesh_view.checks[1].isChecked())
        self.assertEqual(window.mesh_view.sliders[1].value(), 100)
        self.assertEqual(window.panels[0].colors[4], window.head_model.tissues[4][1])
        window.load_e1_prediction(self.mri, self.root / "missing.nii.gz")
        self.wait_idle(window)
        self.assertIsNone(window.head_model)
        self.assertIsNone(window.volume)
        self.assertEqual(window.mesh_view.checks, {})
        self.assertIn("Could not load", window.feedback.text())

    def test_picker_cancellation_preserves_the_existing_mri(self):
        window = Window()
        self.addCleanup(window.close)
        window.load_mri(self.mri)
        self.wait_idle(window)
        old = window.volume
        self.assertTrue(hasattr(window, "choose_e1_prediction"), "Desktop E1 action is missing")
        with patch("prototype.QFileDialog.getOpenFileName", side_effect=[(str(self.mri), ""), ("", "")]):
            window.choose_e1_prediction()
        self.assertIs(window.volume, old)
        self.assertIsNone(window.task)

    def test_e1_prediction_with_stated_units_exports_through_k3(self):
        loaded = self.load()
        self.assertEqual(loaded.export_source, (self.mri, self.pred, "project"))
        window = Window()
        self.addCleanup(window.close)
        window.load_e1_prediction(self.mri, self.pred)
        self.wait_idle(window)
        self.assertTrue(window.export_button.isEnabled())
        folder = self.root / "e1_export"
        window.export_model(folder)
        self.wait_idle(window)
        self.assertTrue((folder / "model.json").is_file())
        self.assertEqual(window.head_model.kind, "project")
        self.assertEqual({surface.role for surface in window.head_model.surfaces}, {"head", "brain"})

    def test_e1_prediction_with_assumed_units_is_not_exported(self):
        unknown = self.save("unknown.nii.gz", self.labels.astype(np.float32), units="unknown")
        self.assertIsNone(self.load(mri=unknown, assume_mm=True).export_source)
        window = Window()
        self.addCleanup(window.close)
        window.load_e1_prediction(unknown, self.pred, assume_mm=True)
        self.wait_idle(window)
        self.assertFalse(window.export_button.isEnabled())
        self.assertIn("export needs", window.feedback.text().lower())

    def test_assumption_is_shown_in_ui_and_not_used_by_later_mri_import(self):
        window = Window()
        self.addCleanup(window.close)
        self.assertTrue(hasattr(window, "load_e1_prediction"), "Desktop E1 action is missing")
        unknown = self.save("unknown.nii.gz", self.labels.astype(np.float32), units="unknown")
        window.load_e1_prediction(unknown, self.pred, assume_mm=True)
        self.wait_idle(window)
        self.assertIn("assumed", window.metadata.text().lower())
        self.assertIn("assumed", window.feedback.text().lower())
        self.assertIn("assumed", window.mesh_view.summary.text().lower())
        window.load_mri(unknown)
        self.wait_idle(window)
        self.assertIsNone(window.volume)
        self.assertIn("units", window.feedback.text())


if __name__ == "__main__":
    unittest.main()
