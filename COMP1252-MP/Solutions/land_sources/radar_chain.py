"""Evaluate each radar processing chain separately, in operational priority order."""

from field_quality import utc
from . import ceda, grd
from .cache import iso
from .cdse import discover_grd, GRD
from .delivery import EARTH
from .radar import radar
from .review import radar_pairs, review
from .windows import measure, uk_radar

ORDER = ("grd", "rtc", "uk_direct")


def choose(options):
    """Take the first complete on-time pair, retaining diagnostic times if all are late."""
    for name in ORDER:
        if name in options and options[name]["radar_pair"]:
            return name, options[name]
    return None, min(options.values(), key=lambda v: v["earliest_pair_time"] or "Z")


def uk_inventory(client, lon, lat, start, end):
    """Earth Search supplies orbit and dates even when Copernicus or Microsoft is down."""
    bbox = f"{lon-.00001:.5f},{lat-.00001:.5f},{lon+.00001:.5f},{lat+.00001:.5f}"
    query = (f"?collections=sentinel-1-grd&bbox={bbox}"
             f"&datetime={start}T00:00:00Z/{end}T23:59:59Z&limit=100")
    data = client.json(EARTH + "/search" + query)
    try:
        items = data["features"]
        # Earth Search includes a next link even when the matched count is exhausted.
        if (not len(items) == data["numberMatched"] < 100
                or data.get("numberReturned", len(items)) != len(items)):
            raise ValueError("Incomplete Earth Search inventory")
        scenes = {}
        for item in items:
            props = item["properties"]
            product = props["s1:product_identifier"]
            match = GRD.fullmatch(product)
            if not match:
                continue
            first, last = utc(props["start_datetime"]), utc(props["end_datetime"])
            absolute = int(product.split("_")[6])
            if (item["id"] != product[:-5] or product[:-5] in scenes or first >= last
                    or item["collection"] != "sentinel-1-grd" or not start <= first.date() <= end
                    or not 1 <= props["sat:relative_orbit"] <= 175
                    or props["sat:orbit_state"] not in ("ascending", "descending")
                    or (first.strftime("%Y%m%dT%H%M%S"), last.strftime("%Y%m%dT%H%M%S")) != match.groups()
                    or props["sat:absolute_orbit"] != absolute or utc(props["created"]) < last):
                raise ValueError("Invalid Earth Search acquisition")
            platform = "sentinel-1" + product[2].lower()
            scenes[product[:-5]] = dict(id=product + "_uk", product=product, platform=platform,
                                         direction=props["sat:orbit_state"], orbit=props["sat:relative_orbit"],
                                         pass_id=f"{platform}-{absolute}", indexed=props["created"],
                                         sensed=iso(first + (last - first)/2), end=iso(last))
        return list(scenes.values())
    except (TypeError, KeyError, AttributeError) as error:
        raise ValueError("Malformed Earth Search metadata") from error


def sample(client, case, scene, source):
    if source == "grd":
        return grd.process(client, case, scene)
    if source == "rtc":
        return measure(client, case, scene, "radar")
    if source != "uk_direct":
        raise ValueError("Unknown processing chain")
    direct = ceda.direct(client, scene)
    result = uk_radar(client, case, direct["url"])
    ready = max(grd.version(client, [direct["metadata_url"]]), utc(scene["indexed"]))
    return dict(**direct, received=iso(ready), modified=[result["modified"]] * 2,
                values=result["values"], unit="gamma0_db", epsg=result["epsg"])


SEARCH = {"grd": discover_grd, "rtc": radar, "uk_direct": uk_inventory}


def assess(acquisition, case, checked, optical, start, end, deadline, cutoff):
    """Reuse the acquisition cache. Do not require a working primary to reach a fallback."""
    options = {}
    key = f"{case['id']}/{start}/{end}"
    attempted = set()
    for source in ORDER:
        ref = key + "/" + source
        attempted.add(ref)
        if ref not in acquisition.candidates:
            acquisition.candidates[ref] = acquisition.attempt(
                source, ref, SEARCH[source], acquisition.client, *case["probe"], start, end)
        candidates = acquisition.candidates[ref]
        eligible = [s for s in candidates or [] if utc(s.get("end", s["sensed"])) <= cutoff]
        pairs = radar_pairs(eligible, start, deadline)
        samples = []
        for scene in {s["id"]: s for pair in pairs for s in pair}.values():
            row = case["id"] + "/" + scene["id"]
            attempted.add(row)
            if row not in acquisition.samples:
                data = acquisition.attempt(source, row, sample, acquisition.client, case, scene, source)
                acquisition.samples[row] = dict(scene, route=source, **(data or {}))
            samples.append(acquisition.samples[row])
        options[source] = review(checked, samples, optical, start, deadline)
        if options[source]["radar_pair"]:
            break
    selected, result = choose(options)
    # Preserve failures for audit even when an independent pair rescued a review.
    if not selected:
        for issue in acquisition.radar_issues:
            if issue["key"] in attempted and issue not in acquisition.errors:
                acquisition.errors.append(issue)
    return dict(result, radar_source=selected)
