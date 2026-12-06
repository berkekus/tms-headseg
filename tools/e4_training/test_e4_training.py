import csv
import json
import tempfile
import unittest
from pathlib import Path

import nibabel as nib
import numpy as np

import build_e4_notebook
import build_e4_package as pkg
import e4_data
import e4_helpers

HERE = Path(__file__).resolve().parent


def labels_map():
    labels = {"background": 0, "skin": 1, "skull": 2, "csf": 3, "other_gray_matter": 4, "white_matter": 5}
    labels.update({f"ctx_r{i}": 6 + i for i in range(34)})
    labels["ignore"] = 40
    return labels


def save(path, data):
    image = nib.Nifti1Image(data, np.eye(4))
    image.header.set_xyzt_units("mm")
    image.set_qform(np.eye(4), code=1)
    image.set_sform(np.eye(4), code=1)
    path.parent.mkdir(parents=True, exist_ok=True)
    nib.save(image, str(path))


class LabelContractTest(unittest.TestCase):
    def test_real_contract_labels_pass(self):
        contract = json.loads((HERE / "e4_contract.json").read_text(encoding="utf-8"))
        e4_data.check_labels(contract["labels"])
        self.assertEqual((len(contract["train"]), len(contract["val"])), (67, 16))

    def test_wrong_ignore_or_region_count_fails(self):
        bad = labels_map()
        bad["ignore"] = 41
        with self.assertRaises(ValueError):
            e4_data.check_labels(bad)
        fewer = {k: v for k, v in labels_map().items() if v < 39}
        fewer["ignore"] = 39
        with self.assertRaises(ValueError):
            e4_data.check_labels(fewer)


class HelperTest(unittest.TestCase):
    def test_training_command_uses_dataset_4_and_e4_trainers(self):
        with tempfile.TemporaryDirectory() as tmp:
            command = e4_helpers.training_command("train", "nnUNetTrainer_E4Smoke", Path(tmp) / "new")
            self.assertEqual(command[1:5], ["4", "3d_fullres", "0", "-tr"])
            with self.assertRaises(ValueError):
                e4_helpers.training_command("train", "nnUNetTrainer_E3Smoke", Path(tmp) / "new")

    def test_subgroup_metrics_summarize_tissues_and_regions(self):
        def row(case, region_dice):
            metrics = {str(k): {"Dice": 0.9} for k in (1, 2, 3, 4, 5)}
            metrics.update({str(k): {"Dice": region_dice} for k in range(6, 40)})
            metrics["7"] = {"Dice": 0.5}
            return {"prediction_file": f"/p/{case}.nii.gz", "reference_file": f"/r/{case}.nii.gz", "metrics": metrics}
        summary = {"metric_per_case": [row("IXI001", 0.8), row("GU001", 0.7)], "foreground_mean": {"Dice": 0.8}}
        groups = e4_helpers.subgroup_metrics(summary, ["IXI001", "GU001"], {"7": "ctx_lowest"})
        self.assertAlmostEqual(groups["IXI"]["tissue_dice"]["skin"], 0.9)
        self.assertEqual(groups["MultiAxial"]["region_lowest"], {"label": 7, "name": "ctx_lowest", "dice": 0.5})
        self.assertAlmostEqual(groups["IXI"]["region_mean_dice"], (33 * 0.8 + 0.5) / 34)


class PackageTest(unittest.TestCase):
    def test_package_round_trip_passes_the_notebook_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            e2, labels_dir = tmp / "e2", tmp / "labels"
            cases = {"IXI001": "train", "GU001": "val"}
            rows = []
            for case in cases:
                save(e2 / "imagesTr" / f"{case}_0000.nii.gz", np.random.default_rng(1).random((6, 6, 6)).astype(np.float32))
                lab = np.zeros((6, 6, 6), np.uint8)
                lab[1:5, 1:5, 1:5] = 5
                lab[2, 2, 2:4] = 6          # one region, 2 voxels
                lab[3, 3, 3] = 40           # ignore, 1 voxel
                lab[3, 2, 2] = 4            # other gray matter, 1 voxel
                save(labels_dir / "labelsTr" / f"{case}.nii.gz", lab)
                rows.append({"subject": case, "split": cases[case], "cohort": "IXI" if case.startswith("IXI") else "MultiAxial",
                             "region_ml": "0.002", "other_gm_ml": "0.001", "ignore_ml": "0.001"})
            (labels_dir / "dataset.json").write_text(json.dumps({"labels": labels_map()}))
            with (labels_dir / "manifest.csv").open("w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            contract_e2 = tmp / "e2_contract.json"
            contract_e2.write_text(json.dumps({"train": ["IXI001"], "val": ["GU001"]}))
            saved = pkg.E2_CONTRACT, pkg.PLANS
            pkg.E2_CONTRACT, pkg.PLANS = contract_e2, tmp / "e4_plans.json"
            try:
                pkg.main(["--e2", str(e2), "--labels", str(labels_dir), "--out", str(tmp / "out"),
                          "--contract-out", str(tmp / "contract.json")])
            finally:
                pkg.E2_CONTRACT, pkg.PLANS = saved
            contract = json.loads((tmp / "contract.json").read_text())
            self.assertEqual(contract["labels"]["ignore"], 40)
            sidecar = (tmp / "out" / "handoff_e4.zip.sha256").read_text().split()[0]
            self.assertEqual(sidecar, contract["archive_sha256"])
            self.assertEqual(json.loads((tmp / "e4_plans.json").read_text())["dataset_name"], e4_data.DATASET)


class NotebookTest(unittest.TestCase):
    def test_notebook_builds_compiles_and_targets_e4(self):
        notebook = build_e4_notebook.build()
        code = [c["source"] for c in notebook["cells"] if c["cell_type"] == "code"]
        for i, source in enumerate(code):
            compile(source, f"cell{i}", "exec")
        text = "\n".join(s for s in code if not s.startswith("# Reviewed embedded"))
        for needle in ("TMS_E4/handoff_e4.zip", '{"RAS": 83}', "nnUNetTrainer_E4.py", "e4_manifest.csv", "ACKNOWLEDGE_E4_DATA = False"):
            self.assertIn(needle, text)
        for leftover in ("handoff_k2_e2", "Dataset002", "nnUNetTrainer_E2", "Dataset003", "e3_"):
            self.assertNotIn(leftover, text)

    def test_saved_notebook_matches_the_generator(self):
        saved = json.loads((HERE / "E4_Colab.ipynb").read_text(encoding="utf-8"))
        self.assertEqual(saved["metadata"]["e4_embedded_sha256"], build_e4_notebook.build()["metadata"]["e4_embedded_sha256"])


if __name__ == "__main__":
    unittest.main()
