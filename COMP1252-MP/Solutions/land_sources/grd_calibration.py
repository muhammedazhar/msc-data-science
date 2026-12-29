"""Calibrate paired, zero-based Sentinel-1 IW GRDH samples to linear sigma nought.

ESA S1-RS-MDA-52-7441 §6.3 and DI-MPC-TN-0392 v2.4 §6.3. Only modern
products with separate range and azimuth noise tables are supported.
"""
from datetime import datetime
from xml.etree import ElementTree as ET

import numpy as np

from .cdse import GRD


def _text(node, name):
    entries = node.findall(name)
    if len(entries) != 1 or not entries[0].text:
        raise ValueError(f"Missing or ambiguous radar field {name}")
    return entries[0].text.strip()


def _document(payload, root, product, band):
    if len(payload) > 8 * 2**20 or b"<!DOCTYPE" in payload or b"\0" in payload:
        raise ValueError("Unexpected Sentinel-1 XML format")
    try:
        doc = ET.fromstring(payload)
    except ET.ParseError as exc:
        raise ValueError("Malformed Sentinel-1 XML") from exc
    if doc.tag != root or len(doc.findall("adsHeader")) != 1:
        raise ValueError("Unexpected radar annotation")
    header = doc.find("adsHeader")
    mission, _, _, _, start, stop, orbit, take, _ = product.split("_")
    expected = dict(missionId=mission, productType="GRD", mode="IW", swath="IW",
                    polarisation=band.upper(), imageNumber="001" if band == "vv" else "002")
    times = tuple(datetime.fromisoformat(_text(header, key)) for key in ("startTime", "stopTime"))
    if (any(_text(header, k) != v for k, v in expected.items())
            or int(_text(header, "absoluteOrbitNumber")) != int(orbit)
            or int(_text(header, "missionDataTakeId")) != int(take, 16)
            or tuple(t.strftime("%Y%m%dT%H%M%S") for t in times) != (start, stop)
            or times[1] <= times[0]):
        raise ValueError("Annotation does not match acquisition and polarisation")
    return doc, times


def _vectors(root, name):
    entries = root.findall(name + "List")
    if len(entries) != 1 or not len(entries[0]) or len(entries[0]) != int(entries[0].get("count", "-1")):
        raise ValueError(f"Incomplete {name} list")
    if any(item.tag != name for item in entries[0]):
        raise ValueError(f"Unexpected {name} record")
    return entries[0]


def _array(vector, key):
    values = np.array(_text(vector, key).split(), dtype=float)
    if len(values) != int(vector.find(key).get("count", "-1")) or not np.isfinite(values).all():
        raise ValueError(f"Invalid {key} vector")
    return values


def _interpolate(vector, axis, key, locations, bounds=None):
    coords, values = _array(vector, axis), _array(vector, key)
    if (len(coords) != len(values) or np.any(np.diff(coords) <= 0)
            or np.any(coords != np.floor(coords)) or np.any(values < 0)):
        raise ValueError(f"Invalid {key} grid")
    if bounds:
        # Never interpolate across a change of sub-swath.
        valid = (coords >= bounds[0]) & (coords <= bounds[1])
        coords, values = coords[valid], values[valid]
    # Zero is missing in the noise vectors. Do not bridge it or extrapolate.
    values[values == 0] = np.nan
    return np.interp(locations, coords, values, left=np.nan, right=np.nan)


def _surface(vectors, key, rows, cols, start, interval, block=None):
    # Azimuth times avoid the shifted noise line numbers in older IPF versions.
    lines = np.array([(datetime.fromisoformat(_text(v, "azimuthTime")) - start).total_seconds()
                      / interval for v in vectors])
    if np.any(np.diff(lines) <= 0):
        raise ValueError("Unordered radar lookup times")
    bounds = None
    if block:
        first, last, left, right = block
        lines = np.rint(lines)
        selected = np.flatnonzero((lines >= first) & (lines <= last))
        if not len(selected):
            raise ValueError("No range noise vector within this azimuth block")
        lines = lines[selected]
        vectors = [vectors[i] for i in selected]
        bounds = left, right
    if len(lines) == 1 and block:
        return _interpolate(vectors[0], "pixel", key, cols, bounds)
    if len(lines) < 2 or rows.min() < lines[0] or rows.max() > lines[-1] or np.any(np.diff(lines) <= 0):
        raise ValueError("Radar lookup lacks azimuth support")
    upper = np.searchsorted(lines, rows).clip(1, len(lines) - 1)
    result = np.empty(len(rows))
    for i in np.unique(upper):
        mask = upper == i
        low = _interpolate(vectors[i-1], "pixel", key, cols[mask], bounds)
        high = _interpolate(vectors[i], "pixel", key, cols[mask], bounds)
        weight = (rows[mask] - lines[i-1]) / (lines[i] - lines[i-1])
        result[mask] = low + (high - low) * weight
    return result


