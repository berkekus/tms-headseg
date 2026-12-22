"""Synthetic checks for E5 training labels (E4 tissues + manual DKT31 regions)."""
import json
import unittest
from pathlib import Path

import numpy as np

import e5_labels as el

HERE = Path(__file__).resolve().parent
E4_LABELS = json.loads((HERE.parent / "e4_training" / "e4_contract.json").read_text(encoding="utf-8"))["labels"]
E5_LABELS = el.dkt.dkt_labels(E4_LABELS)


class ManualRegionTests(unittest.TestCase):
    def test_left_and_right_codes_share_a_value(self):
        codes = np.array([0, 1024, 2024, 1028, 41, 17])
        out = el.manual_regions(codes, E5_LABELS)
        precentral, superiorfrontal = E5_LABELS["ctx_precentral"], E5_LABELS["ctx_superiorfrontal"]
        np.testing.assert_array_equal(out, [0, precentral, precentral, superiorfrontal, 0, 0])

    def test_every_dkt31_region_is_mapped(self):
        self.assertEqual(len(el.FS_CORTEX), 31)
        self.assertEqual({"ctx_" + n for n in el.FS_CORTEX.values()}, {n for n in E5_LABELS if n.startswith("ctx_")})

    def test_rejects_dk_only_codes(self):
        with self.assertRaises(ValueError):
            el.manual_regions(np.array([1001]), E5_LABELS)   # bankssts


class MindboggleLabelTests(unittest.TestCase):
    def setUp(self):
        # A 1 mm row: skin, skull, csf, E4 cortex (precentral value), white matter, E4 cortex far from manual
        # labels, and E4 other gray matter where the manual labels say cortex.
        e4 = E4_LABELS
        self.pred = np.array([1, 2, 3, e4["ctx_precentral"], e4["ctx_precentral"], 5, 5, 5, 5, 5,
                              e4["ctx_bankssts"], 0, 0, 0, 0, 0, 0, 0, 4])[:, None, None]
        self.manual = np.array([0, 0, 0, 0, 1028, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2024])[:, None, None]

    def test_regions_come_from_the_nearest_manual_label(self):
        out, counts = el.mindboggle_labels(self.pred, E4_LABELS, self.manual, E5_LABELS, np.eye(4))
        ignore = E5_LABELS["ignore"]
        expected = [1, 2, 3, E5_LABELS["ctx_superiorfrontal"], E5_LABELS["ctx_superiorfrontal"], 5, 5, 5, 5, 5,
                    ignore,           # E4 cortex 6 mm from any manual label
                    0, 0, 0, 0, 0, 0, 0,
                    ignore]           # E4 other gray matter that the manual labels call cortex
        np.testing.assert_array_equal(out[:, 0, 0], expected)
        self.assertEqual(out.dtype, np.uint8)
        self.assertEqual(counts["region_voxels"], 2)
        self.assertEqual(counts["conflict_voxels"], 1)
        self.assertEqual(counts["ignore_voxels"], 2)
        self.assertAlmostEqual(counts["manual_covered"], 0.5)  # the conflict voxel has no E4 cortex near

    def test_tissue_values_are_unchanged(self):
        out, _ = el.mindboggle_labels(self.pred, E4_LABELS, self.manual, E5_LABELS, np.eye(4))
        tissue = self.pred[:, 0, 0] < 6
        tissue[18] = False  # the conflict voxel
        np.testing.assert_array_equal(out[tissue, 0, 0], self.pred[tissue, 0, 0])

    def test_millimetre_affine_sets_the_distance_limit(self):
        out, _ = el.mindboggle_labels(self.pred, E4_LABELS, self.manual, E5_LABELS, np.diag([0.25, 1, 1, 1]))
        self.assertEqual(out[10, 0, 0], E5_LABELS["ctx_superiorfrontal"])  # 1.5 mm away now (the other label is 2 mm away)

    def test_requires_manual_cortex(self):
        with self.assertRaises(ValueError):
            el.mindboggle_labels(self.pred, E4_LABELS, np.zeros_like(self.manual), E5_LABELS, np.eye(4))


class CharmLabelTests(unittest.TestCase):
    def test_dk40_volume_becomes_dkt31(self):
        e4 = E4_LABELS
        volume = np.array([5, e4["ctx_superiortemporal"], e4["ctx_bankssts"], e4["ignore"], 4], np.uint8)[:, None, None]
        out, labels = el.charm_labels(volume, e4, (1, 1, 1))
        self.assertEqual(labels, E5_LABELS)
        np.testing.assert_array_equal(out[:, 0, 0], [5, labels["ctx_superiortemporal"], labels["ctx_superiortemporal"],
                                                     37, 4])


if __name__ == "__main__":
    unittest.main()
