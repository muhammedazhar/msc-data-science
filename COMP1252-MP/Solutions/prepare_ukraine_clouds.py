#!/usr/bin/env python3
"""Prepare matched Sentinel-2 windows for a cloud-only check on reviewed Ukrainian crops."""

import argparse
import json
import math
import os
from pathlib import Path

import assess_pixel_quality as qa
import benchmark_cloudsen12 as baseline
import download_cloudsen12 as data
from download_cloudsen12 import ROOT, require
from pixelqa_scene_metadata import CLOUD_BANDS, qa_scene_metadata
from verify_site09_migration import REPORT, SOURCES, local_product

OUTPUT = ROOT / "Datasets/CloudSEN12/segmentation-v2/ukraine-v1"
CASE = ROOT / "Docs/Reviews/ValidationSite09V40/timeline/case.json"
TRAINING = ROOT / "Datasets/CuratedPilot/v1/dataset/training_manifest.jsonl"
CASE_HASH = "1369a7b6fdf0489ce966676246d9f36584a42f5c9858d9c5eac1a7439b1379ce"
TRAINING_HASH = "138713e6a0b57e5491015fe42438d1a5d1702c68c753289bf52abb5caf7949aa"
BATCH = 8
CENTRE = slice(112, 144)
REGIONS = ("anchor_target", "anchor_context", "control", "control_context")


def roster():
    """Only the V40 timeline and the reviewed training locations. No forest test groups."""
    require(data.digest(CASE) == CASE_HASH and data.digest(TRAINING) == TRAINING_HASH,
            "Different forest selection")
    case = data.json_read(CASE)
    records = [("site-09", case)]
    groups = {case["group_id"]}
    for row in map(json.loads, TRAINING.read_text().splitlines()):
        other = data.json_read(ROOT / row["source_case_file"])
        require(row["split"] == other["split"] == "train" and row["group_id"] not in groups
                and all(other[k] == row[k] for k in ("event_id", "pair_id", "group_id"))
                and all(other["pair"][k] == row[k] for k in ("grid", "pre_date", "post_date"))
                and [(t["date"], t["scene_id"]) for t in other["timeline"]] ==
                [(t["date"], t["scene_id"]) for t in row["visibility_evidence"]["observations"]],
                "Unmatched training case")
        groups.add(row["group_id"])
        records.append((row["event_id"], other))
    rows = []
    for site, record in records:
        pair = record["pair"]
        endpoints = {pair["pre_date"]: "pre", pair["post_date"]: "post"}
        for t in record["timeline"]:
            obs = t["observation"]
            require(obs["grid"] == pair["grid"] and obs["scene_id"] == t["scene_id"]
                    and obs["config_id"] == baseline.POLICY and not obs["context_incomplete"]
                    and obs["scene_id"].split("_")[2][:8] == t["date"].replace("-", ""),
                    "Unexpected observation")
            rows.append(dict(index=len(rows), site=site, date=t["date"], scene=t["scene_id"],
                             role=endpoints.get(t["date"], "other"), observation=obs,
                             cache_sha256=data.digest(ROOT / obs["cache_path"])))
    require(len(groups) == 14 and len(case["timeline"]) == 13 and len(rows) == 149
            and len({(r["site"], r["date"]) for r in rows}) == len(rows)
            and sum(r["role"] != "other" for r in rows) == 28, "Incomplete timelines")
    return rows


def masks(path):
    import numpy as np
    from run_site09_controls import june_inputs

    bound, _ = june_inputs()
    require(bound["pair"]["grid"] == data.json_read(CASE)["pair"]["grid"], "Different site-09 grid")
    np.savez(path, **{k: bound["masks"][k] for k in REGIONS})


def context(grid):
    from affine import Affine

    west, south, east, north = grid["bounds"]
    require(grid["width"] == grid["height"] == 64 and east-west == north-south == 640
            and grid["transform"] == [10, 0, west, 0, -10, north], "Expected a 640 m square")
    # 112 cells of real imagery on each side of the 32-cell core.
    return dict(crs=grid["crs"], width=256, height=256,
                transform=Affine(20, 0, west-2240, 0, -20, north+2240))


def read_band(path, grid):
    """Use the frozen QA interpolation and validity rules with a wider native window."""
    import numpy as np
    import rasterio
    from affine import Affine
    from rasterio.enums import Resampling
    from rasterio.transform import array_bounds
    from rasterio.warp import reproject
    from rasterio.windows import Window, from_bounds

    transform = grid["transform"] * Affine.scale(.5)
    with rasterio.open(path) as src:
        require(src.crs == grid["crs"], "Wrong source CRS")
        window = from_bounds(*array_bounds(512, 512, transform), transform=src.transform)
        # Include one native cell on each side for bilinear interpolation.
        x, y = math.floor(window.col_off)-1, math.floor(window.row_off)-1
        window = Window(x, y, math.ceil(window.col_off+window.width)-x+1,
                        math.ceil(window.row_off+window.height)-y+1)
        require(max(window.width, window.height) <= 2048, "Unexpected native window")
        native = src.read(1, window=window, boundless=True, fill_value=0)
        options = dict(src_transform=src.window_transform(window), src_crs=src.crs,
                       dst_transform=transform, dst_crs=grid["crs"], num_threads=1, warp_mem_limit=16)
    values = np.empty((512, 512), dtype="float32")
    valid = np.empty_like(values, dtype="uint8")
    reproject(native, values, resampling=Resampling.bilinear, src_nodata=0, dst_nodata=np.nan, **options)
    reproject(((native > 0) & (native < 65535)).astype("uint8"), valid,
              resampling=Resampling.min, src_nodata=None, dst_nodata=0, **options)
    cells = (256, 2, 256, 2)
    good = (valid.astype(bool) & np.isfinite(values)).reshape(cells).all(axis=(1, 3))
    return values.reshape(cells).mean(axis=(1, 3)), good


