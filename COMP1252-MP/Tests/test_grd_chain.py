"""Contract tests for direct product discovery, timing, processing and failover."""
from datetime import date
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
from field_quality import utc
from land_sources import cdse, grd, radar_chain
from land_sources.pipeline import Acquisition
from land_sources.cache import IntegrityError

START = date(2025, 4, 1)
END = date(2025, 4, 14)
CUT = utc("2025-04-14T23:59:59Z")
PRODUCT = "S1A_IW_GRDH_1SDV_20250402T174201_20250402T174226_058581_074022_2022"


def item(name):
    return {"Name": name, "Online": True, "PublicationDate": "2025-04-02T18:41:00Z",
            "ContentDate": {"Start": "2025-04-02T17:42:01.100Z", "End": "2025-04-02T17:42:26.100Z"},
            "Attributes": [{"Name": k, "Value": v} for k, v in
                           [("orbitDirection", "ASCENDING"), ("orbitNumber", 58581), ("relativeOrbitNumber", 59)]]}


def fake(day, chain):
    return dict(id=chain + str(day), pass_id=str(day), sensed=f"2025-04-{day:02}T17:42:26Z",
                platform="sentinel-1a", orbit=59, direction="ascending")


class CatalogueTests(unittest.TestCase):
    def discover(self, *items, count=None):
        client = Mock()
        client.json.return_value = {"@odata.count": len(items) if count is None else count,
                                    "value": list(items)}
        return cdse.discover_grd(client, 0.3, 52.6, START, END)

    def test_uses_standard_package_for_direct_aws_addresses(self):
        scene, = self.discover(item(PRODUCT + ".SAFE"), item(PRODUCT[:-4] + "0011_COG.SAFE"))
        self.assertEqual(scene["id"], PRODUCT)
        self.assertEqual(scene["pass_id"], "sentinel-1a-58581")
        self.assertEqual(scene["published"], "2025-04-02T18:41:00Z")
        paths = grd.files(scene["id"], "vh")
        self.assertEqual(len(set(paths)), 4)
        self.assertTrue(all("/GRD/2025/4/2/IW/DV/" + PRODUCT + "/" in url for url in paths))

    def test_reject_ambiguous_incomplete_or_wrong_orbit(self):
        normal = item(PRODUCT + ".SAFE")
        invalid = item(PRODUCT + ".SAFE")
        invalid["Attributes"][1]["Value"] = 123
        for rows, count in [([normal, normal], 2), ([invalid], 1), ([normal], 2),
                            ([dict(normal, PublicationDate=None)], 1)]:
            with self.assertRaises(ValueError):
                self.discover(*rows, count=count)

    def test_file_times_require_every_dependency(self):
        client = Mock(receipts={k: {"request": {"url": k}, "modified": f"2025-04-02T{h}:00:00Z"}
                                for k, h in [("vv", 18), ("xml", 19)]})
        self.assertEqual(grd.version(client, ["xml", "vv"]), utc("2025-04-02T19:00:00Z"))
        with self.assertRaises(ValueError):
            grd.version(client, ["vv", "vh"])

    def test_bilinear_sampling_order(self):
        rows, cols, weights = grd.neighbours(np.array([2.25]), np.array([3.75]))
        self.assertEqual(rows.tolist(), [2, 2, 3, 3])
        self.assertEqual(cols.tolist(), [3, 4, 3, 4])
        self.assertAlmostEqual(float((weights[:, 0] * [1, 2, 3, 4]).sum()), 2.25)


class ChainTests(unittest.TestCase):
    def run_chain(self, availability):
        acquisition = Acquisition(None, ["radar"], direct_radar=True)
        case = dict(id="EA1", probe=(0.3, 52.6))
        checked = dict(state="open", quality=dict(shape_ok=True, comparable=False), action="review")

        def extract(client, case, scene, source):
            state = availability[source]
            if isinstance(state, Exception):
                raise state
            return dict(received=state, modified=[state] * 2, values={"present": True})

        searches = {source: Mock(return_value=[fake(2, source), fake(14, source)])
                    for source in radar_chain.ORDER}
        with patch.dict(radar_chain.SEARCH, searches), patch.object(radar_chain, "sample", extract):
            report = acquisition.assess(case, checked, START, END, CUT)
        return report, acquisition, searches

    def test_primary_avoids_extra_network_requests(self):
        row, acq, searches = self.run_chain(dict(grd="2025-04-14T21:00:00Z"))
        self.assertEqual(row["radar_source"], "grd")
        self.assertFalse(acq.errors)
        searches["rtc"].assert_not_called()
        searches["uk_direct"].assert_not_called()

    def test_uk_fallback_after_outage_and_late_microsoft(self):
        row, acq, _ = self.run_chain(dict(grd=OSError("unavailable"), rtc="2025-04-15T00:00:00Z",
                                          uk_direct="2025-04-14T23:59:59Z"))
        self.assertEqual(row["radar_pair"], ["uk_direct2", "uk_direct14"])
        self.assertTrue(acq.radar_issues)
        self.assertFalse(acq.errors)

    def test_microsoft_fallback_for_invalid_primary(self):
        row, _, searches = self.run_chain(dict(grd=ValueError("bad field"), rtc="2025-04-14T19:00:00Z"))
        self.assertEqual(row["radar_source"], "rtc")
        searches["uk_direct"].assert_not_called()

    def test_all_routes_missing(self):
        row, acq, _ = self.run_chain({source: OSError() for source in radar_chain.ORDER})
        self.assertEqual(row["assisted"], "review")
        self.assertTrue(acq.errors)

    def test_never_join_incomplete_pairs_or_silence_cache_corruption(self):
        with self.assertRaises(IntegrityError):
            self.run_chain(dict(grd=IntegrityError()))
        options = {key: dict(radar_pair=[], earliest_pair_time=None) for key in radar_chain.ORDER}
        self.assertIsNone(radar_chain.choose(options)[0])


