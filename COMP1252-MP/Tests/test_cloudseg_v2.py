"""Offline checks of loss, reconstruction and grouped comparisons."""

import csv
from pathlib import Path
import sys
import unittest

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
import benchmark_cloudseg_v2 as bench
from benchmark_cloudseg_v2 import fit


class FineTuningTests(unittest.TestCase):
    def test_published_three_way_comparison(self):
        folder = bench.views.V1.parent / "CloudSegmentationV2"
        report = bench.data.json_read(folder / "metadata.json")
        training = bench.data.json_read(folder / "training.json")
        source, refs, prior = bench.reference()
        self.assertEqual(report["weights_sha256"], training["weights_sha256"])
        self.assertEqual(report["training_code"], training["config"]["implementation"])
        self.assertEqual(report["baseline_patches_sha256"], source["patches_sha256"])
        self.assertEqual(report["v1_patches_sha256"], bench.data.digest(bench.views.V1 / "patches.csv"))
        self.assertEqual(report["patches_sha256"], bench.data.digest(folder / "patches.csv"))
        with (folder / "patches.csv").open(newline="") as stream:
            records = [{k: v if k in ("patch", "roi") else int(v) for k, v in row.items()}
                       for row in csv.DictReader(stream)]
        self.assertEqual(bench.compare(records, refs, prior), report["results"])

    def test_vote_loss_excludes_invalid_and_handles_absent_classes(self):
        scores = torch.zeros(1, 4, 1, 2, requires_grad=True)
        votes = torch.zeros_like(scores)
        votes[0, 2, 0, 0], votes[0, 3, 0, 0] = 1, 3
        loss = fit.objective(scores, votes)
        grad, = torch.autograd.grad(loss, scores)
        self.assertFalse(grad[..., 1].any())
        self.assertLess(grad[0, 3, 0, 0], 0)
        self.assertAlmostEqual(fit.objective(scores, 2*votes).item(), loss.item(), places=6)
        with self.assertRaises(ValueError):
            fit.objective(scores, torch.zeros_like(votes))

    def test_interleave_is_exact_for_pointwise_predictions_and_tiles(self):
        def pointwise(batch):
            return batch[:, :4]

        x = torch.rand(10, 256, 256)
        for stride in (1, 2, 4):
            result = bench.scale_scores(pointwise, x, stride)
            torch.testing.assert_close(result, x[:4].softmax(dim=0))
        with self.assertRaises(ValueError):
            bench.scale_scores(pointwise, x[:, :-1], 2)

    def test_mirrored_scores_realign_to_source_cells(self):
        def pointwise(batch):
            return batch[:, :4]

        image = np.random.default_rng(4).uniform(0, 1, (64, 64, 10)).astype("float32")
        valid = np.ones((64, 64), dtype=bool)
        predicted, native = bench.predict(pointwise, image, valid)
        np.testing.assert_array_equal(predicted, image[:, :, :4].argmax(axis=2))
        np.testing.assert_array_equal(predicted, native)

    def test_paired_intervals_use_all_regions_and_match_dates(self):
        _, _, rows = bench.reference()
        result = bench.class_intervals(rows, rows)
        for label in ("thin", "shadow"):
            for key in ("f1", "precision", "recall"):
                self.assertEqual(result[label][key], [0., 0.])
        with self.assertRaises(ValueError):
            bench.class_intervals(rows[:-1], rows[:-1])
        with self.assertRaises(ValueError):
            bench.class_intervals(rows, rows[::-1])
