"""Synthetic checks for the DK40 → DKT31 label conversion."""
import json
import unittest
from pathlib import Path

import numpy as np

import dkt

E4_CONTRACT = Path(__file__).resolve().parents[1] / "e4_training" / "e4_contract.json"
SMALL = {"background": 0, "skin": 1, "skull": 2, "csf": 3, "other_gray_matter": 4, "white_matter": 5,
         "ctx_bankssts": 6, "ctx_superiortemporal": 7, "ctx_frontalpole": 8, "ctx_superiorfrontal": 9, "ignore": 10}


class LabelTableTests(unittest.TestCase):
    def test_e4_table_becomes_31_regions(self):
        dk = json.loads(E4_CONTRACT.read_text(encoding="utf-8"))["labels"]
        new = dkt.dkt_labels(dk)
        regions = [name for name in new if name.startswith("ctx_")]
        self.assertEqual(len(regions), 31)
        self.assertEqual(sorted(new.values()), list(range(len(new))))
        self.assertEqual(new["ignore"], 37)
        self.assertEqual({k: new[k] for k in ("background", "white_matter", "other_gray_matter")},
                         {"background": 0, "white_matter": 5, "other_gray_matter": 4})
        self.assertFalse({"ctx_" + name for name in dkt.DK_ONLY} & set(new))
        kept = [name for name, _ in sorted(dk.items(), key=lambda item: item[1]) if name in new]
        self.assertEqual(kept, sorted(new, key=new.get))  # order unchanged

    def test_small_table(self):
        self.assertEqual(dkt.dkt_labels(SMALL),
                         {"background": 0, "skin": 1, "skull": 2, "csf": 3, "other_gray_matter": 4, "white_matter": 5,
                          "ctx_superiortemporal": 6, "ctx_superiorfrontal": 7, "ignore": 8})


class ConvertTests(unittest.TestCase):
    def test_dk_only_voxels_join_the_nearest_region(self):
        row = np.array([5, 7, 7, 6, 6, 6, 9, 9, 8, 8, 4, 10, 0], np.int16)
        volume = row[:, None, None] * np.ones((1, 2, 2), np.int16)
        out, labels = dkt.convert(volume, SMALL)
        # bankssts (6) between superior temporal (7, left) and superior frontal (9, right): split by distance;
        # frontal pole (8) next to superior frontal; tissues and ignore renumbered, not moved.
        expected = np.array([5, 6, 6, 6, 6, 7, 7, 7, 7, 7, 4, 8, 0])
        np.testing.assert_array_equal(out[:, 0, 0], expected)
        self.assertEqual(out.dtype, volume.dtype)
        self.assertEqual(labels["ignore"], 8)

    def test_millimetre_spacing_decides_the_nearest_region(self):
        volume = np.zeros((3, 3, 1), np.int16)
        volume[0, 1] = 7          # superior temporal one step along axis 0
        volume[1, 0] = 9          # superior frontal one step along axis 1
        volume[1, 1] = 6          # bankssts in the middle
        near_axis1 = dkt.convert(volume, SMALL, zooms=(2.0, 1.0, 1.0))[0]
        near_axis0 = dkt.convert(volume, SMALL, zooms=(1.0, 2.0, 1.0))[0]
        self.assertEqual(near_axis1[1, 1, 0], 7)   # superior frontal, new value 7
        self.assertEqual(near_axis0[1, 1, 0], 6)   # superior temporal, new value 6

    def test_volume_without_dk_only_regions_is_only_renumbered(self):
        volume = np.array([[[0, 5, 7, 9, 10]]], np.uint8)
        out, _ = dkt.convert(volume, SMALL)
        np.testing.assert_array_equal(out, [[[0, 5, 6, 7, 8]]])

    def test_rejects_values_outside_the_table(self):
        with self.assertRaises(ValueError):
            dkt.convert(np.array([[[7, 11]]]), SMALL)

    def test_rejects_dk_only_without_a_neighbor_region(self):
        with self.assertRaises(ValueError):
            dkt.convert(np.array([[[5, 6, 8]]]), SMALL)


if __name__ == "__main__":
    unittest.main()
