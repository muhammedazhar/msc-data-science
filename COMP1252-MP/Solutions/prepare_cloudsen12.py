#!/usr/bin/env python3
"""Check training separation and cache fixed 20 m crops for cloud segmentation."""

import argparse
from collections import Counter
from functools import lru_cache
import math
import os
from pathlib import Path

import benchmark_cloudsen12 as baseline
import download_cloudsen12 as data
import download_cloudsen12_train as train
from download_cloudsen12 import require

CACHE = train.ROOT / "crops"
SIDE = 48
SEED = 1252
ROSTER_SHA256 = "3ffd7c7fc7ba56be0b90e605aa4b0287078d9cfa9e7e25302b434f3ef741210f"
# Binary, little-endian float32 arrays. Ten input bands and four label counts.
SHAPE = (14, SIDE, SIDE)
SAMPLE_BYTES = math.prod(SHAPE)*4
SHARDS = [range(i, min(i+8, len(train.BATCHES))) for i in range(0, len(train.BATCHES), 8)]


@lru_cache(None)
def to_wgs84(crs):
    from pyproj import Transformer
    return Transformer.from_crs(crs, "EPSG:4326", always_xy=True)


def footprint(row):
    """Conservative enclosing circle for the 5.09 or 20 km square in each UTM zone."""
    x, dx, a, y, b, dy = row["stac:geotransform"]
    size = row["real_proj_shape"]
    require((dx, dy, a, b) == (10, -10, 0, 0) and size in (509, 2000), "Unexpected grid")
    lon, lat = to_wgs84(row["stac:crs"]).transform(x+5*size, y-5*size)
    return lon, lat, 4 if size == 509 else 15


def nearby(site, others):
    """Compare great-circle distances in km, including across UTM zones and 180°."""
    import numpy as np
    x, y, radius = site
    lon, lat, radii = others
    h = (np.sin(np.radians((lat-y)/2))**2 + np.cos(np.radians(lat)) *
         math.cos(math.radians(y)) * np.sin(np.radians((lon-x)/2))**2)
    return bool((12742*np.arcsin(np.sqrt(np.clip(h, 0, 1))) <= radius+radii+1).any())


def exclusions(training, held):
    import numpy as np

    products = {r["s2_id"] for r in held}
    sites = {}
    for row in training + held:
        key = row["roi_id"]
        location = (row["stac:geotransform"], row["stac:crs"], row["real_proj_shape"])
        require(sites.setdefault(key, location) == location, "Location changed within a region")
    other = {r["roi_id"]: r for r in held}
    centres = np.asarray([footprint(r) for r in other.values()]).T
    regions = {r["roi_id"]: r for r in training}
    shared = {r["roi_id"] for r in training if r["s2_id"] in products or r["roi_id"] in other}
    near = {key for key, row in regions.items() if nearby(footprint(row), centres)}
    blocked = shared | near
    excluded = {}
    for row in training:
        if row["roi_id"] in blocked:
            excluded[row["tortilla:id"]] = "held_region_or_product"
        elif row["s2_id"].split("_")[3] >= "N0400":
            excluded[row["tortilla:id"]] = "processing_baseline"
    return excluded, {"shared_regions_or_products": len(shared), "nearby_regions": len(near),
                      "excluded_regions_before_baseline_check": len(shared | near)}


def plan(root):
    # Only catalogue metadata is read for validation/test. No outcomes or label fractions.
    rows = [r for part in train.PARTS for r in train.roster(root, part)]
    held = [r for r in train.read_index(root, 4) if r["tortilla:data_split"] != "train"]
    require(len(held) == 2887 and len({r["tortilla:id"] for r in rows}) == 9175,
            "Incomplete catalogue")
    excluded, counts = exclusions(rows, held)
    keep = [r for r in rows if r["tortilla:id"] not in excluded]
    require(len(keep) == 9014 and len({r["roi_id"] for r in keep}) == 2250
            and data.object_hash(keep) == ROSTER_SHA256, "Roster changed")
    return {**counts, "exclusion_counts": dict(Counter(excluded.values())),
            "excluded": excluded, "eligible": len(keep), "locations": 2250,
            "selection_sha256": ROSTER_SHA256,
            "eligible_by_size": dict(Counter(str(r["real_proj_shape"]) for r in keep))}