def metadata(row):
    folder = SOURCES / row["scene"]
    if row["site"] == "site-09" and row["date"] in ("2018-05-22", "2018-06-01", "2018-06-21"):
        folder = local_product(data.json_read(REPORT / "publication" / row["date"] / "download.json"))
    meta = qa_scene_metadata(folder, ROOT)
    require(meta["metadata_usable"] and meta["cloud_model_usable"] and meta["scene_id"] == row["scene"]
            and meta["metadata_uid"] == row["observation"]["metadata_uid"]
            and meta["quantification_value"] == 10000, "Different Sentinel-2 source")
    return meta


def extract(row, path):
    import numpy as np

    obs = row["observation"]
    grid = context(obs["grid"])
    meta = metadata(row)
    quality = meta["quality_paths"]
    invalid = [p for k in ("nodata", "satura", "defect", "tecqua") for p in quality[k]]
    valid = ~qa.burn_paths(invalid, grid)
    inputs = np.empty((256, 256, len(CLOUD_BANDS)), dtype="float32")
    for i, name in enumerate(CLOUD_BANDS):
        values, good = read_band(ROOT / meta["cloud_band_paths"][name], grid)
        valid &= good
        inputs[..., i] = values / meta["quantification_value"]
    inputs[~valid] = 0
    with np.load(ROOT / obs["cache_path"], allow_pickle=False) as cache:
        saved = json.loads(str(cache["metadata"]))
        require(all(saved[k] == obs[k] for k in ("scene_id", "grid", "cache_key", "config_id",
                                                 "metadata_uid", "source_id"))
                and not cache["invalid"].any() and valid[CENTRE, CENTRE].all(),
                "Unmatched or invalid core")
        np.savez(path, inputs=inputs, valid=valid, archived=cache["probability"],
                 rgb=cache["rgb"], qa_cloud=cache["cloud"], buffer=cache["cloud_buffer"],
                 shadow_risk=cache["shadow_risk"], haze_risk=cache["haze_risk"])


def name(row):
    return f"{row['index']:03}.npz"


def verified(folder, identity, names):
    meta = data.json_read(folder / "metadata.json")
    require(meta["identity"] == identity and set(meta["files"]) == set(names)
            and all(data.digest(folder / k) == v for k, v in meta["files"].items()),
            f"Changed batch {folder.name}")
    return meta["files"]


def batches(rows):
    for i in range(0, len(rows), BATCH):
        yield i//BATCH + 1, rows[i:i+BATCH]


def prepare(root, rows, limit=None, run=False):
    identity = data.object_hash([data.digest(__file__), rows, baseline.POLICY])
    hashes = {}
    for number, group in [(0, []), *batches(rows)]:
        if limit is not None and number > limit:
            break
        dest = root / "inputs" / f"{number:02}"
        if run and not dest.exists():
            data.guarded_batch(__file__, dest, number)
        files = [name(row) for row in group] if number else ["regions.npz"]
        hashes.update(verified(dest, identity, files))
    return hashes


def options(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--batch", type=int, help=argparse.SUPPRESS)
    return parser


def main():
    parser = options(__doc__)
    parser.add_argument("--batches", type=int, choices=range(1, 20))
    args = parser.parse_args()
    if args.worker_output:
        os.nice(10)
        os.environ["OPJ_NUM_THREADS"] = "1"
    rows = roster()
    require(qa.policy_id() == baseline.POLICY, "Changed QA implementation")
    if not args.worker_output:
        result = prepare(args.output, rows, args.batches, run=True)
        print(f"Verified {len(result)-1} windows and the site-09 masks")
        return
    import rasterio
    stage = args.worker_output
    with rasterio.Env(GDAL_CACHEMAX=32*2**20, GDAL_NUM_THREADS="1"):
        if args.batch == 0:
            masks(stage / "regions.npz")
        else:
            for row in dict(batches(rows))[args.batch]:
                extract(row, stage / name(row))
    data.finish(stage, dict(identity=data.object_hash([data.digest(__file__), rows, baseline.POLICY]),
                            files={p.name: data.digest(p) for p in stage.glob("*.npz")}))


if __name__ == "__main__":
    main()
