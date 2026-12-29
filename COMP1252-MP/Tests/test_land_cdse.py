"""Synthetic CDSE catalogue responses. No network access."""
from datetime import date
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
from land_sources.cdse import publication, rtc_count


STEM = "S1A_IW_GRDH_1SDV_20250401T120001_20250401T120026_000001_AB1234_"
PRODUCT = STEM + "ABCD"
DAY = date(2025, 4, 1)


def record(package="ABCD_COG", published="2025-04-01T13:06:00Z"):
    return dict(Name=STEM + package + ".SAFE", Online=True,
                ContentDate=dict(Start="2025-04-01T12:00:01.504Z", End="2025-04-01T12:00:26.503Z"),
                PublicationDate=published, OriginDate="2025-04-01T12:35:00Z",
                ModificationDate="2025-05-01T11:11:11Z")


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()

    def read(self, *items):
        self.client.json.return_value = {"value": list(items), "@odata.count": len(items)}
        return publication(self.client, PRODUCT)

    def test_exact_cog_id_keeps_earlier_alternative_separate(self):
        earlier = record("1234", "2025-04-01T13:02:00Z")
        result = self.read(record("4321"), earlier, record())
        self.assertEqual(result["product"], PRODUCT)
        self.assertEqual(result["name"], PRODUCT + "_COG.SAFE")
        self.assertEqual(result["field"], "PublicationDate")
        self.assertEqual(result["published"], "2025-04-01T13:06:00Z")
        self.assertEqual(result["alternate"]["product"], STEM + "1234")
        self.assertEqual(result["alternate"]["published"], earlier["PublicationDate"])

    def test_missing_product_or_date_never_uses_other_times(self):
        self.assertIsNone(self.read()["published"])
        self.assertIsNone(self.read(record("1234"))["published"])
        self.assertIsNone(self.read(record(published=None), record("1234"))["published"])

    def test_duplicate_or_unrelated_identity_rejected(self):
        with self.assertRaises(ValueError):
            self.read(record(), record("ABCD"))
        with self.assertRaises(ValueError):
            self.read(dict(record(), Name=PRODUCT.replace("S1A", "S1C") + ".SAFE"))
        wrong = record()
        wrong["ContentDate"]["Start"] = "2025-04-01T12:00:00Z"
        with self.assertRaises(ValueError):
            self.read(wrong)

    def test_reject_incomplete_or_impossible_dates(self):
        for stamp in ("2025-04-01T12:00:25Z", "2025-04-01T12:01:00", ""):
            with self.assertRaises(ValueError):
                self.read(record(published=stamp))
        self.client.json.return_value = {"value": [record()], "@odata.count": 2}
        with self.assertRaises(ValueError):
            publication(self.client, PRODUCT)

    def test_invalid_product_rejected_before_request(self):
        with self.assertRaises(ValueError):
            publication(self.client, PRODUCT + ".SAFE")
        self.client.json.assert_not_called()

    def test_rtc_coverage_count_and_worldwide_control(self):
        self.client.json.return_value = {"value": [], "@odata.count": 0}
        self.assertEqual(rtc_count(self.client, DAY, date(2025, 4, 14)), 0)
        query = unquote(self.client.json.call_args.args[0])
        self.assertIn("SENTINEL-1-RTC", query)
        self.assertIn("Intersects", query)
        self.assertIn("lt 2025-04-15T00:00:00", query)
        self.client.json.return_value = {"value": [{}, {}], "@odata.count": 10}
        self.assertEqual(rtc_count(self.client, DAY, DAY, worldwide=True), 10)
        self.assertNotIn("Intersects", self.client.json.call_args.args[0])
        with self.assertRaises(ValueError):
            rtc_count(self.client, DAY, date(2025, 4, 15))
