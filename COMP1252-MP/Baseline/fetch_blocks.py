"""Download the image blocks listed in manifest.json into a local cache.

Step 1 reads the 20 m scene classification of every block on both dates,
draws the label raster and decides which samples are usable.
Step 2 reads the seven reflectance bands, for the usable samples only.
Finished files are skipped, so an interrupted run can be started again.

    python fetch_blocks.py [--cache DIR] [--workers 12]

The cache (about 11 GB) is not part of the repository. samples.csv, written
next to this script, records what was kept and why the rest was dropped.
"""

import argparse
import collections
import csv
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.windows import Window

import build_samples
import common as c


def block_name(tile, day, row, col):
    return f"{tile}_{day}_r{row:02d}_c{col:02d}.npy"


def save(path, array):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(f".{os.getpid()}.tmp.npy")
    np.save(temporary, array)
    temporary.replace(path)


class Scene:
    """Lazy handles to the files of one scene date (one or two versions)."""

    def __init__(self, scene, origin):
        self.scene, self.origin, self.open = scene, origin, {}

    def read(self, version, band, window):
        key = (version, band)
        if key not in self.open:
            v = self.scene["versions"][version]
            ds = rasterio.open(f"{c.ARCHIVE}/{v['path']}/{band}.tif")
            pixel = 10 if band in c.BANDS_10M else 20
            assert (ds.transform.c, ds.transform.f) == tuple(self.origin), v["name"]
            assert ds.transform.a == pixel and ds.width == c.TILE_PIXELS * 10 // pixel
            self.open[key] = ds
        data = self.open[key].read(1, window=window)
        offset = self.scene["versions"][version]["offset"]
        if offset and band != "SCL":   # remove the +1000 of newer baselines, keep 0 as no data
            data = np.where(data > 0, np.maximum(data.astype(np.int32) - offset, 1), 0).astype(np.uint16)
        return data

    def close(self):
        for ds in self.open.values():
            ds.close()


def fetch_scene(args):
    """Read one scene's blocks. kind is 'scl' or 'bands'."""
    cache, manifest, key, blocks, kind = args
    scene = manifest["scenes"][key]
    tile, day = scene["tile"], scene["date"]
    done = 0
    with rasterio.Env(**c.GDAL_ENV):
        handles = Scene(scene, manifest["tiles"][tile]["origin"])
        for row, col in sorted(blocks):
            name = block_name(tile, day, row, col)
            target = cache / kind / name
            if target.exists():
                continue
            x, y, w, h = c.block_window(row, col)
            w20 = Window(x // 2, y // 2, w // 2, h // 2)
            fill_path = cache / "fill" / name
            if kind == "scl":
                scl = handles.read(0, "SCL", w20)
                if (scl == 0).any() and len(scene["versions"]) > 1:
                    # The pass was delivered in two parts: fill gaps from the other.
                    other = handles.read(1, "SCL", w20)
                    fill = (scl == 0) & (other != 0)
                    if fill.any():
                        scl[fill] = other[fill]
                        save(fill_path, fill)
                save(target, scl)
            else:
                fill = np.load(fill_path) if fill_path.exists() else None
                out = np.zeros((len(c.BANDS), h, w), np.uint16)
                for i, band in enumerate(c.BANDS):
                    ten = band in c.BANDS_10M
                    window = Window(x, y, w, h) if ten else w20
                    data = handles.read(0, band, window)
                    if fill is not None:
                        where = c.upsample2(fill) if ten else fill
                        data[where] = handles.read(1, band, window)[where]
                    out[i] = data if ten else c.upsample2(data)
                save(target, out)
            done += 1
        handles.close()
    return key, done


def run(cache, manifest, wanted, kind, workers):
    jobs = [(cache, manifest, key, blocks, kind) for key, blocks in sorted(wanted.items())]
    total = sum(len(b) for b in wanted.values())
    print(f"{kind}: {total} blocks of {len(jobs)} scene dates", flush=True)
    with ThreadPoolExecutor(workers) as pool:
        for n, (key, done) in enumerate(pool.map(fetch_scene, jobs), 1):
            if n % 10 == 0 or n == len(jobs):
                print(f"  {n}/{len(jobs)} scene dates", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--cache", type=Path, default=c.HERE / "cache")
    parser.add_argument("--workers", type=int, default=12)
    args = parser.parse_args()
    cache, manifest = args.cache, c.load_manifest()
    samples = manifest["samples"]

    def wanted(chosen):
        need = collections.defaultdict(set)
        for s in chosen:
            for day in (s["pre"], s["post"]):
                need[c.scene_key(s["tile"], day)].add((s["row"], s["col"]))
        return need

    run(cache, manifest, wanted(samples), "scl", args.workers)

    geometry = {}
    for tile in c.SOURCES:
        for r in build_samples.load_annotations(tile)[0]:
            geometry[(r["file"], r["index"])] = r["geometry"]

    rows, used = [], []
    for s in samples:
        origin = manifest["tiles"][s["tile"]]["origin"]
        left, _, _, top = c.block_bounds(origin, s["row"], s["col"])
        _, _, w, h = c.block_window(s["row"], s["col"])
        ids = rasterize([(geometry[tuple(p)], i + 1) for i, p in enumerate(s["polygons"])],
                        out_shape=(h, w), transform=from_origin(left, top, 10, 10), dtype="uint16")
        assert int(np.count_nonzero(ids)) == s["positive_pixels"]
        save(cache / "labels" / f"{s['id']}.npy", ids)
        scl = [np.load(cache / "scl" / block_name(s["tile"], day, s["row"], s["col"]))
               for day in (s["pre"], s["post"])]
        valid = c.valid_mask(scl[0]) & c.valid_mask(scl[1])
        fraction = float(valid.mean())
        valid_positive = int(np.count_nonzero((ids > 0) & c.upsample2(valid)))
        reason = ("" if fraction >= c.MIN_VALID_FRACTION and valid_positive else
                  "every labelled pixel is masked" if fraction >= c.MIN_VALID_FRACTION else
                  "under half the block is usable on both dates")
        if not reason:
            used.append(s)
        gap = (date.fromisoformat(s["post"]) - date.fromisoformat(s["pre"])).days
        rows.append([s["id"], s["tile"], s["pre"], s["post"], gap, s["row"], s["col"], s["fold"],
                     len(s["polygons"]), s["positive_pixels"], f"{fraction:.3f}", valid_positive,
                     "no" if reason else "yes", reason])
    with open(c.HERE / "samples.csv", "w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["id", "tile", "pre", "post", "gap_days", "row", "col", "fold", "polygon_parts",
                         "positive_pixels", "valid_fraction", "valid_positive_pixels", "used", "reason"])
        writer.writerows(rows)
    print(f"usable samples: {len(used)} of {len(samples)}", flush=True)

    run(cache, manifest, wanted(used), "bands", args.workers)
    print("done")


if __name__ == "__main__":
    main()
