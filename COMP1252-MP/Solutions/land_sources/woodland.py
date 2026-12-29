"""Retrospective National Forest Inventory GB 2025 point checks."""
import json
from urllib.parse import urlencode

from .land import _british_grid


# Forestry Commission item 2620d81bd55846b295d980020574e042 publishes ArcGIS REST.
LAYER = ("https://services2.arcgis.com/mHXjwgl3OARRqqD4/arcgis/rest/services/"
         "National_Forest_Inventory_GB_2025/FeatureServer/0")


def woodland(client, lon, lat):
    """Count mapped polygons intersecting a point. Zero does not rule out trees."""
    x, y = _british_grid(lon, lat)
    query = urlencode(dict(f="json", geometry=f"{x:.3f},{y:.3f}", inSR=27700,
                           geometryType="esriGeometryPoint", spatialRel="esriSpatialRelIntersects",
                           returnGeometry="false", returnCountOnly="true"))
    payload = client.get(f"{LAYER}/query?{query}")
    if len(payload) > 1024:
        raise ValueError("Unexpected inventory count response")
    data = json.loads(payload)
    if (not isinstance(data, dict) or set(data) != {"count"}
            or type(data["count"]) is not int or data["count"] < 0):
        raise ValueError("Missing inventory count or unexpected feature data")
    return {"year": 2025, "matches": data["count"]}
