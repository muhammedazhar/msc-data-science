"""Historical optical inventories. No field-quality, delivery or visit claims."""
import json
from urllib.parse import urlencode

from field_quality import utc


USGS = "https://landsatlook.usgs.gov/stac-server/search"
NASA = "https://cmr.earthdata.nasa.gov/search/granules.json"
LANDSAT = "landsat-c2l2-sr"
MISSIONS = {LANDSAT: "landsat", "HLSL30": "landsat", "HLSS30": "sentinel-2"}
LIMIT = 100


def _bounds(lon, lat, start, end):
    if not (-180 <= lon <= 180 and -90 <= lat <= 90 and 0 <= (end - start).days < 14):
        raise ValueError("Expected a WGS84 point and one to fourteen dates")
    return f"{start}T00:00:00Z", f"{end}T23:59:59Z"


def _inventory(rows, start, end):
    # Keep the actual product IDs, but collapse overlapping tiles, reprocessing
    # and same-day passes by parent mission. Never add HLS days to source days.
    items = {}
    days = {"landsat": set(), "sentinel-2": set()}
    for key, collection, sensed in rows:
        day = utc(sensed).date()
        if not isinstance(key, str) or not key.strip() or not start <= day <= end:
            raise ValueError("Invalid identifier or acquisition outside the request")
        mission = MISSIONS[collection]
        item = dict(id=key, collection=collection, sensed=sensed, mission=mission)
        if key in items and items[key] != item:
            raise ValueError("Conflicting catalogue items")
        items[key] = item
        days[mission].add(day.isoformat())
    return dict(items=sorted(items.values(), key=lambda row: (utc(row["sensed"]), row["id"])),
                mission_days={name: sorted(dates) for name, dates in days.items()})


def landsat(client, lon, lat, start, end):
    """USGS Collection 2 Level-2 surface reflectance footprints."""
    point = json.dumps(dict(type="Point", coordinates=[lon, lat]), separators=(",", ":"))
    query = urlencode(dict(collections=LANDSAT, intersects=point, limit=LIMIT,
                           datetime="/".join(_bounds(lon, lat, start, end))))
    data = client.json(USGS + "?" + query)
    try:
        features = data["features"]
        # USGS includes a next cursor even when all matches fit on one page.
        if (data["type"] != "FeatureCollection" or not isinstance(features, list)
                or not len(features) == data["numberReturned"] == data["numberMatched"] < LIMIT
                or any(row["collection"] != LANDSAT for row in features)):
            raise ValueError("Incomplete or unexpected USGS catalogue")
        rows = ((r["id"], LANDSAT, r["properties"]["datetime"]) for r in features)
        return _inventory(rows, start, end)
    except (KeyError, TypeError) as error:
        raise ValueError("Malformed USGS inventory") from error


def hls(client, lon, lat, start, end):
    """NASA CMR v2.0 granules derived from Landsat (L30) and Sentinel-2 (S30)."""
    query = urlencode({"short_name[]": ["HLSL30", "HLSS30"], "version": "2.0",
                       "point": f"{lon},{lat}", "page_size": LIMIT,
                       "temporal": ",".join(_bounds(lon, lat, start, end))}, doseq=True)
    data = client.json(NASA + "?" + query)
    try:
        entries = data["feed"]["entry"]
        if not isinstance(entries, list) or len(entries) >= LIMIT:
            raise ValueError("Incomplete NASA HLS catalogue")
        rows = []
        for row in entries:
            title = row["title"]
            if not title.startswith(("HLS.S30.", "HLS.L30.")) or not title.endswith(".v2.0"):
                raise ValueError("Unexpected NASA HLS product")
            rows.append((title, "HLS" + title[4:7], row["time_start"]))
        return _inventory(rows, start, end)
    except (AttributeError, KeyError, TypeError) as error:
        raise ValueError("Malformed NASA HLS inventory") from error
