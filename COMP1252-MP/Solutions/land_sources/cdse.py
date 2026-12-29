"""Publication of Sentinel-1 GRD source products in the Copernicus catalogue."""
from datetime import datetime, timedelta, timezone
import re
from urllib.parse import quote, urlencode


HOST = "catalogue.dataspace.copernicus.eu"
PRODUCTS = f"https://{HOST}/odata/v1/Products"
GRD = re.compile(r"S1[A-D]_IW_GRDH_1SDV_([0-9]{8}T[0-9]{6})_([0-9]{8}T[0-9]{6})_"
                 r"[0-9]{6}_[0-9A-F]{6}_[0-9A-F]{4}")
ENGLAND_BOX = "POLYGON((-5.8 50, 1.85 50, 1.85 55.9, -5.8 55.9, -5.8 50))"


def _search(client, query, limit, *, attributes=False):
    options = {"$filter": query, "$top": limit, "$count": "true"}
    if attributes:
        options["$expand"] = "Attributes"
    params = urlencode(options,
                       safe="$'()/:,", quote_via=quote)
    data = client.json(f"{PRODUCTS}?{params}")
    if (not isinstance(data, dict) or type(data.get("@odata.count")) is not int
            or not isinstance(data.get("value"), list) or data["@odata.count"] < 0
            or len(data["value"]) != min(limit, data["@odata.count"])):
        raise ValueError("Incomplete CDSE response")
    return data


def discover_grd(client, lon, lat, start, end):
    """Return standard packages only. The COG variant can have a different ID."""
    if not (-1 <= lon <= 2 and 51 <= lat <= 54 and 0 <= (end - start).days < 14):
        raise ValueError("Expected a local East Anglia point and up to fourteen days")
    query = ("Collection/Name eq 'SENTINEL-1' and contains(Name,'_IW_GRDH_1SDV_')"
             f" and ContentDate/Start ge {start}T00:00:00Z"
             f" and ContentDate/Start lt {end+timedelta(days=1)}T00:00:00Z"
             f" and OData.CSC.Intersects(area=geography'SRID=4326;POINT({lon} {lat})')")
    data = _search(client, query, 100, attributes=True)
    if data.get("@odata.nextLink") or data["@odata.count"] != len(data["value"]):
        raise ValueError("Incomplete Copernicus inventory")
    scenes = {}
    try:
        for item in data["value"]:
            name = item["Name"]
            if name.endswith("_COG.SAFE"):
                continue
            product = name.removesuffix(".SAFE")
            match = GRD.fullmatch(product)
            if not match or product[:-5] in scenes:
                raise ValueError("Invalid or ambiguous standard GRD product")
            row = _record(item, product[:-4], match.groups())
            attrs = {a["Name"]: a["Value"] for a in item["Attributes"]}
            orbit = attrs["relativeOrbitNumber"]
            direction = attrs["orbitDirection"].lower()
            absolute = int(product.split("_")[6])
            begin, finish = _time(row["start"]), _time(row["end"])
            if (type(orbit) is not int or not 1 <= orbit <= 175 or attrs["orbitNumber"] != absolute
                    or direction not in ("ascending", "descending") or not start <= begin.date() <= end
                    or not row["published"]):
                raise ValueError("Incomplete GRD orbit or publication metadata")
            platform = "sentinel-1" + product[2].lower()
            scenes[product[:-5]] = dict(id=product, platform=platform, orbit=orbit,
                                        direction=direction, pass_id=f"{platform}-{absolute}",
                                        sensed=_iso(begin + (finish - begin) / 2), end=row["end"],
                                        published=row["published"])
    except (KeyError, AttributeError, TypeError) as error:
        raise ValueError("Incomplete GRD metadata") from error
    return sorted(scenes.values(), key=lambda row: (row["sensed"], row["id"]))


def rtc_count(client, start, end, *, worldwide=False):
    """Count precomputed CDSE RTC products for a broad England box, dates inclusive."""
    if not 0 <= (end - start).days < 14:
        raise ValueError("Expected 1 to 14 days")
    query = (f"Collection/Name eq 'SENTINEL-1-RTC' and ContentDate/Start ge {start}T00:00:00.000Z"
             f" and ContentDate/Start lt {end+timedelta(days=1)}T00:00:00.000Z")
    if not worldwide:
        query += f" and OData.CSC.Intersects(area=geography'SRID=4326;{ENGLAND_BOX}')"
    return _search(client, query, 2)["@odata.count"]


def _time(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("Missing catalogue time zone")
    return stamp.astimezone(timezone.utc)


def _iso(stamp):
    return stamp.isoformat().replace("+00:00", "Z")


def _record(item, stem, times):
    # The COG and standard packages can have different final four hex digits.
    # Keep the published filename as well as the ID used in the RTC asset path.
    name = item["Name"]
    if not re.fullmatch(stem + r"[0-9A-F]{4}(?:_COG)?\.SAFE", name):
        raise ValueError("Unexpected GRD package")
    start, end = (_time(item["ContentDate"][key]) for key in ("Start", "End"))
    if start >= end or tuple(t.strftime("%Y%m%dT%H%M%S") for t in (start, end)) != times:
        raise ValueError("GRD acquisition times disagree with its name")
    published = item.get("PublicationDate")
    if published is not None:
        stamp = _time(published)
        if stamp < end:
            raise ValueError("GRD publication precedes acquisition")
        published = _iso(stamp)
    if not isinstance(item["Online"], bool):
        raise ValueError("Invalid current availability")
    return dict(product=name.removesuffix(".SAFE").removesuffix("_COG"), name=name,
                published=published, start=_iso(start), end=_iso(end), online=item["Online"])


def publication(client, product):
    """Return the source's own PublicationDate and the first alternative separately.

    Never borrow another ID's timestamp. Delivery to an adviser and publication
    of a downstream terrain-corrected product remain separate questions.
    """
    identity = GRD.fullmatch(product) if isinstance(product, str) else None
    if not identity:
        raise ValueError("Expected a full Sentinel-1 GRDH product ID")
    day = datetime.strptime(identity[1], "%Y%m%dT%H%M%S").date()
    stem = product[:-4]
    query = (f"Collection/Name eq 'SENTINEL-1' and startswith(Name,'{stem}')"
             f" and ContentDate/Start ge {day}T00:00:00.000Z"
             f" and ContentDate/Start le {day}T23:59:59.999Z")
    data = _search(client, query, 10)
    if data.get("@odata.nextLink") or data["@odata.count"] > 10:
        raise ValueError("Incomplete GRD catalogue response")
    try:
        rows = [_record(item, stem, identity.groups()) for item in data["value"]]
    except (KeyError, AttributeError, TypeError) as error:
        raise ValueError("Malformed GRD catalogue response") from error
    if len({row["product"] for row in rows}) != len(rows):
        raise ValueError("Ambiguous GRD product identity")
    exact = next((row for row in rows if row["product"] == product), None)
    other = [row for row in rows if row != exact and row["published"] is not None]
    alternate = min(other, key=lambda r: (_time(r["published"]), r["name"]), default=None)
    if exact is None:
        exact = dict(product=product, name=None, published=None, start=None, end=None, online=None)
    return dict(exact, field="PublicationDate", alternate=alternate)
