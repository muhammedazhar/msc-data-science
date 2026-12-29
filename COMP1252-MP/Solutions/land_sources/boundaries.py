"""Sample inferred Fields of the World 2025 outlines. These are not legal parcels."""
from io import RawIOBase
from math import isfinite


VECTOR = "https://data.source.coop/ftw/global-data-2e/vector/2025/zone={0}/utm{0}.parquet"
MIB = 2**20


class _Ranges(RawIOBase):
    """Give PyArrow a seekable view of a large file with a strict per-point limit."""
    def __init__(self, client, url):
        self.client, self.url = client, url
        header, meta = client.range(url, 0, 3)
        if header != b"PAR1":
            raise ValueError("Unexpected FTW file")
        self.size = meta["size"]
        self.position = 0
        self.remaining = 16 * MIB - len(header)

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=0):
        position = (0, self.position, self.size)[whence] + offset
        if not 0 <= position <= self.size:
            raise ValueError("Outside FTW file")
        self.position = position
        return position

    def read(self, size=-1):
        if size < 0 or size > self.remaining:
            raise ValueError("FTW range budget exceeded")
        self.remaining -= size
        parts = []
        while size:
            count = min(size, 8 * MIB)
            parts.append(self.client.range(self.url, self.position, self.position + count - 1)[0])
            self.position += count
            size -= count
        return b"".join(parts)


def _candidate_rows(file, lon, lat):
    # Skip whole row groups using the footer. Read only bounding boxes until
    # a group has a possible match, as one geometry column can exceed 8 MiB.
    for index in range(file.num_row_groups):
        group = file.metadata.row_group(index)
        stats = {group.column(i).path_in_schema: group.column(i).statistics
                 for i in range(group.num_columns)}
        if any(not stats.get(k) or not stats[k].has_min_max
               for k in ("bbox.xmin", "bbox.xmax", "bbox.ymin", "bbox.ymax")):
            raise ValueError("Missing FTW spatial index")
        if not (stats["bbox.xmin"].min <= lon <= stats["bbox.xmax"].max
                and stats["bbox.ymin"].min <= lat <= stats["bbox.ymax"].max):
            continue
        if group.num_rows > 16384 or group.total_byte_size > 64 * MIB:
            raise ValueError("Unexpected FTW group size")
        boxes = file.read_row_group(index, columns=["bbox"], use_threads=False)
        rows = [i for i, box in enumerate(boxes["bbox"].to_pylist())
                if box["xmin"] <= lon <= box["xmax"] and box["ymin"] <= lat <= box["ymax"]]
        if rows:
            table = file.read_row_group(index, columns=["geometry", "metrics:area"], use_threads=False)
            for row in rows:
                yield table["geometry"][row].as_py(), table["metrics:area"][row].as_py()


def fields(client, lon, lat):
    """Trace a unique predicted outline containing an East Anglia probe, if any."""
    try:
        from pyarrow.parquet import ParquetFile
    except ImportError:
        raise ValueError("Install the project PyArrow dependency for predicted fields") from None
    from shapely import Point, from_wkb
    from shapely.geometry import mapping

    if not -6 <= lon < 6 or not 49 <= lat <= 56:
        raise ValueError("Outside supported English zones")
    url = VECTOR.format(30 if lon < 0 else 31)
    point = Point(lon, lat)
    matches = []
    with _Ranges(client, url) as stream:
        file = ParquetFile(stream, pre_buffer=False)
        if not {"geometry", "metrics:area", "bbox"} <= set(file.schema_arrow.names):
            raise ValueError("Unexpected FTW schema")
        for wkb, area in _candidate_rows(file, lon, lat):
            shape = from_wkb(wkb, on_invalid="ignore")
            if (shape is None or shape.geom_type not in ("Polygon", "MultiPolygon")
                    or not shape.is_valid or not isfinite(area) or area <= 0):
                raise ValueError("Invalid FTW outline")
            if shape.covers(point):
                matches.append((mapping(shape), area))
    outline, area = matches[0] if len(matches) == 1 else (None, None)
    return {"year": 2025, "matches": len(matches), "geometry": outline, "area_m2": area}
