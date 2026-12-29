"""Bounded range reads against small synthetic TIFFs. No external data."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

import numpy as np
import rasterio
from rasterio.transform import from_origin

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
from land_sources.grd_tiff import HEADER, LIMIT, _ranges, read_dn


def fixture(tiled=True, dtype="uint16"):
    values = np.random.default_rng(21).integers(32, 65535, size=(389, 411), dtype="uint16").astype(dtype)
    values[-1, -3:] = [0, 65535, 31]
    with TemporaryDirectory() as directory:
        path = Path(directory) / "fixture.tif"
        options = dict(tiled=True, blockxsize=64, blockysize=64, compress="deflate") if tiled else {}
        with rasterio.open(path, "w", driver="GTiff", width=411, height=389, count=1,
                           transform=from_origin(300000, 5800000, 10, 10), crs="EPSG:32631",
                           dtype=dtype, nodata=31, **options) as dst:
            dst.write(values, 1)
        payload = path.read_bytes()
    client = Mock()
    client.range.side_effect = lambda url, a, b: (payload[a:b+1], dict(size=len(payload), modified="known"))
    return client, values


class GrdTiffTests(unittest.TestCase):
    def test_native_samples_preserve_repetition_and_order(self):
        for tiled in (True, False):
            with self.subTest(tiled=tiled):
                client, values = fixture(tiled)
                rows, cols = [388, 0, 283, 388, 282], [402, 0, 172, 402, 184]
                actual = read_dn(client, "field", rows, cols, values.shape)
                self.assertEqual(actual.dtype, np.uint16)
                np.testing.assert_array_equal(actual, values[rows, cols])
                calls = [call.args for call in client.range.call_args_list]
                self.assertEqual(calls[0], ("field", 0, HEADER - 1))
                self.assertTrue(1 < len(calls) <= 4)
                self.assertLess(sum(b - a + 1 for _, a, b in calls), values.nbytes // 2)

    def test_bad_indices_stop_before_download(self):
        client = Mock()
        for rows, cols in (([1], [1, 2]), ([], []), ([0.5], [0]), ([0], [10]), ([-1], [0]), ([[1]], [[0]])):
            with self.assertRaises(ValueError):
                read_dn(client, "field", rows, cols, (10, 10))
        client.range.assert_not_called()

    def test_must_match_annotation_and_unsigned_encoding(self):
        for dtype, shape in (("uint16", (411, 389)), ("uint32", (389, 411))):
            client, _ = fixture(dtype=dtype)
            with self.assertRaisesRegex(ValueError, "dimensions or sample type"):
                read_dn(client, "field", [0], [0], shape)
            self.assertEqual(client.range.call_count, 1)

    def test_nodata_and_saturation_in_requested_points(self):
        client, values = fixture()
        for col in (408, 409, 410):
            with self.assertRaisesRegex(ValueError, "Missing"):
                read_dn(client, "field", [388], [col], values.shape)

    def test_spans_do_not_exceed_request_cap_or_repeat_header(self):
        spans = [(0, 100), (100, HEADER + 5), (HEADER + 13, HEADER + LIMIT),
                 (HEADER + LIMIT, HEADER + LIMIT + 5)]
        self.assertEqual(_ranges(spans[::-1], 2 * LIMIT),
                         [(HEADER, HEADER + LIMIT), (HEADER + LIMIT, HEADER + LIMIT + 5)])
        for malformed in ([(0, LIMIT + 1)], [(100, 120), (110, 130)], [(1, 1)], [(LIMIT, LIMIT + 1)]):
            with self.assertRaises(ValueError):
                _ranges(malformed, LIMIT)
