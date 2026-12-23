"""Small CPU examples for the four-class network and the paired comparison."""

import csv
import io
from pathlib import Path
import sys
import unittest

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
import benchmark_cloudseg as score
import train_cloudsen12 as fit


class TrainingTests(unittest.TestCase):
    def test_four_logits_and_masked_gradient(self):
        model = fit.network().eval()
        logits = model(torch.zeros(2, 10, 16, 16))
        self.assertEqual(tuple(logits.shape), (2, 4, 16, 16))
        labels = torch.zeros_like(logits)
        labels[0, :, 5, 5] = 1
        loss, weight = fit.objective(logits, labels)
        self.assertEqual(weight, 5)
        gradient, = torch.autograd.grad(loss, logits)
        self.assertFalse(gradient[1].any())
        self.assertTrue(gradient[0, :, 5, 5].any())
        with self.assertRaises(ValueError):
            fit.objective(logits, labels*0)

    def test_alignment_across_shards_and_reproducible_augmentation(self):
        files = []
        for i in range(2):
            arr = np.zeros(fit.prep.SHAPE, dtype="<f4")
            arr[0, 3, 1] = arr[10+i, 3, 1] = i+1
            files.append(io.BytesIO(arr.tobytes()))
        samples = fit.read_batch(files, [1, 2], [1, 0], 105)
        np.testing.assert_array_equal(samples, fit.read_batch(files, [1, 2], [1, 0], 105))
        for i, k in enumerate((1, 0)):
            self.assertEqual(samples[i, 0].max(), k+1)
            np.testing.assert_array_equal(samples[i, 0], samples[i, 10+k])

    def test_schedule_independent_of_worker_boundaries(self):
        self.assertLess(fit.schedule(0, 2000), fit.schedule(100, 2000))
        self.assertAlmostEqual(fit.schedule(100, 2000), .003)
        self.assertAlmostEqual(fit.schedule(1999, 2000), .0001)


class SegmentationTests(unittest.TestCase):
    def test_published_comparison_from_counts(self):
        folder = score.REFERENCE.parent / "CloudSegmentationV1"
        report = score.data.json_read(folder / "metadata.json")
        trained = score.data.json_read(folder / "training.json")
        self.assertEqual(trained["weights_sha256"], report["weights_sha256"])
        self.assertEqual(trained["config"]["selection_sha256"], fit.prep.ROSTER_SHA256)
        self.assertEqual(report["patches_sha256"], score.data.digest(folder / "patches.csv"))
        original, expected = score.reference()
        self.assertEqual(original["patches_sha256"], report["baseline_patches_sha256"])
        with (folder / "patches.csv").open(newline="") as stream:
            rows = [{k: int(v) if k in score.CELLS else v for k, v in row.items()}
                    for row in csv.DictReader(stream)]
        self.assertEqual(score.summary(rows, expected), report["results"])

    def test_label_exclusions_and_matrix_orientation(self):
        labels = np.array([[0, 1, 2, 3, 255, 3], [2, 3, 1, 2, 99, 0]], dtype="uint8")
        pred = np.array([[1, 2, 3]])
        mask, flat = score.compare(pred, np.array([[1, 0, 1]], dtype=bool), labels)
        np.testing.assert_array_equal(mask, [[1, 1, 255, 255, 255, 3], [1, 1, 255, 255, 255, 3]])
        self.assertEqual(flat, [0, 1, 0, 1, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1])
        with self.assertRaises(ValueError):
            score.compare(pred+1, np.ones_like(pred, bool), labels)

    def test_binary_cloud_vs_four_way_labels(self):
        # The two cloud types are swapped, but their combined detection is perfect.
        matrix = np.eye(4, dtype=int)[[0, 2, 1, 3]]
        row = {"patch": "x", "roi": "y", **dict(zip(score.CELLS, matrix.flatten().tolist()))}
        ref = dict(patch="x", roi="y", clear=1, thick=1, thin=1, shadow=1, invalid=0, unlabelled=0)
        self.assertEqual(score.base.confusion(score.binary(row, ref)), (2, 0, 0, 2))
        four = score.multiclass([row])
        self.assertEqual(four["classes"]["thin"]["recall"], 0)
        self.assertEqual(four["classes"]["shadow"]["precision"], 1)
        self.assertEqual(four["mean_iou"], .5)
        with self.assertRaises(ValueError):
            score.binary(row, dict(ref, thin=2))

    def test_paired_resampling_preserves_the_107_regions(self):
        _, rows = score.reference()
        result = score.paired_regions(rows, rows)
        self.assertEqual(result["regions_same_cover_mae"], 107)
        self.assertEqual(result["f1_delta_95pct"], [0, 0])
        self.assertEqual(result["mae_pp_delta_95pct"], [0, 0])
        with self.assertRaises(ValueError):
            score.paired_regions(rows, list(reversed(rows)))