def _noise(doc, rows, cols, start, interval):
    ranges = _vectors(doc, "noiseRangeVector")
    power = np.empty(len(rows))
    covered = np.zeros(len(rows), dtype=bool)
    for vector in _vectors(doc, "noiseAzimuthVector"):
        block = tuple(int(_text(vector, k)) for k in
                      ("firstAzimuthLine", "lastAzimuthLine", "firstRangeSample", "lastRangeSample"))
        first, last, left, right = block
        use = (first <= rows) & (rows <= last) & (left <= cols) & (cols <= right)
        if _text(vector, "swath") not in ("IW1", "IW2", "IW3") or np.any(covered & use):
            raise ValueError("Ambiguous radar sub-swath")
        if use.any():
            azimuth = _interpolate(vector, "line", "noiseAzimuthLut", rows[use])
            power[use] = azimuth * _surface(ranges, "noiseRangeLut", rows[use], cols[use],
                                            start, interval, block)
            covered[use] = True
    if not covered.all() or not np.isfinite(power).all() or np.any(power <= 0):
        raise ValueError("Missing thermal noise support")
    return power


def calibrate(product, band, annotation, calibration, noise, rows, cols, dn, *, keep_signed=False):
    """Return linear sigma0. Keep signed power only for subsequent linear averaging."""
    if not GRD.fullmatch(product) or band not in ("vv", "vh"):
        raise ValueError("Expected dual-polarisation IW GRDH")
    doc, times = _document(annotation, "product", product, band)
    cal, cal_times = _document(calibration, "calibration", product, band)
    nads, noise_times = _document(noise, "noise", product, band)
    image = "imageAnnotation/imageInformation/"
    process = "imageAnnotation/processingInformation/"
    interval = float(_text(doc, image + "azimuthTimeInterval"))
    height = int(_text(doc, image + "numberOfLines"))
    width = int(_text(doc, image + "numberOfSamples"))
    corrected = _text(doc, process + "thermalNoiseCorrectionPerformed")
    if (times != cal_times or times != noise_times or corrected not in ("true", "false")
            or _text(doc, process + "detectionPerformed") != "true"
            or _text(doc, process + "srgrConversionApplied") != "true"
            or _text(doc, image + "pixelValue") != "Detected"
            or _text(doc, image + "outputPixels") != "16 bit Unsigned Integer"
            or not np.isfinite(interval) or interval <= 0
            or abs((times[1] - times[0]).total_seconds() / interval - (height - 1)) > 0.01):
        raise ValueError("Inconsistent GRD annotation or processing flags")
    rows, cols, dn = map(np.asarray, (rows, cols, dn))
    if (not dn.size or dn.ndim != 1 or dn.shape != rows.shape or dn.shape != cols.shape
            or rows.dtype.kind not in "iu" or cols.dtype.kind not in "iu" or dn.dtype.kind not in "iuf"
            or rows.min() < 0 or rows.max() >= height or cols.min() < 0 or cols.max() >= width
            or not np.isfinite(dn).all() or np.any(dn != np.floor(dn)) or dn.min() <= 0 or dn.max() >= 65535):
        raise ValueError("Invalid or missing GRD samples")
    lut = _surface(_vectors(cal, "calibrationVector"), "sigmaNought", rows, cols, times[0], interval)
    if not np.isfinite(lut).all() or np.any(lut <= 0):
        raise ValueError("Missing sigma calibration support")
    power = dn.astype(float) ** 2
    if corrected == "false":
        power -= _noise(nads, rows, cols, times[0], interval)
    sigma = power / lut**2
    if not np.isfinite(sigma).all() or (not keep_signed and np.any(sigma <= 0)):
        raise ValueError("Invalid or non-positive calibrated power")
    return sigma
