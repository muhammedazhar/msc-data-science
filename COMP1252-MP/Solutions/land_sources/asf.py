"""Check ASF's Sentinel-1 products in NASA CMR without inferring publication."""
from datetime import datetime, timezone
import re
from urllib.parse import urlencode

from field_quality import utc


SEARCH = "https://cmr.earthdata.nasa.gov/search/granules.umm_json"
PRODUCT = re.compile(r"S1[ABC]_IW_GRDH_1SDV_(\d{8}T\d{6})_(\d{8}T\d{6})_\d{6}_[0-9A-F]{6}_[0-9A-F]{4}")
LIMIT = 10


def _record(item, prefix, stop):
    meta, data = item["meta"], item["umm"]
    names = [entry["Identifier"] for entry in data["DataGranule"]["Identifiers"]
             if entry["IdentifierType"] == "ProducerGranuleId"]
    if (meta["provider-id"] != "ASF" or len(names) != 1 or not PRODUCT.fullmatch(names[0])
            or names[0][:-4] != prefix or data["GranuleUR"] != names[0] + "-GRD_HD"):
        raise ValueError("Unexpected ASF product or acquisition")
    # CMR defines Insert as insertion into the provider's database. Neither
    # an insertion nor a processing, update or revision time proves delivery.
    dates = [row["Date"] for row in data.get("ProviderDates", []) if row["Type"] == "Insert"]
    if len(dates) > 1 or (dates and utc(dates[0]) < stop):
        raise ValueError("Ambiguous or impossible ASF insertion time")
    return dict(product=names[0], published=None, inserted=dates[0] if dates else None,
                field="ProviderDates.Insert" if dates else None, concept=meta["concept-id"])


def publication(client, product):
    """Keep the requested GRD separate from other versions of its acquisition."""
    match = PRODUCT.fullmatch(product)
    if not match:
        raise ValueError("Expected a complete Sentinel-1 IW GRDH dual-V product name")
    start, stop = (datetime.strptime(value, "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)
                   for value in match.groups())
    if stop <= start:
        raise ValueError("Invalid Sentinel-1 sensing interval")
    # Wildcard only the four-character product identifier. Keep platform,
    # start and stop times, orbit, datatake, mode and polarisation fixed.
    prefix = product[:-4]
    query = urlencode({"provider": "ASF", "options[granule_ur][pattern]": "true",
                       "granule_ur": prefix + "????-GRD_HD", "page_size": LIMIT})
    result = client.json(SEARCH + "?" + query)
    try:
        items = result["items"]
        if not isinstance(items, list) or not len(items) == result["hits"] < LIMIT:
            raise ValueError("Incomplete ASF result")
        records = {}
        for item in items:
            row = _record(item, prefix, stop)
            if row["product"] in records:
                raise ValueError("Duplicate ASF identifier")
            records[row["product"]] = row
    except (KeyError, TypeError) as error:
        raise ValueError("Malformed ASF granule metadata") from error
    if product in records:
        return dict(records[product], alternate=None)

    def order(row):
        timestamp = utc(row["inserted"]) if row["inserted"] else datetime.max.replace(tzinfo=timezone.utc)
        return timestamp, row["product"]

    return dict(product=product, published=None, inserted=None, field=None, concept=None,
                alternate=min(records.values(), key=order, default=None),
                reason="No exact GRD identifier in ASF inventory")
