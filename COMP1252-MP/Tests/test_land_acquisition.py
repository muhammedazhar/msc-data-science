"""Synthetic transport and decision tests. No network, farm records or production runs."""
from datetime import date
from io import BytesIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
from acquire_land import field_sheet
from field_quality import utc
from land_sources.cache import Cache, IntegrityError, LIMIT
from land_sources.optical import bands, scenes
from land_sources.review import available, radar_pairs, review
from land_sources.windows import measure


START = date(2025, 4, 1)
END = utc("2025-04-14T23:59:59Z")
URL = "https://environment.data.gov.uk/example"


def observation(day, **overrides):
    at = f"2025-04-{day:02}T10:00:00Z"
    row = dict(id=str(day), sensed=at, pass_id=f"A{day}", orbit=42, direction="ascending",
               platform="A", received=None, modified=[at, at], values={"target": {}, "reference": {}})
    return {**row, **overrides}


def response(data, status=200, **headers):
    request = MagicMock()
    reply = request.__enter__.return_value
    reply.raw = BytesIO(data)
    reply.status_code = status
    reply.headers = headers
    return request


class CacheTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.client = Cache(self.root, True)
        self.client.session = MagicMock()

    def test_immutable_hit_replay_and_tamper(self):
        self.client.session.get.return_value = response(b'{"x":1}')
        self.assertEqual(self.client.json(URL), {"x": 1})
        self.assertEqual(self.client.json(URL), {"x": 1})
        self.client.session.get.assert_called_once()
        offline = Cache(self.root)
        self.assertEqual(offline.json(URL), {"x": 1})
        self.assertEqual(offline.calls, 0)
        next(self.root.glob("*/body")).write_bytes(b'{"x":2}')
        with self.assertRaises(IntegrityError):
            offline.json(URL)

    def test_offline_missing_and_restricted_hosts(self):
        cache = Cache(self.root)
        with self.assertRaises(FileNotFoundError):
            cache.get(URL)
        with self.assertRaises(ValueError):
            cache.get("https://other.example/a")
        with self.assertRaises(ValueError):
            cache.range(URL, 0, LIMIT)
        self.assertEqual(cache.calls, 0)

    def test_mixed_versions_stop_replay(self):
        self.client.session.get.side_effect = [
            response(b"ab", 206, **{"Content-Range": "bytes 0-1/4", "ETag": "first"}),
            response(b"cd", 206, **{"Content-Range": "bytes 2-3/4", "ETag": "second"})]
        self.client.range(URL, 0, 1)
        with self.assertRaises(IntegrityError):
            self.client.range(URL, 2, 3)

    def test_ignored_range_truncation_and_denial_never_become_files(self):
        for item in [response(b"abcd"), response(b"", 403),
                     response(b"cd", 206, **{"Content-Range": "bytes 2-3/4", "ETag": "x"}),
                     response(b"a", 206, **{"Content-Range": "bytes 0-1/4", "ETag": "x"})]:
            self.client.session.get.return_value = item
            with self.assertRaises(OSError):
                self.client.range(URL, 0, 1)
        self.assertFalse(list(self.root.iterdir()))

    def test_transient_failure_retries_once(self):
        self.client.session.get.side_effect = [response(b"", 503), response(b"ok")]
        with patch("land_sources.cache.time.sleep"):
            self.assertEqual(self.client.get(URL), b"ok")
        self.assertEqual(self.client.calls, 2)


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.case = dict(quality={"shape_ok": True, "comparable": False},
                         state="open", action="review")

    def result(self, *rows):
        return review(self.case, rows, [], START, END)

    def test_radar_is_separate_and_order_independent(self):
        a, b = observation(1), observation(13)
        result = self.result(b, a)
        self.assertEqual(result, self.result(a, b, b))
        self.assertEqual(result["assisted"], "review_radar")
        self.assertEqual(result["radar_pair"], ["1", "13"])
        self.assertFalse(result["optical_eligible"])
        self.assertTrue(result["radar_after_delay"])

    def test_time_limits_and_latency(self):
        self.assertTrue(available(observation(14), END))
        self.assertFalse(available(observation(14), END, 1))
        self.assertFalse(available(observation(14, modified=[None, None]), END))
        self.assertFalse(available(observation(14, received="2025-04-15T00:00:00Z"), END))
        self.assertFalse(available(observation(14, modified=["2025-04-13T00:00:00Z"] * 2), END))
        self.assertFalse(self.result(observation(1), observation(7))["radar_pair"])
        self.assertFalse(radar_pairs([observation(1), observation(13)], date(2025, 4, 2), END))

    def test_late_missing_and_incompatible_observations(self):
        for other in [observation(1, id="slice"), observation(13, pass_id="A1"),
                      observation(13, orbit=81), observation(13, platform="C"),
                      observation(13, direction="descending"), observation(13, values=None),
                      observation(13, modified=["2025-04-16T00:00:00Z"] * 2), observation(15)]:
            self.assertEqual(self.result(observation(1), other)["assisted"], "review")

    def test_no_change_to_protected_actions_or_unsupported_geometry(self):
        for action in ["withdraw", "hold", "keep", "check_gap"]:
            self.case.update(action=action)
            self.assertEqual(self.result(observation(1), observation(13))["assisted"], action)
        self.case.update(state="disputed")
        self.assertFalse(self.result(observation(1), observation(13))["radar_pair"])
        self.case.update(state="open", quality={"shape_ok": False, "comparable": False})
        self.assertFalse(self.result(observation(1), observation(13))["radar_pair"])

    def test_early_or_missing_optical_bands_cannot_complete_a_series(self):
        days = [1, 5, 13]
        history = [dict(date=observation(i)["sensed"][:10], pass_id=f"A{i}",
                        clear=True, reference_clear=True) for i in days]
        self.case.update(action="compare")
        self.case["quality"].update(comparable=True, history=history,
                                    comparison_dates=[h["date"] for h in history])
        series = [observation(i) for i in days]
        self.assertEqual(review(self.case, [], series, START, END)["optical_series"], ["1", "5", "13"])
        series[-1]["modified"] = ["2025-04-15T00:00:00Z"] * 2
        self.assertFalse(review(self.case, [], series, START, END)["optical_series"])

    def test_optical_band_math_and_alignment(self):
        case = {"nir": "x", "red": "y"}
        block = np.arange(36) + 1000
        with patch("land_sources.windows.read_band") as read:
            a = ([block * 2, block], (32631,), "2025-04-10T00:00:00Z")
            b = ([block, block], (32631,), a[2])
            read.side_effect = [a, b]
            result = measure(None, {}, case, "optical")
            self.assertAlmostEqual(result["values"]["target"]["dvi"], 0.10175)
            self.assertEqual(result["values"]["reference"]["dvi"], 0)
            read.side_effect = [a, (b[0], (32630,), b[2])]
            with self.assertRaises(ValueError):
                measure(None, {}, case, "optical")

    def test_reject_wrong_day_and_unsupported_optical_regions(self):
        self.assertTrue(bands("S2B_31UCU_20250402_0_L2A.tif")["red"].endswith("/B04.tif"))
        q = dict(comparable=True, target_pixels=9, reference_pixels=9, comparison_dates=["2025-04-01"],
                 history=[dict(pass_id="A1", date="2025-04-01", clear=True, reference_clear=True)])
        row = observation(1, path="S2B_31UCU_20250402_0_L2A.tif", received="2025-04-02T00:00:00Z")
        with self.assertRaises(ValueError):
            scenes([row], q, END)
        with self.assertRaises(ValueError):
            scenes([], dict(q, target_pixels=8), END)

    def test_input_window_and_probe_validation(self):
        row = dict(probe=[0.3, 52.6], scenes=[observation(1)])
        self.assertNotIn("probe", field_sheet({"cases": [row]}, START)["cases"][0])
        with self.assertRaises(ValueError):
            field_sheet({"cases": [row]}, date(2025, 4, 2))
        with self.assertRaises(ValueError):
            field_sheet({"cases": [dict(row, probe=[80, 30])]}, START)

    def test_late_pair_is_a_diagnostic_only(self):
        from land_sources.report import summarise

        later = observation(13, modified=["2025-04-15T02:00:00Z", "2025-04-15T03:00:00Z"])
        record = dict(self.result(observation(1), later), box="A", deadline="2025-04-14")
        self.assertEqual(record["earliest_pair_time"], "2025-04-15T03:00:00Z")
        self.assertEqual(summarise([record])["decisions_changed"], 0)
        self.assertEqual(summarise([record])["radar_late_only"], 1)
        with self.assertRaises(ValueError):
            summarise([record, record])

    def test_discovery_selects_one_grid_and_skips_late_assets(self):
        from land_sources.optical import discover

        def item(tile, day, created):
            key = f"S2A_{tile}_202504{day:02}_0_L2A"
            return dict(id=key, collection="sentinel-2-l2a", assets={"scl": {"href": bands(key)["scl"]}},
                        properties={"proj:epsg": 32600+int(tile[:2]), "s2:datatake_id": f"P{day}_N05",
                                    "datetime": observation(day)["sensed"], "created": observation(created)["sensed"]})

        rows = [item("30UYD", 1, 1), item("31UCU", 1, 1), item("31UCU", 13, 15)]
        client = MagicMock()
        client.json.return_value = dict(type="FeatureCollection", features=rows,
                                        numberMatched=3, numberReturned=3)
        client.get.return_value = b"example"
        with TemporaryDirectory() as temp:
            chosen = discover(client, (0.3, 52.6), START, "2025-04-14T23:59:59Z", Path(temp))
            self.assertEqual([r["pass_id"] for r in chosen], ["P1", "P13"])
            client.get.assert_called_once()
            client.json.return_value["numberMatched"] = 4
            with self.assertRaises(ValueError):
                discover(client, (0.3, 52.6), START, "2025-04-14T23:59:59Z", Path(temp))

    def test_native_window_uses_exact_pixels_and_rejects_nodata(self):
        import rasterio
        from rasterio.transform import from_origin
        from rasterio.warp import transform_geom
        from shapely.geometry import box, mapping
        from land_sources.windows import read_band

        def region(x):
            return transform_geom(32631, 4326, mapping(box(x, 5801000, x+60, 5801060)))

        case = dict(target=region(301400), reference=region(301500))
        client = MagicMock()
        with TemporaryDirectory() as temp:
            path = Path(temp) / "synthetic.tif"
            for value in (12, 0):
                with rasterio.open(path, "w", driver="GTiff", width=256, height=256, count=1,
                                   dtype="uint16", nodata=0, tiled=True, blockxsize=64, blockysize=64,
                                   crs="EPSG:32631", transform=from_origin(300000, 5802560, 10, 10)) as src:
                    src.write(np.full((256, 256), value, dtype="uint16"), 1)
                data = path.read_bytes()
                client.range.side_effect = lambda url, a, b: (data[a:b+1], dict(size=len(data), modified="known"))
                if value:
                    regions, _, _ = read_band(client, URL, case, "uint16")
                    self.assertEqual([len(r) for r in regions], [36, 36])
                    self.assertTrue(all(np.all(r == value) for r in regions))
                else:
                    with self.assertRaises(ValueError):
                        read_band(client, URL, case, "uint16")
