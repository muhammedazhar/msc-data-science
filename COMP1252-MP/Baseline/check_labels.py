"""Check that the labels line up with the imagery, in place and in time.

For every usable sample the script measures the fall in NDVI between the two
dates inside each clear-cut labelled for that pair, and in a ring 30 to 120 m
around it. It does the same for clear-cuts of the same block that were
labelled before the first date or after the second. If the polygons and the
dates mean what build_samples.py assumes, only the first set should show a
larger fall inside than around.

    python check_labels.py [--cache DIR]

Writes Results/label_check.json.
"""

import argparse
import collections
import json
from datetime import date
from pathlib import Path

import numpy as np
from rasterio.features import rasterize
from rasterio.transform import from_origin
from shapely.geometry import box

import build_samples
import common as c
from train import load_samples


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--cache", type=Path, default=c.HERE / "cache")
    args = parser.parse_args()
    manifest = c.load_manifest()
    info = {s["id"]: s for s in manifest["samples"]}
    records = {tile: build_samples.load_annotations(tile)[0] for tile in c.SOURCES}

    found = collections.defaultdict(list)
    for s in load_samples(args.cache):
        m = info[s.id]
        pre, post = date.fromisoformat(m["pre"]), date.fromisoformat(m["post"])
        left, bottom, right, top = c.block_bounds(manifest["tiles"][m["tile"]]["origin"], m["row"], m["col"])
        x = c.features(np.asarray(s.pre), np.asarray(s.post))
        drop = x[c.NDVI_PRE] - x[c.NDVI_POST]
        height, width = s.shape
        for r in records[m["tile"]]:
            g = r["geometry"]
            if not g.intersects(box(left, bottom, right, top)):
                continue
            kind = ("labelled for the pair" if pre < r["date"] <= post else
                    "labelled earlier" if r["date"] <= pre else "labelled later")
            x0, y0, x1, y1 = g.buffer(130).bounds
            col0, row0 = max(0, int((x0 - left) // 10)), max(0, int((top - y1) // 10))
            col1, row1 = min(width, int((x1 - left) // 10) + 1), min(height, int((top - y0) // 10) + 1)
            shape = (row1 - row0, col1 - col0)
            transform = from_origin(left + 10 * col0, top - 10 * row0, 10, 10)
            window = np.s_[row0:row1, col0:col1]
            ring_shape = g.buffer(120).difference(g.buffer(30))
            inside = rasterize([(g, 1)], out_shape=shape, transform=transform, dtype="uint8").astype(bool)
            ring = rasterize([(ring_shape, 1)], out_shape=shape, transform=transform, dtype="uint8").astype(bool)
            inside, ring = inside & s.valid[window], ring & s.valid[window]
            if inside.sum() >= 3 and ring.sum() >= 3:
                found[kind].append((drop[window][inside].mean(), drop[window][ring].mean()))

    out = {}
    for kind, pairs in sorted(found.items()):
        inside, ring = np.array(pairs).T
        out[kind] = dict(clear_cuts=len(pairs),
                         median_ndvi_fall_inside=round(float(np.median(inside)), 3),
                         median_ndvi_fall_in_ring=round(float(np.median(ring)), 3),
                         share_inside_exceeds_ring_by_0_05=round(float(np.mean(inside - ring > 0.05)), 3))
    c.RESULTS.mkdir(exist_ok=True)
    (c.RESULTS / "label_check.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
