#!/usr/bin/env python3
"""Prepare a spatially separate, prediction-blind Ukrainian cloud annotation packet."""

import argparse
import os
from pathlib import Path

import prepare_ukraine_clouds as ua
from download_cloudsen12 import ROOT, require
from prepare_ukraine_clouds import data

DEFAULT = ROOT / "Datasets/CloudSEN12/segmentation-v2/ua-annotations-v1"
CATALOGUE = ROOT / "Datasets/AnnotationAudit/v1/annotations_clean.geojson"
CATALOGUE_SHA = "06a1090c8451d670929163ff7be067d63454cb1893a3e8cbee97519fbb69cbce"
SIZE = 256
MODES = ("rgb", "nir", "swir")
# Four seasonal windows per tile. Rotate dates across sites without looking at pixels.
DATES = {
    "36UXA": ("20180507 20180517 20180522 20180601", "20180621 20180716 20180721 20180726",
              "20180731 20180805 20180810 20180815", "20180820 20180825 20180830 20180904"),
    "36UYA": ("20190407 20190417 20190422 20190507", "20190517 20190601 20190611 20190621",
              "20190701 20190706 20190721 20190726", "20190805 20190815 20190825 20190904"),
}


def product(scene):
    day = scene[11:19]
    if "_T36UXA_" in scene and day in ("20180522", "20180601", "20180621"):
        date = f"{day[:4]}-{day[4:6]}-{day[6:]}"
        path = ua.local_product(data.json_read(ua.REPORT / "publication" / date / "download.json"))
        require(path.name == scene, "Wrong migrated product")
        return path
    return ua.SOURCES / scene


def cloud_catalogue():
    import numpy as np
    import prepare_cloudsen12 as training

    tr = training.train
    rows = [r for part in tr.PARTS for r in tr.roster(tr.TRAIN, part)]
    rows.extend(r for r in tr.read_index(tr.TRAIN, 4) if r["tortilla:data_split"] != "train")
    require(len(rows) == 12062, "Cloud catalogue size changed")
    regions = {r["roi_id"]: r for r in rows}
    return {r["s2_id"] for r in rows}, np.array([training.footprint(r) for r in regions.values()]).T


def eligible_centres(tile, footprints, cloud_sites, selected):
    """Exclude all forest splits, including the QA margin, and nearby CloudSEN12+ regions."""
    import prepare_cloudsen12 as training

    east = 620000 if tile == "36UXA" else 710000
    centres = [(x, y) for x in range(east, east+42000, 2000) for y in range(5510000, 5581000, 2000)]
    for x, y in sorted(centres, key=lambda p: data.object_hash(["ua-cloud-review-1", *p])):
        if any(max(abs(x-a), abs(y-b)) < 8000 for a, b in selected):
            continue
        # All 5.12 km of imagery, including the CNN context, must be separate.
        if any(w-x <= 4000 and x-e <= 4000 and s-y <= 4000 and y-n <= 4000
               for w, s, e, n in footprints):
            continue
        lon, lat = training.to_wgs84("EPSG:32636").transform(x, y)
        if training.nearby((lon, lat, 4), cloud_sites):
            continue
        yield x, y
    raise ValueError("Too few independent locations")


