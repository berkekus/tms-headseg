"""E4 inference contracts: label mapping, checkpoint restore, and tissues + regions on the source grid."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import nibabel as nib
import numpy as np

import demo

REGION_NAMES = ["bankssts", "caudalanteriorcingulate", "caudalmiddlefrontal", "cuneus", "entorhinal", "fusiform",
                "inferiorparietal", "inferiortemporal", "isthmuscingulate", "lateraloccipital", "lateralorbitofrontal",
                "lingual", "medialorbitofrontal", "middletemporal", "parahippocampal", "paracentral", "parsopercularis",
                "parsorbitalis", "parstriangularis", "pericalcarine", "postcentral", "posteriorcingulate", "precentral",
                "precuneus", "rostralanteriorcingulate", "rostralmiddlefrontal", "superiorfrontal", "superiorparietal",
                "superiortemporal", "supramarginal", "frontalpole", "temporalpole", "transversetemporal", "insula"]
E4_LABELS = {"background": 0, "skin": 1, "skull": 2, "csf": 3, "other_gray_matter": 4, "white_matter": 5,
             **{f"ctx_{name}": 6 + i for i, name in enumerate(REGION_NAMES)}, "ignore": 40}


class E4LabelTests(unittest.TestCase):
    def test_exact_e4_mapping_is_accepted(self):
        self.assertTrue(demo.e4_labels_valid(E4_LABELS))

    def test_other_mappings_are_rejected(self):
        broken = [demo.LABELS, demo.LABELS | {"ignore": 6}, {**E4_LABELS, "ignore": 41},
                  {k: v for k, v in E4_LABELS.items() if k != "ctx_insula"}, {**E4_LABELS, "ctx_insula": 41},
                  {**E4_LABELS, "extra": 41}, None]
        for labels in broken:
            with self.subTest(labels=None if labels is None else len(labels)):
                self.assertFalse(demo.e4_labels_valid(labels))

    def test_e4_reports_no_tissue_cohort(self):
        self.assertIsNone(demo.cohort_metrics(None, "E4"))
        with self.assertRaisesRegex(ValueError, "E4"):
            demo.cohort_metrics("summary.json", "E4")


try:
    import torch
except ImportError:
    torch = None


@unittest.skipIf(torch is None, "Checkpoint tests require the inference runtime with torch")
class E4CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "fold_0").mkdir()
        self.dataset = {"labels": dict(E4_LABELS), "channel_names": {"0": "T1"}, "file_ending": ".nii.gz"}
        self.plans = {"dataset_name": "Dataset004_E4Regions", "plans_name": "nnUNetPlans",
                      "configurations": {"3d_fullres": {}}}
        self.network = torch.nn.Conv3d(1, 40, 1)
        self.checkpoint = {"trainer_name": "nnUNetTrainer_E4Preliminary", "current_epoch": 100,
                           "init_args": {"plans": self.plans, "dataset_json": self.dataset, "configuration": "3d_fullres"},
                           "network_weights": self.network.state_dict(), "inference_allowed_mirroring_axes": (0, 1, 2)}
        self.write()

    def write(self):
        (self.root / "dataset.json").write_text(json.dumps(self.dataset))
        (self.root / "plans.json").write_text(json.dumps(self.plans))
        torch.save(self.checkpoint, self.root / "fold_0/checkpoint_final.pth")

    def initialize(self, experiment="E4", heads=40):
        from nnunetv2.training.nnUNetTrainer.nnUNetTrainer import nnUNetTrainer
        from nnunetv2.utilities.label_handling.label_handling import LabelManager
        plans = Mock()
        plans.get_label_manager.return_value = LabelManager(self.dataset["labels"], None)
        predictor = Mock()
        with patch("nnunetv2.utilities.plans_handling.plans_handler.PlansManager", return_value=plans), \
             patch("nnunetv2.utilities.label_handling.label_handling.determine_num_input_channels", return_value=1), \
             patch.object(nnUNetTrainer, "build_network_architecture", return_value=self.network) as builder:
            demo.initialize_planned(predictor, self.root, experiment)
        self.assertEqual(builder.call_args.args[-1], heads)
        return predictor

    def test_e5_needs_final_fold_one_and_exact_dkt_mapping(self):
        self.dataset["labels"] = dict(demo.E5_LABELS)
        self.plans["dataset_name"] = "Dataset005_E5DKT"
        self.network = torch.nn.Conv3d(1, 37, 1)
        self.checkpoint.update(trainer_name="nnUNetTrainer_E5FineTune", network_weights=self.network.state_dict())
        self.checkpoint["init_args"]["fold"] = 1
        self.write()
        with self.assertRaisesRegex(ValueError, "checkpoint"):
            demo.validate_model(self.root, "E5")
        (self.root / "fold_1").mkdir()
        path = self.root / "fold_1/checkpoint_final.pth"
        torch.save(self.checkpoint, path)
        self.assertEqual(demo.validate_model(self.root, "E5")["fold"], 1)
        self.initialize("E5", 37)
        self.checkpoint["init_args"]["fold"] = 0
        torch.save(self.checkpoint, path)
        with self.assertRaisesRegex(ValueError, "fold 1"):
            self.initialize("E5", 37)
        self.dataset["labels"].update(ctx_precentral=25, ctx_postcentral=27)
        self.write()
        with self.assertRaisesRegex(ValueError, "DKT31"):
            demo.validate_model(self.root, "E5")

    def test_e4_model_is_accepted_with_forty_heads(self):
        self.assertEqual(demo.validate_model(self.root, experiment="E4")["fold"], 0)
        predictor = self.initialize()
        self.assertEqual(predictor.manual_initialization.call_args.args[5], "nnUNetTrainer_E4Preliminary")

    def test_e4_rejects_other_plans_and_labels(self):
        self.plans["dataset_name"] = "Dataset002_E2Charm"
        self.write()
        with self.assertRaisesRegex(ValueError, "Dataset004_E4Regions"):
            demo.validate_model(self.root, experiment="E4")
        self.plans["dataset_name"] = "Dataset004_E4Regions"
        self.dataset["labels"] = demo.LABELS
        self.write()
        with self.assertRaisesRegex(ValueError, "E4 region mapping"):
            demo.validate_model(self.root, experiment="E4")

    def test_other_checkpoints_cannot_be_used_as_e4(self):
        for trainer, epoch in (("nnUNetTrainer_E2Preliminary", 100), ("nnUNetTrainer_E4Smoke", 5)):
            with self.subTest(trainer=trainer):
                self.checkpoint.update(trainer_name=trainer, current_epoch=epoch)
                self.write()
                with self.assertRaisesRegex(ValueError, "E4"):
                    self.initialize()

    def test_e4_models_are_not_accepted_as_e2(self):
        with self.assertRaisesRegex(ValueError, "labels"):
            demo.validate_model(self.root, experiment="E2")


@unittest.skipIf(torch is None, "Inference-path checks require the inference runtime with torch")
class E4GeometryTests(unittest.TestCase):
    def test_e4_writes_tissues_and_regions_on_the_source_grid(self):
        sys.path.insert(0, str(Path(demo.__file__).resolve().parents[1]))
        from headmodel import model_io
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "model").mkdir()
            (root / "model/dataset.json").write_text(json.dumps({"labels": E4_LABELS}))
            mri = root / "mri.nii.gz"
            data = np.zeros((28, 30, 32), dtype=np.float32)
            data[4:24, 4:26, 4:28] = 10
            affine = np.array([[0, 0, 2, 1], [-2, 0, 0, 2], [0, -2, 0, 3], [0, 0, 0, 1]], dtype=float)
            image = nib.Nifti1Image(data, affine)
            image.header.set_xyzt_units("mm")
            nib.save(image, mri)
            before = demo.sha256(mri)
            for emitted, fails in ((None, False), (40, True)):
                with self.subTest(emitted=emitted):
                    output = root / f"result_{emitted}"
                    predictor = Mock()

                    def emit(inputs, outputs, **kwargs):
                        source = nib.load(inputs[0][0])
                        self.assertEqual(nib.aff2axcodes(source.affine), ("R", "A", "S"))
                        inside = np.asarray(source.dataobj) > 0
                        x = np.indices(inside.shape)[0]
                        labels = np.where(inside, np.where(x % 2, 28, 5), 0).astype(np.uint8)  # precentral / WM
                        labels[inside & (x == x[inside].min())] = 1
                        if emitted is not None:
                            labels[inside] = emitted
                        nib.save(nib.Nifti1Image(labels, source.affine), outputs[0] + ".nii.gz")

                    predictor.predict_from_files.side_effect = emit
                    with patch.object(demo, "validate_model", return_value={}), \
                         patch.object(demo, "initialize_e4") as initialize, \
                         patch("nnunetv2.inference.predict_from_raw_data.nnUNetPredictor", return_value=predictor), \
                         patch.object(model_io, "restore_labels", wraps=model_io.restore_labels) as restore, \
                         patch.object(demo, "make_report", return_value=output / "report/report.html") as report:
                        if fails:
                            with self.assertRaisesRegex(ValueError, "0–39"):
                                demo.predict(root / "model", mri, output, experiment="E4", tta=False)
                            report.assert_not_called()
                            continue
                        demo.predict(root / "model", mri, output, experiment="E4", tta=False)
                    initialize.assert_called_once_with(predictor, root / "model")
                    self.assertEqual(restore.call_count, 1)
                    tissues = nib.load(output / "prediction.nii.gz")
                    regions = nib.load(output / demo.REGION_LABELS)
                    for result in (tissues, regions):
                        self.assertEqual(result.shape, image.shape)
                        np.testing.assert_allclose(result.affine, image.affine)
                    tissue_values, region_values = np.asarray(tissues.dataobj), np.asarray(regions.dataobj)
                    self.assertEqual(set(np.unique(tissue_values)), {0, 1, 4, 5})
                    self.assertEqual(set(np.unique(region_values)), {0, 1, 5, 28})
                    np.testing.assert_array_equal(tissue_values == 4, region_values == 28)
                    self.assertEqual(json.loads((output / demo.REGION_NAMES).read_text())["labels"], E4_LABELS)
                    self.assertEqual(report.call_args.kwargs["experiment"], "E4")
                    self.assertEqual(json.loads((output / "status.json").read_text())["state"], "completed")
            self.assertEqual(demo.sha256(mri), before)


if __name__ == "__main__":
    unittest.main()
