"""Turn the published clear-cut annotations into a fixed list of samples.

A sample is one 10.24 km block of a Sentinel-2 tile seen on two dates, with
the clear-cuts that were first annotated between those dates as its label.
The script writes manifest.json, which the other scripts read. It needs the
network only to look up which scenes the public archive holds.

    python build_samples.py
"""

import collections
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import numpy as np
import pyproj
import shapely
from rasterio.features import rasterize
from rasterio.transform import from_origin
from shapely.geometry import box, shape

import common as c

TO_UTM = pyproj.Transformer.from_crs("EPSG:4326", f"EPSG:{c.EPSG}", always_xy=True)


def get(url):
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read()


def to_utm(geometry):
    def project(xy):
        x, y = TO_UTM.transform(xy[:, 0], xy[:, 1])
        return np.column_stack([x, y])
    projected = shapely.transform(geometry, project)
    return projected if projected.is_valid else shapely.make_valid(projected)


def load_annotations(tile):
    """Read every usable record of a tile: (date, UTM geometry, file, index)."""
    records, skipped = [], collections.Counter()
    for name in c.SOURCES[tile]:
        features = json.loads((c.ANNOTATIONS / name).read_text())["features"]
        for index, feature in enumerate(features):
            text = (feature["properties"].get("img_date") or "").replace("/", "-")[:10]
            if feature["geometry"] is None or not re.fullmatch(r"\d{4}-\d\d-\d\d", text):
                skipped["no geometry or date"] += 1
                continue
            records.append(dict(date=date.fromisoformat(text), file=name, index=index,
                                geometry=to_utm(shape(feature["geometry"]))))
    return records, skipped


def list_scenes(tile, months):
    """Scene names in the archive for each (year, month) of a tile."""
    zone, band, square = tile[:2], tile[2], tile[3:]
    names = []
    for year, month in sorted(months):
        prefix = f"{c.ARCHIVE_PREFIX}/{zone}/{band}/{square}/{year}/{month}/"
        xml = get(f"{c.ARCHIVE}/?list-type=2&delimiter=/&prefix={prefix}")
        for element in ET.fromstring(xml).iter():
            if element.tag.endswith("}Prefix") and element.text != prefix:
                names.append(element.text.rstrip("/"))
    return names


def describe(path):
    """Read the metadata of one scene version from its STAC record."""
    name = path.rsplit("/", 1)[1]
    p = json.loads(get(f"{c.ARCHIVE}/{path}/{name}.json"))["properties"]
    baseline = p["s2:processing_baseline"]
    # From baseline 04.00 the digital numbers carry a +1000 offset unless the
    # archive has already removed it. Older baselines carry none.
    offset = 1000 if float(baseline) >= 4.0 and not p.get("earthsearch:boa_offset_applied") else 0
    return dict(name=name, path=path, baseline=baseline, offset=offset,
                product=p["s2:product_uri"], sensed=p["datetime"],
                cloud_cover=round(p["eo:cloud_cover"], 2),
                nodata_percent=round(p["s2:nodata_pixel_percentage"], 2))


