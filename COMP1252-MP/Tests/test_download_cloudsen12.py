"""Offline checks for the validation-only CloudSEN12+ reader."""

import io
from pathlib import Path
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
import download_cloudsen12 as data


class Response(io.BytesIO):
    def __init__(self, body=b"abc", status=206, start=7):
        super().__init__(body)
        self.status = status
        self.headers = {"Content-Range": f"bytes {start}-9/{data.PART_SIZE}"}


class DownloadTests(unittest.TestCase):
    def test_only_the_requested_range(self):
        with patch.object(data, "urlopen", return_value=Response()) as request:
            self.assertEqual(data.fetch(7, 3), b"abc")
        self.assertEqual(request.call_args.args[0].get_header("Range"), "bytes=7-9")
        with patch.object(data, "urlopen") as request:
            for start, size in [(-1, 5), (0, 0), (0, 25 * 2**20), (data.PART_SIZE, 1)]:
                with self.assertRaises(ValueError):
                    data.fetch(start, size)
            request.assert_not_called()

    def test_http_200_and_misaligned_responses_refused(self):
        for response in (Response(status=200), Response(start=6)):
            with patch.object(data, "urlopen", return_value=response), self.assertRaises(ValueError):
                data.fetch(7, 3)

    def test_short_read_retried_but_access_denial_is_terminal(self):
        with patch.object(data.time, "sleep"), patch.object(data, "urlopen",
                side_effect=[Response(b"a"), Response()]):
            self.assertEqual(data.fetch(7, 3), b"abc")
        error = HTTPError(data.URL, 403, "Denied", {}, None)
        with patch.object(data, "urlopen", side_effect=error) as request:
            with self.assertRaisesRegex(RuntimeError, "403"):
                data.fetch(7, 3)
            self.assertEqual(request.call_count, 1)

    def test_no_training_test_sparse_or_large_samples(self):
        row = {"tortilla:data_split": "validation", "label_type": "high",
               "real_proj_shape": 509, "stac:raster_shape": [512, 512]}
        self.assertTrue(data.selected(row))
        for key, value in [("tortilla:data_split", "train"), ("tortilla:data_split", "test"),
                           ("label_type", "scribble"), ("label_type", "nolabel"),
                           ("real_proj_shape", 2000), ("stac:raster_shape", [2000, 2000])]:
            self.assertFalse(data.selected({**row, key: value}))

    def test_corrupt_index_fails_before_parsing(self):
        with self.assertRaisesRegex(ValueError, "Index checksum"):
            data.roster(b"PAR1")

    def test_record_extracts_only_the_expected_pair(self):
        header = bytearray(200)
        struct.pack_into("<2sQQ", header, 0, b"#y", 206, 4)
        record = bytes(header) + b"abc123PAR1"
        rows = [{"tortilla:id": name, "tortilla:file_format": "GTiff",
                 "tortilla:offset": 200 + i*3, "tortilla:length": 3}
                for i, name in enumerate(data.MEMBERS)]
        with patch.object(data, "parquet_rows", return_value=rows):
            self.assertEqual(dict(data.unpack(record)), {"s2l1c": b"abc", "target": b"123"})
            with self.assertRaises(ValueError):
                list(data.unpack(record[:-1]))
            rows[1]["tortilla:offset"] = 202
            with self.assertRaisesRegex(ValueError, "member"):
                list(data.unpack(record))
            rows[1]["tortilla:id"] = "cloud_prediction"
            with self.assertRaisesRegex(ValueError, "target"):
                list(data.unpack(record))

    def test_shifted_or_mislabelled_raster_refused(self):
        transform = (100, 10, 0, 200, 0, -10)
        src = SimpleNamespace(driver="GTiff", shape=(512, 512), descriptions=("target",),
                              dtypes=("uint8",), crs="EPSG:32612",
                              transform=SimpleNamespace(to_gdal=lambda: transform))
        row = {"stac:crs": src.crs, "stac:geotransform": list(transform)}
        data.check_grid(src, row, "target")
        with self.assertRaises(ValueError):
            data.check_grid(src, row, "s2l1c")
        row["stac:geotransform"][0] += 10
        with self.assertRaisesRegex(ValueError, "Misregistered"):
            data.check_grid(src, row, "target")

    def test_resume_checks_every_member(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "00"
            folder.mkdir()
            rows = [{"tortilla:id": "r"}]
            files = {}
            for name in data.MEMBERS:
                path = folder / f"r-{name}.tif"
                path.write_bytes(b"valid")
                files[path.name] = data.digest(path)
            data.json_write(folder / "metadata.json", {
                "source": data.URL, "index_sha256": data.INDEX_SHA256,
                "selection_sha256": data.object_hash(rows), "patches": 1, "files": files})
            self.assertEqual(data.verify(Path(tmp), 0, rows), data.object_hash(files))
            path.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "Checksum"):
                data.verify(Path(tmp), 0, rows)
