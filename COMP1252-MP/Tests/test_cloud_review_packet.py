"""Replay the public selection without requiring access to private model masks."""

from collections import Counter
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
import predict_cloud_review as predict
from prepare_cloud_review import ROOT, data, grid, SIZE


class ReviewPacketTests(unittest.TestCase):
    def test_predeclared_roster(self):
        record = data.json_read(ROOT / "Docs/Reviews/CloudReviewV1/selection.json")
        rows = record["rows"]
        self.assertEqual(data.object_hash(rows), predict.SELECTION)
        self.assertEqual(record["implementation"], data.digest(predict.packet.__file__))
        self.assertEqual(record["reader"], data.digest(predict.packet.ua.__file__))
        self.assertEqual(len({r["id"] for r in rows}), 64)
        self.assertEqual(Counter(r["tile"] for r in rows), {"36UXA": 32, "36UYA": 32})
        self.assertEqual(len({r["scene"] for r in rows}), 32)
        self.assertEqual(len({r["site"] for r in rows}), 16)
        points = {}
        for row in rows:
            point = row["west"], row["north"]
            self.assertEqual(points.setdefault(row["site"], point), point)
            self.assertEqual(row["date"].replace("-", ""), row["scene"][11:19])
            self.assertEqual(sum(x["site"] == row["site"] for x in rows), 4)
            transform = grid(row)["transform"]
            self.assertEqual(transform*(64, 64), point)
            self.assertEqual(transform*(192, 192), (point[0]+SIZE*10, point[1]-SIZE*10))
        for a, (x, y) in points.items():
            for b, (u, v) in points.items():
                if a != b:
                    self.assertGreaterEqual(max(abs(x-u), abs(y-v)), 8000)

    def test_model_bindings(self):
        record = data.json_read(ROOT / "Docs/Reviews/CloudReviewV1/packet.json")
        config = record["config"]
        self.assertEqual(config["implementation"], data.digest(predict.__file__))
        self.assertEqual(config["selection"], predict.SELECTION)
        self.assertEqual(config["models"]["baseline"]["threshold"], .4)
        for version in ("v1", "v2"):
            folder = ROOT / "Docs/Reviews" / ("CloudSegmentation"+version.upper())
            model = data.json_read(folder / "training.json")
            self.assertEqual(config["models"][version]["weights_sha256"], model["weights_sha256"])
