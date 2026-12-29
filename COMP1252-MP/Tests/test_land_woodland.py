"""Check point counts without querying the live Forestry Commission service."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
from land_sources.woodland import woodland


class WoodlandTests(unittest.TestCase):
    def test_requests_only_count_at_one_british_grid_point(self):
        client = Mock()
        client.get.return_value = b'{"count": 2}'
        self.assertEqual(woodland(client, 0.3, 52.6), {"year": 2025, "matches": 2})
        client.get.assert_called_once()
        url = urlsplit(client.get.call_args.args[0])
        self.assertEqual(url.hostname, "services2.arcgis.com")
        self.assertIn("National_Forest_Inventory_GB_2025/FeatureServer/0/query", url.path)
        query = parse_qs(url.query)
        self.assertEqual(query["returnCountOnly"], ["true"])
        self.assertEqual(query["returnGeometry"], ["false"])
        self.assertEqual(query["geometryType"], ["esriGeometryPoint"])
        self.assertEqual(query["spatialRel"], ["esriSpatialRelIntersects"])
        self.assertEqual(query["inSR"], ["27700"])
        x, y = map(float, query["geometry"][0].split(","))
        self.assertAlmostEqual(x, 555867, delta=10)
        self.assertAlmostEqual(y, 302729, delta=10)

    def test_zero_count_is_distinct_from_unknown(self):
        client = Mock()
        client.get.return_value = b'{"count":0}'
        self.assertEqual(woodland(client, 0.3, 52.6)["matches"], 0)
        for body in (b'{"error": {}}', b'{"count":true}', b'{"count":-1}', b'{"count":"0"}',
                     b'{"count":0,"features":[]}', b'[]', b'bad syntax', b' ' * 1025):
            with self.subTest(body=body), self.assertRaises(ValueError):
                client.get.return_value = body
                woodland(client, 0.3, 52.6)

    def test_outside_grid_never_requests(self):
        client = Mock()
        with self.assertRaises(ValueError):
            woodland(client, -70, 0)
        client.get.assert_not_called()
