import unittest

import numpy as np

import volume_labels as vl


class LabelVolumeTest(unittest.TestCase):
    def setUp(self):
        self.gm = np.zeros((20, 6, 6), bool)
        self.gm[2:18, 3, 3] = True
        self.affine = np.diag([1.0, 1.0, 1.0, 1.0])
        # One left point near x=4, one right point near x=15, one unlabeled point near x=9.
        self.points = np.array([[4.0, 3, 3], [15.0, 3, 3], [9.0, 3, 3]])
        self.codes = np.array([1001, 2001, vl.OTHER_GM], np.uint16)

    def test_voxels_take_the_nearest_point_code(self):
        labels = vl.label_volume(self.gm, self.affine, self.points, self.codes, max_mm=3)
        self.assertEqual(labels[4, 3, 3], 1001)
        self.assertEqual(labels[6, 3, 3], 1001)
        self.assertEqual(labels[14, 3, 3], 2001)
        self.assertEqual(labels[9, 3, 3], vl.OTHER_GM)  # nearest vertex is unlabeled (medial wall)

    def test_far_gray_matter_is_other(self):
        labels = vl.label_volume(self.gm, self.affine, self.points[:2], self.codes[:2], max_mm=2)
        self.assertEqual(labels[2, 3, 3], 1001)          # 2 mm from the left point
        self.assertEqual(labels[10, 3, 3], vl.OTHER_GM)  # 5 mm from both points
        self.assertEqual(labels[0, 0, 0], 0)             # not gray matter

    def test_far_voxels_can_take_their_own_value(self):
        labels = vl.label_volume(self.gm, self.affine, self.points, self.codes, max_mm=1, far=999)
        self.assertEqual(labels[4, 3, 3], 1001)
        self.assertEqual(labels[9, 3, 3], vl.OTHER_GM)  # near an unlabeled vertex, not far
        self.assertEqual(labels[12, 3, 3], 999)         # 3 mm from the nearest point

    def test_world_coordinates_follow_the_affine(self):
        affine = np.diag([2.0, 1.0, 1.0, 1.0])           # 2 mm voxels along x
        labels = vl.label_volume(self.gm, affine, np.array([[8.0, 3, 3]]), np.array([2001], np.uint16), max_mm=1)
        self.assertEqual(labels[4, 3, 3], 2001)          # voxel 4 sits at x = 8 mm
        self.assertEqual(labels[6, 3, 3], vl.OTHER_GM)

    def test_summary_counts_parts(self):
        labels = np.zeros((10, 4, 4), np.uint16)
        labels[1:3, 1, 1] = 1001
        labels[6, 1, 1] = 1001
        rows = vl.summarize(labels, np.eye(4), {vl.OTHER_GM: ("Other", (1, 1, 1)), 1001: ("Left x", (2, 2, 2))})
        self.assertEqual(rows["1001"]["parts"], 2)
        self.assertAlmostEqual(rows["1001"]["largest_part"], 2 / 3, places=3)
        self.assertNotIn("1", rows)


if __name__ == "__main__":
    unittest.main()
