"""Read one field and local, single-band Sentinel-2 scene classifications."""

import math
from pathlib import Path

import numpy as np


# Limit stored classifications to 16 MiB. Read only one window at a time.
MAX_SCENES = 64
MAX_SIDE = 512
MAX_VERTICES = 4096
CELL = 20
TOLERANCE = 1e-6  # metres, for round trips through longitude and latitude


def _local_tiff(base, name):
    if not isinstance(name, str) or not name or ":" in name or "\\" in name:
        raise ValueError("Provide a local TIFF path relative to the input directory")
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or path.suffix.lower() not in {".tif", ".tiff"}:
        raise ValueError("Provide a relative .tif or .tiff path inside the input directory")
    path = (base / path).resolve(strict=True)
    if not path.is_relative_to(base) or path.suffix.lower() not in {".tif", ".tiff"} or not path.is_file():
        raise ValueError("The TIFF must be a file inside the input directory")
    if path.stat().st_size > 128 * 1024 * 1024:
        raise ValueError("SCL file exceeds 128 MiB")
    # Sidecars are disabled below. Never silently discard an external mask.
    if path.with_name(path.name + ".msk").exists():
        raise ValueError("Use a standalone GeoTIFF with any mask stored internally")
    return path


def _check_source(source):
    grid = source.transform
    crs = source.crs
    if source.driver != "GTiff" or source.dtypes != ("uint8",) or source.nodata not in (None, 0):
        raise ValueError("Use a single uint8 GeoTIFF band with SCL nodata 0")
    if not crs or not crs.is_projected or crs.linear_units_factor[1] != 1:
        raise ValueError("SCL grids require a projected CRS in metres")
    if (grid.a, grid.b, grid.d, grid.e) != (CELL, 0, 0, -CELL) or not all(map(math.isfinite, grid)):
        raise ValueError("Use native north-up 20 m pixels without rotation")
    if max(source.width, source.height) > 8192 or math.prod(source.block_shapes[0]) > 4096**2:
        raise ValueError("SCL image or storage block exceeds the reader limits")


def _project(geometry, crs):
    from rasterio.warp import transform
    from shapely.geometry import Polygon

    if not isinstance(geometry, dict) or geometry.get("type") != "Polygon" or "crs" in geometry:
        raise ValueError("Provide a GeoJSON Polygon in longitude and latitude")
    rings = geometry.get("coordinates")
    if not isinstance(rings, (list, tuple)) or not rings:
        raise ValueError("A polygon needs at least one closed ring")
    projected = []
    vertices = 0
    for ring in rings:
        if not isinstance(ring, (list, tuple)) or len(ring) < 4 or ring[0] != ring[-1]:
            raise ValueError("Close every polygon ring with its starting position")
        vertices += len(ring)
        if vertices > MAX_VERTICES:
            raise ValueError("Polygon exceeds the vertex limit")
        for point in ring:
            if (not isinstance(point, (list, tuple)) or len(point) != 2
                    or any(type(n) not in (int, float) for n in point)
                    or not -180 <= point[0] <= 180 or not -90 <= point[1] <= 90):
                raise ValueError("Use finite longitude and latitude pairs in degrees")
        if any(abs(a[0] - b[0]) > 180 for a, b in zip(ring, ring[1:])):
            raise ValueError("A local field cannot cross the antimeridian")
        x, y = transform("EPSG:4326", crs, *zip(*ring))
        if not all(map(math.isfinite, x + y)):
            raise ValueError("The polygon cannot be projected onto this grid")
        projected.append(list(zip(x, y)))
    polygon = Polygon(projected[0], projected[1:])
    if not Polygon(rings[0], rings[1:]).is_valid or not polygon.is_valid or polygon.is_empty:
        raise ValueError("Invalid polygon or holes")
    return polygon


