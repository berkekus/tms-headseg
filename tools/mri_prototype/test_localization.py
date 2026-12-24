"""Live display changes must not affect study state or model identifiers."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path
from types import SimpleNamespace
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

import nibabel as nib
import numpy as np
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QPushButton

from localization import language, load_language, translate, use_language
from prototype import Window
from technical import TechnicalWindow
from test_regions_view import fake_regions
from turkish import TR
from workspace_store import WorkspaceStore


class LanguageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = WorkspaceStore(self.root / "store")
        settings = QSettings(str(self.root / "ui.ini"), QSettings.Format.IniFormat)
        self.enterContext(patch("localization.QSettings", return_value=settings))
        self.addCleanup(use_language, language())
        load_language()

    def window(self, cls=Window):
        window = cls(self.store)
        self.addCleanup(window.close)
        window.resize(1150, 760)
        window.show()
        self.app.processEvents()
        return window

    def test_language_menu_precedes_open_persists_and_switches_back(self):
        w = self.window()
        self.assertLess(w.language_button.geometry().right(), w.open_files.geometry().left())
        actions = w.language_button.menu().actions()
        self.assertFalse(any(action.isCheckable() for action in actions))
        actions[1].trigger()
        self.assertEqual(w.language_button.text(), "Türkçe")
        self.assertFalse(any(action.isCheckable() for action in actions))
        self.assertEqual(w.open_files.text(), "Aç")
        self.assertEqual(w.export_files.text(), "Dışa aktar")
        self.assertEqual(w.display.theme.text(), "Koyu mod")
        self.assertEqual(w.physician.home_open_button.text(), "T1 MR aç…")
        self.assertIn("2  Hazırla", w.physician.step_label.text())
        self.assertEqual(w.open_menu.actions()[1].text(), "Kayıtlı çalışma...")
        with patch.object(QFileDialog, "getOpenFileName", return_value=("", "")) as chooser:
            w.physician.open_mri()
            self.assertEqual(chooser.call_args.args[1], "T1 MR aç")
        w.close()
        use_language("en")
        load_language()
        reopened = self.window()
        self.assertEqual(reopened.language_button.text(), "Türkçe")
        self.assertEqual(reopened.tabs.tabText(1), "3B görünüm")
        reopened.language_button.menu().actions()[0].trigger()
        self.assertEqual(reopened.open_files.text(), "Open")
        self.assertEqual(reopened.physician.home_open_button.text(), "Open T1 MRI…")
        self.assertEqual(reopened.tabs.tabText(1), "3D view")

    def test_open_study_preserves_slices_contrast_and_dialog_actions(self):
        w = self.window()
        path = self.root / "Open.nii.gz"
        image = nib.Nifti1Image(np.arange(512, dtype=np.float32).reshape(8, 8, 8), np.eye(4))
        image.header.set_xyzt_units("mm")
        nib.save(image, path)
        flow = w.physician
        flow.source_loaded(flow.load_source(path))
        w.update_controls()
        w.panels[0].slider.setValue(2)
        w.width.setValue(153)
        def state():
            return ([panel.slider.value() for panel in w.panels], w.width.value(), w.level.value())
        before = state()
        w.language_button.select("tr")
        self.assertTrue(w.language_button.isVisible())
        self.assertTrue(w.panels[0].isVisible())
        self.assertEqual(state(), before)
        self.assertIn("Kaynak:", w.metadata.text())
        self.assertEqual(w.source.text(), path.name)
        self.assertIn("Hazırla", flow.step_label.text())
        dialogs = []
        def inspect(dialog):
            dialogs.append((dialog.windowTitle(), [button.text() for button in dialog.findChildren(QPushButton)]))
            return QDialog.DialogCode.Rejected
        self.assertEqual(flow.build_button.text(), "3B model oluştur")
        self.assertFalse(hasattr(flow, "reconstruct_button"))
        with patch.object(QDialog, "exec", inspect):
            flow.open_study()
            with patch.object(flow, "dirty", return_value=True):
                self.assertFalse(flow.confirm_leave())
        self.assertEqual([title for title, buttons in dialogs],
                         ["Kayıtlı çalışma aç", "Kaydedilmemiş 3B görünüm"])
        self.assertIn("Kaydet ve çık", dialogs[-1][1])
        w.language_button.select("en")
        self.assertEqual(state(), before)
        self.assertIn("Source:", w.metadata.text())

    def test_sequential_prediction_progress_and_cancel(self):
        w = self.window()
        flow, inference = w.physician, w.inference
        w.language_button.select("tr")
        runner = Mock(started_at=time.monotonic(), cancelled=False)
        runner.poll.return_value = None
        runner.read_output.side_effect = [
            "perform_everything_on_device: False\n  0%| | 0/27 [00:00<?, ?it/s]",
            "\r 37%|███▋| 10/27 [01:40<03:13, 11.40s/it]",
            "\r100%|████| 27/27 [04:00<00:00, 9s/it]", ""]
        inference.experiment = "E5"
        inference.python = inference.model = str(self.root)
        with patch("study_inference.InferenceRunner", return_value=runner):
            inference.start(self.root / "test.nii", self.root)
        self.addCleanup(inference.timer.stop)
        self.assertTrue(flow.progress_banner.isVisible())
        self.assertEqual(flow.progress_bar.maximum(), 0)
        self.assertFalse(flow.percent_label.isVisible())
        inference.tick()
        flow.refresh()
        self.assertEqual(flow.percent_label.text(), "%0 tamamlandı")
        inference.tick()
        flow.refresh()
        self.assertEqual((flow.progress_bar.value(), flow.progress_bar.maximum()), (10, 27))
        self.assertEqual(flow.stage_label.text(), "MR segmentasyonu · 10 / 27 parça")
        self.assertEqual(flow.percent_label.text(), "%37 tamamlandı")
        w.language_button.select("en")
        self.assertEqual(flow.percent_label.text(), "37% complete")
        inference.tick()
        flow.refresh()
        self.assertEqual(flow.stage_label.text(), "Saving result")
        self.assertEqual(flow.progress_bar.maximum(), 0)
        self.assertFalse(flow.percent_label.isVisible())
        runner.cancelled = True
        runner.poll.return_value = 1
        inference.tick()
        self.assertFalse(flow.progress_banner.isVisible())
        self.assertIsNone(inference.progress)

    def test_atlas_search_and_notes_keep_canonical_data(self):
        w = self.window()
        v = w.mesh_view
        v.regions_supported = True
        v.set_regions(fake_regions())
        v.model = SimpleNamespace(kind="simnibs", surface_step=1, surface_smoothing=.5)
        key = ("lh", 1)
        item = v.region_items[key]
        original = item.text()
        w.language_button.select("tr")
        self.assertEqual(item.text(), "Sol presantral · Motor korteks (M1)")
        v.region_search.setText("sol presantral")
        self.assertFalse(item.isHidden())
        self.assertTrue(v.region_items["rh", 1].isHidden())
        v.region_list.setCurrentItem(item)
        v.confirm_region()
        v.demo_note.setText("Open")
        v.edit_note("Open")
        self.assertEqual(v.demo_entries[0]["name"], original)
        state = w.physician.view_state()
        w.language_button.select("en")
        self.assertEqual(w.physician.view_state(), state)
        self.assertEqual(item.text(), original)
        self.assertEqual(v.demo_note.text(), "Open")
        self.assertEqual(v.region_search.text(), "sol presantral")

    def test_technical_model_and_batch_controls(self):
        w = self.window(TechnicalWindow)
        w.inference.experiment.setCurrentText("E4")
        w.language_button.select("tr")
        self.assertEqual(w.tabs.tabText(3), "YZ segmentasyonu")
        self.assertEqual(w.processing_tabs.tabText(1), "Toplu CHARM")
        self.assertEqual(w.inference.experiment.currentText(), "E4")
        self.assertIn("E4", w.inference.run_button.text())
        w.inference.experiment.setCurrentText("E5")
        self.assertEqual(w.inference.run_button.text(), "E5 segmentasyonunu test et")
        self.assertIn("seçildi", w.inference.status.text())
        w.language_button.select("en")
        self.assertEqual(w.inference.run_button.text(), "Run test E5 segmentation")

    def test_messages_retain_placeholders_and_user_values(self):
        use_language("tr")
        for source, target in TR.items():
            self.assertEqual(source.count("{}"), target.count("{}"), source)
        self.assertEqual(translate("View saved · Open"), "Görünüm kaydedildi · Open")
        self.assertEqual(translate("Downloading 35%"), "İndiriliyor %35")
        self.assertEqual(translate("Study A123BC · Left test.nii"), "Çalışma A123BC · Left test.nii")
