"""Bounded reads at paired line and sample indices in radar and elevation TIFFs."""
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import rasterio

from .cache import LIMIT

HEADER = 65536


def _ranges(spans, size):
    """Coalesce adjacent strips or tiles, including eight-byte COG framing gaps."""
    reads = []
    previous = 0
    for start, stop in sorted(spans):
        if start < previous or not 0 < stop - start <= LIMIT or stop > size:
            raise ValueError("Invalid GRD block offsets")
        previous = stop
        if stop <= HEADER:
            continue
        start = max(start, HEADER)
        if reads and start - reads[-1][1] <= 8 and stop - reads[-1][0] <= LIMIT:
            start, _ = reads.pop()
        reads.append((start, stop))
    return reads


def _blocks(src, rows, cols):
    height, width = src.block_shapes[0]
    if height * width * np.dtype(src.dtypes[0]).itemsize > LIMIT:
        raise ValueError("TIFF block exceeds the decode budget")
    blocks = {}
    for i, (row, col) in enumerate(zip(rows, cols, strict=True)):
        key = (int(row) // height, int(col) // width)
        blocks.setdefault(key, []).append(i)
    if len(blocks) > 64:
        raise ValueError("Too many TIFF blocks for a field measurement")
    spans = []
    for y, x in blocks:
        # AWS stores the full-resolution TIFF block index in the header.
        offset, length = (src.get_tag_item(f"BLOCK_{tag}_{x}_{y}", "TIFF", bidx=1)
                          for tag in ("OFFSET", "SIZE"))
        if not offset or not length or int(offset) <= 0:
            raise ValueError("Missing TIFF block index")
        spans.append((int(offset), int(offset) + int(length)))
    return blocks, spans


def read_values(client, url, rows, cols, shape, dtype, grid=None):
    """Read native pixels, optionally checking a known point grid and its CRS."""
    rows, cols = np.asarray(rows), np.asarray(cols)
    if (len(shape) != 2 or min(shape) < 1 or max(shape) > 65536
            or rows.shape != cols.shape or not 0 < rows.size <= 65536
            or any(indices.ndim != 1 or indices.dtype.kind not in "iu"
                   or indices.min() < 0 or indices.max() >= length
                   for indices, length in zip((rows, cols), shape))):
        raise ValueError("Expected paired integer indices within the image")
    header, receipt = client.range(url, 0, HEADER - 1)
    size = receipt["size"]
    if len(header) != HEADER or not receipt["modified"] or not HEADER <= size <= 8 * 2**30:
        raise ValueError("Incomplete TIFF header, file size or timestamp")

    # Keep GDAL offline. Only the requested blocks occupy space in this sparse file.
    with TemporaryDirectory() as directory:
        path = Path(directory) / "measurement.tif"
        with path.open("wb") as out:
            out.write(header)
            out.truncate(size)
        with rasterio.open(path, driver="GTiff", GEOREF_SOURCES="INTERNAL") as src:
            if src.shape != tuple(shape) or src.dtypes != (dtype,):
                raise ValueError("TIFF dimensions or sample type disagree with the expected grid")
            if grid is not None:
                epsg, transform = grid
                if (not src.crs or src.crs.to_epsg() != epsg or src.tags().get("AREA_OR_POINT") != "Point"
                        or not src.transform.almost_equals(transform, precision=1e-10)):
                    raise ValueError("Unexpected terrain coordinate system or pixel registration")
            blocks, spans = _blocks(src, rows, cols)
        with path.open("r+b") as out:
            for start, stop in _ranges(spans, size):
                data, _ = client.range(url, start, stop - 1)
                if len(data) != stop - start:
                    raise ValueError("Incomplete TIFF block")
                out.seek(start)
                out.write(data)
        values = np.empty(rows.size, dtype=dtype)
        with rasterio.open(path, driver="GTiff", GEOREF_SOURCES="INTERNAL") as src:
            for (y, x), indices in blocks.items():
                window = src.block_window(1, y, x)
                data = src.read(1, window=window)
                values[indices] = data[rows[indices] - int(window.row_off), cols[indices] - int(window.col_off)]
            if not np.isfinite(values).all() or (src.nodata is not None and (values == src.nodata).any()):
                raise ValueError("Missing TIFF sample")
        return values


def read_dn(client, url, rows, cols, shape):
    """Return uint16 DN in request order. Row and column numbers start at zero."""
    dn = read_values(client, url, rows, cols, shape, "uint16")
    if (dn == 0).any() or (dn == 65535).any():
        raise ValueError("Missing or saturated GRD sample")
    return dn
