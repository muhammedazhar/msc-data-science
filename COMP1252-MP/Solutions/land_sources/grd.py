"""East Anglia field extraction from dual-polarisation Sentinel-1 IW GRDH."""
from datetime import datetime, timedelta

import numpy as np
from pyproj import Transformer
from rasterio.features import geometry_mask
from rasterio.transform import from_origin

from field_quality import utc
from field_quality_input import _project
from .cache import iso
from .cdse import GRD
from .delivery import AWS
from .grd_calibration import calibrate
from .grd_geometry import field_coordinates
from .grd_terrain import heights
from .grd_tiff import read_dn

# Historical replay allowance for all network, decoding and processing work.
PROCESSING = timedelta(minutes=5)


def files(product, band):
    """Derive the AWS path from the standard ESA identifier without a second index."""
    match = GRD.fullmatch(product)
    if not match or band not in ("vv", "vh"):
        raise ValueError("Expected an IW GRDH product and VV or VH")
    day = datetime.strptime(match[1], "%Y%m%dT%H%M%S")
    root = f"{AWS}GRD/{day.year}/{day.month}/{day.day}/IW/DV/{product}/"
    return [root + path for path in (f"annotation/iw-{band}.xml",
                                     f"annotation/calibration/calibration-iw-{band}.xml",
                                     f"annotation/calibration/noise-iw-{band}.xml",
                                     f"measurement/iw-{band}.tiff")]


def centres(case):
    """The same 36 UTM centres per interior block as in the optical comparison."""
    shapes = [_project(case[name], "EPSG:32631") for name in ("target", "reference")]
    if shapes[0].intersects(shapes[1]):
        raise ValueError("Radar blocks must be separate")
    points = []
    for polygon in shapes:
        left, bottom, right, top = polygon.bounds
        if max(right-left, top-bottom) > 100:
            raise ValueError("Use the fixed 60 m interior blocks")
        grid = from_origin(np.floor(left/10)*10, np.ceil(top/10)*10, 10, 10)
        y, x = np.nonzero(geometry_mask([polygon], (12, 12), grid, invert=True))
        if len(y) != 36:
            raise ValueError("Expected 36 target and 36 reference centres")
        points.append(np.column_stack(grid * (x + 0.5, y + 0.5)))
    x, y = np.concatenate(points).T
    return Transformer.from_crs(32631, 4326, always_xy=True).transform(x, y)


def neighbours(rows, cols):
    """Four native neighbours per output centre. Interpolate power, never decibels."""
    y, x = np.floor(rows).astype(int), np.floor(cols).astype(int)
    fy, fx = rows - y, cols - x
    weights = np.stack(((1-fy)*(1-fx), (1-fy)*fx, fy*(1-fx), fy*fx))
    return np.concatenate((y, y, y+1, y+1)), np.concatenate((x, x+1, x, x+1)), weights


def version(client, urls):
    """Require a dated receipt for every file, including calibration and terrain."""
    stamps = {r["request"]["url"]: r["modified"] for r in client.receipts.values()
              if r["request"]["url"] in urls}
    if set(stamps) != set(urls) or not all(stamps.values()):
        raise ValueError("Missing required file time")
    return max(utc(s) for s in stamps.values())


def process(client, case, scene):
    """Geocode, denoise and calibrate both bands. Output regional sigma0 medians in dB."""
    lon, lat = centres(case)
    height, terrain = heights(client, lon, lat)
    ready = max(utc(scene["published"]), version(client, terrain))
    values = {region: {"pixels": 36} for region in ("target", "reference")}
    times, residuals, inputs, rejected = [], {}, {}, {}
    for band in ("vv", "vh"):
        urls = files(scene["id"], band)
        inputs[band] = urls
        annotation, calibration, noise = [client.get(url) for url in urls[:3]]
        row, col, shape, error = field_coordinates(annotation, scene["direction"], lon, lat, height)
        residuals[band] = round(error, 6)
        rows, cols, weights = neighbours(row, col)
        dn = read_dn(client, urls[3], rows, cols, shape)
        sigma = calibrate(scene["id"], band, annotation, calibration, noise, rows, cols, dn,
                          keep_signed=True)
        power = (sigma.reshape(weights.shape) * weights).sum(axis=0)
        if not np.isfinite(power).all():
            raise ValueError("Non-finite radar power")
        for region, block in zip(values, np.split(power, 2), strict=True):
            # A valid measurement can lie below the noise floor. Keep the exclusion
            # with its provenance. Never clip, drop pixels or use a partial median.
            if (block <= 0).any():
                rejected[f"{region}/{band}"] = int((block <= 0).sum())
            else:
                values[region][band] = round(float(10 * np.log10(np.median(block))), 5)
        modified = version(client, [urls[3]])
        times.append(iso(modified))
        ready = max(ready, version(client, urls))
    if min(map(utc, times)) < utc(scene["end"]):
        raise ValueError("GRD measurement time precedes sensing end")
    return dict(unit="sigma0_db", values=None if rejected else values, nonpositive=rejected,
                modified=times, epsg=32631, inputs=inputs,
                terrain=terrain, grid_error_px=residuals, ready_inputs=iso(ready),
                received=iso(ready + PROCESSING), processing_allowance_s=int(PROCESSING.total_seconds()))
