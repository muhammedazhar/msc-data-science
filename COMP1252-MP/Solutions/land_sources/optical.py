"""Pair an Earth Search classification with its own native reflectance bands."""
from pathlib import Path
import re


def bands(name):
    item = Path(name).stem
    match = re.fullmatch(r"S2[ABC]_(\d\d)([A-Z])([A-Z]{2})_(\d{4})(\d\d)\d\d_\d+_L2A", item)
    if not match:
        raise ValueError("Use the Earth Search L2A item ID for the mask filename")
    zone, latitude, tile, year, month = match.groups()
    root = ("https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/"
            f"{int(zone)}/{latitude}/{tile}/{year}/{int(month)}/{item}/")
    return dict(id=item, nir=root+"B08.tif", red=root+"B04.tif", scl=root+"SCL.tif")


def scenes(rows, quality, deadline):
    """Only sample the clear pass of each requested date, never cherry-pick a value."""
    from field_quality import utc

    if not quality or not quality["comparable"]:
        return []
    if (quality["target_pixels"], quality["reference_pixels"]) != (9, 9):
        raise ValueError("Spectral comparison requires two fixed 3 by 3 blocks")
    selected = []
    for day in quality["comparison_dates"]:
        history = [h for h in quality["history"]
                   if h["date"] == day and h["clear"] and h["reference_clear"]]
        key = history[-1]["pass_id"]
        # Stable manifest order selects one tile per pass for overlapping masks.
        row = next(r for r in rows if r["pass_id"] == key and utc(r["received"]) <= deadline)
        assets = bands(row["path"])
        if assets["id"].split("_")[2] != day.replace("-", ""):
            raise ValueError("Optical item and pass dates disagree")
        selected.append(dict(**assets, pass_id=key, sensed=row["sensed"],
                             received=row["received"]))
    return selected


def discover(client, probe, start, deadline, folder, *, receive_until=None):
    """Fetch native masks for one point on its own UTM grid, without a cloud filter."""
    from field_quality import utc

    lon, lat = probe
    epsg = 32630 if lon < 0 else 32631
    bbox = f"{lon-.00001:.5f},{lat-.00001:.5f},{lon+.00001:.5f},{lat+.00001:.5f}"
    url = ("https://earth-search.aws.element84.com/v1/search?collections=sentinel-2-l2a"
           f"&bbox={bbox}&datetime={start}T00:00:00Z/{deadline}&limit=65")
    data = client.json(url)
    rows = data["features"]
    if (not 0 < len(rows) == data["numberMatched"] == data["numberReturned"] <= 64
            or data["type"] != "FeatureCollection"):
        raise ValueError("Empty or incomplete Earth Search catalogue")
    files = []
    seen = set()
    for item in sorted(rows, key=lambda r: r["id"]):
        properties = item["properties"]
        if properties["proj:epsg"] != epsg:
            continue
        key = properties["s2:datatake_id"].split("_N")[0]
        sensed, created = properties["datetime"], properties["created"]
        if not start <= utc(sensed).date() or utc(sensed) > utc(deadline) or utc(created) < utc(sensed):
            raise ValueError("Unexpected Earth Search timestamps")
        name = item["id"] + ".tif"
        if Path(name).name != name:
            raise ValueError("Expected a single item identifier")
        asset = bands(name)["scl"]
        if (item["collection"] != "sentinel-2-l2a" or asset != item["assets"]["scl"]["href"]
                or item["id"].split("_")[2] != sensed[:10].replace("-", "")):
            raise ValueError("Unexpected Earth Search classification")
        tile = (key, item["id"].split("_")[1])
        if tile in seen:
            raise ValueError("Multiple revisions for one pass and tile")
        seen.add(tile)
        path = folder / name
        if utc(created) <= (receive_until or utc(deadline)) and not path.exists():
            path.write_bytes(client.get(asset))
        files.append(dict(path=name, pass_id=key, sensed=sensed, received=created))
    if not files:
        raise ValueError("No Sentinel-2 coverage on the selected grid")
    return files
