"""Small retrospective samples from Defra's open services for East Anglia."""
from math import floor
from urllib.parse import urlencode
from xml.etree import ElementTree

from pyproj import Transformer


BASE = "https://environment.data.gov.uk/spatialdata/"
GOP = "dataset-5ab8d86d-1e14-4630-9fd0-e1a459420409:RPA_Ground_Observation_Points_2025"
CROME = "dataset-04dc895b-e25d-485d-9b0c-d912a0259da8:Crop_Map_of_England_2025_"
DTM = "Lidar_Composite_DTM_1m"
GRID = Transformer.from_crs(4326, 27700, always_xy=True)


def _british_grid(lon, lat):
    """The three services expect metres, with easting first."""
    x, y = GRID.transform(lon, lat)
    if not (0 <= x <= 700000 and 0 <= y <= 1300000):
        raise ValueError("Outside British National Grid")
    return x, y


def _wfs(dataset, layer, **options):
    query = urlencode(dict(service="WFS", version="2.0.0", request="GetFeature",
                           typeNames=layer, **options))
    return BASE + dataset + "/wfs?" + query


def ground(client, lon, lat):
    """Count RPA observations in a 10 km square. Never request parcel records."""
    x, y = map(round, _british_grid(lon, lat))
    url = _wfs("rpa-ground-observation-points-2025", GOP, resultType="hits",
               bbox=f"{x-5000},{y-5000},{x+5000},{y+5000},EPSG:27700")
    payload = client.get(url)
    if len(payload) > 16384 or b"<!DOCTYPE" in payload:
        raise ValueError("Unexpected WFS count document")
    try:
        root = ElementTree.fromstring(payload)
    except ElementTree.ParseError as error:
        raise ValueError("Unreadable RPA count") from error
    count = root.get("numberMatched", "")
    if (root.tag != "{http://www.opengis.net/wfs/2.0}FeatureCollection"
            or root.get("numberReturned") != "0" or not count.isdecimal()):
        raise ValueError("Missing RPA count or unexpected feature data")
    return {"year": 2025, "square_km": 100, "observations": int(count)}


def _features(data):
    if (not isinstance(data, dict) or data.get("type") != "FeatureCollection"
            or not isinstance(data.get("features"), list)
            or data.get("numberReturned") != len(data["features"])):
        raise ValueError("Unexpected feature collection")
    for feature in data["features"]:
        if not isinstance(feature, dict) or not isinstance(feature.get("properties"), dict):
            raise ValueError("Missing feature properties")
        yield feature["properties"]


def crops(client, lon, lat):
    """Resolve a point against the 2025 CROME hexagons, including county edges."""
    x, y = _british_grid(lon, lat)
    matches = []
    for county in ("Norfolk", "Suffolk", "Cambridgeshire", "Essex"):
        url = _wfs("crop-map-of-england-2025", CROME + county, count=2,
                   outputFormat="application/json", propertyName="lucode,prob,county",
                   CQL_FILTER=f"INTERSECTS(shape,POINT({x:.3f} {y:.3f}))")
        matches.extend(_features(client.json(url)))
    if len(matches) != 1:
        raise ValueError("No unique CROME hexagon in the four counties")
    code, probability, county = (matches[0].get(key) for key in ("lucode", "prob", "county"))
    if (not isinstance(code, str) or not code.strip() or not isinstance(county, str)
            or not county.strip() or type(probability) not in (float, int)
            or not 0 <= probability <= 1):
        raise ValueError("Invalid CROME classification")
    return {"year": 2025, "lucode": code, "probability": probability, "county": county}


def terrain(client, lon, lat):
    """Ask for one cell from the 2022 composite in metres above Ordnance Datum Newlyn."""
    x, y = map(floor, _british_grid(lon, lat))
    query = urlencode(dict(service="WMS", version="1.3.0", request="GetFeatureInfo",
                           layers=DTM, query_layers=DTM, crs="EPSG:27700", styles="",
                           bbox=f"{x-1},{y-1},{x+2},{y+2}", width=3, height=3, i=1, j=1,
                           info_format="application/json", format="image/png"))
    url = BASE + "lidar-composite-digital-terrain-model-dtm-1m/wms?" + query
    matches = list(_features(client.json(url)))
    elevation = matches[0].get("Elevation") if len(matches) == 1 else None
    # Negative heights in the Fens are plausible. Exclude missing-data sentinels.
    if type(elevation) not in (float, int) or not -100 <= elevation <= 1200:
        raise ValueError("Missing or implausible English terrain height")
    return {"year": 2022, "elevation_m_odn": round(elevation, 2)}
