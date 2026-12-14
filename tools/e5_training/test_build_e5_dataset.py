"""Checks for the E5 split and subject listing (no real data)."""
import tempfile
import unittest
from pathlib import Path

import build_e5_dataset as b


def fake_volumes(root, cohorts):
    for cohort, count in cohorts.items():
        for i in range(1, count + 1):
            folder = Path(root) / f"{cohort}_volumes" / f"{cohort}-{i}"
            folder.mkdir(parents=True)
            (folder / "t1weighted.nii.gz").write_bytes(b"")
            (folder / "labels.DKT31.manual.nii.gz").write_bytes(b"")


class SubjectTests(unittest.TestCase):
    def test_lists_in_numeric_order_without_overlap(self):
        with tempfile.TemporaryDirectory() as root:
            fake_volumes(root, {"NKI-RS-22": 22})
            names = [s for _, s, _ in b.subjects(root, ("NKI-RS-22",))]
        self.assertEqual(len(names), 20)
        self.assertNotIn("NKI-RS-22-3", names)
        self.assertNotIn("NKI-RS-22-14", names)
        self.assertEqual(names[:3], ["NKI-RS-22-1", "NKI-RS-22-2", "NKI-RS-22-4"])
        self.assertEqual(names[-1], "NKI-RS-22-22")

    def test_refuses_the_test_cohort(self):
        with self.assertRaises(ValueError):
            b.subjects("unused", ("MMRR-21", "OASIS-TRT-20"))


class SplitTests(unittest.TestCase):
    def test_two_folds(self):
        mindboggle = [("MMRR-21", "MMRR-21-1"), ("NKI-RS-22", "NKI-RS-22-1"), ("Extra-18", "HLN-12-1"),
                      ("NKI-TRT-20", "NKI-TRT-20-1")]
        folds = b.splits(mindboggle, ["GU002", "IXI028"], ["GU003"])
        self.assertEqual(folds[0], {"train": ["MMRR-21-1", "NKI-RS-22-1", "HLN-12-1"], "val": ["NKI-TRT-20-1"]})
        self.assertEqual(folds[1], {"train": ["MMRR-21-1", "NKI-RS-22-1", "HLN-12-1", "GU002", "IXI028"],
                                    "val": ["NKI-TRT-20-1", "GU003"]})

    def test_requires_a_tuning_cohort(self):
        with self.assertRaises(ValueError):
            b.splits([("MMRR-21", "MMRR-21-1")], [], [])


if __name__ == "__main__":
    unittest.main()
