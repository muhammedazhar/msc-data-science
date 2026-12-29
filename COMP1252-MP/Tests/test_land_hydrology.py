"""Synthetic Environment Agency responses. No network or field records."""
from datetime import date, timedelta
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
from land_sources.hydrology import LEVEL, RAIN, rainfall, river


DAY = date(2025, 4, 1)
POINT = (0.3, 52.6)


def station(code, lat):
    return dict(label=code, notation=code, lat=lat, long=POINT[0],
                type=[{"@id": "type/RiverStation"}],
                measures=[{"@id": f"measures/{code}-{kind}"} for kind in (RAIN, LEVEL)])


def reading(kind=RAIN, hour=9, minute=0, value=0, day=DAY):
    row = dict(measure={"@id": f"measures/near-{kind}"}, date=str(day), value=value,
               dateTime=f"{day}T{hour:02}:{minute:02}:00", quality="Good")
    if kind == RAIN:
        row["completeness"] = "Complete"
    return row


class Fixture:
    def __init__(self, *rows):
        self.rows = list(rows)
        self.stations = [station("far", 52.65), station("near", 52.61)]
        self.urls = []

    def json(self, url):
        self.urls.append(url)
        return {"items": self.stations if "/stations?" in url else self.rows}


class GaugeTests(unittest.TestCase):
    def test_rain_keeps_zero_and_drops_unreliable_days(self):
        client = Fixture(reading(), dict(reading(day=DAY + timedelta(days=1)), completeness="Incomplete"),
                         dict(reading(day=DAY + timedelta(days=2)), quality="Suspect"))
        result = rainfall(client, *POINT, DAY, DAY + timedelta(days=2))
        self.assertEqual(result["days"], {"2025-04-01": 0})
        self.assertEqual(result["station"], "near")
        self.assertAlmostEqual(result["distance_km"], 1.11, places=2)
        self.assertIsNone(result["published_at"])
        self.assertIn("near-rainfall-t-86400-mm-qualified", client.urls[1])
        self.assertTrue(client.urls[1].endswith("mineq-date=2025-04-01&maxeq-date=2025-04-03"))

    def test_level_needs_all_96_values_with_good_quality(self):
        client = Fixture(*(reading(LEVEL, i // 4, 15 * (i % 4), i - 48) for i in range(96)))
        self.assertEqual(river(client, *POINT, DAY, DAY)["days"], {"2025-04-01": -0.5})
        client.rows[-1]["quality"] = "Estimated"
        self.assertEqual(river(client, *POINT, DAY, DAY)["days"], {})
        client.rows.pop()
        self.assertEqual(river(client, *POINT, DAY, DAY)["days"], {})

    def test_reject_wrong_gauge_bad_time_and_invalid_values(self):
        for invalid in (reading(day=DAY + timedelta(days=1)), reading(LEVEL), reading(minute=1),
                        reading(value=-1), reading(value=True), reading(value=float("nan")), {}):
            with self.subTest(row=invalid), self.assertRaises(ValueError):
                rainfall(Fixture(invalid), *POINT, DAY, DAY)
        with self.assertRaises(ValueError):
            rainfall(Fixture(reading(), reading()), *POINT, DAY, DAY)

    def test_no_nearby_river_or_rain_gauge(self):
        client = Fixture()
        client.stations = [station("far", 53.0)]
        with self.assertRaises(OSError):
            rainfall(client, *POINT, DAY, DAY)
        client.stations.append(dict(station("tide", 52.6), type=[{"@id": "type/TideStation"}]))
        with self.assertRaises(OSError):
            river(client, *POINT, DAY, DAY)
        self.assertTrue(all("/stations?" in url for url in client.urls))

    def test_invalid_queries_do_not_request_data(self):
        client = Fixture()
        for lat, delta in ((91, 1), (52.6, -1), (52.6, 31)):
            with self.assertRaises(ValueError):
                rainfall(client, 0.3, lat, DAY, DAY + timedelta(days=delta))
        self.assertFalse(client.urls)
