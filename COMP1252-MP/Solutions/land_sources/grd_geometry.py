"""Map WGS84 field centres to zero-based Sentinel-1 IW GRDH rows and columns.

Use the L1 product specification's imageInformation, Earth-fixed orbit and
coordinateConversion tables. This corrects geometry, not radar brightness.
"""
from datetime import datetime
from xml.etree import ElementTree

import numpy as np
from pyproj import Transformer


def _product(annotation):
    if len(annotation) > 8 * 2**20 or b"<!DOCTYPE" in annotation:
        raise ValueError("Invalid GRD annotation")
    try:
        root = ElementTree.fromstring(annotation)
    except ElementTree.ParseError as exc:
        raise ValueError("Malformed GRD annotation") from exc
    processing = root.find("imageAnnotation/processingInformation")
    if (root.findtext("adsHeader/productType") != "GRD" or root.findtext("adsHeader/mode") != "IW"
            or processing is None or processing.findtext("ellipsoidName") != "WGS84"
            or processing.findtext("bistaticDelayCorrectionApplied") != "true"
            or processing.findtext("srgrConversionApplied") != "true"):
        raise ValueError("Unsupported GRD geometry or timing convention")
    return root


def _items(root, path, name):
    table = root.find(path)
    if table is None or not 2 <= len(table) <= 2048 or len(table) != int(table.get("count", "0")):
        raise ValueError("Missing or truncated " + name + " table")
    if any(item.tag != name for item in table):
        raise ValueError("Unexpected item in " + name + " table")
    return table


def _seconds(items, key, start):
    times = np.array([(datetime.fromisoformat(p.findtext(key, "")) - start).total_seconds()
                      for p in items])
    if (np.diff(times) <= 0).any():
        raise ValueError("GRD metadata times must be increasing")
    return times


def _values(items, keys):
    values = np.array([[float(p.findtext(k, "")) for p in items] for k in keys.split()])
    if not np.isfinite(values).all():
        raise ValueError("Non-finite GRD metadata")
    return values


def _zero_doppler(orbits, start, duration, xyz):
    """Solve for the time when the sight line is perpendicular to velocity."""
    t = _seconds(orbits, "time", start)
    if (any(p.findtext("frame") != "Earth Fixed" for p in orbits)
            or t[0] > -0.01 or t[-1] < duration + 0.01 or np.diff(t).max() > 10.01):
        raise ValueError("Expected bracketing Earth-fixed orbit vectors")
    pos = _values(orbits, "position/x position/y position/z").T
    vel = _values(orbits, "velocity/x velocity/y velocity/z").T

    def state(time):
        # Cubic Hermite interpolation honours both positions and velocities.
        i = np.searchsorted(t, time, side="right") - 1
        span = (t[i + 1] - t[i])[:, None]
        u = (time - t[i])[:, None] / span
        change = pos[i + 1] - pos[i]
        a, b = span * vel[i], span * vel[i + 1]
        c = 3 * change - 2 * a - b
        d = a + b - 2 * change
        location = pos[i] + u * (a + u * (c + u * d))
        velocity = (a + u * (2 * c + 3 * d * u)) / span
        return location, velocity

    # Allow for the small range-dependent delay at the image edges.
    low = np.full(len(xyz), -0.01)
    high = np.full(len(xyz), duration + 0.01)
    for _ in range(32):
        time = (low + high) / 2
        location, velocity = state(time)
        closing = ((xyz - location) * velocity).sum(axis=1)
        low = np.where(closing > 0, time, low)
        high = np.where(closing > 0, high, time)
    # Slant range alone cannot distinguish a point on the opposite side.
    right = np.cross(velocity, location)
    if (np.abs(closing) > 1).any() or ((right * (xyz - location)).sum(axis=1) <= 0).any():
        raise ValueError("Point outside the right-looking orbit segment")
    return time, np.linalg.norm(xyz - location, axis=1)


def _coefficients(records, name):
    rows = []
    for record in records:
        node = record.find(name)
        if node is None or not node.text:
            raise ValueError("Missing range polynomial")
        row = [float(v) for v in node.text.split()]
        if len(row) != int(node.get("count", "0")) or not 2 <= len(row) <= 16:
            raise ValueError("Invalid range polynomial")
        rows.append(row)
    values = np.asarray(rows)
    if not np.isfinite(values).all():
        raise ValueError("Non-finite range polynomial")
    return values.T


