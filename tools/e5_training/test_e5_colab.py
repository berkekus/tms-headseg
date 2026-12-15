"""Checks for the E5 Colab package, audit, run guards and notebook (synthetic data only)."""
import csv
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import nibabel as nib
import numpy as np

import build_e5_notebook
import build_e5_package as pkg
import e5_data
import e5_helpers


def labels_map():
    labels = {"background": 0, "skin": 1, "skull": 2, "csf": 3, "other_gray_matter": 4, "white_matter": 5}
    labels.update({f"ctx_r{i}": 6 + i for i in range(31)})
    labels["ignore"] = 37
    return labels


def save(path, data, affine=np.eye(4)):
    image = nib.Nifti1Image(data, affine)
    image.header.set_xyzt_units("mm")
    path.parent.mkdir(parents=True, exist_ok=True)
    nib.save(image, str(path))


FOLDS = [{"train": ["MMRR-21-1", "MMRR-21-2"], "val": ["NKI-TRT-20-1"]},
         {"train": ["MMRR-21-1", "MMRR-21-2", "IXI002"], "val": ["NKI-TRT-20-1", "GU001"]}]
SOURCES = {"MMRR-21-1": "MMRR-21", "MMRR-21-2": "MMRR-21", "NKI-TRT-20-1": "NKI-TRT-20", "IXI002": "IXI", "GU001": "MultiAxial"}