def _masks(spec, source):
    from affine import Affine
    from rasterio.features import geometry_mask

    field, target, reference = (_project(spec.get(key), source.crs)
                                for key in ("field", "target", "reference"))
    boundary = field.buffer(TOLERANCE)
    if not boundary.covers(target) or not boundary.covers(reference):
        raise ValueError("Target and reference must lie within the field")
    if target.intersection(reference).area > 0:
        raise ValueError("Target and reference must not overlap")

    # Cover the whole parcel even when the first tile covers only part of it.
    west, south, east, north = field.bounds
    origin = source.transform
    left = math.floor((west - origin.c + TOLERANCE) / CELL) - 1
    top = math.floor((origin.f - north + TOLERANCE) / CELL) - 1
    right = math.ceil((east - origin.c - TOLERANCE) / CELL) + 1
    bottom = math.ceil((origin.f - south - TOLERANCE) / CELL) + 1
    shape = (bottom - top, right - left)
    if max(shape) > MAX_SIDE:
        raise ValueError("Padded field exceeds the 512 by 512 cell limit")
    grid = origin * Affine.translation(left, top)
    masks = [geometry_mask([polygon], shape, grid, invert=True, all_touched=False)
             for polygon in (field, target, reference)]
    parcel, patch, control = masks
    if np.any(patch & control) or np.any((patch | control) & ~parcel):
        raise ValueError("The rasterised regions overlap or extend outside the field")
    return grid, masks


def _read_window(source, grid, shape):
    from rasterio.windows import Window

    # Copy only native cells. A partial tile leaves unknown cells at zero.
    x = grid.c - source.transform.c
    y = source.transform.f - grid.f
    col, row = round(x / CELL), round(y / CELL)
    if abs(x - col * CELL) > TOLERANCE or abs(y - row * CELL) > TOLERANCE:
        raise ValueError("SCL grids do not align on whole 20 m pixels")
    height, width = shape
    left, top = max(0, col), max(0, row)
    right, bottom = min(source.width, col + width), min(source.height, row + height)
    if right <= left or bottom <= top:
        raise ValueError("SCL tile does not intersect the padded field window")
    window = Window(left, top, right - left, bottom - top)
    data = source.read(1, window=window, masked=True).filled(0)
    if np.any(data > 11):
        raise ValueError("SCL values must be in the range 0 to 11")
    scl = np.zeros(shape, dtype=np.uint8)
    scl[top-row:bottom-row, left-col:right-col] = data
    return scl


def load_field(spec: dict, base: Path):
    """Return field, target and reference centre masks and aligned SCL scenes.

    The caller checks pass identities and UTC timestamps. A valid narrow
    polygon can have no pixel centres. Keep its empty mask for that decision.
    """
    import rasterio

    items = spec.get("scenes") if isinstance(spec, dict) else None
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_SCENES:
        raise ValueError("Supply between 1 and 64 local SCL scenes")
    scenes = []
    files = set()
    try:
        base = Path(base).resolve(strict=True)
        with rasterio.Env(GDAL_NUM_THREADS="1", GDAL_CACHEMAX=8 * 1024**2,
                          GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_PAM_ENABLED="NO",
                          PROJ_NETWORK="OFF"):
            for item in items:
                if not isinstance(item, dict) or set(item) != {"path", "pass_id", "sensed", "received"}:
                    raise ValueError("Each scene needs path, pass_id, sensed and received")
                path = _local_tiff(base, item["path"])
                stat = path.stat()
                file_id = stat.st_dev, stat.st_ino
                if file_id in files:
                    raise ValueError("A source file may appear only once per field")
                files.add(file_id)
                with rasterio.open(path, driver="GTiff", GEOREF_SOURCES="INTERNAL") as source:
                    _check_source(source)
                    if not scenes:
                        crs = source.crs
                        grid, masks = _masks(spec, source)
                    elif source.crs != crs:
                        raise ValueError("All SCL tiles must use the same projected CRS")
                    scl = _read_window(source, grid, masks[0].shape)
                    scenes.append(dict(pass_id=item["pass_id"], sensed=item["sensed"],
                                       received=item["received"], scl=scl))
    except (OSError, RuntimeError, rasterio.errors.RasterioError):
        raise ValueError("Cannot read the local SCL GeoTIFF or project the field") from None
    return (*masks, scenes)
