"""Offline checks with invented Defra responses and field predictions."""
from io import BytesIO
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
from land_sources.land import crops, ground, terrain
from land_sources.boundaries import fields, _Ranges, MIB


def collection(*properties):
    return dict(type="FeatureCollection", numberReturned=len(properties),
                features=[{"properties": item} for item in properties])


class LandTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.point = (0.3, 52.6)

    def test_count_requests_no_individual_features(self):
        self.client.get.return_value = (
            b'<FeatureCollection xmlns="http://www.opengis.net/wfs/2.0" '
            b'numberMatched="0" numberReturned="0"/>')
        self.assertEqual(ground(self.client, *self.point)["observations"], 0)
        query = parse_qs(urlsplit(self.client.get.call_args.args[0]).query)
        self.assertEqual(query["resultType"], ["hits"])
        left, bottom, right, top, crs = query["bbox"][0].split(",")
        self.assertEqual(crs, "EPSG:27700")
        self.assertEqual((int(right)-int(left), int(top)-int(bottom)), (10000, 10000))

    def test_missing_count_does_not_become_zero(self):
        for reply in (b"bad xml", b"<Exception/>",
                      b'<FeatureCollection xmlns="http://www.opengis.net/wfs/2.0" '
                      b'numberMatched="unknown" numberReturned="0"/>'):
            self.client.get.return_value = reply
            with self.assertRaises(ValueError):
                ground(self.client, *self.point)

    def test_one_crop_match_across_counties(self):
        match = collection({"lucode": "AC00", "prob": 0.24, "county": "SUF"})
        self.client.json.side_effect = [collection(), match, collection(), collection()]
        self.assertEqual(crops(self.client, *self.point),
                         {"year": 2025, "lucode": "AC00", "probability": 0.24, "county": "SUF"})
        self.client.json.side_effect = [match, match, collection(), collection()]
        with self.assertRaises(ValueError):
            crops(self.client, *self.point)

    def test_invalid_probability(self):
        bad = collection({"lucode": "AC00", "prob": float("nan"), "county": "NOR"})
        self.client.json.side_effect = [bad, collection(), collection(), collection()]
        with self.assertRaises(ValueError):
            crops(self.client, *self.point)

    def test_negative_height_and_missing_height(self):
        self.client.json.return_value = collection({"Elevation": -2.207})
        self.assertEqual(terrain(self.client, *self.point)["elevation_m_odn"], -2.21)
        for bad in (collection(), collection({"Elevation": -9999}), {}, []):
            self.client.json.return_value = bad
            with self.assertRaises(ValueError):
                terrain(self.client, *self.point)

    def test_predicted_outlines_only_for_unique_matches(self):
        import pyarrow as pa
        from pyarrow.parquet import write_table
        from shapely import box

        outlines = [box(x, 52.59, x+0.02, 52.61) for x in (0.29, 0.30)]
        labels = ["xmin", "ymin", "xmax", "ymax"]
        stream = BytesIO()
        table = pa.table({"geometry": [shape.wkb for shape in outlines],
                          "metrics:area": [5000., 6000.],
                          "bbox": [dict(zip(labels, shape.bounds)) for shape in outlines]})
        write_table(table, stream, row_group_size=1)
        payload = stream.getvalue()
        self.client.range.side_effect = lambda url, start, end: (payload[start:end+1],
                                                                 {"size": len(payload)})
        self.assertEqual(fields(self.client, 0.295, 52.6)["area_m2"], 5000.)
        self.assertIsNone(fields(self.client, 0.305, 52.6)["geometry"])
        self.assertEqual(fields(self.client, 1.3, 52.7)["matches"], 0)

    def test_large_range_request_is_rejected_before_download(self):
        self.client.range.return_value = (b"PAR1", {"size": 900 * MIB})
        with _Ranges(self.client, "example") as stream:
            with self.assertRaises(ValueError):
                stream.read(16 * MIB)
            self.client.range.assert_called_once()
