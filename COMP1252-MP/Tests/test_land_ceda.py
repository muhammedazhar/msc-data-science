"""Exercise the CEDA catalogue and archive boundary without network access."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
from land_sources.ceda import lookup, urls


REQUEST = "S1A_IW_GRDH_1SDV_20250414T174200_20250414T174225_058756_074755_BE8A"
VARIANT = REQUEST[:-4] + "36BD"
PREFIX = ("https://dap.ceda.ac.uk/neodc/sentinel_ard/data/sentinel_1/2025/04/14/"
          "S1A_20250414_59_asc_174200_174225_VVVH_G0_GB_OSGB_RTCK_SpkRL")


def lineage(name):
    return f"<metadata><lineage>ESA file name: {name}</lineage></metadata>".encode()


class CedaTests(unittest.TestCase):
    def setUp(self):
        self.props = {
            "datetime": "2025-04-14T17:42:00Z", "created": "2025-04-25T10:29:53Z",
            "platform": "sentinel-1a", "sat:relative_orbit": "59", "sat:absolute_orbit": "058756",
            "sat:orbit_state": "asc", "sar:polarization": ["VV", "VH"],
            "proj:code": "EPSG:27700", "proj:shape": [23000, 30000],
            "proj:transform": [10, 0, 470000, 0, -10, 460000, 0, 0, 1],
        }
        self.assets = {"data": {"href": PREFIX + ".tif"}, "metadata": {"href": PREFIX + "_meta.xml"}}
        item = dict(collection="sentinel1_ard", properties=self.props, assets=self.assets)
        self.client = Mock()
        self.client.json.return_value = dict(type="FeatureCollection", features=[item],
                                             numberMatched=1, numberReturned=1, links=[])
        self.client.get.return_value = lineage(VARIANT)

    def test_catalogue_and_direct_paths_confirm_the_variant(self):
        tif, meta = urls(REQUEST, 59, "ascending")
        result = lookup(self.client, REQUEST)
        self.assertEqual((tif, meta), (PREFIX + ".tif", PREFIX + "_meta.xml"))
        self.assertEqual(result["product"], VARIANT)
        self.assertEqual(result["url"], tif)
        self.assertEqual(result["metadata_url"], meta)
        self.assertEqual(result["created"], self.props["created"])
        self.assertIsNone(result["published"])
        self.client.get.assert_called_once_with(meta)

    def test_empty_and_truncated_pages_are_distinct(self):
        page = self.client.json.return_value
        page.update(features=[], numberReturned=0)
        with self.assertRaises(ValueError):
            lookup(self.client, REQUEST)
        page.update(numberMatched=0)
        self.assertIsNone(lookup(self.client, REQUEST)["url"])
        self.client.get.assert_not_called()

    def test_reject_other_datatake_or_orbit_and_missing_lineage(self):
        for data in (lineage(VARIANT.replace("074755", "074756")),
                     lineage(VARIANT.replace("058756", "058757")), b"<metadata/>", b"invalid"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.client.get.return_value = data
                lookup(self.client, REQUEST)

    def test_do_not_follow_unexpected_locations_or_mislabelled_grids(self):
        for key, value in (("proj:code", "EPSG:4326"), ("sat:absolute_orbit", "058757"),
                           ("created", "2025-04-13T00:00:00Z"), ("sar:polarization", ["VV"])):
            old = self.props[key]
            self.props[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                lookup(self.client, REQUEST)
            self.props[key] = old
        self.assets["metadata"]["href"] = PREFIX + "_other.xml"
        with self.assertRaises(ValueError):
            lookup(self.client, REQUEST)
        self.client.get.assert_not_called()

    def test_invalid_product_rejected_before_search(self):
        for bad in (REQUEST + ".SAFE", REQUEST.replace("174225", "174159"), "bad"):
            with self.subTest(product=bad), self.assertRaises(ValueError):
                lookup(self.client, bad)
        self.client.json.assert_not_called()
