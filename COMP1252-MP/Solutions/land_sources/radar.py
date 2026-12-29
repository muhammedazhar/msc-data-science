"""Discover dual-polarisation Sentinel-1 RTC scenes through Planetary Computer."""
from datetime import datetime, timezone
from math import isfinite
from urllib.parse import urlsplit


SEARCH = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
HOST = "sentinel1euwestrtc.blob.core.windows.net"
COLLECTION = "sentinel-1-rtc"


def _utc(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("Missing radar time zone")
    return stamp.astimezone(timezone.utc)


def _asset(asset, polarisation):
    # Cache only static public references. Transport handles temporary access.
    url = asset["href"]
    parts = urlsplit(url)
    if (parts.scheme != "https" or parts.netloc != HOST or parts.query or parts.fragment
            or not parts.path.startswith("/sentinel1-grd-rtc/GRD/")
            or ".." in parts.path or "%" in parts.path
            or not parts.path.endswith(f"/measurement/iw-{polarisation}.rtc.tiff")):
        raise ValueError("Unexpected radar reference")
    band, = asset["raster:bands"]
    if (band["nodata"] != -32768 or band["data_type"] != "float32"
            or band["spatial_resolution"] != 10):
        raise ValueError("Unexpected radar band specification")
    return url


def _scene(item, start, end):
    properties = item["properties"]
    sensed = _utc(properties["datetime"])
    if item["collection"] != COLLECTION or not start <= sensed.date() <= end:
        raise ValueError("Radar item outside the request")
    if (properties["sar:instrument_mode"] != "IW"
            or not {"VV", "VH"}.issubset(properties["sar:polarizations"])):
        return None
    orbit = properties["sat:relative_orbit"]
    direction = properties["sat:orbit_state"]
    if not 1 <= orbit <= 175 or direction not in ("ascending", "descending"):
        raise ValueError("Invalid radar orbit")
    created = properties.get("created")
    received = None
    if created is not None:
        stamp = _utc(created)
        if stamp < sensed:
            raise ValueError("Radar publication precedes acquisition")
        received = stamp.isoformat().replace("+00:00", "Z")

    # Neighbouring slices of a single pass are not separate visits.
    platform = properties["platform"].lower()
    if platform not in {"sentinel-1a", "sentinel-1b", "sentinel-1c", "sentinel-1d"}:
        raise ValueError("Unrecognised Sentinel-1 platform")
    return dict(id=item["id"], platform=platform, orbit=orbit, direction=direction,
                pass_id=f"{platform}-{properties['sat:absolute_orbit']}",
                sensed=sensed.isoformat().replace("+00:00", "Z"), received=received,
                vv=_asset(item["assets"]["vv"], "vv"), vh=_asset(item["assets"]["vh"], "vh"),
                epsg=properties["proj:epsg"], transform=properties["proj:transform"],
                shape=properties["proj:shape"], unit="gamma0", nodata=-32768)


def radar(client, lon, lat, start, end):
    """List candidate scenes for a point, inclusive of both UTC dates.

    A missing catalogue creation time stays unknown. Nominal product timeliness
    is not evidence that either band was available at the decision deadline.
    """
    if not (isfinite(lon) and isfinite(lat) and -180 <= lon <= 180 and -90 <= lat <= 90
            and start <= end):
        raise ValueError("Invalid radar search bounds")
    url = (f"{SEARCH}?collections={COLLECTION}&bbox={lon},{lat},{lon},{lat}"
           f"&datetime={start}T00:00:00Z/{end}T23:59:59Z&limit=100")
    data = client.json(url)
    try:
        features = data["features"]
        if (data["type"] != "FeatureCollection" or not isinstance(features, list)
                or len(features) >= 100 or data.get("numberReturned", len(features)) != len(features)
                or any(link["rel"] == "next" for link in data["links"])):
            raise ValueError("Incomplete radar catalogue. Request a shorter interval.")
        scenes = {}
        for item in features:
            scene = _scene(item, start, end)
            if scene is None:
                continue
            key = scene["id"]
            if key in scenes and scenes[key] != scene:
                raise ValueError("Conflicting radar items")
            scenes[key] = scene
    except (AttributeError, KeyError, TypeError) as error:
        raise ValueError("Malformed radar catalogue") from error
    return sorted(scenes.values(), key=lambda row: (_utc(row["sensed"]), row["id"]))
