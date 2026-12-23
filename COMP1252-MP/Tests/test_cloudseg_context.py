"""Check the spatial sampling of wider CloudSEN12+ views."""

from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
import prepare_cloudseg_context as views


class ContextTests(unittest.TestCase):
    def test_deterministic_aligned_windows(self):
        for size, repeats in ((509, 1), (2000, 3)):
            row = {"tortilla:id": "ROI_2", "real_proj_shape": size}
            windows = list(views.windows(row))
            self.assertEqual(windows, list(views.windows(row)))
            self.assertEqual(sorted(w[2] for w in windows), [2]*repeats+[4]*repeats)
            for x, y, stride, extent in windows:
                self.assertEqual((x%2, y%2), (0, 0))
                self.assertTrue(0 <= min(x, y) <= max(x, y) <= size-extent)

    def test_sparse_grid_retains_only_aligned_two_by_two_cells(self):
        for stride in views.STRIDES:
            raster = np.arange(384**2).reshape(384, 384)
            sampled = views.sample_grid(raster, stride)
            self.assertEqual(sampled.shape, (96, 96))
            self.assertTrue(np.array_equal(sampled[:2, :2], raster[:2, :2]))
            j = 94*stride
            self.assertTrue(np.array_equal(sampled[-2:, -2:], raster[j:j+2, j:j+2]))
            cube = np.stack([raster, -raster])
            np.testing.assert_array_equal(views.sample_grid(cube, stride)[1], -sampled)
