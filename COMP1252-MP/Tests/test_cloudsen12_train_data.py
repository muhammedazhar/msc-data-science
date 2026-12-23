"""Offline training acquisition, separation and label tests."""

import asyncio
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
import download_cloudsen12_train as train
import prepare_cloudsen12 as prep


class FakeResponse:
    def __init__(self, status, payload=b"abc"):
        self.status = status
        self.content = self
        self.headers = {"Content-Range": f"bytes 7-9/{train.PARTS[0][0]}"}
        self.payload = payload
        self.reads = 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass

    async def iter_chunked(self, size):
        self.reads += 1
        yield self.payload

    def get(self, url, headers):
        self.headers_sent = headers
        return self


class AcquisitionTests(unittest.TestCase):
    def test_exact_training_slice_and_reject_full_response(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "member"
            r = FakeResponse(200)
            with self.assertRaises(ValueError):
                asyncio.run(train.transfer(r, 0, 7, 3, dest))
            self.assertEqual(r.reads, 0)
            self.assertFalse(dest.exists())
            r = FakeResponse(206)
            asyncio.run(train.transfer(r, 0, 7, 3, dest))
            self.assertEqual(dest.read_bytes(), b"abc")
            self.assertEqual(r.headers_sent["Range"], "bytes=7-9")

    def test_refuse_incomplete_oversized_or_wrong_ranges(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "member"
            r = FakeResponse(206, b"a")
            with patch.object(train.asyncio, "sleep"), self.assertRaises(RuntimeError):
                asyncio.run(train.transfer(r, 0, 7, 3, path))
            self.assertEqual(r.reads, 3)
            with self.assertRaises(ValueError):
                asyncio.run(train.transfer(FakeResponse(206, b"abcd"), 0, 7, 3, path))
            with self.assertRaises(ValueError):
                asyncio.run(train.transfer(FakeResponse(206), 0, 6, 3, path))

    def test_all_dense_records_once(self):
        self.assertEqual(sum(end-start for _, start, end in train.BATCHES), 9175)
        for part, details in train.PARTS.items():
            seen = [i for n, a, b in train.BATCHES if n == part for i in range(a, b)]
            self.assertEqual(seen, list(range(details[-1])))
        self.assertEqual(train.url(4), train.data.URL)

    def test_only_dense_training_patches_in_pinned_order(self):
        row = {"tortilla:id": "ROI_1", "tortilla:data_split": "train", "label_type": "high",
               "tortilla:offset": 200, "tortilla:length": 30, "real_proj_shape": 509,
               "stac:raster_shape": [512, 512]}
        rows = [dict(row, **{"tortilla:data_split": split}) for split in ("test", "validation")]
        rows += [dict(row, label_type="scribble"), dict(row, label_type="nolabel"), row]
        with patch.dict(train.PARTS, {0: (900, 800, 10, "a", 1)}), \
                patch.object(train, "read_index", return_value=rows):
            self.assertEqual(train.roster(None, 0), [row])
            row["tortilla:id"] = "../dir"
            with self.assertRaises(ValueError):
                train.roster(None, 0)


def region(key, x, product="A_B_C_N0206_D"):
    return {"roi_id": str(key), "s2_id": product, "tortilla:id": str(key)+"_"+product,
            "stac:geotransform": [x, 10, 0, 5900000, 0, -10], "real_proj_shape": 509,
            "stac:crs": "EPSG:32630"}


class PreparationTests(unittest.TestCase):
    def test_whole_region_excluded_for_shared_product_or_proximity(self):
        hold = region("held", 500000, "B_B_C_N0206_D")
        train_rows = [region(1, 550000, hold["s2_id"]), region(1, 550000),
                      region(2, 502000), region(3, 530000, "A_B_C_N0400_D"), region(4, 545000)]
        excluded, stats = prep.exclusions(train_rows, [hold])
        self.assertEqual(stats["excluded_regions_before_baseline_check"], 2)
        self.assertEqual(set(excluded), {r["tortilla:id"] for r in train_rows[:4]})
        self.assertEqual(excluded[train_rows[3]["tortilla:id"]], "processing_baseline")

    def test_proximity_crosses_date_line(self):
        other = np.asarray([[-179.99], [0], [4]])
        self.assertTrue(prep.nearby((179.99, 0, 4), other))
        self.assertFalse(prep.nearby((179, 0, 4), other))

    def test_aligned_deterministic_crops_inside_unpadded_support(self):
        for size, number in ((509, 2), (2000, 6)):
            row = {"tortilla:id": "ROI_X", "real_proj_shape": size}
            positions = list(prep.windows(row))
            self.assertEqual(positions, list(prep.windows(row)))
            self.assertEqual(len(set(positions)), number)
            for xy in positions:
                for i in xy:
                    self.assertEqual(i % 2, 0)
                    self.assertTrue(0 <= i <= size-2*prep.SIDE)

    def test_mixed_labels_and_unknowns(self):
        mask = np.array([[0, 1, 1, 2, 99, 255], [3, 2, 0, 2, 1, 1]], dtype="uint8")
        valid = np.array([[True, False, True]])
        counts = prep.label_counts(mask, valid)
        np.testing.assert_array_equal(counts[:, 0, 0], [1, 1, 1, 1])
        np.testing.assert_array_equal(counts[:, 0, 1], [0]*4)
        np.testing.assert_array_equal(counts[:, 0, 2], [0, 2, 0, 0])
        mask[0, 0] = 4
        with self.assertRaises(ValueError):
            prep.label_counts(mask, valid)

    def test_input_scale_and_ignore(self):
        self.assertEqual(prep.baseline.CLOUD_BANDS[7], "B10")
        features = prep.features(np.full((1, 2, 10), .01, dtype="float32"), np.array([[True, False]]))
        self.assertAlmostEqual(float(features[7, 0, 0]), np.log(11)-1, places=5)
        self.assertFalse(features[:, 0, 1].any())
