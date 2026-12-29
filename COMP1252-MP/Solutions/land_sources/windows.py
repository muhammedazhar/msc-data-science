"""Read native pixels via small, verifiable HTTP ranges. No GDAL network access."""
from math import ceil, floor
from tempfile import TemporaryDirectory
from pathlib import Path

import numpy as np
import rasterio
from rasterio.features import geometry_mask
from rasterio.windows import Window

from field_quality_input import _project


def _layout(src, case, dtype, count=1):
    grid = src.transform
    if (src.dtypes != (dtype,) * count or not src.crs or not src.crs.is_projected
            or src.crs.linear_units_factor[1] != 1 or max(src.shape) > 65536
            or (grid.a, grid.b, grid.d, grid.e) != (10, 0, 0, -10)
            or max(src.block_shapes[0]) > 2048):
        raise ValueError("Expected the specified native 10 m bands")
    if count > 1 and (src.crs.to_epsg() != 27700 or src.nodatavals != (0.0, 0.0)
                      or len(set(src.block_shapes)) != 1):
        raise ValueError("Unexpected UK radar stack")
    shapes = [_project(case[k], src.crs) for k in ("target", "reference")]
    left, bottom, right, top = shapes[0].union(shapes[1]).bounds
    x, y = (~grid) * (left, top)
    end_x, end_y = (~grid) * (right, bottom)
    c, r = floor(x), floor(y)
    stop, base = ceil(end_x), ceil(end_y)
    if (min(c, r) < 0 or stop > src.width or base > src.height
            or max(stop-c, base-r) > 1024):
        raise ValueError("Area outside the bounded image window")
    window = Window(c, r, stop-c, base-r)
    shape = (base-r, stop-c)
    masks = [geometry_mask([g], shape, src.window_transform(window), invert=True) for g in shapes]
    if min(m.sum() for m in masks) < 9 or np.any(masks[0] & masks[1]):
        raise ValueError("Insufficient separate block support")
    # GDAL exposes the native TIFF block table in the first bytes of a COG.
    h, w = src.block_shapes[0]
    spans = []
    for row in range(r // h, (base-1) // h + 1):
        for col in range(c // w, (stop-1) // w + 1):
            for band in range(1, count + 1):
                offset, size = (src.get_tag_item(f"BLOCK_{k}_{col}_{row}", "TIFF", bidx=band)
                                for k in ("OFFSET", "SIZE"))
                if not offset or not size or int(size) <= 0:
                    raise ValueError("Missing COG tile index")
                span = (int(offset), int(offset) + int(size) - 1)
                if span not in spans:
                    spans.append(span)
    return window, masks, spans


def _regions(client, url, case, dtype, count):
    header, receipt = client.range(url, 0, 65535)
    if not receipt["modified"] or not 65536 <= receipt["size"] <= 8 * 2**30:
        raise ValueError("Missing modification time or unexpected image size")
    # A sparse, local temporary file lets GDAL decode only the tiles we verified.
    with TemporaryDirectory() as directory:
        path = Path(directory) / "band.tif"
        with path.open("wb") as out:
            out.write(header)
            out.truncate(receipt["size"])
        with rasterio.open(path, driver="GTiff", GEOREF_SOURCES="INTERNAL") as src:
            window, masks, spans = _layout(src, case, dtype, count)
            grid = (src.crs.to_epsg(), tuple(src.window_transform(window)), src.shape, tuple(src.transform)[:6])
        with path.open("r+b") as out:
            for start, end in spans:
                if start < len(header) or end >= receipt["size"]:
                    raise ValueError("Invalid COG block location")
                block, _ = client.range(url, start, end)
                out.seek(start)
                out.write(block)
        with rasterio.open(path, driver="GTiff", GEOREF_SOURCES="INTERNAL") as src:
            raw = src.read(window=window, masked=True)
            regions = [raw[:, mask] for mask in masks]
            if any(np.ma.is_masked(x) or not np.isfinite(x).all() for x in regions):
                raise ValueError("Missing or invalid block pixels")
            return [x.data.astype(float) for x in regions], grid, receipt["modified"]


def read_band(client, url, case, dtype):
    regions, grid, modified = _regions(client, url, case, dtype, 1)
    if any((x <= 0).any() for x in regions):
        raise ValueError("Non-positive optical or radar intensity")
    return [x[0] for x in regions], grid, modified


def uk_radar(client, case, url):
    """JNCC supplies one file with VV and VH already in dB. Zero denotes nodata."""
    regions, grid, modified = _regions(client, url, case, "float32", 2)
    values = {}
    for name, data in zip(("target", "reference"), regions):
        vv, vh = np.median(data, axis=1)
        values[name] = dict(vv=round(float(vv), 5), vh=round(float(vh), 5), pixels=data.shape[1])
    return dict(values=values, epsg=grid[0], shape=grid[2], transform=grid[3], modified=modified)


def measure(client, case, scene, kind):
    radar = kind == "radar"
    a, b = ("vv", "vh") if radar else ("nir", "red")
    dtype = "float32" if radar else "uint16"
    first, grid, time_a = read_band(client, scene[a], case, dtype)
    second, other, time_b = read_band(client, scene[b], case, dtype)
    if grid != other:
        raise ValueError("Band grids differ")
    if radar and (grid[0] != scene["epsg"] or grid[2] != tuple(scene["shape"])
                  or grid[3] != tuple(scene["transform"][:6])):
        raise ValueError("Radar geometry disagrees with catalogue")
    values = {}
    for region, x, y in zip(("target", "reference"), first, second):
        if radar:
            values[region] = {k: round(float(10 * np.log10(np.median(z))), 5)
                              for k, z in ((a, x), (b, y))}
        else:
            if len(x) != 36:
                raise ValueError("Optical block must cover exactly 36 native pixel centres")
            if (x == 65535).any() or (y == 65535).any():
                raise ValueError("Saturated optical data")
            values[region] = {"dvi": round(float(np.median(x - y)) / 10000, 6)}
        values[region]["pixels"] = len(x)
    return dict(values=values, modified=[time_a, time_b], epsg=grid[0])
