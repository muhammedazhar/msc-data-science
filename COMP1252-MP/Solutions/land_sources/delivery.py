"""Measure publication, file versions and completed reads as distinct events."""
from datetime import datetime, time, timedelta, timezone
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from field_quality import utc
from .cdse import GRD
from .cache import iso

AWS = "https://sentinel-s1-l1c.s3.eu-central-1.amazonaws.com/"
EARTH = "https://earth-search.aws.element84.com/v1"
LONDON = ZoneInfo("Europe/London")


def morning(deadline):
    """The next UK calendar morning following the UTC observation date."""
    return datetime.combine(deadline.date() + timedelta(days=1), time(8), LONDON).astimezone(timezone.utc)


def source_id(scene):
    ids = {urlsplit(scene[k]).path.split("/")[-3] for k in ("vv", "vh")}
    if len(ids) != 1 or not GRD.fullmatch(next(iter(ids))):
        raise ValueError("RTC bands must identify the same complete GRD source")
    return ids.pop()


def aws_grd(client, product):
    """Match the same acquisition, while retaining the archive's own product suffix."""
    if not GRD.fullmatch(product):
        raise ValueError("Unexpected GRD identity")
    stem = product[:-5]
    item = client.json(f"{EARTH}/collections/sentinel-1-grd/items/{stem}")
    props = item["properties"]
    identity = props["s1:product_identifier"]
    match = GRD.fullmatch(identity)
    if (item["collection"] != "sentinel-1-grd" or item["id"] != stem or not match
            or identity[:-5] != stem or utc(props["end_datetime"]).strftime("%Y%m%dT%H%M%S") != match[2]
            or utc(props["created"]) < utc(props["end_datetime"])):
        raise ValueError("Unexpected Earth Search product or timestamp")
    if (utc(props["start_datetime"]).strftime("%Y%m%dT%H%M%S") != match[1]
            or props["sat:absolute_orbit"] != int(identity.split("_")[6])):
        raise ValueError("Unexpected Earth Search pass")
    row = dict(product=identity, indexed=props["created"], end=props["end_datetime"],
               orbit=props["sat:relative_orbit"], direction=props["sat:orbit_state"])
    for channel in ("vv", "vh"):
        asset = urlsplit(item["assets"][channel]["href"])
        if (asset.scheme != "s3" or asset.netloc != "sentinel-s1-l1c" or asset.query
                or not asset.path.endswith(f"/{identity}/measurement/iw-{channel}.tiff")):
            raise ValueError("Unexpected source band")
        row[channel] = AWS + asset.path.lstrip("/")
    return row


def timed_headers(client, urls):
    """Read each image header once. Durations come from the original network requests."""
    records = []
    for url in urls:
        data, receipt = client.range(url, 0, 65535)
        if data[:4] not in (b"II*\x00", b"II+\x00", b"MM\x00*", b"MM\x00+"):
            raise ValueError("Expected a TIFF header")
        if "seconds" not in receipt:
            raise ValueError("Missing timing receipt. Use a new download cache.")
        records.append(receipt)
    return dict(fetched=max(r["fetched"] for r in records),
                seconds=round(sum(r["seconds"] for r in records), 6),
                bytes=sum(r["length"] for r in records),
                modified=max(r["modified"] for r in records) if all(r["modified"] for r in records) else None,
                created=max(r["created"] for r in records) if all(r.get("created") for r in records) else None)


def recent(client, cutoff, probe):
    """A single bounded acquisition-to-read check, never part of the historical score."""
    end = utc(cutoff)
    start = iso(end - timedelta(days=7))
    lon, lat = probe
    bbox = f"{lon-.00001:.5f},{lat-.00001:.5f},{lon+.00001:.5f},{lat+.00001:.5f}"
    search = f"?collections=sentinel-1-grd&bbox={bbox}&datetime={start}/{cutoff}&limit=30"
    results = client.json(EARTH + "/search" + search)
    if not 0 < len(results["features"]) == results["numberMatched"] < 30:
        raise ValueError("Incomplete recent GRD inventory")
    items = [x["properties"] for x in results["features"]
             if GRD.fullmatch(x["properties"]["s1:product_identifier"])
             and utc(start) <= utc(x["properties"]["end_datetime"]) <= end]
    if not items:
        raise ValueError("No recent dual-polarisation GRD")
    newest = max(items, key=lambda p: utc(p["end_datetime"]))
    scene = aws_grd(client, newest["s1:product_identifier"])
    scene["transfer"] = timed_headers(client, [scene["vv"], scene["vh"]])
    scene["cutoff"] = cutoff
    return scene


def uk_scene(rtc, measurement, sources, *, indexed):
    """One processing chain per pair. Direct discovery uses orbit and dates from AWS."""
    from .ceda import urls

    uk, aws = sources["uk"], sources["aws"]
    if not uk.get("url") or not measurement:
        return None
    key = source_id(rtc)
    if (uk["product"] != aws["product"] or aws["product"][:-5] != key[:-5]
            or uk["orbit"] != rtc["orbit"] or uk["direction"] != rtc["direction"]
            or urls(aws["product"], aws["orbit"], aws["direction"]) != (uk["url"], uk["metadata_url"])
            or measurement["modified"] != uk["transfer"]["modified"]):
        raise ValueError("Mismatched acquisition, grid source or file version")
    # Both polarisations are in one stack. Require its companion lineage file too.
    times = [uk["xml_modified"], uk["created"] if indexed else aws["indexed"]]
    modified = measurement["modified"]
    if not modified or not all(times):
        return None
    return dict(id=uk["product"], pass_id=rtc["pass_id"], sensed=rtc["sensed"],
                platform=rtc["platform"], orbit=rtc["orbit"], direction=rtc["direction"],
                received=iso(max(utc(t) for t in times)), modified=[modified, modified],
                values=measurement["values"])


def compare_routes(checked, samples, uk_measurements, routes, start, cutoff, deadline):
    """Hold the observations fixed while varying the availability deadline."""
    from .review import review

    optical, by_route = [], {"rtc": [], "uk_index": [], "uk_direct": []}
    for key, scene in samples.items():
        if (key.split("/")[0] != checked["id"] or utc(scene["sensed"]) > cutoff
                or utc(scene["sensed"]).date() < start):
            continue
        if "vv" not in scene:
            optical.append(scene)
            continue
        by_route["rtc"].append(scene)
        for name in ("uk_index", "uk_direct"):
            uk = uk_scene(scene, uk_measurements.get(key), routes[source_id(scene)],
                          indexed=name == "uk_index")
            if uk:
                by_route[name].append(uk)
    verdicts = {name: review(checked, rows, optical, start, deadline)
                for name, rows in by_route.items()}
    original = verdicts["rtc"]
    if original["optical_eligible"] and not original["optical_series"]:
        raise ValueError("An eligible optical comparison needs verified spectral measurements")
    # Keep each chain intact. A valid RTC result always takes precedence.
    chosen = next((name for name, result in verdicts.items() if result["assisted"] == "review_radar"), None)
    return dict(box=checked["id"], original_cutoff=iso(cutoff), deadline=iso(deadline),
                optical=original["optical_series"], original=original["original"],
                action=verdicts[chosen]["assisted"] if chosen else original["original"],
                selected=chosen, routes=verdicts)
