"""Delivery clocks and matched routes on fictional timestamps and samples."""
from datetime import date
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
from field_quality import utc
from land_sources.ceda import direct, urls
from land_sources.delivery import aws_grd, compare_routes, morning, source_id, timed_headers
from land_sources.windows import uk_radar

START = date(2025, 4, 1)
BEFORE = utc("2025-04-14T23:59:59Z")
AFTER = utc("2025-04-15T07:00:00Z")
FIRST = "2025-04-02T19:00:00Z"
ARRIVED = "2025-04-15T05:00:00Z"
LATE = "2025-04-16T06:00:00Z"


def example(day, rtc_ready, uk_ready):
    product = f"S1A_IW_GRDH_1SDV_202504{day:02}T174200_202504{day:02}T174225_058756_074755_ABCD"
    sample = dict(id=str(day), pass_id=str(day), platform="sentinel-1a", orbit=59, direction="ascending",
                  sensed=f"2025-04-{day:02}T17:42:00Z", values={"target": {}, "reference": {}},
                  modified=[rtc_ready, rtc_ready], received=None,
                  vv=f"https://example/{product}/measurement/vv", vh=f"https://example/{product}/measurement/vh")
    image, xml = urls(product, 59, "ascending")
    sources = dict(aws=dict(product=product, indexed=uk_ready, orbit=59, direction="ascending"),
                   uk=dict(url=image, metadata_url=xml, xml_modified=uk_ready, created=LATE,
                           orbit=59, direction="ascending", product=product, transfer=dict(modified=uk_ready)))
    return sample, dict(values=sample["values"], modified=uk_ready), sources


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.case = dict(id="EA1", action="review", state="open", quality=dict(shape_ok=True, comparable=False))

    def run_pair(self, first, last, deadline=AFTER):
        samples, uk, sources = {}, {}, {}
        for sample, measurement, data in (first, last):
            key = "EA1/" + sample["id"]
            samples[key] = sample
            uk[key] = measurement
            sources[source_id(sample)] = data
        return compare_routes(self.case, samples, uk, sources, START, BEFORE, deadline)

    def test_next_morning_uses_london_calendar(self):
        self.assertEqual(morning(BEFORE), AFTER)
        self.assertEqual(morning(utc("2025-12-31T23:59:59Z")), utc("2026-01-01T08:00:00Z"))
        self.assertEqual(morning(utc("2025-03-29T23:59:59Z")), utc("2025-03-30T07:00:00Z"))

    def test_one_chain_only(self):
        result = self.run_pair(example(2, FIRST, LATE), example(14, LATE, ARRIVED))
        self.assertIsNone(result["selected"])

    def test_prerequisite_for_direct_lookup(self):
        a, b = example(2, FIRST, FIRST), example(14, LATE, ARRIVED)
        self.assertIsNone(self.run_pair(a, b, BEFORE)["selected"])
        self.assertEqual(self.run_pair(a, b)["selected"], "uk_direct")
        b[2]["aws"]["indexed"] = LATE
        self.assertIsNone(self.run_pair(a, b)["selected"])
        b[2]["uk"]["created"] = ARRIVED
        self.assertIsNone(self.run_pair(a, b)["selected"])
        a[2]["uk"]["created"] = FIRST
        self.assertEqual(self.run_pair(a, b)["selected"], "uk_index")
        b[2]["uk"]["xml_modified"] = None
        self.assertIsNone(self.run_pair(a, b)["selected"])

    def test_exact_deadline_and_route_preference(self):
        a, b = example(2, FIRST, FIRST), example(14, "2025-04-15T07:00:00Z", ARRIVED)
        self.assertEqual(self.run_pair(a, b)["selected"], "rtc")
        b[0]["modified"][1] = "2025-04-15T07:00:01Z"
        self.assertEqual(self.run_pair(a, b)["selected"], "uk_direct")

    def test_same_pass_and_new_acquisition_excluded(self):
        a, b = example(2, FIRST, FIRST), example(14, ARRIVED, ARRIVED)
        b[0]["pass_id"] = "2"
        self.assertIsNone(self.run_pair(a, b)["selected"])
        b[0].update(pass_id="15", sensed="2025-04-15T01:00:00Z")
        self.assertIsNone(self.run_pair(a, b)["selected"])

    def test_bad_identity_or_version_stops_comparison(self):
        a, b = example(2, FIRST, FIRST), example(14, LATE, ARRIVED)
        b[1]["modified"] = LATE
        with self.assertRaises(ValueError):
            self.run_pair(a, b)
        b[0]["vh"] = a[0]["vh"]
        with self.assertRaises(ValueError):
            source_id(b[0])

    def test_unrelated_grd_rejected(self):
        client = Mock()
        product = source_id(example(2, FIRST, FIRST)[0])
        client.json.return_value = dict(collection="sentinel-1-grd", id=product[:-5],
                                        properties={"s1:product_identifier":source_id(example(14, LATE, ARRIVED)[0])})
        with self.assertRaises(ValueError):
            aws_grd(client, product)

    def test_direct_route_does_not_require_stac(self):
        client = Mock()
        aws = example(2, FIRST, FIRST)[2]["aws"]
        client.get.return_value = f'<meta>ESA file name: {aws["product"]}</meta>'.encode()
        self.assertEqual(direct(client, aws)["product"], aws["product"])
        client.json.assert_not_called()
        client.get.assert_called_once()

    def test_timing_needs_real_receipts_and_tiff_headers(self):
        client = Mock()
        receipt = dict(modified=ARRIVED, fetched=LATE, length=65536)
        client.range.return_value = (b"II*\x00", receipt)
        with self.assertRaises(ValueError):
            timed_headers(client, ["a"])
        receipt["seconds"] = .25
        result = timed_headers(client, ["a", "b"])
        self.assertEqual((result["seconds"], result["bytes"]), (.5, 131072))
        client.range.return_value = (b"html", receipt)
        with self.assertRaises(ValueError):
            timed_headers(client, ["a"])

    def test_stack_preserves_negative_db_and_band_order(self):
        block = np.array([[-8.] * 36, [-13.] * 36])
        grid = (27700, (), (256, 256), (10, 0, 10, 0, -10, 200))
        with patch("land_sources.windows._regions", return_value=([block, block], grid, FIRST)):
            result = uk_radar(None, {}, "sample")
        self.assertEqual(result["values"]["target"], {"vv":-8., "vh":-13., "pixels":36})