def fake_raw(root, folds=FOLDS, affine=np.eye(4)):
    """nnUNet_raw as build_e5_dataset.py writes it, with tiny volumes."""
    root = Path(root)
    dataset = root / e5_data.DATASET
    for i, case in enumerate(sorted(SOURCES)):
        save(dataset / "imagesTr" / f"{case}_0000.nii.gz", np.full((6, 6, 6), i, np.float32), affine)
        values = np.zeros((6, 6, 6), np.uint8)
        values[1:5, 1:5, 1:5] = 4
        values[2, 2, 2] = 6 + i
        values[3, 3, 3] = 37
        save(dataset / "labelsTr" / f"{case}.nii.gz", values, affine)
    (dataset / "dataset.json").write_text(json.dumps({"channel_names": {"0": "T1"}, "labels": labels_map(),
                                                      "numTraining": len(SOURCES), "file_ending": ".nii.gz"}))
    (root / "e5_splits_final.json").write_text(json.dumps(folds))
    with (root / "e5_manifest.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["case_id", "cohort", "source"])
        for case, cohort in SOURCES.items():
            writer.writerow([case, cohort, "charm (E4)" if cohort in ("IXI", "MultiAxial") else "Mindboggle"])
    return root


def fake_checkpoint(path):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("archive/data.pkl", b"weights")
    return path


def build_package(tmp, raw):
    tmp = Path(tmp)
    with mock.patch.object(pkg, "PLANS", tmp / "e5_plans.json"):
        pkg.main(["--raw", str(raw), "--e4-checkpoint", str(fake_checkpoint(tmp / "e4.pth")),
                  "--out", str(tmp / "out"), "--contract-out", str(tmp / "e5_contract.json")])
    return json.loads((tmp / "e5_contract.json").read_text())


class LabelAndSplitTest(unittest.TestCase):
    def test_labels(self):
        e5_data.check_labels(labels_map())
        bad = labels_map()
        bad["ignore"] = 40
        with self.assertRaises(ValueError):
            e5_data.check_labels(bad)

    def test_folds_refuse_overlap_and_test_cohort(self):
        self.assertEqual(e5_data.check_folds(FOLDS), set(SOURCES))
        with self.assertRaises(ValueError):
            e5_data.check_folds([{"train": ["A"], "val": ["A"]}, FOLDS[1]])
        with self.assertRaises(ValueError):
            e5_data.check_folds([FOLDS[0], {"train": ["OASIS-TRT-20-1"], "val": ["B"]}])
        with self.assertRaises(ValueError):
            e5_data.check_folds(FOLDS[:1])


class PackageTest(unittest.TestCase):
    def test_package_round_trip_and_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            contract = build_package(tmp, fake_raw(Path(tmp) / "raw"))
            archive = Path(tmp) / "out" / pkg.ARCHIVE
            self.assertEqual(contract["folds"], FOLDS)
            self.assertEqual(contract["sources"], SOURCES)
            with zipfile.ZipFile(archive) as z:
                names = z.namelist()
            self.assertIn(pkg.PRETRAINED, names)
            self.assertIn(f"nnUNet_preprocessed/{e5_data.DATASET}/splits_final.json", names)
            self.assertFalse(any("OASIS" in n for n in names))
            layout = e5_data.extract_handoff(archive, Path(tmp) / "x", contract["archive_sha256"])
            report = e5_data.audit(layout["dataset"], layout["splits"], contract)
            self.assertEqual(report["semantic_dataset_sha256"], contract["semantic_dataset_sha256"])
            self.assertEqual(report["axis_codes"], {"RAS": 5})
            changed = dict(contract, folds=[FOLDS[1], FOLDS[0]])
            with self.assertRaises(ValueError):
                e5_data.audit(layout["dataset"], layout["splits"], changed)

    def test_non_ras_data_is_refused(self):
        flipped = np.diag([-1.0, 1.0, 1.0, 1.0])
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                build_package(tmp, fake_raw(Path(tmp) / "raw", affine=flipped))


class HelperTest(unittest.TestCase):
    def test_fresh_run_needs_e4_weights_and_resume_does_not_take_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            weights = fake_checkpoint(Path(tmp) / "e4.pth")
            command = e5_helpers.training_command("train", "nnUNetTrainer_E5Smoke", 1, Path(tmp) / "new", pretrained=weights)
            self.assertEqual(command[1:4], ["5", "3d_fullres", "1"])
            self.assertEqual(command[-2:], ["-pretrained_weights", str(weights)])
            with self.assertRaises(ValueError):
                e5_helpers.training_command("train", "nnUNetTrainer_E5Smoke", 0, Path(tmp) / "new")
            with self.assertRaises(ValueError):
                e5_helpers.training_command("train", "nnUNetTrainer_E4Smoke", 0, Path(tmp) / "new", pretrained=weights)
            folder = Path(tmp) / "run"
            folder.mkdir()
            fake_checkpoint(folder / "checkpoint_latest.pth")
            self.assertEqual(e5_helpers.training_command("train", "nnUNetTrainer_E5FineTune", 0, folder, resume=True)[-1], "--c")
            with self.assertRaises(ValueError):
                e5_helpers.training_command("train", "nnUNetTrainer_E5FineTune", 0, folder, resume=True, pretrained=weights)

    def test_validation_metrics_per_source(self):
        def row(case, dice):
            metrics = {str(label): {"Dice": dice} for label in range(1, 37)}
            return {"prediction_file": f"/p/{case}.nii.gz", "reference_file": f"/r/{case}.nii.gz", "metrics": metrics}
        summary = {"metric_per_case": [row("NKI-TRT-20-1", .7), row("GU001", .9)], "foreground_mean": {"Dice": .8}}
        result = e5_helpers.validation_metrics(summary, FOLDS[1]["val"], SOURCES)
        self.assertEqual(sorted(result), ["MultiAxial", "NKI-TRT-20"])
        self.assertAlmostEqual(result["NKI-TRT-20"]["region_mean_dice"], .7)
        with self.assertRaises(ValueError):
            e5_helpers.validation_metrics(summary, FOLDS[0]["val"], SOURCES)


class NotebookTest(unittest.TestCase):
    def test_notebook_compiles_and_embeds_e5_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            build_package(tmp, fake_raw(Path(tmp) / "raw"))
            files = dict(build_e5_notebook.EMBEDDED_FILES, **{"e5_contract.json": Path(tmp) / "e5_contract.json",
                                                              "e5_plans.json": Path(tmp) / "e5_plans.json"})
            with mock.patch.object(build_e5_notebook, "EMBEDDED_FILES", files):
                notebook = build_e5_notebook.build()
        code = [c["source"] for c in notebook["cells"] if c["cell_type"] == "code"]
        for i, source in enumerate(code):
            compile(source, f"cell{i}", "exec")
        text = "\n".join(code)
        self.assertIn('THRESHOLDS["state"] == "accepted"', text)
        self.assertIn("pretrained = PRETRAINED", text)
        self.assertIn("TMS_E5", text)
        self.assertNotIn("TMS_E4", text)
        self.assertEqual(set(notebook["metadata"]["e5_embedded_sha256"]), set(build_e5_notebook.EMBEDDED_FILES))

    def test_embedded_plan_hash_matches_contract_as_colab_writes_it(self):
        """Colab writes embedded text with LF; the contract must hash that, not a Windows CRLF copy."""
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            contract = build_package(tmp, fake_raw(Path(tmp) / "raw"))
            embedded = (Path(tmp) / "e5_plans.json").read_text(encoding="utf-8")
        self.assertEqual(hashlib.sha256(embedded.encode("utf-8")).hexdigest(), contract["plans_sha256"])


if __name__ == "__main__":
    unittest.main()
