"""Local workspace and study reopening regressions, with synthetic MRI data."""

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import nibabel as nib
import numpy as np
from PySide6.QtCore import QCoreApplication, QEvent, QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QInputDialog, QMessageBox, QPushButton, QStyle, QStyleOptionButton

from prototype import Window
from visual_theme import apply_light_theme
from workspace_store import WorkspaceStore


class WorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = WorkspaceStore(self.root / "workbench")

    def wait_idle(self, window):
        deadline = time.monotonic() + 12
        while window.task is not None and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(.01)
        self.assertIsNone(window.task, window.feedback.text())

    def test_e3_is_technical_only_and_cannot_replace_physician_model(self):
        self.store.save_setup({"experiment": "E2"})
        with self.assertRaisesRegex(ValueError, "Technical"):
            self.store.save_setup({"experiment": "E3"})
        self.assertEqual(self.store.setup(), {"experiment": "E2"})
        technical = Window(self.store, technical=True)
        physician = Window(self.store)
        self.addCleanup(technical.close)
        self.addCleanup(physician.close)
        self.assertGreaterEqual(technical.inference.experiment.findText("E3"), 0)
        self.assertEqual(physician.inference.experiment.findText("E3"), -1)
        technical.inference.experiment.setCurrentText("E3")
        self.assertFalse(technical.inference.save_workstation_button.isEnabled())
        technical.save_workstation_setup()
        self.assertEqual(self.store.setup(), {"experiment": "E2"})

    def test_e4_is_technical_only_and_cannot_replace_physician_model(self):
        self.store.save_setup({"experiment": "E2"})
        with self.assertRaisesRegex(ValueError, "Technical"):
            self.store.save_setup({"experiment": "E4"})
        self.assertEqual(self.store.setup(), {"experiment": "E2"})
        technical = Window(self.store, technical=True)
        self.addCleanup(technical.close)
        technical.inference.experiment.setCurrentText("E4")
        self.assertFalse(technical.inference.save_workstation_button.isEnabled())
        with self.assertRaisesRegex(ValueError, "Technical"):
            technical.validate_physician_setup({"experiment": "E4", "models": {}})

    def test_standard_install_finds_e5_in_both_roles_without_setup(self):
        from bundled_e5 import FILES, runtime
        from inference_runner import InferenceJob
        root = self.root / "Moved Workbench" / "E5"
        for item in [runtime(root), root / "worker.py", *(root / "model" / name for name in FILES)]:
            item.parent.mkdir(parents=True, exist_ok=True)
            item.touch()
        runtime(root).chmod(0o755)
        with (patch("prototype.standard_root", return_value=root),
              patch("inference_panel.standard_root", return_value=root),
              patch("inference_runner.standard_root", return_value=root),
              patch("inference_panel.InferencePanel.read_local_defaults", return_value=None)):
            for technical in (True, False):
                window = Window(self.store, technical=technical)
                self.addCleanup(window.close)
                panel = window.inference
                self.assertEqual(panel.experiment.currentText(), "E5")
                self.assertEqual(panel.python.text(), str(runtime(root)))
                self.assertEqual(panel.model.text(), str(root / "model"))
                self.assertFalse(panel.setup_button.isChecked())
                self.assertFalse(panel.mri.text())
                self.assertEqual(panel.device.currentData(), "cpu")
                if not technical:
                    self.assertIn("E5", window.physician.build_button.text())
            job = InferenceJob(runtime(root), root / "model", self.root / "input.nii",
                               self.root, "test", experiment="E5")
            self.assertEqual(job.command()[:5], [str(runtime(root)), "-I", "-B", "-u", str(root / "worker.py")])
            self.assertIsNone(self.store.setup())

    def test_standard_install_resolves_saved_paths_after_move(self):
        from bundled_e5 import runtime, with_standard_model
        saved = {"experiment": "E5", "python": "/old", "models": {"E5": "/old", "E1": "/other"},
                 "output": "saved"}
        setup = with_standard_model(saved, self.root)
        self.assertEqual(setup["python"], str(runtime(self.root)))
        self.assertEqual(setup["models"]["E5"], str(self.root / "model"))
        self.assertEqual(setup["output"], "saved")
        self.assertEqual(saved["models"]["E5"], "/old")
        self.assertEqual(with_standard_model(dict(saved, experiment="E1"), self.root)["python"], "/old")

    def test_e5_final_fold_is_shared_with_physician_without_test_mri(self):
        technical = Window(self.store, technical=True)
        self.addCleanup(technical.close)
        panel = technical.inference
        panel.experiment.setCurrentText("E5")
        self.assertTrue(panel.save_workstation_button.isEnabled())
        model = self.root / "e5-model"
        (model / "fold_1").mkdir(parents=True)
        for name in ("plans.json", "dataset.json", "fold_1/checkpoint_best.pth"):
            (model / name).touch()
        panel.python.setText(sys.executable)
        panel.model.setText(str(model))
        panel.workstation_output.setText(str(self.root))
        with self.assertRaisesRegex(ValueError, "fold_1/checkpoint_final"):
            technical.validate_physician_setup(panel.workstation_defaults())
        (model / "fold_1/checkpoint_final.pth").touch()
        technical.save_workstation_setup()
        saved = self.store.setup()
        self.assertEqual(saved["experiment"], "E5")
        self.assertFalse({"E3", "E4"}.intersection(saved["models"]))
        doctor = Window(self.store)
        self.addCleanup(doctor.close)
        self.assertEqual(doctor.inference.experiment.currentText(), "E5")
        self.assertEqual(doctor.inference.model.text(), str(model))
        self.assertFalse(doctor.inference.mri.text())

    def test_physician_reopens_dkt31_prediction(self):
        import json
        from e1_training.demo import E5_LABELS
        from test_e4_regions import synthetic_e4
        tissues, labels = synthetic_e4()
        mri, prediction = self.root / "T1.nii.gz", self.root / "prediction.nii.gz"
        for path, data in ((mri, tissues * 10), (prediction, tissues),
                           (self.root / "prediction_regions.nii.gz", labels)):
            image = nib.Nifti1Image(data, np.eye(4))
            image.header.set_xyzt_units("mm")
            nib.save(image, path)
        (self.root / "region_labels.json").write_text(json.dumps({"labels": E5_LABELS}))
        with patch("mesh_viewer.MeshView.ensure_renderer"):
            window = Window(self.store)
            self.addCleanup(window.close)
            flow = window.physician
            flow.source_loaded(flow.load_source(mri))
            flow.inference_completed(SimpleNamespace(mri=mri, prediction=prediction, assume_mm=False))
            self.wait_idle(window)
            window.change_regions("DKT31")
            self.wait_idle(window)
            self.assertEqual(flow.view_state()["atlas"], "DKT31")
            with patch.object(QInputDialog, "getText", return_value=("Cortex", True)):
                flow.save_button.click()
            reopened = Window(self.store)
            self.addCleanup(reopened.close)
            reopened.physician.open_record(flow.study_id, mri)
            self.wait_idle(reopened)
            self.assertEqual(reopened.mesh_view.region_atlas.currentData(), "DKT31", reopened.feedback.text())

    def test_physician_save_excludes_technical_e3_path(self):
        technical = Window(self.store, technical=True)
        self.addCleanup(technical.close)
        model = self.root / "e2-model"
        (model / "fold_0").mkdir(parents=True)
        for name in ("plans.json", "dataset.json", "fold_0/checkpoint_final.pth"):
            (model / name).touch()
        panel = technical.inference
        panel.experiment.setCurrentText("E2")
        panel.python.setText(sys.executable)
        panel.model.setText(str(model))
        panel.model_paths["E3"] = str(self.root / "e3-model")
        panel.workstation_output.setText(str(self.root))
        technical.save_workstation_setup()
        saved = self.store.setup()
        self.assertEqual(saved["experiment"], "E2")
        self.assertNotIn("E3", saved["models"])

    def test_both_workspaces_start_with_one_voxel_and_half_smoothing(self):
        for technical in (True, False):
            with self.subTest(technical=technical):
                window = Window(self.store, technical=technical)
                self.addCleanup(window.close)
                self.assertEqual(window.mesh_view.detail.currentData(), 1)
                self.assertEqual(window.mesh_view.smoothing.value(), 0.5)

    def test_one_mri_prediction_save_and_resume(self):
        labels = np.zeros((16, 16, 16), dtype=np.uint8)
        labels[2:14, 2:14, 2:14] = 1
        labels[5:11, 5:11, 5:11] = 4
        paths = [self.root / name for name in ("T1.nii.gz", "prediction.nii.gz")]
        for path, voxels in zip(paths, (labels.astype(np.float32), labels), strict=True):
            image = nib.Nifti1Image(voxels, np.eye(4))
            image.header.set_xyzt_units("mm")
            nib.save(image, path)

        technical = Window(self.store, technical=True)
        self.addCleanup(technical.close)
        model = self.root / "model"
        (model / "fold_0").mkdir(parents=True)
        for name in ("plans.json", "dataset.json", "fold_0/checkpoint_final.pth"):
            (model / name).touch()
        results_dir = self.root / "physician-results"
        results_dir.mkdir()
        technical.open_physician_setup()
        panel = technical.inference
        self.assertTrue(panel.setup_button.isChecked())
        panel.experiment.setCurrentText("E1")  # This fixture supplies fold 0, regardless of workstation defaults.
        panel.python.setText(sys.executable)
        panel.model.setText(str(model))
        panel.workstation_output.setText(str(results_dir))
        panel.mri.clear()
        panel.output.setText(str(self.root / "unused-test-output"))
        self.assertFalse(panel.run_button.isEnabled())
        legacy = {"experiment": "E1", "models": {"E1": str(model)}, "python": sys.executable,
                  "output": str(results_dir), "mri": str(paths[1])}
        with patch.object(type(panel), "read_local_defaults", return_value=legacy):
            fallback = Window(self.store)
            self.addCleanup(fallback.close)
        self.assertIsNone(self.store.setup())
        self.assertEqual(fallback.inference.model.text(), str(model))
        self.assertFalse(fallback.inference.mri.text())
        self.assertNotIn("mri", fallback.physician.setup)
        panel.save_workstation_button.click()
        settings = self.store.setup()
        self.assertIsNotNone(settings, technical.feedback.text())
        self.assertNotIn("mri", settings)
        self.assertEqual(settings["output"], str(results_dir))
        panel.mri.setText(str(paths[1]))
        panel.save_workstation_button.click()
        self.assertEqual(self.store.setup(), settings)

        with patch("mesh_viewer.MeshView.ensure_renderer"):
            window = Window(self.store)
            self.addCleanup(window.close)
            flow = window.physician
            self.assertEqual([window.tabs.isTabVisible(i) for i in range(4)], [True, False, True, False])
            self.assertFalse(window.inference.mri.text())
            self.assertEqual(window.inference.model.text(), str(model))
            layout = window.centralWidget().layout()
            self.assertIs(layout.itemAt(layout.count() - 1).layout().itemAt(1).widget(), flow.back_button)
            with patch.object(QFileDialog, "getOpenFileName", return_value=(str(paths[0]), "")) as choose:
                flow.home_open_button.click()
            self.wait_idle(window)
            self.assertEqual(choose.call_count, 1)
            self.assertEqual(flow.source_path, paths[0].resolve())
            with patch.object(flow, "output_directory", return_value=self.root), patch.object(window.inference, "start") as start:
                flow.build_button.click()
            start.assert_called_once_with()
            self.assertEqual(Path(window.inference.mri.text()), paths[0].resolve())
            window.inference.completed.emit(SimpleNamespace(mri=paths[0], prediction=paths[1], assume_mm=False))
            self.wait_idle(window)
            self.assertEqual(window.tabs.currentIndex(), 2, window.feedback.text())

            self.assertEqual(window.head_model.surface_step, 1)
            self.assertEqual(window.head_model.surface_smoothing, 0.5)
            unsaved = Window(self.store)
            self.addCleanup(unsaved.close)
            unsaved.physician.open_record(flow.study_id, paths[0])
            self.wait_idle(unsaved)
            self.assertEqual(unsaved.head_model.surface_step, 1)
            self.assertEqual(unsaved.head_model.surface_smoothing, 0.5)

            window.change_surface_detail(2, 0.2)
            self.wait_idle(window)
            self.assertEqual(window.head_model.surface_step, 2)
            self.assertEqual(window.head_model.surface_smoothing, 0.2)

            window.mesh_view.checks[1].setChecked(False)
            window.mesh_view.sliders[4].setValue(62)
            window.mesh_view.show_planes.setChecked(True)
            window.panels[0].slider.setValue(4)
            self.assertTrue(flow.dirty())
            with patch.object(QInputDialog, "getText", return_value=("Review", True)):
                flow.save_button.click()
            self.assertFalse(flow.dirty())
            window.mesh_view.sliders[4].setValue(78)
            state = flow.view_state()
            study, result = flow.study_id, flow.result_id
            button_sizes = {}

            def save_and_leave(dialog):
                dialog.show()
                dialog.layout().activate()
                buttons = dialog.findChildren(QPushButton)
                for button in buttons:
                    option = QStyleOptionButton()
                    option.initFrom(button)
                    option.text = button.text()
                    contents = button.style().subElementRect(QStyle.SubElement.SE_PushButtonContents, option, button)
                    button_sizes[button.text()] = (contents.width(), button.fontMetrics().horizontalAdvance(button.text()),
                                                   dialog.rect().contains(button.geometry()))
                next(button for button in buttons if button.text() == "Save and leave").click()
                return dialog.result()

            with patch.object(QDialog, "exec", new=save_and_leave):
                flow.back_button.click()
            self.assertEqual(set(button_sizes), {"Stay in study", "Discard view changes", "Save and leave"})
            for label, (available, required, in_dialog) in button_sizes.items():
                self.assertGreaterEqual(available, required, label)
                self.assertTrue(in_dialog, label)
            self.assertIsNone(window.volume)

            reopened_store = WorkspaceStore(self.store.directory)
            reopened = Window(reopened_store)
            self.addCleanup(reopened.close)
            reopened.physician.open_record(study, paths[1])
            self.wait_idle(reopened)
            self.assertIsNone(reopened.volume)
            self.assertIn("does not match", reopened.feedback.text())
            reopened.physician.open_record(study, paths[0])
            self.wait_idle(reopened)
            self.assertEqual(reopened.physician.view_name, "Review", reopened.feedback.text())
            self.assertEqual(reopened.physician.view_state(), state)
            self.assertFalse(reopened.physician.dirty())


if __name__ == "__main__":
    unittest.main()
