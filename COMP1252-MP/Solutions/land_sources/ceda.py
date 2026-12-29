"""Match a Sentinel-1 acquisition to the UK Defra and JNCC backscatter archive."""
from datetime import datetime
from math import isfinite
import re
from xml.etree import ElementTree


ARCHIVE = "https://dap.ceda.ac.uk/neodc/sentinel_ard/data/sentinel_1"
SEARCH = "https://api.stac.ceda.ac.uk/search?collections=sentinel1_ard"
PRODUCT = re.compile(
    r"S1[ABCD]_IW_GRDH_1SDV_\d{8}T\d{6}_\d{8}T\d{6}_\d{6}_[0-9A-F]{6}_[0-9A-F]{4}"
)
DIRECTIONS = {"asc": "ascending", "desc": "descending"}


def _times(product):
    if not PRODUCT.fullmatch(product):
        raise ValueError("Invalid Sentinel-1 IW dual-polarisation product name")
    start, end = [datetime.strptime(t, "%Y%m%dT%H%M%S") for t in product.split("_")[4:6]]
    if end <= start:
        raise ValueError("Invalid Sentinel-1 acquisition interval")
    return start, end


def urls(product, orbit, direction):
    """Construct both archive paths directly from the GRD acquisition and orbit."""
    start, end = _times(product)
    if type(orbit) is not int or not 1 <= orbit <= 175 or direction not in DIRECTIONS.values():
        raise ValueError("Invalid Sentinel-1 orbit")
    prefix = (f"{ARCHIVE}/{start:%Y/%m/%d}/{product[:3]}_{start:%Y%m%d}_{orbit}_"
              f"{direction.removesuffix('ending')}_{start:%H%M%S}_{end:%H%M%S}"
              "_VVVH_G0_GB_OSGB_RTCK_SpkRL")
    return prefix + ".tif", prefix + "_meta.xml"


def _source(payload, requested):
    """Use XML lineage for the actual ESA product, including its processing variant."""
    if len(payload) > 128 * 1024 or b"<!DOCTYPE" in payload:
        raise ValueError("Unexpected CEDA metadata document")
    try:
        text = "\n".join(ElementTree.fromstring(payload).itertext())
    except ElementTree.ParseError as error:
        raise ValueError("Malformed CEDA metadata") from error
    names = re.findall(r"ESA file name:\s*(\S+)", text)
    if len(names) != 1 or not PRODUCT.fullmatch(names[0]):
        raise ValueError("Missing or ambiguous CEDA source")
    # The final four hexadecimal digits can differ across processing versions.
    if names[0].rsplit("_", 1)[0] != requested.rsplit("_", 1)[0]:
        raise ValueError("CEDA source is a different acquisition")
    return names[0]


def direct(client, aws):
    """Resolve the file and check its source without consulting CEDA's STAC index."""
    image, xml = urls(aws["product"], aws["orbit"], aws["direction"])
    actual = _source(client.get(xml), aws["product"])
    if actual != aws["product"]:
        raise ValueError("Direct UK lookup resolved a different GRD version")
    return dict(product=actual, url=image, metadata_url=xml)


def lookup(client, product):
    """Check the catalogue and the archive independently. Indexing is not publication."""
    start, _ = _times(product)
    stamp = start.isoformat() + "Z"
    entries = client.json(f"{SEARCH}&datetime={stamp}&limit=10")
    try:
        items = entries["features"]
        if (entries["type"] != "FeatureCollection" or not isinstance(items, list)
                or entries["numberMatched"] != len(items) or entries["numberReturned"] != len(items)
                or any(link["rel"] == "next" for link in entries["links"])):
            raise ValueError("Incomplete CEDA search")
        if not items:
            return dict(product=None, url=None, published=None, reason="No CEDA catalogue match")
        if len(items) != 1:
            raise ValueError("Ambiguous CEDA search")
        item = items[0]
        props = item["properties"]
        orbit = int(props["sat:relative_orbit"])
        direction = DIRECTIONS[props["sat:orbit_state"]]
        tif, meta = urls(product, orbit, direction)
        if (item["collection"] != "sentinel1_ard" or props["datetime"] != stamp
                or props["platform"] != "sentinel-1" + product[2].lower()
                or int(props["sat:absolute_orbit"]) != int(product.split("_")[6])
                or props["sar:polarization"] != ["VV", "VH"]
                or item["assets"]["data"]["href"] != tif or item["assets"]["metadata"]["href"] != meta):
            raise ValueError("Unexpected CEDA scene or assets")
        shape, transform = props["proj:shape"], props["proj:transform"]
        if (props["proj:code"] != "EPSG:27700" or len(shape) != 2
                or any(type(n) is not int or n <= 0 for n in shape)
                or len(transform) != 9 or not all(map(isfinite, transform))
                or transform[:2] != [10, 0] or transform[3:5] != [0, -10] or transform[6:] != [0, 0, 1]):
            raise ValueError("Unexpected UK backscatter grid")
        created = props.get("created")
        if created is not None and (not created.endswith("Z")
                                    or datetime.fromisoformat(created[:-1]) < start):
            raise ValueError("Invalid CEDA catalogue time")
    except (AttributeError, KeyError, TypeError) as error:
        raise ValueError("Malformed CEDA item") from error
    actual = _source(client.get(meta), product)
    return dict(product=actual, url=tif, metadata_url=meta, published=None, created=created,
                epsg=27700, shape=shape, transform=transform, orbit=orbit,
                direction=direction, unit="gamma0_db")
