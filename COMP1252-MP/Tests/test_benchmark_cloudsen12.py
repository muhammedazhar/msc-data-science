"""Check synthetic cases and published counts without loading imagery or the model."""

import csv
import json
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
import benchmark_cloudsen12 as bench


def counts(**changes):
    return {**dict.fromkeys(bench.FIELDS, 0), "invalid": 0, "unlabelled": 0,
            "roi": "x", "patch": "id", **changes}


class BenchmarkTests(unittest.TestCase):
    def test_published_validation_metrics_from_counts(self):
        report = bench.qa.ROOT / "Docs/Reviews/CloudSEN12V1"
        summary = json.loads((report / "metadata.json").read_text())
        self.assertTrue(summary["complete_509_validation"])
        self.assertEqual(summary["config"]["policy_id"], bench.POLICY)
        self.assertEqual(summary["config"]["threshold"], .4)
        self.assertEqual(summary["index_sha256"], bench.data.INDEX_SHA256)
        self.assertEqual(summary["patches_sha256"], bench.qa.digest(report / "patches.csv"))
        with (report / "patches.csv").open(newline="") as stream:
            records = [{k: v if k in ("patch", "roi") else int(v) for k, v in row.items()}
                       for row in csv.DictReader(stream)]
        self.assertEqual(len(records), len({r["patch"] for r in records}))
        self.assertEqual(len(records), 535)
        self.assertEqual(len({r["roi"] for r in records}), 107)
        self.assertEqual(bench.summarise(records), summary["results"])

    def test_existing_band_order_scaling_and_block_validity(self):
        self.assertEqual(bench.BAND_NUMBERS, (1, 2, 4, 5, 8, 9, 10, 11, 12, 13))
        dn = np.full((10, 2, 6), 1000, dtype="uint16")
        dn[1, 0, 0] = 3000
        dn[9, 1, 3] = 0
        dn[4, 0, 4] = 65535
        inputs, valid = bench.model_grid(dn)
        np.testing.assert_array_equal(valid, [[True, False, False]])
        self.assertEqual(inputs.shape, (1, 3, 10))
        self.assertAlmostEqual(inputs[0, 0, 1], .15)
        self.assertAlmostEqual(inputs[0, 0, 0], .1)
        self.assertFalse(inputs[0, 1:].any())

    def test_cloud_threshold_repeat_and_label_semantics(self):
        result = bench.compare(np.array([[.4, .399]]), np.ones((1, 2), bool),
                               np.array([[0, 1, 2, 0], [3, 1, 2, 3]], dtype="uint8"))
        self.assertEqual(bench.confusion(result), (2, 2, 2, 2))
        self.assertEqual(result["shadow_flagged"], 1)
        self.assertEqual(result["thin_flagged"], 0)

    def test_unknowns_are_never_clear(self):
        labels = np.zeros((2, 10), dtype="uint8")
        labels[0, :2] = [99, 255]
        result = bench.compare(np.array([[.1, .9, np.nan, -1, 2]]),
                               np.array([[True, False, True, True, True]]), labels)
        self.assertEqual((result["clear"], result["invalid"], result["unlabelled"]), (2, 16, 2))
        labels[1, 0] = 4
        with self.assertRaises(ValueError):
            bench.compare(np.zeros((1, 5)), np.ones((1, 5), bool), labels)

    def test_pooled_metrics_and_patch_errors_have_different_denominators(self):
        result = bench.summarise([counts(clear=2, clear_flagged=1, thick=2, thick_flagged=2),
                                  counts(thin=1, roi="y"), counts(invalid=4)])
        self.assertEqual(result["scored_pixels"], 5)
        self.assertEqual(result["locations"], 2)
        self.assertEqual(result["patches_without_scores"], 1)
        self.assertAlmostEqual(result["f1"], 2/3)
        self.assertEqual(result["iou"], .5)
        self.assertEqual(result["accuracy"], .6)
        self.assertEqual(result["cloud_cover_mae_pp"], 62.5)
        self.assertEqual(result["cloud_cover_bias_pp"], -37.5)
        self.assertIsNone(result["classes"]["shadow"]["flagged_fraction"])

    def test_missing_classes_and_empty_evaluation(self):
        result = bench.summarise([counts(clear=10)])
        for key in ("f1", "iou", "precision", "recall"):
            self.assertIsNone(result[key])
        with self.assertRaises(ValueError):
            bench.summarise([counts(invalid=5)])

    def test_replay_refuses_changed_roster_settings_or_counts(self):
        rows = [{"tortilla:id": "id", "roi_id": "x"}]
        records = [counts(clear=512**2)]
        receipt = {"config": {}, "source_sha256": "a", "records": records,
                   "records_sha256": bench.qa.object_hash(records)}
        self.assertEqual(bench.checked_records(receipt, {}, "a", rows), records)
        for params in [({}, "b", rows), ({'threshold': .3}, "a", rows), ({}, "a", [])]:
            with self.assertRaises(ValueError):
                bench.checked_records(receipt, *params)
        records[0]["clear"] -= 1
        with self.assertRaises(ValueError):
            bench.checked_records(receipt, {}, "a", rows)
        receipt["records_sha256"] = bench.qa.object_hash(records)
        with self.assertRaisesRegex(ValueError, "Unbalanced"):
            bench.checked_records(receipt, {}, "a", rows)
