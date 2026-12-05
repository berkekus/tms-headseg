import unittest

import numpy as np

import prepare_regions as pr


class HybridTissueTest(unittest.TestCase):
    def test_reference_brain_replaces_charm_brain(self):
        e2 = np.array([pr.SKIN, pr.SKULL, pr.CSF, pr.GM, pr.GM, pr.WM, pr.BACKGROUND])
        ref = np.array([pr.SKIN, pr.CSF, pr.GM, pr.CSF, pr.WM, pr.WM, pr.GM])
        out = pr.hybrid_tissues(e2, ref)
        self.assertEqual(out[0], pr.SKIN)        # head tissues stay charm's
        self.assertEqual(out[1], pr.SKULL)
        self.assertEqual(out[2], pr.GM)          # reference cortex charm missed (stroke edge)
        self.assertEqual(out[3], pr.CSF)         # charm brain where the reference has none
        self.assertEqual(out[4], pr.WM)
        self.assertEqual(out[6], pr.BACKGROUND)  # never adds brain outside E2's acquired head

    def test_without_reference_labels_are_unchanged(self):
        e2 = np.array([0, 1, 2, 3, 4, 5])
        np.testing.assert_array_equal(pr.hybrid_tissues(e2), e2)


class RegionTest(unittest.TestCase):
    def setUp(self):
        self.tissues = np.full((12, 3, 3), pr.WM, np.uint8)
        self.tissues[:, 1, 1] = pr.GM
        self.labeling = np.zeros(self.tissues.shape, np.int16)
        self.labeling[11, 1, 1] = 8  # left cerebellum cortex
        # Atlas: index 0 = "unknown" (not cortex), 1 = region A, 2 = region B.
        self.lookup = np.array([-1, 0, 1])
        self.points = np.array([[1.0, 1, 1], [5.0, 1, 1]])
        self.codes = np.array([1000 + 1 + 1, 2000 + 2 + 1], np.uint16)  # lh region A, rh region B

    def regions(self):
        return pr.add_regions(self.tissues, np.eye(4), self.points, self.codes, self.labeling, self.lookup,
                              region_count=2, max_mm=2)

    def test_gray_matter_takes_hemisphere_free_region_classes(self):
        out = self.regions()
        self.assertEqual(out[1, 1, 1], pr.FIRST_REGION + 0)
        self.assertEqual(out[5, 1, 1], pr.FIRST_REGION + 1)
        self.assertEqual(out[0, 0, 0], pr.WM)

    def test_far_gray_matter_is_ignored_unless_charm_calls_it_noncortical(self):
        out = self.regions()
        self.assertEqual(out[10, 1, 1], pr.ignore_label(2))  # cortex the surfaces missed
        self.assertEqual(out[11, 1, 1], pr.GM)               # cerebellum stays other gray matter

    def test_ignore_is_the_highest_label(self):
        labels = pr.label_map(["a", "b", "c"])
        self.assertEqual(labels["ignore"], max(labels.values()))
        self.assertEqual(sorted(labels.values()), list(range(len(labels))))


class LeftRightTest(unittest.TestCase):
    def test_ratio_uses_world_x(self):
        labels = np.zeros((10, 2, 2), np.uint8)
        labels[1:5] = pr.WM
        labels[5:9] = pr.WM
        labels[1:3, 0, 0] = pr.GM   # 2 voxels left of the midline
        labels[5:9, 0, 0] = pr.GM   # 4 voxels right
        self.assertAlmostEqual(pr.left_right_gm(labels, np.eye(4), (pr.GM,)), 0.5)


if __name__ == "__main__":
    unittest.main()
