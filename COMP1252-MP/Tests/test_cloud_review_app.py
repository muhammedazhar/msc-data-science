"""Offline checks with disposable human masks and known model decisions."""

import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
import cloud_review_app as app
from cloud_review_db import BLANK, Conflict, Labels, PIXELS, UNCERTAIN, summary
from score_cloud_review import MODELS, confusion, describe, score


def filled(label):
    return bytes([label])*PIXELS


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.rows = [dict(id="a", site="test", west=50, north=60, date="2018-06-01"),
                     dict(id="b", site="test", west=50, north=60, date="2018-06-21")]
        with patch.object(app.benchmark, "packet_info", return_value=(self.rows, "test")):
            self.app = app.Review(self.root)
        self.db = self.app.db

    def test_offline_font_assets_are_allowlisted(self):
        self.assertIn(b'href="/fonts/typography.css"', self.app.get("/")[1])
        mime, css = self.app.get("/fonts/typography.css")
        self.assertEqual(mime, "text/css")
        for name in ("dmsans", "dmmono", "prata", "prata-digits"):
            self.assertIn(f'url("{name}.woff2")'.encode(), css)
            mime, font = self.app.get(f"/fonts/{name}.woff2")
            self.assertEqual(mime, "font/woff2")
            self.assertTrue(font.startswith(b"wOF2"))
        self.assertIn(b"SIL OPEN FONT LICENSE", self.app.get("/fonts/OFL.txt")[1])
        for path in ("/fonts/build_digits.py", "/fonts/__init__.py", "/fonts/../cloud_review_db.py"):
            with self.assertRaises(FileNotFoundError):
                self.app.get(path)

    def test_empty_is_not_clear(self):
        self.assertEqual(self.db.get("a"), (0, 0, BLANK))
        self.assertEqual(summary(BLANK), (0, 0))
        self.assertEqual(summary(filled(0)), (PIXELS, 0))
        self.assertEqual(summary(filled(99)), (PIXELS, PIXELS))
        for mask in (filled(4), bytes(1), BLANK):
            with self.assertRaises(ValueError):
                self.db.save("a", 0, mask, True)
        with self.assertRaises(ValueError):
            self.db.freeze(self.db.state()["digest"])

    def test_resume_reopen_and_stale_writes(self):
        self.db.save("a", 0, filled(2), False)
        other = Labels(self.root, self.rows, "test")
        self.assertEqual(other.get("a"), (1, 0, filled(2)))
        other.save("a", 1, filled(2), True)
        with self.assertRaises(Conflict):
            self.db.save("a", 1, filled(1), False)
        with self.assertRaises(Conflict):
            self.db.save("a", 2, filled(1), False)
        self.db.save("a", 2, filled(2), False)
        self.db.save("a", 3, filled(1), True)
        self.assertEqual(other.get("a")[2], filled(1))
        with self.assertRaises(ValueError):
            Labels(self.root, self.rows, "wrong-packet")

    def test_no_early_predictions_no_post_lock_edits(self):
        with self.assertRaises(Conflict):
            self.app.get("/api/prediction/v2/a")
        with self.assertRaises(Conflict):
            self.app.post("/api/benchmark", b"", {"X-Packet": "test"})
        with self.assertRaises(Conflict):
            self.app.post("/api/labels/a", filled(1), {"X-Packet": "other"})
        for path in ("/private/v1/a.bin", "/api/image/a/../private", "/annotations.sqlite3"):
            with self.assertRaises(FileNotFoundError):
                self.app.get(path)
        state = self.db.save("a", 0, filled(2), True)
        final = self.db.save("b", 0, filled(3), True)
        with self.assertRaises(Conflict):
            self.db.freeze(state["digest"])
        frozen = self.db.freeze(final["digest"])
        self.assertEqual(self.db.snapshot(True)[0]["frozen"], frozen)
        with self.assertRaises(Conflict):
            self.db.save("b", 1, filled(3), False)
        with self.db.connect() as conn:
            conn.execute("UPDATE labels SET mask=? WHERE scene='b'", (filled(2),))
        with self.assertRaises(ValueError):
            self.db.snapshot(True)

    def test_no_lock_without_any_definite_label(self):
        for key in self.db.ids:
            state = self.db.save(key, 0, filled(UNCERTAIN), True)
        with self.assertRaises(ValueError):
            self.db.freeze(state["digest"])

    def test_draft_export_preserves_ids_grid_and_blinding(self):
        mask = bytes([0, 1, 2, 3, 99])+BLANK[5:]
        self.db.save("a", 0, mask, False)
        mime, blob = self.app.get("/api/export")
        self.assertEqual(mime, "application/zip")
        with ZipFile(io.BytesIO(blob)) as archive:
            self.assertEqual(set(archive.namelist()), {"a.png", "a.pgw", "b.png", "b.pgw", "manifest.json"})
            with Image.open(io.BytesIO(archive.read("a.png"))) as image:
                self.assertEqual(image.mode, "P")
                self.assertEqual(image.tobytes(), mask)
                self.assertEqual(image.info["transparency"], 255)
            self.assertEqual(archive.read("a.pgw").splitlines(), [b"10", b"0", b"0", b"-10", b"55", b"55"])
            self.assertEqual(json.loads(archive.read("manifest.json"))["labels"]["a"]["labelled"], 5)

    def test_prediction_expansion_and_unknown_exclusion(self):
        target = np.full((256, 256), 99, dtype="uint8")
        target[:2, :2] = [[0, 1], [2, 3]]
        target[0, 2] = 3
        prediction = np.zeros((128, 128), dtype="uint8")
        prediction[0, 0] = 1
        result = describe(confusion(target, prediction, 2))
        self.assertEqual(result["matrix"], [[0, 1], [0, 1], [0, 1], [1, 1]])
        self.assertNotIn("classes", result)
        self.assertEqual(result["cloud"]["support"], 2)
        self.assertAlmostEqual(result["cloud"]["f1"], 2/3)
        self.assertEqual(result["cloud"]["precision"], .5)
        target[0, 0] = 255
        with self.assertRaises(ValueError):
            confusion(target, prediction, 2)

    def test_paired_scores_exclude_uncertain_and_count_shadow_separately(self):
        for name in MODELS:
            folder = self.root / "private" / name
            folder.mkdir(parents=True)
            for key in self.db.ids:
                value = {"v1": 0, "v2": 3, "s2cloudless": 1}[name]
                (folder / (key+".bin")).write_bytes(bytes([value])*(128*128))
        result = score(self.root, self.rows, {"a": filled(3), "b": filled(99)})
        self.assertEqual(result["uncertain"], PIXELS)
        self.assertEqual(result["scored"], PIXELS)
        models = result["models"]
        self.assertEqual(models["s2cloudless"]["cloud"]["fp"], PIXELS)
        self.assertEqual(models["v2"]["cloud"]["tn"], PIXELS)
        self.assertEqual(models["v2"]["classes"]["shadow"]["f1"], 1)
        self.assertIsNone(models["v2"]["cloud"]["recall"])
        self.assertEqual(models["v1"]["classes"]["shadow"]["f1"], 0)
        with self.assertRaises(ValueError):
            score(self.root, self.rows, {"a": BLANK, "b": filled(2)})
