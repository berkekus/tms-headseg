import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QCheckBox, QWidget

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mesh_viewer import MeshView, region_triangles, regions_module  # noqa: E402

rg = regions_module()


def fake_regions():
    """Two hemispheres of four vertices: precentral (motor), cuneus and medial wall."""
    names = ["unknown", "precentral", "cuneus"]
    colors = np.array([[25, 5, 25], [60, 20, 220], [220, 180, 140]], np.uint8)
    triangles = np.array([[0, 1, 2], [2, 3, 0]])
    hemis = []
    for name, x in (("lh", -40.0), ("rh", 40.0)):
        points = np.array([[x, 0, 0], [x, 10, 0], [x, 10, 10], [x, 0, 10]], float)
        hemis.append(rg.Hemisphere(name, points, triangles, np.array([1, 1, 2, rg.UNKNOWN]), names, colors))
    return rg.CortexRegions("DK40", hemis)


class RegionViewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.view = MeshView()
        self.view.regions_supported = True

    def test_support_depends_on_model_kind_cortex_and_atlas(self):
        self.view.update_region_support(SimpleNamespace(kind="e1", directory=Path(".")))
        self.assertFalse(self.view.region_atlas.isEnabled())
        self.assertIn("no brain regions", self.view.region_hint.text())
        with tempfile.TemporaryDirectory() as tmp:
            surfaces = Path(tmp) / "surfaces"
            surfaces.mkdir()
            model = SimpleNamespace(kind="simnibs", directory=Path(tmp))
            self.view.update_region_support(model)
            self.assertIn("no cortical surfaces", self.view.region_hint.text())
            for hemi in rg.HEMISPHERES:
                (surfaces / f"{hemi}.pial.gii").touch()
                (surfaces / f"{hemi}.sphere.reg.gii").touch()
            hcp = self.view.region_atlas.model().item(self.view.region_atlas.findData("HCP_MMP1"))
            dk40 = self.view.region_atlas.model().item(self.view.region_atlas.findData("DK40"))
            with mock.patch.object(rg, "find_atlas_dir", return_value=None):  # no SimNIBS on this machine
                self.view.update_region_support(model)
                self.assertTrue(self.view.region_atlas.isEnabled())
                self.assertTrue(dk40.isEnabled())
                self.assertFalse(hcp.isEnabled())
                self.assertIn("HCP-MMP1 needs SimNIBS", self.view.region_hint.text())
            with mock.patch.object(rg, "find_atlas_dir", return_value=Path(tmp)):
                self.view.update_region_support(model)
                self.assertTrue(hcp.isEnabled())

    def test_list_names_regions_and_marks_tms_targets(self):
        self.view.set_regions(fake_regions())
        items = [self.view.region_list.item(i).text() for i in range(self.view.region_list.count())]
        self.assertEqual(len(items), 4)  # precentral and cuneus, both sides
        self.assertIn("Left precentral · Motor cortex (M1)", items)
        self.assertIn("Right cuneus", items)
        self.assertTrue(self.view.region_list.isEnabled())

    def test_hiding_a_region_drops_its_triangles(self):
        regions = fake_regions()
        self.view.set_regions(regions)
        item = next(self.view.region_list.item(i) for i in range(self.view.region_list.count())
                    if self.view.region_list.item(i).text().startswith("Left precentral"))
        item.setCheckState(Qt.CheckState.Unchecked)
        self.assertIn(("lh", 1), self.view.hidden_regions)
        lh, rh = regions.hemispheres
        self.assertEqual(region_triangles(lh, self.view.hidden_regions).tolist(), [False, True])
        self.assertEqual(region_triangles(rh, self.view.hidden_regions).tolist(), [True, True])
        self.view.set_all_regions(True)
        self.assertFalse(self.view.hidden_regions)

    def test_gray_matter_surface_is_hidden_while_regions_show_and_restored_after(self):
        brain = QCheckBox()
        brain.setChecked(True)
        self.view.checks[2] = brain
        self.view.presets = {"brain": 2}
        self.view.set_regions(fake_regions())
        self.assertFalse(brain.isChecked())
        self.view.preset(True)  # the Brain button must not bring the overlapping surface back
        self.assertFalse(brain.isChecked())
        self.view.set_regions(None)
        self.assertTrue(brain.isChecked())

    def test_click_point_names_the_nearest_region_or_nothing(self):
        self.view.set_regions(fake_regions())
        self.assertEqual(self.view.region_at(np.array([-40.5, 0.5, 0.0])), "Left precentral · Motor cortex (M1)")
        self.assertEqual(self.view.region_at(np.array([41.0, 10.0, 10.0])), "Right cuneus")
        self.assertIn("medial wall", self.view.region_at(np.array([40.0, 0.0, 10.0])))
        self.assertIsNone(self.view.region_at(np.array([0.0, 0.0, 0.0])))

    def test_a_pick_names_the_region_and_reports_it(self):
        self.view.set_regions(fake_regions())
        picked = []
        self.view.region_picked.connect(picked.append)
        point = np.array([-40.0, 0.0, 0.0])
        self.view.show_pick(point, self.view.region_at(point))
        self.assertEqual(picked, ["Left precentral · Motor cortex (M1)"])
        self.assertEqual(self.view.region_picked_label.text(), "Left precentral · Motor cortex (M1)")
        self.view.set_regions(None)
        self.assertEqual(self.view.region_picked_label.text(), "Click the cortex to name a region.")

    def test_choosing_an_atlas_requests_it_and_off_clears(self):
        requested = []
        self.view.regions_requested.connect(requested.append)
        self.view.region_atlas.setCurrentIndex(self.view.region_atlas.findData("HCP_MMP1"))
        self.view.region_atlas.setCurrentIndex(0)
        self.assertEqual(requested, ["HCP_MMP1", ""])

    def test_search_selects_by_side_and_label_without_changing_visibility(self):
        regions = fake_regions()
        for hemi in regions.hemispheres:
            hemi.names[2] = "superiorfrontal"
        self.view.set_regions(regions)
        view = self.view
        view.region_search.setText("right superior frontal")
        item = view.region_items["rh", 2]
        self.assertEqual([i for i in view.region_items.values() if not i.isHidden()], [item])
        self.assertEqual(item.text(), "Right superior frontal")
        self.assertEqual(item.toolTip(), "Right superiorfrontal")
        view.region_list.setCurrentItem(item)
        self.assertEqual(view.selected_key, ("rh", 2))
        self.assertFalse(view.hidden_regions)
        view.region_search.setText("left M1")
        self.assertIsNone(view.selected_key)
        self.assertFalse(view.region_items["lh", 1].isHidden())
        point = np.array([40., 0., 0.])
        view.show_pick(point, view.region_at(point))
        self.assertFalse(view.region_search.text())
        self.assertIs(view.region_list.currentItem(), view.region_items["rh", 1])
        view.region_list.currentItem().setCheckState(Qt.CheckState.Unchecked)
        self.assertIsNone(view.selected_key)
        self.assertIsNone(view.region_at(point))
        view.set_regions(None)
        self.assertEqual(view.region_atlas.currentData(), "")
        self.assertNotIn("medial wall", view.region_hint.text())

    def test_side_filter_isolate_and_show_all(self):
        view = self.view
        view.set_region_controls(True, "Ready")
        view.set_regions(fake_regions())
        view.side.setCurrentIndex(view.side.findData("rh"))
        self.assertTrue(view.region_items["lh", 1].isHidden())
        self.assertFalse(view.hidden_regions)
        view.region_list.setCurrentItem(view.region_items["rh", 1])
        view.isolate_button.click()
        self.assertEqual(set(view.region_items) - view.hidden_regions, {("rh", 1)})
        view.set_all_regions(True)
        self.assertFalse(view.hidden_regions)
        view.side.setCurrentIndex(1)
        self.assertFalse(view.focus_button.isEnabled())

    def test_manual_demo_only_exports_confirmed_region(self):
        view = self.view
        view.set_region_controls(True, "Ready")
        view.set_regions(fake_regions())
        view.demo_toggle.click()
        self.assertFalse(view.confirm_demo.isEnabled())
        view.region_list.setCurrentItem(view.region_items["rh", 2])
        view.confirm_demo.click()
        view.region_list.setCurrentItem(view.region_items["lh", 1])
        self.assertEqual(view.demo_selection["hemisphere"], "rh")
        self.assertFalse(view.demo_selection["fmri_used"])
        view.confirm_demo.click()
        self.assertEqual(view.demo_selection["hemisphere"], "lh")
        view.set_regions(None)
        self.assertIsNone(view.demo_selection)

    def test_points_distance_notes_and_removal(self):
        from region_review import review_record, write_review
        view = self.view
        view.set_region_controls(True, "Ready")
        view.set_regions(fake_regions())
        view.demo_toggle.click()
        self.assertIn("1 / 3", view.review_step.text())
        for y, z in ((1, 0), (4, 4)):
            view.show_pick([-40, y, z], "Left precentral", ("lh", 1))
            self.assertIn("2 / 3", view.review_step.text())
            view.confirm_demo.click()
            self.assertIn("3 / 3", view.review_step.text())
            self.assertFalse(view.confirm_demo.isEnabled())
        view.edit_note("<sample>")
        record = review_record(view.demo_entries)
        self.assertEqual(record["distances"][0]["straight_line_mm"], 5)
        self.assertEqual(record["entries"][1]["note"], "<sample>")
        with tempfile.TemporaryDirectory() as directory:
            pdf = Path(directory) / "review.pdf"
            write_review(pdf, view.demo_entries, pdf=True)
            self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))
            long_entries = [dict(view.demo_entries[0], note="Review " * 70) for _ in range(12)]
            write_review(pdf, long_entries, pdf=True)
            self.assertGreater(pdf.read_bytes().count(b"/Type /Page"), 2)
        self.assertEqual(record["entries"][1]["method"], "surface_click")
        view.remove_demo.click()
        self.assertEqual(len(view.demo_entries), 1)
        self.assertEqual(view.demo_note.text(), "")
        view.clear_action.trigger()
        self.assertFalse(view.demo_entries)

    def test_review_areas_history_and_model_check(self):
        import json
        from review_geometry import read_entries
        from region_review import write_review
        v = self.view
        v.set_regions(fake_regions())
        v.demo_toggle.click()
        v.region_list.setCurrentItem(v.region_items["lh", 1])
        v.confirm_demo.click()
        # One 50 mm2 triangle with two precentral corners and one with one.
        entry = v.demo_entries[0]
        self.assertAlmostEqual(entry["area_mm2"], 50.)
        self.assertAlmostEqual(entry["opposite_mm2"], 50.)
        v.edit_note("test")
        v.undo_action.trigger()
        self.assertEqual(v.demo_entries[0]["note"], "")
        v.redo_action.trigger()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "review.json"
            write_review(path, v.demo_entries)
            self.assertEqual(read_entries(path, v), v.demo_entries)
            data = json.loads(path.read_text())
            data["entries"][0]["ras_mm"][0] += 8
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "mean"):
                read_entries(path, v)
            data["model_key"] = "other"
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "original model"):
                read_entries(path, v)
        v.set_regions(None)
        self.assertFalse(v.undo_stack)
        self.assertFalse(v.demo_entries)

    def test_ras_to_slice_markers(self):
        from viewer import display_voxel, slice_marker
        affine = np.diag([2., 3., 4., 1.])
        affine[:3, 3] = [-8, -12, -16]
        vol = SimpleNamespace(data=np.zeros((8, 10, 12)), image=SimpleNamespace(affine=affine))
        point = display_voxel(vol, [-4, -3, 4])
        np.testing.assert_array_equal(point, [2, 3, 5])
        for axis, expected in enumerate(((3.5/10, 6.5/12), (2.5/8, 6.5/12), (2.5/8, 6.5/10))):
            np.testing.assert_allclose(slice_marker(vol.data.shape, point, axis), expected)
        self.assertIsNone(display_voxel(vol, [100, 0, 0]))

    def test_dkt31_guide_loads_and_follows_each_side_without_a_reference(self):
        from vtkmodules.vtkRenderingCore import vtkRenderer
        from study_guide import supports_guide, supports_template
        v = self.view
        v.predicted_atlas = "DKT31"
        v.region_atlas.setItemData(1, "DKT31")
        v.inspector.setCurrentIndex(3)
        requested = []
        v.regions_requested.connect(requested.append)
        v.guide.buttons[1].click()
        self.assertEqual(requested, ["DKT31"])
        regions = rg.CortexRegions("DKT31", fake_regions().hemispheres, surface="predicted brain surface")
        for h in regions.hemispheres:
            h.names = ["unknown", "parstriangularis", "rostralmiddlefrontal"]
            h.points += [110., 90., 63.]
        v.renderer = vtkRenderer()
        camera = v.renderer.GetActiveCamera()
        previous = camera.GetPosition()
        v.set_regions(regions)
        v.guide.atlas_loaded()
        self.assertTrue(supports_guide(v))
        self.assertFalse(supports_template(v))
        self.assertEqual(v.selected_key, ("lh", 2))
        np.testing.assert_allclose(camera.GetFocalPoint(), v.region_mean(("lh", 2)))
        self.assertLess(camera.GetPosition()[0], camera.GetFocalPoint()[0])
        v.guide.buttons[0].click()
        self.assertEqual(v.selected_key, ("rh", 1))
        self.assertGreater(camera.GetPosition()[0], camera.GetFocalPoint()[0])
        self.assertIsNone(v.guide.point)
        self.assertEqual(v.demo_entries, [])
        point = regions.hemispheres[1].points[0]
        v.show_pick(point, "Right pars triangularis", ("rh", 1))
        v.guide.compare(point, "Right pars triangularis")
        self.assertTrue(v.guide.reveal.isHidden())
        v.guide.transfer.click()
        self.assertEqual(len(v.demo_entries), 1)
        self.assertEqual(v.demo_entries[0]["source"], "E5_prediction")
        self.assertEqual(v.demo_entries[0]["ras_mm"], point.tolist())
        self.assertNotIn("reference_ras_mm", v.demo_entries[0])
        v.inspector.setCurrentIndex(3)
        v.guide.buttons[1].click()
        v.inspector.setCurrentIndex(2)
        self.assertEqual(len(v.demo_entries), 1)
        self.assertNotEqual(previous, camera.GetPosition())
        self.assertGreater(camera.GetPosition()[0], camera.GetFocalPoint()[0])

    def test_function_examples_focus_and_accept_manual_points(self):
        from vtkmodules.vtkRenderingCore import vtkRenderer
        from study_guide import DEMO_KEYS
        examples = [
            ("parsopercularis", "G_front_inf-Opercular", "Left pars opercularis"),
            ("precentral", "G_precentral", "Left precentral gyrus"),
            ("postcentral", "G_postcentral", "Left postcentral gyrus"),
        ]
        for atlas in ("DKT31", "DK40", "a2009s"):
            for index, (name, detailed, caption) in enumerate(examples, start=2):
                with self.subTest(atlas=atlas, region=name):
                    v = MeshView()
                    v.regions_supported = True
                    v.renderer = vtkRenderer()
                    surface = "predicted brain surface" if atlas == "DKT31" else "pial"
                    regions = rg.CortexRegions(atlas, fake_regions().hemispheres, surface=surface)
                    regions.hemispheres[0].names[1] = detailed if atlas == "a2009s" else name
                    v.set_regions(regions)
                    if atlas in DEMO_KEYS:
                        v.review_key = DEMO_KEYS[atlas]
                    v.inspector.setCurrentIndex(3)
                    v.guide.buttons[index].click()
                    self.assertEqual(v.selected_key, ("lh", 1))
                    self.assertEqual(v.guide.anatomy.text(), caption)
                    self.assertIn("pubmed.ncbi.nlm.nih.gov", v.guide.sources.text())
                    self.assertLess(v.renderer.GetActiveCamera().GetPosition()[0], 0)
                    point = regions.hemispheres[0].points[0]
                    v.show_pick(point, caption, ("lh", 1))
                    v.guide.compare(point, caption)
                    v.guide.transfer.click()
                    self.assertEqual(len(v.demo_entries), 1)
                    self.assertEqual(v.demo_entries[0]["ras_mm"], point.tolist())
                    self.assertEqual("reference_ras_mm" in v.demo_entries[0], atlas in DEMO_KEYS)
                    v.pulse.stop()
                    v.deleteLater()

    def test_dkt31_missing_or_hidden_region_never_selects_a_substitute(self):
        from vtkmodules.vtkRenderingCore import vtkRenderer
        v = self.view
        regions = rg.CortexRegions("DKT31", fake_regions().hemispheres, surface="predicted brain surface")
        regions.hemispheres[1].names = ["unknown", "parstriangularis", "cuneus"]
        v.set_regions(regions)
        v.renderer = vtkRenderer()
        v.inspector.setCurrentIndex(3)
        v.set_hidden({("rh", 1)})
        v.guide.buttons[0].click()
        self.assertIn("hidden", v.guide.hint.text())
        self.assertIsNone(v.selected_key)
        v.guide.buttons[1].click()
        self.assertFalse(v.guide.start.isEnabled())
        self.assertIn("missing", v.guide.hint.text())
        self.assertIsNone(v.selected_key)
        self.assertIn("No cortical region label", v.region_at([40., 0., 10.]))

    def test_region_swatches_follow_palette_and_restore(self):
        v = self.view
        regions = rg.CortexRegions("DKT31", fake_regions().hemispheres, surface="predicted brain surface")
        regions.hemispheres[0].names = ["unknown", "precentral", "rostralmiddlefrontal"]
        v.set_regions(regions)
        def rgb(key):
            return v.region_items[key].icon().pixmap(14, 14).toImage().pixelColor(5, 5).getRgb()[:3]
        original = {k: rgb(k) for k in v.region_items}
        v.set_hidden({("rh", 2)})
        v.region_targets.setChecked(True)
        self.assertEqual(rgb(("lh", 1)), rg.TARGET_COLORS["Motor cortex (M1)"])
        self.assertEqual(rgb(("lh", 2)), rg.TARGET_COLORS["DLPFC (approx.)"])
        self.assertEqual(rgb(("rh", 2)), rg.UNLABELED_COLOR)
        self.assertIn("other regions", v.color_legend.text())
        self.assertEqual(v.hidden_regions, {("rh", 2)})
        v.region_targets.setChecked(False)
        self.assertEqual({k: rgb(k) for k in v.region_items}, original)
        self.assertIn("without a cortical region label", v.color_legend.text())
        v.set_regions(None)
        self.assertTrue(v.color_legend.isHidden())

    def test_studies_require_matching_template_and_preserve_review(self):
        v = self.view
        regions = fake_regions()
        v.set_regions(regions)
        v.demo_toggle.click()
        v.region_list.setCurrentItem(v.region_items["lh", 1])
        v.confirm_demo.click()
        entries = list(v.demo_entries)
        v.inspector.setCurrentIndex(3)
        self.assertFalse(v.guide.start.isEnabled())
        self.assertFalse(v.demo_toggle.isChecked())
        self.assertIn("Reading mode", v.guide.hint.text())
        v.guide.buttons[1].click()
        self.assertIn("Left rostral", v.guide.anatomy.text())
        self.assertEqual(entries, v.demo_entries)
        v.set_regions(None)
        self.assertIsNone(v.guide.key)

    def test_guided_mark_requires_in_region_click_and_one_explicit_add(self):
        v = self.view
        from study_guide import DEMO_KEYS
        regions = fake_regions()
        regions.hemispheres[1].names[1] = "parstriangularis"
        v.set_regions(regions)
        v.review_key = DEMO_KEYS["DK40"]
        v.inspector.setCurrentIndex(3)
        v.guide.transfer_mark()
        self.assertFalse(v.demo_toggle.isChecked())
        v.guide.key = ("rh", 1)
        v.guide.point = np.array([40., 0., 0.])
        outside = np.array([-40., 1., 0.])
        v.show_pick(outside, "Left precentral", ("lh", 1))
        v.guide.compare(outside, "Left precentral")
        self.assertFalse(v.guide.transfer.isEnabled())
        v.guide.transfer_mark()
        self.assertFalse(v.demo_entries)
        manual = np.array([40., 1., 0.])
        v.show_pick(manual, "Right precentral", ("rh", 1))
        v.guide.compare(manual, "Right precentral")
        v.guide.transfer.click()
        self.assertTrue(v.demo_toggle.isChecked())
        self.assertEqual(len(v.demo_entries), 1)
        self.assertEqual(v.demo_entries[0]["study_example"], "Aphasia")
        self.assertEqual(v.demo_entries[0]["reference_distance_mm"], 1.0)
        self.assertTrue(v.confirm_demo.isHidden())
        v.guide.transfer_mark()
        self.assertEqual(len(v.demo_entries), 1)
        np.testing.assert_equal(v.demo_entries[0]["ras_mm"], manual)

    def test_a2009s_reference_is_recomputed_and_checked_on_restore(self):
        from study_guide import DEMO_KEYS, STUDIES, example_vertex
        from review_geometry import validated_entries
        v = self.view
        regions = fake_regions()
        detailed = rg.CortexRegions("a2009s", regions.hemispheres)
        for h in detailed.hemispheres:
            h.names = ["unknown", "G_front_inf-Triangul", "G_front_middle"]
        v.set_regions(detailed)
        v.review_key = DEMO_KEYS["a2009s"]
        self.assertEqual(example_vertex(detailed, STUDIES[1])[0], ("lh", 2))
        v.demo_toggle.click()
        v.show_pick([40., 1., 0.], "Right pars triangularis", ("rh", 1))
        v.confirm_region(study_example="Aphasia")
        record = v.review_states()["a2009s"]["record"]
        row = record["entries"][0]
        row["reference_distance_mm"] = 999
        row["reference_ras_mm"] = [0, 0, 0]
        self.assertEqual(validated_entries(record, v), v.demo_entries)
        row["study_example"] = "Depression"
        with self.assertRaisesRegex(ValueError, "study example"):
            validated_entries(record, v)

    def test_technical_save_point_writes_selected_entry_and_note_only(self):
        from technical import TechnicalWindow as Window
        from review_geometry import read_entries
        window = Window()
        self.addCleanup(window.close)
        v = window.mesh_view
        v.regions_supported = True
        v.set_regions(fake_regions())
        v.demo_toggle.click()
        for side in ("lh", "rh"):
            v.show_pick(None, side, (side, 1))
            v.confirm_demo.click()
        v.saved_points.setCurrentIndex(0)
        QTest.keyClicks(v.demo_note, "Keep this note")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "point.json"
            with mock.patch("prototype.QFileDialog.getSaveFileName", return_value=("", "")):
                v.save_point_button.click()
            self.assertEqual(v.save_point_button.text(), "Save point")
            with mock.patch("prototype.QFileDialog.getSaveFileName", return_value=(str(path), "")):
                v.save_point_button.click()
            self.assertEqual(v.save_point_button.text(), "Point saved")
            self.assertEqual(len(v.demo_entries), 2)
            self.assertEqual(read_entries(path, v), [v.demo_entries[0]])
            self.assertEqual(v.demo_entries[0]["note"], "Keep this note")

    def test_reviews_are_independent_per_atlas_and_snapshot_edits(self):
        v = self.view
        dk = fake_regions()
        detailed = rg.CortexRegions("a2009s", fake_regions().hemispheres)
        v.set_regions(dk)
        v.demo_toggle.click()
        v.region_list.setCurrentItem(v.region_items["lh", 1])
        v.confirm_demo.click()
        v.edit_note("first")
        saved = v.review_states()
        v.edit_note("updated")
        self.assertEqual(saved["DK40"]["record"]["entries"][0]["note"], "first")
        v.switch_regions(None)
        v.switch_regions(detailed)
        self.assertFalse(v.demo_entries)
        v.region_list.setCurrentItem(v.region_items["rh", 2])
        v.confirm_demo.click()
        v.edit_note("second")
        states = v.review_states()
        v.reset_regions()
        self.assertFalse(v.review_states())
        v.set_regions(detailed)
        v.restore_reviews(states)
        self.assertEqual(v.demo_note.text(), "second")
        v.switch_regions(dk)
        self.assertEqual(v.demo_note.text(), "updated")
        v.clear_selection()
        self.assertEqual(list(v.review_states()), ["a2009s"])

    def test_study_vertex_is_label_restricted_and_reproducible(self):
        from study_guide import STUDIES, example_vertex
        regions = fake_regions()
        for h in regions.hemispheres:
            h.names = ["unknown", "parstriangularis", "rostralmiddlefrontal"]
        key, index, point = example_vertex(regions, STUDIES[0])
        self.assertEqual((key, index), (("rh", 1), 0))
        np.testing.assert_array_equal(point, [40, 0, 0])
        self.assertEqual(example_vertex(regions, STUDIES[1])[0], ("lh", 2))
        regions.hemispheres[0].names[2] = "other"
        with self.assertRaises(ValueError):
            example_vertex(regions, STUDIES[1])

    def test_small_click_motion_picks_but_a_returning_drag_does_not(self):
        canvas = QWidget()
        self.addCleanup(canvas.close)
        canvas.resize(240, 180)
        canvas.show()
        self.app.processEvents()
        self.view.canvas = canvas
        self.view.region_actors = [object()]
        canvas.installEventFilter(self.view)
        point = canvas.rect().center()
        button = Qt.MouseButton.LeftButton
        with mock.patch.object(self.view, "pick_at") as pick:
            QTest.mousePress(canvas, button, pos=point)
            QTest.mouseRelease(canvas, button, pos=point + QPoint(2, 1))
            pick.assert_called_once()
            QTest.mousePress(canvas, button, pos=point)
            QTest.mouseMove(canvas, point + QPoint(QApplication.startDragDistance() + 1, 0))
            QTest.mouseRelease(canvas, button, pos=point)
            QTest.mouseClick(canvas, button, Qt.KeyboardModifier.ShiftModifier, point)
            pick.assert_called_once()
        self.view.canvas = None

    def test_highlight_uses_target_colors(self):
        regions = fake_regions()
        colors = regions.vertex_colors(regions.hemispheres[0], highlight_targets=True)
        self.assertEqual(tuple(colors[0]), rg.TARGET_COLORS["Motor cortex (M1)"])
        self.assertEqual(tuple(colors[2]), rg.UNLABELED_COLOR)


if __name__ == "__main__":
    unittest.main()
