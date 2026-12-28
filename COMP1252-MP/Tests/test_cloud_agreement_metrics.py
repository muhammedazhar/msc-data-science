"""Synthetic label pairs for the human and AI agreement dashboard."""

import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
from cloud_agreement_metrics import combine, compare
from cloud_review_db import PIXELS, UNCERTAIN


def mask(*labels):
    return bytes(labels) + bytes([UNCERTAIN]) * (PIXELS - len(labels))


class AgreementTests(unittest.TestCase):
    def test_human_rows_ai_columns_and_binary_matches(self):
        human = mask(0, 0, 1, 1, 1, 2, 3, 3, 99, 1, 2)
        ai = mask(0, 3, 1, 2, 2, 2, 0, 1, 3, 99, 99)
        result = compare(human, ai)
        self.assertEqual(result["matrix"], [[1, 0, 0, 1], [0, 1, 2, 0],
                                           [0, 0, 1, 0], [1, 1, 0, 0]])
        self.assertEqual(result["total"], PIXELS)
        self.assertEqual(result["human_only_uncertain"], 1)
        self.assertEqual(result["ai_only_uncertain"], 2)
        self.assertEqual(result["both_uncertain"], PIXELS - 11)
        self.assertEqual(result["scored"], 8)
        self.assertEqual(result["matches"], 3)
        self.assertEqual(result["disagreed"], 5)
        self.assertEqual(result["agreement"], 3/8)
        self.assertEqual(result["cloud_agreement"], 7/8)
        self.assertAlmostEqual(result["kappa"], 9/49)
        self.assertEqual(result["classes"]["thin"],
                         dict(human=1, ai=3, precision=1/3, recall=1, f1=1/2, iou=1/3))
        self.assertEqual(result["classes"]["shadow"]["f1"], 0)
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)

    def test_no_common_pixels_is_undefined(self):
        result = compare(mask(1, 99), mask(99, 2))
        self.assertEqual(result["scored"], 0)
        self.assertEqual(result["disagreed"], 0)
        for field in ("agreement", "kappa", "cloud_agreement"):
            self.assertIsNone(result[field])
        for values in result["classes"].values():
            self.assertEqual(values, dict(human=0, ai=0, precision=None, recall=None,
                                         f1=None, iou=None))

    def test_single_class_and_missing_denominators(self):
        clear = bytes(PIXELS)
        perfect = compare(clear, clear)
        self.assertEqual(perfect["agreement"], 1)
        self.assertIsNone(perfect["kappa"])
        one_sided = compare(clear, mask(1))["classes"]
        self.assertIsNone(one_sided["clear"]["precision"])
        self.assertEqual(one_sided["clear"]["recall"], 0)
        self.assertEqual(one_sided["thick"]["precision"], 0)
        self.assertIsNone(one_sided["thick"]["recall"])
        self.assertEqual(one_sided["thick"]["iou"], 0)

    def test_opposite_labels_can_have_negative_kappa(self):
        result = compare(mask(0, 1), mask(1, 0))
        self.assertEqual(result["kappa"], -1)
        self.assertEqual(result["cloud_agreement"], 0)

    def test_invalid_codes_and_incomplete_masks_fail_even_if_other_side_uncertain(self):
        for bad in (mask(4), mask(255), mask()[:-1], mask() + b"0"):
            with self.assertRaises(ValueError):
                compare(bad, mask())
            with self.assertRaises(ValueError):
                compare(mask(), bad)

    def test_pool_counts_before_computing_agreement(self):
        pairs = [compare(mask(1, 2, 3), mask(1, 2, 3)),
                 compare(mask(0), mask(3)), compare(mask(99, 2), mask(1, 99))]
        pooled = combine(iter(pairs))
        self.assertEqual(pooled["total"], PIXELS * 3)
        self.assertEqual(pooled["both_uncertain"], PIXELS * 3 - 6)
        self.assertEqual(pooled["human_only_uncertain"], 1)
        self.assertEqual(pooled["ai_only_uncertain"], 1)
        self.assertEqual(pooled["scored"], 4)
        self.assertEqual(pooled["agreement"], 3/4)
        self.assertEqual(pooled["cloud_agreement"], 1)
        self.assertAlmostEqual(pooled["kappa"], 2/3)
        self.assertEqual(pooled["classes"]["shadow"]["f1"], 2/3)
        self.assertEqual(combine([combine(pairs[:2]), pairs[2]]), pooled)
        with self.assertRaises(ValueError):
            combine(iter([]))