def _project(root, lon, lat, height):
    lon, lat, height = (np.asarray(v, dtype=float) for v in (lon, lat, height))
    if (lon.ndim != 1 or lon.shape != lat.shape or lon.shape != height.shape
            or not 1 <= lon.size <= 8192 or not np.isfinite([lon, lat, height]).all()
            or (abs(lon) > 180).any() or (abs(lat) > 90).any()
            or (height < -500).any() or (height > 10000).any()):
        raise ValueError("Expected paired WGS84 points with ellipsoidal heights in metres")
    ecef = Transformer.from_crs(4979, 4978, always_xy=True)
    xyz = np.column_stack(ecef.transform(lon, lat, height))
    info = root.find("imageAnnotation/imageInformation")
    if info is None:
        raise ValueError("Missing GRD image information")
    start = datetime.fromisoformat(info.findtext("productFirstLineUtcTime", ""))
    end = datetime.fromisoformat(info.findtext("productLastLineUtcTime", ""))
    duration = (end - start).total_seconds()
    interval = float(info.findtext("azimuthTimeInterval", ""))
    spacing = float(info.findtext("rangePixelSpacing", ""))
    lines, samples = (int(info.findtext(k, "")) for k in ("numberOfLines", "numberOfSamples"))
    if (not 2 <= min(lines, samples) <= max(lines, samples) <= 65536 or spacing != 10
            or not 0 < interval < 0.01 or abs((lines - 1) * interval - duration) > 2e-6):
        raise ValueError("Inconsistent GRDH image dimensions, spacing or line times")

    orbits = _items(root, "generalAnnotation/orbitList", "orbit")
    time, distance = _zero_doppler(orbits, start, duration, xyz)
    records = _items(root, "coordinateConversion/coordinateConversionList", "coordinateConversion")
    t = _seconds(records, "azimuthTime", start)
    sr0, gr0 = _values(records, "sr0 gr0")
    if t[0] > time.min() or t[-1] < time.max() or (gr0 != 0).any():
        raise ValueError("Unsupported range origin or time outside conversion table")
    # First-line UTC refers to mid-slant range. Remove the difference in
    # one-way travel time at the ground point to get the line coordinate.
    inverse = _coefficients(records, "grsrCoefficients")
    far = np.polynomial.polynomial.polyval((samples - 1) * spacing, inverse)
    middle = np.interp(time, t, (inverse[0] + far) / 2)
    rows = (time - (distance - middle) / 299792458) / interval
    # Interpolate each coefficient between successive azimuth updates.
    coeff = [np.interp(time, t, c) for c in _coefficients(records, "srgrCoefficients")]
    offset = distance - np.interp(time, t, sr0)
    cols = np.polynomial.polynomial.polyval(offset, coeff, tensor=False) / spacing
    if (not np.isfinite([rows, cols]).all() or min(rows.min(), cols.min()) < -0.5
            or rows.max() >= lines - 0.5 or cols.max() >= samples - 0.5):
        raise ValueError("Point outside the GRD image")
    return rows, cols


def locate(annotation, lon, lat, height):
    """Return continuous image indices for paired WGS84 points, height above ellipsoid."""
    return _project(_product(annotation), lon, lat, height)


def _grid_error(root):
    grid = _items(root, "geolocationGrid/geolocationGridPointList", "geolocationGridPoint")
    lon, lat, height, lines, samples = _values(grid, "longitude latitude height line pixel")
    rows, cols = _project(root, lon, lat, height)
    error = float(max(abs(rows - lines).max(), abs(cols - samples).max()))
    if error >= 0.5:
        raise ValueError("GRD geometry disagrees with annotation by at least half a pixel")
    return error


def grid_error(annotation):
    """Check internal consistency against every annotated point, in pixels per axis."""
    return _grid_error(_product(annotation))


def field_coordinates(annotation, direction, lon, lat, height):
    """Use one orbit and conversion table for both the quality check and extraction."""
    root = _product(annotation)
    if root.findtext("generalAnnotation/productInformation/pass", "").lower() != direction:
        raise ValueError("GRD pass direction disagrees with the catalogue")
    image = "imageAnnotation/imageInformation/"
    shape = tuple(int(root.findtext(image + k, "")) for k in ("numberOfLines", "numberOfSamples"))
    error = _grid_error(root)
    rows, cols = _project(root, lon, lat, height)
    return rows, cols, shape, error