class DecisionBoundaryTests(unittest.TestCase):
    def test_delivery_extension_does_not_extend_sensing(self):
        from acquire_land import for_deadline
        original = {"cases": [{"scenes": [{"sensed": "2025-04-14T18:00:00Z"},
                                          {"sensed": "2025-04-15T05:00:00Z"}]}]}
        updated = for_deadline(original, CUT, utc("2025-04-15T07:00:00Z"))
        self.assertEqual(len(original["cases"][0]["scenes"]), 2)
        self.assertEqual(updated["as_of"], "2025-04-15T07:00:00Z")
        self.assertEqual(updated["cases"][0]["scenes"], [{"sensed": "2025-04-14T18:00:00Z"}])

    def test_no_overnight_radar_pass_and_no_mixed_pairs(self):
        acquisition = Acquisition(None, ["radar"], direct_radar=True)
        case = dict(id="EA1", probe=(0.3, 52.6))
        checked = dict(state="open", quality=dict(shape_ok=True, comparable=False), action="review")
        searches = {"grd": Mock(return_value=[fake(2, "grd"), fake(15, "grd")]),
                    "rtc": Mock(return_value=[fake(14, "rtc")]),
                    "uk_direct": Mock(return_value=[fake(2, "uk")])}
        with patch.dict(radar_chain.SEARCH, searches), patch.object(radar_chain, "sample") as extract:
            row = acquisition.assess(case, checked, START, END, utc("2025-04-15T19:00:00Z"), cutoff=CUT)
        self.assertEqual(row["assisted"], "review")
        self.assertFalse(row["radar_pair"])
        extract.assert_not_called()

    def test_earth_search_next_link_when_all_records_already_returned(self):
        client = Mock()
        props = {"s1:product_identifier": PRODUCT, "start_datetime": "2025-04-02T17:42:01Z",
                 "end_datetime": "2025-04-02T17:42:26Z", "created": "2025-04-02T19:00:00Z",
                 "sat:absolute_orbit": 58581, "sat:relative_orbit": 59, "sat:orbit_state": "ascending"}
        feature = {"properties": props, "id": PRODUCT[:-5], "collection": "sentinel-1-grd"}
        result = dict(features=[feature], numberMatched=1, numberReturned=1, links=[dict(rel="next")])
        client.json.return_value = result
        row, = radar_chain.uk_inventory(client, 0.3, 52.6, START, END)
        self.assertEqual(row["product"], PRODUCT)
        result["numberMatched"] = 2
        with self.assertRaises(ValueError):
            radar_chain.uk_inventory(client, 0.3, 52.6, START, END)

    def test_one_noise_floor_failure_excludes_the_whole_measurement(self):
        scene = dict(id=PRODUCT, published="2025-04-02T18:00:00Z", direction="ascending",
                     end="2025-04-02T17:42:26Z")
        target = np.zeros(72)
        corrected = np.ones(288)
        corrected[0] = -0.001
        with (patch.object(grd, "centres", return_value=(target, target)),
              patch.object(grd, "heights", return_value=(target, ["dem", "geoid"])),
              patch.object(grd, "version", return_value=utc("2025-04-02T19:00:00Z")),
              patch.object(grd, "field_coordinates", return_value=(target, target, (100, 100), 0.1)),
              patch.object(grd, "read_dn"), patch.object(grd, "calibrate", side_effect=[np.ones(288), corrected])):
            sample = grd.process(Mock(), {}, scene)
        self.assertIsNone(sample["values"])
        self.assertEqual(sample["nonpositive"], {"target/vh": 1})
        self.assertEqual(sample["received"], "2025-04-02T19:05:00Z")
