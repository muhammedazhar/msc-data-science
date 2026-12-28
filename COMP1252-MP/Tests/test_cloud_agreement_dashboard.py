"""Offline report checks using only generated pairs and disposable locked reviews."""

import base64
import csv
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare_cloud_labels as report
from cloud_review_db import Conflict, PIXELS
from test_cloud_agreement_inputs import synthetic_packet


def embedded(page, name):
    tag = f'<script type="application/json" id="{name}">'
    return json.loads(page.split(tag, 1)[1].split("</script>", 1)[0])


class DashboardTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)

    def test_demo_never_touches_live_inputs(self):
        with patch.object(report.inputs, "load", side_effect=AssertionError):
            report.build(self.out, demo=True)
        page = (self.out / "index.html").read_text()
        data = embedded(page, "report")
        self.assertTrue(data["demo"])
        self.assertEqual(len(data["records"]), 8)
        self.assertEqual(data["records"][-1]["scored"], 0)
        self.assertIsNone(data["records"][-1]["agreement"])
        self.assertEqual(data["records"][-2]["agreement"], 1)
        self.assertEqual(set(embedded(page, "pair-0")), {"human", "ai"})
        self.assertNotIn("UA-01", page)
        self.assertNotIn("annotations.sqlite3", page)

    def test_standalone_report_bundles_fonts_and_licence(self):
        report.build(self.out, demo=True)
        page = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertIn("font-src data:;", page)
        self.assertIn(report.cloud_fonts.LICENCE.read_text(encoding="utf-8"), page)
        self.assertNotRegex(page, r'url\(["\']?(?:https?:|[^)]+\.woff2)')
        fonts = re.findall(r'url\("data:font/woff2;base64,([^"]+)"\)', page)
        self.assertCountEqual([base64.b64decode(font, validate=True) for font in fonts],
                              [path.read_bytes() for path in report.cloud_fonts.FONTS])
        hashes = report.data.json_read(self.out / "metadata.json")["implementation"]
        for path in (report.cloud_fonts.CSS, report.cloud_fonts.LICENCE, *report.cloud_fonts.FONTS):
            self.assertEqual(hashes[path.name], report.data.digest(path))

    def test_real_path_requires_lock_and_emits_nothing_early(self):
        with synthetic_packet(locked=False) as (root, ref, db):
            original = report.data.digest(db.path)
            with self.assertRaises(Conflict):
                report.build(self.out, root=root, reference=ref)
            self.assertEqual(original, report.data.digest(db.path))
            self.assertEqual(list(self.out.iterdir()), [])

    def test_locked_fixture_renders_correct_masks_and_exports(self):
        with synthetic_packet() as (root, ref, db):
            before = report.data.digest(db.path)
            report.build(self.out, root=root, reference=ref)
            self.assertEqual(before, report.data.digest(db.path))
            page = (self.out / "index.html").read_text()
            self.assertNotRegex(page, r'<(?:script|img|link)[^>]+(?:src|href)="https?://')
            self.assertNotIn("/* SCRIPT */", page)
            self.assertNotIn("/* STYLE */", page)
            self.assertNotIn("<!-- DATA -->", page)
            self.assertEqual(len(re.findall(r'id="pair-\d+"', page)), 4)
            data = embedded(page, "report")
            self.assertFalse(data["demo"])
            self.assertEqual(data, report.data.json_read(self.out / "agreement.json"))
            self.assertEqual(data["provenance"]["human_frozen"], db.state()["frozen"])
            self.assertEqual(data["pooled"]["scored"], 4*PIXELS*7//8)
            self.assertEqual(data["sites"]["Test-01"]["scored"], 2*PIXELS*7//8)
            self.assertEqual(data["pooled"]["disagreed"], 4*PIXELS//8)
            for i, row in enumerate(data["records"]):
                layers = embedded(page, f"pair-{i}")
                human, ai = [base64.b64decode(layers[k]) for k in ("human", "ai")]
                self.assertEqual(human, db.get(row["id"])[2])
                self.assertEqual(row["matrix"], report.metrics.compare(human, ai)["matrix"])
                for mode in report.MODES:
                    png = report.folder(root, 1) / f"{row['id']}-{mode}.png"
                    self.assertEqual(base64.b64decode(layers[mode]), png.read_bytes())
            output = (self.out / "agreement.csv").read_text()
            self.assertEqual(output, embedded(page, "table-data"))
            rows = list(csv.DictReader(output.splitlines()))
            self.assertEqual(len(rows), (1+2+4)*4)
            self.assertEqual({r["scope"] for r in rows}, {"pooled", "site", "observation"})
            self.assertEqual(float(rows[0]["agreement"]), data["pooled"]["agreement"])
            self.assertEqual(int(rows[0]["disagreed"]), data["pooled"]["disagreed"])
            meta = report.data.json_read(self.out / "metadata.json")
            for file, digest in meta["files"].items():
                self.assertEqual(report.data.digest(self.out / file), digest)

    def test_unsafe_script_end_is_encoded(self):
        value = {"id": "</script><script>bad</script>"}
        encoded = report.inline(value)
        self.assertNotIn("<", encoded)
        self.assertEqual(json.loads(encoded), value)

    def test_duplicate_or_different_observation_ids_rejected(self):
        row = dict(id="a", site="example", date="sample")
        for rows, ai in [([row, row], {"a": b""}), ([row], {"other": b""})]:
            with self.assertRaisesRegex(ValueError, "observation lists"):
                report.analyse(rows, {"a": b""}, ai, {}, True)