def selection():
    from datetime import datetime

    require(data.digest(CATALOGUE) == CATALOGUE_SHA, "Forest catalogue changed")
    footprints = [f["properties"]["group_footprint_bounds"] for f in data.json_read(CATALOGUE)["features"]]
    require(len(footprints) == 3911, "Incomplete forest exclusions")
    # Also avoid the wider context used by the previous 149 comparisons.
    for row in ua.roster():
        w, s, e, n = row["observation"]["grid"]["bounds"]
        footprints.append((w-2240, s-2240, e+2240, n+2240))
    products, cloud_sites = cloud_catalogue()
    rows, skipped = [], []
    for tile, periods in DATES.items():
        selected = []
        for x, y in eligible_centres(tile, footprints, cloud_sites, selected):
            i = len(selected)
            group = []
            site = f"UA-{1+len(rows)//4:02}"
            for j, period in enumerate(periods):
                day = period.split()[(i+j*3+i//4) % 4]
                scene, = ua.SOURCES.glob(f"S2?_MSIL1C_{day}T*_R064_T{tile}_*")
                require(scene.name not in products, "Overlapping CloudSEN12+ product")
                meta = ua.qa_scene_metadata(product(scene.name), ROOT)
                require(meta["metadata_usable"] and meta["cloud_model_usable"]
                        and meta["quantification_value"] == 10000 and meta["crs"] == "EPSG:32636"
                        and meta["scene_id"] == scene.name, "Unexpected Level-1C metadata")
                group.append(dict(id=f"{site}-{day}", site=site, tile=tile, scene=scene.name,
                                 date=datetime.strptime(day, "%Y%m%d").date().isoformat(),
                                 metadata_uid=meta["metadata_uid"], crs=meta["crs"],
                                 west=x-1280, north=y+1280))
                if ua.qa.burn_paths(invalid_paths(meta), grid(group[-1])).any():
                    skipped.append(dict(x=x, y=y, scene=scene.name, reason="sensor quality footprint"))
                    break
            else:
                rows.extend(group)
                selected.append((x, y))
                if len(selected) == 8:
                    break
    return rows, skipped


def invalid_paths(meta):
    return [p for k in ("nodata", "satura", "defect", "tecqua") for p in meta["quality_paths"][k]]


def grid(row):
    from affine import Affine

    return dict(crs=row["crs"], width=256, height=256,
                transform=Affine(20, 0, row["west"]-1280, 0, -20, row["north"]+1280))


def native(path, row):
    """Aligned native 10 m window for the annotator, without stretching the model data."""
    import rasterio
    from rasterio.windows import Window

    with rasterio.open(path) as src:
        r, c = src.index(row["west"], row["north"])
        require(src.crs == row["crs"] and src.res == (10, 10)
                and src.xy(r, c, offset="ul") == (row["west"], row["north"]), "Unaligned preview")
        return src.read(1, window=Window(c, r, SIZE, SIZE))


def extract(row, stage):
    import numpy as np
    from PIL import Image

    meta = ua.qa_scene_metadata(product(row["scene"]), ROOT)
    require(meta["metadata_uid"] == row["metadata_uid"], "Source metadata changed")
    g = grid(row)
    valid = ~ua.qa.burn_paths(invalid_paths(meta), g)
    inputs = np.empty((256, 256, 10), dtype="float32")
    for i, band in enumerate(ua.CLOUD_BANDS):
        coarse, good = ua.read_band(ROOT / meta["cloud_band_paths"][band], g)
        valid &= good
        inputs[..., i] = coarse / 10000
    require(valid.all(), "Incomplete model context for "+row["id"])
    blue, green, red, nir = [native(ROOT / meta["feature_band_paths"][b], row)
                             for b in ("B02", "B03", "B04", "B08")]
    require(all(a.shape == (SIZE, SIZE) and ((a > 0) & (a < 65535)).all()
                for a in (blue, green, red, nir)), "Invalid native pixels")
    def upsample(band):
        k = ua.CLOUD_BANDS.index(band)
        return inputs[64:192, 64:192, k].repeat(2, 0).repeat(2, 1)*10000

    channels = {"rgb": (red, green, blue), "nir": (nir, red, green),
                "swir": (upsample("B12"), upsample("B8A"), red)}
    for mode, planes in channels.items():
        # Fixed tone curve across dates. The browser provides additional exposure controls.
        image = np.stack(planes, axis=-1).astype("float32") / 10000
        scaled = (np.arcsinh(np.maximum(image-.025, 0)*8)/np.arcsinh(5.6)).clip(0, 1)
        Image.fromarray(np.rint(scaled*255).astype("uint8")).save(stage / f"{row['id']}-{mode}.png")
    np.save(stage / (row["id"]+".npy"), inputs, allow_pickle=False)


def folder(root, number):
    return root / "inputs" / f"{number:02}"


def batch_names(rows):
    return [r["id"]+suffix for r in rows for suffix in (".npy", "-rgb.png", "-nir.png", "-swir.png")]


def verified_rows(root):
    meta = data.json_read(folder(root, 0) / "metadata.json")
    rows = meta["rows"]
    require(len(rows) == len({r["id"] for r in rows}) == 64
            and meta["implementation"] == data.digest(__file__) and meta["reader"] == data.digest(ua.__file__)
            and data.object_hash(rows) == meta["selection"], "Selection changed")
    return rows


def verify(root, rows):
    hashes = {}
    for n in range(1, 9):
        hashes.update(ua.verified(folder(root, n), data.object_hash(rows),
                                  batch_names(rows[(n-1)*8:n*8])))
    return hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT)
    parser.add_argument("--batch", type=int, help=argparse.SUPPRESS)
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    root, stage, n = args.output, args.worker_output, args.batch
    if stage:
        os.nice(10)
        os.environ["OPJ_NUM_THREADS"] = "1"
        if n == 0:
            rows, skipped = selection()
            data.finish(stage, dict(rows=rows, skipped=skipped, selection=data.object_hash(rows),
                                    implementation=data.digest(__file__), reader=data.digest(ua.__file__)))
        else:
            import rasterio
            rows = verified_rows(root)
            group = rows[(n-1)*8:n*8]
            with rasterio.Env(GDAL_CACHEMAX=32*2**20, GDAL_NUM_THREADS="1"):
                for row in group:
                    extract(row, stage)
            data.finish(stage, dict(identity=data.object_hash(rows),
                                    files={f: data.digest(stage / f) for f in batch_names(group)}))
        return
    for n in range(9):
        if not folder(root, n).exists():
            data.guarded_batch(__file__, folder(root, n), n)
        if n == 0:
            rows = verified_rows(root)
    verify(root, rows)
    print("Verified 64 review patches, 16 locations, 4 dates each.")


if __name__ == "__main__":
    main()
