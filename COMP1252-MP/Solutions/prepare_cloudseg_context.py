#!/usr/bin/env python3
"""Add wider training views without changing the measured 20 m cells or split."""

import argparse
from collections import Counter
import os
from pathlib import Path

import download_cloudsen12 as data
from download_cloudsen12 import require
import prepare_cloudsen12 as prep
from prepare_cloudsen12 import train

ROOT = train.ROOT.parent / "segmentation-v2"
CACHE = ROOT / "context"
V1 = data.ROOT / "Docs/Reviews/CloudSegmentationV1"
STRIDES = (2, 4)


def windows(row):
    """One view at each stride per small patch, three per stride for large patches."""
    import numpy as np

    size = row["real_proj_shape"] // 2
    rng = np.random.default_rng([20261223, int(data.object_hash(row["tortilla:id"])[:8], 16)])
    columns = 1 if size < 500 else 3
    for stride in STRIDES:
        extent = stride*(prep.SIDE-1)+1
        for j in range(columns):
            x = int(rng.integers(j*size//columns, (j+1)*size//columns-extent+1))
            y = int(rng.integers(0, size-extent+1))
            yield 2*x, 2*y, stride, 2*extent


def sample_grid(array, stride):
    """Keep the four original 10 m pixels together, including at a class boundary."""
    import numpy as np

    starts = 2*stride*np.arange(prep.SIDE)
    indices = np.stack([starts, starts+1], axis=1).ravel()
    return array[..., indices[:, None], indices]


def write_views(path, row, stream):
    import numpy as np
    import rasterio
    from rasterio.windows import Window

    name = row["tortilla:id"]
    totals = []
    # File hashes and grid checks were recorded when the native V1 crops were made.
    with rasterio.open(path / f"{name}-s2l1c.tif") as image, \
            rasterio.open(path / f"{name}-target.tif") as labels:
        require(image.descriptions == data.BANDS and labels.descriptions == ("target",)
                and image.crs == labels.crs and image.transform == labels.transform
                and image.shape == labels.shape == tuple(row["stac:raster_shape"]),
                "Misaligned training rasters")
        for x, y, stride, length in windows(row):
            view = Window(x, y, length, length)
            dn = sample_grid(image.read(prep.baseline.BAND_NUMBERS, window=view), stride)
            target = sample_grid(labels.read(1, window=view), stride)
            inputs, valid = prep.baseline.model_grid(dn)
            counts = prep.label_counts(target, valid)
            if counts.any():
                stream.write(prep.features(inputs, valid).tobytes())
                stream.write(counts.tobytes())
                totals.append((stride, counts.sum(axis=(1, 2), dtype=np.int64)))
    return totals


def prepare(args):
    import numpy as np

    excluded = data.json_read(args.cache / "plan/metadata.json")["excluded"]
    native = data.json_read(args.cache / f"{args.batch:02d}/metadata.json")
    histogram = np.zeros(4, dtype=np.int64)
    counts, sources, empty, images = Counter(), [], 0, 0
    part = None
    samples = args.worker_output / "samples.bin"
    with samples.open("xb") as out:
        for batch in prep.SHARDS[args.batch]:
            source, start, end = train.BATCHES[batch]
            if part != source:
                part = source
                rows = train.roster(args.dataset, part)
            sources.append(train.verify(args.dataset, batch, rows[start:end]))
            for row in rows[start:end]:
                if row["tortilla:id"] in excluded:
                    continue
                views = write_views(train.folder(args.dataset, batch), row, out)
                images += 1
                empty += not views
                for stride, votes in views:
                    counts[str(stride)] += 1
                    histogram += votes
    require(sources == native["source_sha256"] and images == native["images"],
            "Training inputs differ from V1")
    require(samples.stat().st_size == sum(counts.values())*prep.SAMPLE_BYTES, "Incomplete views")
    return {"images": images, "images_without_views": empty, "samples": sum(counts.values()),
            "strides": dict(counts), "class_counts": histogram.tolist(),
            "samples_sha256": data.digest(samples), "source_sha256": sources,
            "implementation": data.digest(__file__), "selection_sha256": prep.ROSTER_SHA256}


def check_native(cache):
    old = data.json_read(V1 / "data.json")
    manifest = data.json_read(cache / "plan/metadata.json")
    counts, digest = prep.cache_info(cache)
    require(digest == old["samples_sha256"] and
            manifest["selection_sha256"] == prep.ROSTER_SHA256 == old["selection"]["selection_sha256"]
            and data.object_hash(manifest["excluded"]) == old["exclusions_sha256"],
            "Original training selection or crops differ")
    return counts, digest


def check_context(root):
    records = []
    for i in range(len(prep.SHARDS)):
        path = root / f"{i:02d}"
        record = data.json_read(path / "metadata.json")
        require(record["implementation"] == data.digest(__file__) and
                record["selection_sha256"] == prep.ROSTER_SHA256 and
                record["samples_sha256"] == data.digest(path / "samples.bin") and
                (path / "samples.bin").stat().st_size == record["samples"]*prep.SAMPLE_BYTES,
                "Changed context preparation or training views")
        records.append(record)
    old = data.json_read(V1 / "data.json")
    require(sum(r["images"] for r in records) == old["prepared"] and
            data.object_hash([h for r in records for h in r["source_sha256"]]) == old["file_sets_sha256"],
            "Training roster or source files changed")
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=train.TRAIN)
    parser.add_argument("--cache", type=Path, default=prep.CACHE)
    parser.add_argument("--output", type=Path, default=CACHE)
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--batch", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker_output:
        os.nice(10)
        data.finish(args.worker_output, prepare(args))
        return
    check_native(args.cache)
    for i in range(len(prep.SHARDS)):
        path = args.output / f"{i:02d}"
        if not path.exists():
            data.guarded_batch(__file__, path, i)
    records = check_context(args.output)
    print(f"Verified {sum(r['samples'] for r in records)} additional training views.")


if __name__ == "__main__":
    main()