def windows(row):
    """Jitter one window in each of two or six strata, aligned to the original grid."""
    import numpy as np
    size = row["real_proj_shape"] // 2
    rng = np.random.default_rng(SEED + int(data.object_hash(row["tortilla:id"])[:12], 16))
    columns = 1 if size < 500 else 3
    for i in range(2):
        for j in range(columns):
            y = int(rng.integers(i*size//2, (i+1)*size//2-SIDE+1))
            x = int(rng.integers(j*size//columns, (j+1)*size//columns-SIDE+1))
            yield x*2, y*2


def features(inputs, valid):
    """A log transform preserves dark-surface contrast and the weak cirrus signal."""
    import numpy as np
    values = np.log1p(inputs * 50) - 2
    values[..., 7] = np.log1p(inputs[..., 7] * 1000) - 1
    values[~valid] = 0
    return np.ascontiguousarray(values.transpose(2, 0, 1), dtype="<f4")


def label_counts(target, valid):
    import numpy as np
    h, w = valid.shape
    require(target.shape == (2*h, 2*w) and
            np.all((target <= 3) | (target == 99) | (target == 255)), "Unexpected label grid")
    blocks = target.reshape(h, 2, w, 2)
    return np.stack([(blocks == n).sum(axis=(1, 3))*valid for n in range(4)]).astype("<f4")


def write_samples(path, row, stream):
    import numpy as np
    import rasterio
    from rasterio.windows import Window

    name = row["tortilla:id"]
    side = row["stac:raster_shape"][0]
    totals = []
    with rasterio.open(path / f"{name}-s2l1c.tif") as image, \
            rasterio.open(path / f"{name}-target.tif") as labels:
        for src, bands, dtype in ((image, data.BANDS, "uint16"), (labels, ("target",), "uint8")):
            require(src.driver == "GTiff" and src.descriptions == bands and
                    src.dtypes == (dtype,)*len(bands) and src.shape == (side, side) and
                    str(src.crs) == row["stac:crs"] and
                    list(src.transform.to_gdal()) == row["stac:geotransform"], "Unexpected raster")
        for x, y in windows(row):
            window = Window(x, y, SIDE*2, SIDE*2)
            inputs, valid = baseline.model_grid(image.read(baseline.BAND_NUMBERS, window=window))
            counts = label_counts(labels.read(1, window=window), valid)
            if counts.any():
                stream.write(features(inputs, valid).tobytes())
                stream.write(counts.tobytes())
                totals.append(counts.sum(axis=(1, 2), dtype=np.int64))
    return totals


def prepare(args):
    import numpy as np
    selection = data.json_read(args.output / "plan/metadata.json")
    source_hashes, samples = [], []
    image_count = 0
    hist = np.zeros(4, dtype=np.int64)
    crops = args.worker_output / "samples.bin"
    part = None
    with crops.open("xb") as out:
        for batch in SHARDS[args.batch]:
            source, start, end = train.BATCHES[batch]
            if part != source:
                part = source
                rows = train.roster(args.dataset, part)
            source_hashes.append(train.verify(args.dataset, batch, rows[start:end]))
            for row in rows[start:end]:
                name = row["tortilla:id"]
                if name in selection["excluded"]:
                    continue
                votes = write_samples(train.folder(args.dataset, batch), row, out)
                image_count += 1
                samples.append((name, len(votes)))
                for counts in votes:
                    hist += counts
    n = sum(n for _, n in samples)
    require(crops.stat().st_size == n*SAMPLE_BYTES, "Incomplete crop cache")
    return {"samples": n, "images": image_count, "empty_images": sum(k == 0 for _, k in samples),
            "class_counts": hist.tolist(), "samples_sha256": data.digest(crops),
            "source_sha256": source_hashes, "sample_order_sha256": data.object_hash(samples)}


def implementation():
    return data.object_hash([data.digest(p) for p in
                             (__file__, train.__file__, data.__file__, baseline.__file__)])


def cache_info(root):
    counts, hashes = [], []
    identity = implementation()
    for number in range(len(SHARDS)):
        path = root / f"{number:02d}"
        receipt = data.json_read(path / "metadata.json")
        require(receipt["implementation"] == identity and
                receipt["samples_sha256"] == data.digest(path / "samples.bin") and
                receipt["samples"]*SAMPLE_BYTES == (path / "samples.bin").stat().st_size,
                "Changed training samples")
        counts.append(receipt["samples"])
        hashes.append(receipt["samples_sha256"])
    return counts, data.object_hash(hashes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=train.TRAIN)
    parser.add_argument("--output", type=Path, default=CACHE)
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--batch", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    identity = implementation()
    if args.worker_output:
        os.nice(10)
        record = plan(args.dataset) if args.batch == -1 else prepare(args)
        data.finish(args.worker_output, {"implementation": identity, **record})
        return
    total = 0
    for n in range(-1, len(SHARDS)):
        path = args.output / ("plan" if n == -1 else f"{n:02d}")
        if not path.exists():
            data.guarded_batch(__file__, path, n)
        record = data.json_read(path / "metadata.json")
        require(record["implementation"] == identity, "Preparation code changed")
        if n == -1:
            for key, value in plan(args.dataset).items():
                require(record[key] == value, "Training separation changed")
        else:
            total += record["images"]
    counts, checksum = cache_info(args.output)
    require(total == 9014, "Incomplete preparation")
    print(f"Verified {sum(counts)} crops from {total} eligible images, SHA-256 {checksum}")


if __name__ == "__main__":
    main()
