"""Retrospective gauge context from the Environment Agency Hydrology API (OGL 3).

The archive gives observation times, without the original publication times.
Keep these readings separate from evidence available by a historical deadline.
"""
from collections import defaultdict
from datetime import date
import math
import re
from statistics import fmean
from urllib.parse import urlencode

from pyproj import Geod


ROOT = "https://environment.data.gov.uk/hydrology/id"
RADIUS_KM = 15
RAIN = "rainfall-t-86400-mm-qualified"
LEVEL = "level-i-900-m-qualified"
QUARTERS = {f"{hour:02}:{minute:02}:00" for hour in range(24) for minute in range(0, 60, 15)}


def _items(client, url):
    data = client.json(url)
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ValueError("Invalid Hydrology API response")
    rows = data["items"]
    if len(rows) >= data.get("meta", {}).get("limit", 100000):
        raise ValueError("Hydrology result may be truncated")
    return rows


def _nearest(client, lon, lat, series):
    """Pick one gauge by distance before seeing any values. Never fill from another gauge."""
    query = urlencode(dict(lat=lat, long=lon, dist=RADIUS_KM,
                           observedProperty="rainfall" if series == RAIN else "waterLevel"))
    geod = Geod(ellps="WGS84")
    choices = []
    for station in _items(client, f"{ROOT}/stations?{query}"):
        if series == LEVEL and not any(t["@id"].endswith("/RiverStation") for t in station["type"]):
            continue
        code = station["notation"]
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", code):
            raise ValueError("Invalid station code")
        measure = f"{code}-{series}"
        if not any(m["@id"].endswith("/" + measure) for m in station["measures"]):
            continue
        _, _, distance = geod.inv(lon, lat, station["long"], station["lat"])
        if distance <= RADIUS_KM * 1000:
            choices.append((distance, measure, station["label"]))
    if not choices:
        raise OSError(f"No supported gauge within {RADIUS_KM} km")
    return min(choices)


def _days(rows, measure, start, end, rain):
    """Only retain complete days with good readings for this measure."""
    slots = {"09:00:00"} if rain else QUARTERS
    values = defaultdict(list)
    seen = set()
    for row in rows:
        day = row["date"]
        stamp = row["dateTime"]
        if not row["measure"]["@id"].endswith("/" + measure):
            raise ValueError("Reading belongs to a different gauge or measure")
        if not start <= date.fromisoformat(day) <= end or not stamp.startswith(day + "T"):
            raise ValueError("Reading outside the requested dates")
        if stamp in seen or stamp[11:] not in slots:
            raise ValueError("Duplicate or off-grid gauge reading")
        seen.add(stamp)
        if row.get("quality") != "Good":
            continue
        # Instantaneous river levels generally have no completeness flag.
        if (rain or "completeness" in row) and row.get("completeness") != "Complete":
            continue
        value = row.get("value")
        if type(value) not in (float, int) or not math.isfinite(value) or (rain and value < 0):
            raise ValueError("Invalid gauge reading")
        values[day].append(value)
    return {day: fmean(samples) for day, samples in sorted(values.items()) if len(samples) == len(slots)}


def _history(client, lon, lat, start, end, series):
    if not -180 <= lon <= 180 or not -90 <= lat <= 90 or not 0 <= (end - start).days <= 30:
        raise ValueError("Expected WGS84 coordinates and 1 to 31 days")
    try:
        distance, measure, station = _nearest(client, lon, lat, series)
        url = f"{ROOT}/measures/{measure}/readings?mineq-date={start}&maxeq-date={end}"
        days = _days(_items(client, url), measure, start, end, series == RAIN)
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError("Malformed Hydrology API data") from error
    return dict(station=station, distance_km=round(distance / 1000, 2), measure=measure,
                unit="mm" if series == RAIN else "m", days=days, published_at=None)


def rainfall(client, lon, lat, start, end):
    """Daily totals in mm, keyed by the source date stamped at 09:00."""
    return _history(client, lon, lat, start, end, RAIN)


def river(client, lon, lat, start, end):
    """Daily means of 96 quarter-hourly readings in metres relative to the gauge datum."""
    return _history(client, lon, lat, start, end, LEVEL)
