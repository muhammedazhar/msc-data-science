"""Offline checks for Sentinel-1 discovery using fictional assets."""
from datetime import date
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
from land_sources.radar import HOST, radar


def item(identifier="test", day=2):
    properties = {
        "datetime": f"2025-04-{day:02d}T10:00:00Z",
        "platform": "SENTINEL-1A", "sar:instrument_mode": "IW",
        "sat:orbit_state": "ascending", "sat:relative_orbit": 59,
        "sat:absolute_orbit": 123, "sar:polarizations": ["VV", "VH"],
        "proj:epsg": 32631, "proj:shape": [512, 512],
        "proj:transform": [10, 0, 244610, 0, -10, 5974320, 0, 0, 1],
        "s1:product_timeliness": "NRT-3h",
    }
    assets = {}
    for pol in ("vv", "vh"):
        assets[pol] = {
            "href": f"https://{HOST}/sentinel1-grd-rtc/GRD/{identifier}/measurement/iw-{pol}.rtc.tiff",
            "raster:bands": [{"nodata": -32768, "data_type": "float32", "spatial_resolution": 10}],
        }
    return dict(id=identifier, collection="sentinel-1-rtc", properties=properties, assets=assets)


class RadarTests(unittest.TestCase):
    def discover(self, *items, links=()):
        client = Mock()
        client.json.return_value = dict(type="FeatureCollection", features=list(items), links=links)
        result = radar(client, 0.3, 52.6, date(2025, 4, 1), date(2025, 4, 14))
        self.assertIn("2025-04-01T00:00:00Z/2025-04-14T23:59:59Z", client.json.call_args.args[0])
        return result

    def test_discovery_retains_slices_and_unknown_availability(self):
        first, second = self.discover(item("b"), item("a"), item("a"))
        self.assertEqual([first["id"], second["id"]], ["a", "b"])
        self.assertEqual(first["pass_id"], second["pass_id"])
        self.assertIsNone(first["received"])
        self.assertEqual(first["orbit"], 59)
        self.assertEqual(first["unit"], "gamma0")

    def test_known_publication_date_retained_even_when_late(self):
        scene = item()
        scene["properties"]["created"] = "2025-04-16T00:00:00+01:00"
        self.assertEqual(self.discover(scene)[0]["received"], "2025-04-15T23:00:00Z")
        for invalid in ("2025-04-01T10:00:00Z", "2025-04-04T00:00:00"):
            scene["properties"]["created"] = invalid
            with self.assertRaises(ValueError):
                self.discover(scene)

    def test_reject_partial_catalogues_conflicts_and_wrong_dates(self):
        with self.assertRaises(ValueError):
            self.discover(item(), links=[{"rel": "next"}])
        with self.assertRaises(ValueError):
            self.discover(item(), item(day=3))
        with self.assertRaises(ValueError):
            self.discover(item(day=15))

    def test_no_matches_and_other_polarisations(self):
        self.assertEqual(self.discover(), [])
        scene = item()
        scene["properties"]["sar:polarizations"] = ["HH", "HV"]
        self.assertEqual(self.discover(scene), [])

    def test_refuse_unexpected_urls_and_bands(self):
        for change in ("?temporary=example", "/other"):
            scene = item()
            scene["assets"]["vv"]["href"] += change
            with self.assertRaises(ValueError):
                self.discover(scene)
        scene = item()
        scene["assets"]["vh"]["raster:bands"][0]["nodata"] = 0
        with self.assertRaises(ValueError):
            self.discover(scene)