def main():
    manifest = dict(
        config=dict(max_gap_days=c.MAX_GAP_DAYS, block_pixels=c.BLOCK, seed=c.SEED,
                    bands=c.BANDS, invalid_scl=list(c.INVALID_SCL),
                    folds=c.FOLDS,
                    archive=f"{c.ARCHIVE}/{c.ARCHIVE_PREFIX}", epsg=c.EPSG),
        tiles={}, scenes={}, pairs=[], samples=[], summary={})
    blocks = {}   # (tile, row, col) -> ground box, for every block with a sample

    for tile in c.SOURCES:
        records, skipped = load_annotations(tile)
        dates = sorted({r["date"] for r in records})

        # Which annotated dates does the archive hold?
        months = {(d.year, d.month) for d in dates}
        by_date = collections.defaultdict(list)
        for path in list_scenes(tile, months):
            stamp = path.rsplit("/", 1)[1].split("_")[2]
            by_date[date(int(stamp[:4]), int(stamp[4:6]), int(stamp[6:]))].append(path)
        wanted = sorted(p for d in dates for p in by_date.get(d, []))
        with ThreadPoolExecutor(8) as pool:
            described = dict(zip(wanted, pool.map(describe, wanted)))
        series = []
        for d in dates:
            versions = [described[p] for p in by_date.get(d, [])]
            # Keep one processing baseline per date, the oldest, so that a
            # scene is never a mix of two processing versions. Versions of
            # one baseline are parts of the same pass and are mosaicked.
            if versions:
                oldest = min(v["baseline"] for v in versions)
                versions = sorted((v for v in versions if v["baseline"] == oldest),
                                  key=lambda v: v["nodata_percent"])
                manifest["scenes"][c.scene_key(tile, d.isoformat())] = dict(
                    tile=tile, date=d.isoformat(), versions=versions)
                series.append(d)
        missing = [d.isoformat() for d in dates if d not in series]

        # The tile grid comes from the first scene's own header.
        import rasterio
        first = manifest["scenes"][c.scene_key(tile, series[0].isoformat())]["versions"][0]
        with rasterio.Env(**c.GDAL_ENV), rasterio.open(f"{c.ARCHIVE}/{first['path']}/B04.tif") as ds:
            assert ds.width == ds.height == c.TILE_PIXELS and ds.crs.to_epsg() == c.EPSG
            assert ds.block_shapes[0] == (c.BLOCK, c.BLOCK) and ds.transform.a == 10.0
            origin = (ds.transform.c, ds.transform.f)
        manifest["tiles"][tile] = dict(origin=origin, pixels=c.TILE_PIXELS)
        extent = box(origin[0], origin[1] - 10 * c.TILE_PIXELS,
                     origin[0] + 10 * c.TILE_PIXELS, origin[1])

        usable = collections.Counter()
        for pre, post in zip(series, series[1:]):
            gap = (post - pre).days
            new = [r for r in records if pre < r["date"] <= post]
            if gap > c.MAX_GAP_DAYS:
                usable["interval too long"] += len(new)
                continue
            manifest["pairs"].append(dict(tile=tile, pre=pre.isoformat(), post=post.isoformat(),
                                          gap_days=gap, polygons=len(new)))
            for r in new:
                usable["outside the tile" if not r["geometry"].intersects(extent)
                       else "in a pair"] += 1
            n_blocks = -(-c.TILE_PIXELS // c.BLOCK)
            for row in range(n_blocks):
                for col in range(n_blocks):
                    bounds = c.block_bounds(origin, row, col)
                    inside = [r for r in new if r["geometry"].intersects(box(*bounds))]
                    if not inside:
                        continue
                    x, y, w, h = c.block_window(row, col)
                    transform = from_origin(bounds[0], bounds[3], 10, 10)
                    ids = rasterize([(r["geometry"], i + 1) for i, r in enumerate(inside)],
                                    out_shape=(h, w), transform=transform, dtype="uint16")
                    drawn = sorted(set(np.unique(ids)) - {0})
                    if not drawn:
                        continue
                    blocks[(tile, row, col)] = box(*bounds)
                    manifest["samples"].append(dict(
                        id=c.sample_id(tile, post.isoformat(), row, col), tile=tile,
                        pre=pre.isoformat(), post=post.isoformat(), row=row, col=col,
                        polygons=[[inside[i - 1]["file"], inside[i - 1]["index"]] for i in drawn],
                        positive_pixels=int(np.count_nonzero(ids))))
        first_date = sum(r["date"] <= series[0] for r in records)
        manifest["summary"][tile] = dict(
            records=len(records), skipped=dict(skipped), annotated_dates=len(dates),
            dates_in_archive=len(series), dates_missing_from_archive=missing,
            polygons_on_or_before_first_date=first_date, polygons=dict(usable))

    # Location groups: a block is a group, and blocks of the two tiles that
    # cover the same ground are merged, so no ground is shared between splits.
    keys = sorted(blocks)
    parent = {k: k for k in keys}

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if a[0] != b[0] and blocks[a].intersection(blocks[b]).area > 0:
                ra, rb = find(a), find(b)
                parent[max(ra, rb)] = min(ra, rb)
    members = collections.defaultdict(list)
    for k in keys:
        members[find(k)].append(k)
    group_of = {}
    for group in members.values():
        group_id = "+".join(f"{t}-r{r:02d}-c{col:02d}" for t, r, col in sorted(group))
        for k in group:
            group_of[k] = group_id
    for s in manifest["samples"]:
        s["group"] = group_of[(s["tile"], s["row"], s["col"])]
        s["fold"] = c.fold_for(s["group"])

    # No ground may be shared between two folds.
    fold_of = {k: c.fold_for(g) for k, g in group_of.items()}
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if fold_of[a] != fold_of[b]:
                assert blocks[a].intersection(blocks[b]).area == 0, (a, b)

    table = collections.defaultdict(collections.Counter)
    for s in manifest["samples"]:
        t = table[s["fold"]]
        t["samples"] += 1
        t["polygon_parts"] += len(s["polygons"])
        t["positive_pixels"] += s["positive_pixels"]
    for fold, groups in collections.Counter(c.fold_for(g) for g in set(group_of.values())).items():
        table[fold]["groups"] = groups
    manifest["summary"]["folds"] = {str(k): dict(v) for k, v in sorted(table.items())}
    manifest["summary"]["scene_dates"] = len(manifest["scenes"])

    c.MANIFEST.write_text(json.dumps(manifest, indent=1) + "\n")
    json.dump(manifest["summary"], sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main()
