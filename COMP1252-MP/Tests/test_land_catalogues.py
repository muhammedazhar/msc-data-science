"""Public metadata contracts on small synthetic catalogues, entirely offline."""
from datetime import date
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
from land_sources.catalogues import LANDSAT, hls, landsat


POINT = (0.3, 52.6, date(2025, 4, 1), date(2025, 4, 14))


def usgs(*ids):
    rows = [dict(id=key, collection=LANDSAT, properties={"datetime": "2025-04-01T11:00:00Z"})
            for key in ids]
    return dict(type="FeatureCollection", features=rows, links=[{"rel": "next"}],
                numberMatched=len(rows), numberReturned=len(rows))


def granule(component, tile):
    return dict(title=f"HLS.{component}.{tile}.2025104T110000.v2.0",
                time_start="2025-04-14T11:00:00.123Z")


class CatalogueTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()

    def test_landsat_keeps_distinct_products_and_collapses_days(self):
        self.client.json.return_value = usgs("b", "a", "a")
        result = landsat(self.client, *POINT)
        self.assertEqual([r["id"] for r in result["items"]], ["a", "b"])
        self.assertEqual(result["mission_days"], {"landsat": ["2025-04-01"], "sentinel-2": []})

    def test_hls_component_dates_belong_to_their_source_missions(self):
        rows = [granule("S30", "T31UCU"), granule("S30", "T31UCT"), granule("L30", "T31UCT")]
        self.client.json.return_value = {"feed": {"entry": rows}}
        result = hls(self.client, *POINT)
        self.assertEqual(len(result["items"]), 3)
        self.assertEqual(result["mission_days"],
                         {"landsat": ["2025-04-14"], "sentinel-2": ["2025-04-14"]})
        query = parse_qs(urlsplit(self.client.json.call_args.args[0]).query)
        self.assertEqual(query["short_name[]"], ["HLSL30", "HLSS30"])
        self.assertEqual(query["temporal"], ["2025-04-01T00:00:00Z,2025-04-14T23:59:59Z"])

    def test_partial_responses_are_not_empty_catalogues(self):
        self.client.json.return_value = dict(usgs(), numberMatched=3)
        with self.assertRaises(ValueError):
            landsat(self.client, *POINT)
        self.client.json.return_value = {"feed": {"entry": [granule("S30", "T31UCU")] * 100}}
        with self.assertRaises(ValueError):
            hls(self.client, *POINT)

    def test_conflicting_identifiers_wrong_dates_and_unexpected_products(self):
        data = usgs("a", "a")
        data["features"][0]["properties"]["datetime"] = "2025-04-02T11:00:00Z"
        self.client.json.return_value = data
        with self.assertRaises(ValueError):
            landsat(self.client, *POINT)
        for bad in (granule("X30", "T31UCU"),
                    dict(granule("S30", "T31UCU"), time_start="2025-04-15T00:00:00Z")):
            self.client.json.return_value = {"feed": {"entry": [bad]}}
            with self.assertRaises(ValueError):
                hls(self.client, *POINT)

    def test_oversized_interval_makes_no_request(self):
        for source in (landsat, hls):
            with self.assertRaises(ValueError):
                source(self.client, *POINT[:3], date(2025, 4, 15))
        self.client.json.assert_not_called()
