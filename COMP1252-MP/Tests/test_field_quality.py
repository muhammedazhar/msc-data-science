"""Field visibility and optional plan checks on synthetic inputs only."""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
from field_quality import screen
from field_quality_demo import example, grids, regions, scene
from field_quality_report import render_report
from field_round import assess


NOW = "2025-07-28T10:00:00Z"


class QualityTests(unittest.TestCase):
    def setUp(self):
        self.field, self.target, self.ref = regions()
        self.good = np.full(self.field.shape, 4, dtype=np.uint8)

    def evaluate(self, *scenes):
        return screen(self.field, self.target, self.ref, list(scenes), NOW)

    def test_fixed_blocks_date_and_age_limits(self):
        later = scene(21, self.good)
        observed = [scene(day, self.good) for day in (14, 18)] + [later]
        result = self.evaluate(*reversed(observed))
        self.assertTrue(result["comparable"])
        self.assertEqual(result["comparison_dates"], ["2025-07-14", "2025-07-18", "2025-07-21"])
        self.assertEqual(result["shared_pixels"], 24)
        self.assertEqual(result["age_days"], 7)
        self.assertFalse(self.evaluate(scene(13, self.good), *observed[1:])["comparable"])
        self.assertTrue(self.evaluate(*observed[:2], scene(20, self.good))["stale"])

    def test_timestamps_and_late_delivery(self):
        missing = self.evaluate(scene(28, self.good))
        self.assertEqual(missing["files"], 0)
        self.assertIsNone(missing["last_clear"])
        with self.assertRaises(ValueError):
            self.evaluate(dict(scene(27, self.good), received="2025-07-26T00:00:00Z"))
        with self.assertRaises(ValueError):
            self.evaluate(dict(scene(27, self.good), received="2025-07-27T15:00:00"))
        with self.assertRaises(ValueError):
            self.evaluate(scene(17, self.good, "reused"), scene(19, self.good, "reused"))

    def test_overlapping_tiles_conflict_and_order(self):
        dark = self.good.copy()
        dark[self.ref] = 3
        tiles = [scene(25, self.good), scene(25, dark), scene(25, self.good)]
        q = self.evaluate(*tiles)
        self.assertEqual(q, self.evaluate(*reversed(tiles)))
        self.assertEqual((q["files"], q["passes"], q["dates"]), (3, 1, 1))
        self.assertEqual(q["history"][0]["disputed_reference_shadow"], 9)
        self.assertEqual(q["shadow_reference"], 0)
        self.assertEqual(q["status"], "Reference unavailable")
        self.assertEqual(q["history"][0]["conflicting"], 9)

    def test_same_day_multiple_passes_are_one_date(self):
        extra = dict(scene(27, self.good, "flight-b"), sensed="2025-07-27T11:00:00Z")
        q = self.evaluate(scene(25, self.good), scene(27, self.good), extra)
        self.assertEqual((q["passes"], q["dates"]), (3, 2))
        self.assertFalse(q["comparable"])
        with self.assertRaises(ValueError):
            self.evaluate(scene(27, self.good), scene(27, self.good, "other"))

    def test_missing_only_is_not_a_conflict(self):
        half = self.good.copy()
        half[self.target] = 0
        q = self.evaluate(scene(27, half), scene(27, self.good))
        self.assertEqual(q["history"][0]["conflicting"], 0)
        self.assertEqual(q["last_clear"], "2025-07-27")

    def test_target_and_reference_qualities_are_distinct(self):
        for code in range(12):
            mask = self.good.copy()
            mask[self.ref] = code
            q = self.evaluate(scene(16, self.good), scene(20, self.good), scene(27, mask))
            self.assertEqual(q["comparable"], code in (4, 5))
            self.assertEqual(q["last_clear"], "2025-07-27")
            self.assertEqual(q["shadow_reference"], 9 if code == 3 else 0)
        mask[self.target] = 3
        self.assertEqual(self.evaluate(scene(27, mask))["shadow_target"], 9)

    def test_a_clear_block_cannot_move_between_dates(self):
        field = np.ones((5, 14), dtype=bool)
        target = np.zeros_like(field)
        target[1:4, 1:7] = True
        ref = np.zeros_like(field)
        ref[1:4, 9:12] = True
        left = np.full(field.shape, 4, dtype=np.uint8)
        right = left.copy()
        left[:, 4:7] = 9
        right[:, 1:4] = 9
        q = screen(field, target, ref, [scene(18,left), scene(21,right), scene(26,left)], NOW)
        self.assertTrue(all(item["clear"] for item in q["history"]))
        self.assertFalse(q["comparable"])

    def test_shadowed_latest_cannot_be_hidden_by_older_clear_triple(self):
        mask = self.good.copy()
        mask[self.ref] = 3
        q = self.evaluate(*[scene(d, self.good) for d in (16, 18, 21)], scene(26, mask))
        self.assertEqual(q["status"], "Reference unavailable")
        self.assertFalse(q["comparable"])

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            self.evaluate(scene(27, self.good * 3))
        with self.assertRaises(ValueError):
            screen(self.field, self.target, self.target, [], NOW)


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.cases = [dict(id="F2", group="A", slot=1, flexible=True),
                      dict(id="F3", group="A", flexible=True, on_route=True)]
        self.spec = dict(as_of=NOW, cases=self.cases)

    def test_protected_default_and_explicit_opt_in(self):
        self.assertFalse(assess(self.spec, None, grids)["changes"])
        self.spec["allow_swap"] = True
        self.assertEqual(len(assess(self.spec, None, grids)["changes"]), 1)
        for key, value in [("flexible", False), ("group", "B"), ("on_route", False)]:
            alt = dict(self.cases[1], **{key:value})
            protected = dict(self.spec, cases=[self.cases[0], alt])
            self.assertFalse(assess(protected, None, grids)["changes"])

    def test_non_image_states_skip_pixels_and_no_duplicate_assignments(self):
        for state, action in [("reported","keep"), ("disputed","hold"), ("withdrawn","withdraw")]:
            result = assess(dict(as_of=NOW, cases=[dict(id="A", state=state)]), None)
            self.assertEqual(result["cases"][0]["action"], action)
            self.assertIsNone(result["cases"][0]["quality"])
        with self.assertRaises(ValueError):
            assess(dict(self.spec, cases=self.cases * 2), None, grids)
        self.cases[1]["slot"] = 1
        with self.assertRaises(ValueError):
            assess(self.spec, None, grids)

    def test_offline_rendering_and_escaped_labels(self):
        report = example()
        report["cases"][0]["label"] = "<script>external</script>"
        page = render_report(report)
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn("<script>", page)
        self.assertIn("data:font/woff2", page)
        self.assertIn("F3 in place of F2", page)
        self.assertIn("Reference unavailable", page)

    def test_disputed_and_withdrawn_slots_are_historical_only(self):
        for state in ("disputed", "withdrawn"):
            row = dict(id="X", group="A", slot=1, state=state)
            outcome = assess(dict(as_of=NOW, cases=[row]), None)["cases"][0]
            self.assertEqual(outcome["slot"], 1)
            self.assertIsNone(outcome["proposed_slot"])
