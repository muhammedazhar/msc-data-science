"""Synthetic alignment checks and replay of the public, cloud-only Ukrainian counts."""

import csv
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
import compare_ukraine_clouds as study
from compare_ukraine_clouds import data, prep


class UkraineCloudTests(unittest.TestCase):
    def test_native_window_and_aligned_decisions(self):
        grid = data.json_read(prep.CASE)["pair"]["grid"]
        outer = prep.context(grid)
        self.assertEqual(outer["transform"] * (112, 112), (621960, 5564220))
        self.assertEqual(outer["transform"] * (144, 144), (622600, 5563580))
        image = np.arange(256*256).reshape(256, 256)
        core = image[prep.CENTRE, prep.CENTRE]
        expanded = study.expand(core)
        self.assertEqual(expanded.shape, (64, 64))
        np.testing.assert_array_equal(expanded[1::2, ::2], image[112:144, 112:144])
        with self.assertRaises(ValueError):
            study.expand(image)
        with self.assertRaises(ValueError):
            prep.context(dict(grid, width=63))

    def test_qa_and_wide_reader_match_on_native_band_with_nodata(self):
        import rasterio
        from affine import Affine

        grid = data.json_read(prep.CASE)["pair"]["grid"]
        transform = Affine(*grid["transform"]) * Affine.translation(-240, -240)
        raw = np.arange(544*544, dtype="uint32").reshape(544, 544) % 10000 + 1
        raw[260, 260] = 0
        raw[283, 281] = 65535
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sample.tif"
            with rasterio.open(path, "w", driver="GTiff", crs=grid["crs"], transform=transform,
                               width=544, height=544, count=1, dtype="uint16") as dst:
                dst.write(raw.astype("uint16"), 1)
            values, good = prep.read_band(path, prep.context(grid))
            old, valid, _, _ = prep.qa.read_fused_band(path, grid, False)
        np.testing.assert_array_equal(values[52:204, 52:204], old)
        np.testing.assert_array_equal(good[52:204, 52:204], valid)
        self.assertEqual((~good).sum(), 2)

    def test_cloud_is_thick_plus_thin_and_qa_is_a_union(self):
        region = np.array([[True, True, True], [True, True, False]])
        v1 = np.array([[0, 0, 0], [1, 3, 3]])
        v2 = np.array([[0, 2, 3], [2, 0, 3]])
        s2 = v2 == 2
        qa = dict(qa_cloud=s2, buffer=s2, shadow_risk=(v2 == 3), haze_risk=s2)
        row = study.counts(region, s2, v1, v2, qa)
        self.assertEqual(row["pixels"], 5)
        self.assertEqual(row["v2_thin"], 2)
        self.assertEqual(row["v2_shadow"], 1)
        self.assertEqual(row["v2_s2_same_cloud"], 5)
        self.assertEqual(row["all_same_cloud"], 4)
        self.assertEqual(row["v1_v2_same_class"], 1)
        self.assertEqual(row["v1_clear_to_shadow"], 1)
        self.assertEqual(row["v1_masked_to_clear"], 1)
        self.assertEqual(row["qa_flagged"], 3)
        with self.assertRaises(ValueError):
            study.counts(region, s2, v1, v2+99, qa)

    def test_changed_batch_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            path = folder / "sample"
            path.write_text("a")
            files = {path.name: data.digest(path)}
            data.json_write(folder / "metadata.json", dict(identity="test", files=files))
            self.assertEqual(prep.verified(folder, "test", ["sample"]), files)
            with self.assertRaises(ValueError):
                prep.verified(folder, "changed", ["sample"])
            path.write_text("b")
            with self.assertRaises(ValueError):
                prep.verified(folder, "test", ["sample"])

    def test_independent_audit_and_figure(self):
        audit = data.json_read(study.REPORT / "audit.json")
        figure = data.json_read(study.REPORT / "figure.json")
        self.assertEqual(audit["implementation"], data.digest(prep.ROOT / "Solutions/audit_ukraine_clouds.py"))
        self.assertEqual(audit["observations_sha256"], data.digest(study.REPORT / "observations.csv"))
        self.assertEqual(audit["regions_checked"], 201)
        self.assertEqual(audit["crop_pixels_checked"], 149*64*64)
        self.assertEqual(audit["reviewed_pair_pixels"], 2791)
        for model in ("s2", "v1", "v2"):
            self.assertEqual(audit[model+"_reviewed_flagged_on_either_date"], 0)
        self.assertEqual(figure["comparison"], data.json_read(study.REPORT / "results.json")["identity"])
        self.assertEqual(figure["implementation"], data.digest(prep.ROOT / "Solutions/plot_ukraine_clouds.py"))
        self.assertEqual(figure["sha256"], data.digest(study.REPORT / "site-09.png"))

    def test_published_results(self):
        report = data.json_read(study.REPORT / "results.json")
        path = study.REPORT / "observations.csv"
        self.assertEqual(report["observations_sha256"], data.digest(path))
        self.assertEqual(report["config"]["preparation"], data.digest(prep.__file__))
        self.assertEqual(report["config"]["comparison"], data.digest(study.__file__))
        self.assertEqual(report["config"]["baseline"]["threshold"], .4)
        for version in ("V1", "V2"):
            training = data.json_read(study.REPORT.parent / ("CloudSegmentation"+version) / "training.json")
            self.assertEqual(report["config"][version.lower()]["weights_sha256"], training["weights_sha256"])
        with path.open(newline="") as stream:
            rows = [{k: v if k in study.LABELS else int(v) for k, v in r.items()}
                    for r in csv.DictReader(stream)]
        self.assertEqual(study.summarise(rows), report["results"])
        self.assertEqual(len({(r["site"], r["date"], r["region"]) for r in rows}), 201)
        for row in rows:
            for model in ("v1", "v2"):
                self.assertEqual(sum(row[model+"_"+k] for k in study.baseline.CLASSES), row["pixels"])
        site = {(r["date"], r["region"]): r for r in rows if r["site"] == "site-09"}
        case = data.json_read(prep.CASE)
        self.assertEqual(data.digest(prep.CASE), prep.CASE_HASH)
        for t in case["timeline"]:
            for key, metrics in (("anchor_target", "roi"), ("anchor_context", "context")):
                self.assertEqual(site[t["date"], key]["qa_flagged"],
                                 t["target_metrics"][metrics]["unusable_pixels"])
        self.assertEqual(site["2018-06-04", "anchor_context"]["qa_buffer"], 2)
        self.assertEqual(site["2018-06-04", "anchor_target"]["qa_flagged"], 0)


if __name__ == "__main__":
    unittest.main()
