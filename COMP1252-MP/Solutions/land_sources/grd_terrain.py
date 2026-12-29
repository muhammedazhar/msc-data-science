"""WGS84 ellipsoid heights for the East Anglia radar geocoder."""
import numpy as np
from rasterio.transform import from_origin

from .grd_tiff import read_values

DEM = "https://copernicus-dem-30m.s3.eu-central-1.amazonaws.com"
GEOID = "https://cdn.proj.org/us_nga_egm08_25.tif"


def _bilinear(client, url, lon, lat, shape, epsg, west, north, dx, dy):
    # West and north locate the first sample centre. GDAL reports its corner.
    transform = from_origin(west - dx / 2, north + dy / 2, dx, dy)
    x, y = (lon - west) / dx, (north - lat) / dy
    c, r = np.floor(x).astype(int), np.floor(y).astype(int)
    if np.any((c < 0) | (r < 0) | (c + 1 >= shape[1]) | (r + 1 >= shape[0])):
        raise ValueError("Terrain interpolation needs all four neighbours on one tile")
    rows = np.concatenate((r, r, r + 1, r + 1))
    cols = np.concatenate((c, c + 1, c, c + 1))
    values = read_values(client, url, rows, cols, shape, "float32", grid=(epsg, transform))
    if (values < -1000).any() or (values > 10000).any():
        raise ValueError("Invalid terrain sample")
    nw, ne, sw, se = values.reshape(4, -1)
    u, v = x - c, y - r
    return (1 - v) * ((1 - u) * nw + u * ne) + v * ((1 - u) * sw + u * se)


def heights(client, lon, lat):
    """Add EGM2008 undulation to Copernicus surface height, both in metres."""
    lon, lat = np.asarray(lon, dtype=float), np.asarray(lat, dtype=float)
    if (lon.ndim != 1 or lon.shape != lat.shape or not 0 < lon.size <= 16384
            or not (np.isfinite(lon).all() and np.isfinite(lat).all())
            or lon.min() < -180 or lon.max() >= 180 or lat.min() < 50 or lat.max() >= 60):
        raise ValueError("Expected paired points in the northern 50–60 degree DEM band")
    west, south = int(np.floor(lon[0])), int(np.floor(lat[0]))
    if np.any(np.floor(lon) != west) or np.any(np.floor(lat) != south):
        raise ValueError("A field must fit on one Copernicus DEM tile")
    meridian = "E" if west >= 0 else "W"
    name = f"Copernicus_DSM_COG_10_N{south:02}_00_{meridian}{abs(west):03}_00_DEM"
    url = f"{DEM}/{name}/{name}.tif"
    # At this latitude GLO-30 is sampled every 1.5 arcseconds east and 1 north.
    surface = _bilinear(client, url, lon, lat, (3600, 2400), 4326, west, south + 1, 1/2400, 1/3600)
    undulation = _bilinear(client, GEOID, lon, lat, (4321, 8640), 4979, -180, 90, 1/24, 1/24)
    if (np.abs(undulation) > 200).any():
        raise ValueError("Invalid EGM2008 undulation")
    return surface + undulation, [url, GEOID]
