#!/usr/bin/env python3
"""Recount the comparison and check cloud-mask overlap with reviewed training pixels."""

from collections import Counter
import csv
import json
import os

from compare_ukraine_clouds import data, prep, require


def reviewed_pixels():
    """Read only the binary footprint of supervision, never a forest class."""
    import numpy as np
    import rasterio
    from affine import Affine

    folder = prep.TRAINING.parent
    pins = data.json_read(folder / "metadata.json")["output_sha256_excluding_this_metadata"]
    for row in map(json.loads, prep.TRAINING.read_text().splitlines()):
        name = row["artifact_paths"]["valid_mask"]
        require(row["split"] == "train" and data.digest(folder / name) == pins[name],
                "Different training footprint")
        with rasterio.open(folder / name) as src:
            valid = src.read(1)
            require(src.transform == Affine(*row["grid"]["transform"]) and src.crs == row["grid"]["crs"]
                    and valid.shape == (64, 64) and np.isin(valid, (0, 1)).all()
                    and valid.sum() == 4096-row["ignored_pixels"], "Unexpected training support")
        yield row["event_id"], valid.astype(bool)


def audit(root):
    import numpy as np

    path = root / "comparison/observations.csv"
    require(data.json_read(path.with_name("results.json"))["observations_sha256"] == data.digest(path),
            "Published counts changed")
    with path.open(newline="") as stream:
        table = {(r["site"], r["date"], r["region"]): r for r in csv.DictReader(stream)}
    with np.load(root / "inputs/00/regions.npz", allow_pickle=False) as masks:
        regions = {k: masks[k] for k in prep.REGIONS}
    pairs, totals = {}, Counter()
    for row in prep.roster():
        name = prep.name(row)
        key = row["site"], row["date"]
        with np.load(prep.ROOT / row["observation"]["cache_path"], allow_pickle=False) as original:
            probability = original["probability"]
            flags = np.logical_or.reduce([original[k] for k in prep.qa.MASK_NAMES])
        with np.load(root / "models/s2cloudless" / name, allow_pickle=False) as s2:
            require(np.array_equal(np.kron(s2["probability"], np.ones((2, 2))), probability),
                    "Earlier raw probability differs")
        with np.load(root / "models/v1" / name) as v1, np.load(root / "models/v2" / name) as v2:
            a, b = v1["mask"], v2["mask"]
        areas = {"crop": np.ones((64, 64), dtype=bool)}
        if row["site"] == "site-09":
            areas.update(regions)
        elif row["role"] != "other":
            masks = np.stack([probability >= .4, np.kron(a, np.ones((2, 2))) != 0,
                              np.kron(b, np.ones((2, 2))) != 0])
            pairs[row["site"]] = pairs.get(row["site"], False) | masks
        for region, mask in areas.items():
            record = table.pop((*key, region))
            y, x = np.nonzero(mask)
            s = probability[mask] >= .4
            expected = dict(pixels=len(x), s2_cloud=s.sum(), qa_flagged=flags[mask].sum())
            one, two = a[y//2, x//2], b[y//2, x//2]
            for model, values in (("v1", one), ("v2", two)):
                for i, label in enumerate(("clear", "thick", "thin", "shadow")):
                    expected[model+"_"+label] = (values == i).sum()
            left, right = (one > 0) & (one < 3), (two > 0) & (two < 3)
            expected.update(v1_v2_same_class=(one == two).sum(), v1_v2_same_cloud=(left == right).sum(),
                            v1_s2_same_cloud=(left == s).sum(), v2_s2_same_cloud=(right == s).sum(),
                            all_same_cloud=((left == s) & (right == s)).sum())
            require(record["scene"] == row["scene"] and record["role"] == row["role"]
                    and all(int(record[k]) == v for k, v in expected.items()), "Recount differs")
            totals["regions_checked"] += 1
        totals["crop_pixels_checked"] += probability.size
    require(not table and len(pairs) == 13, "Incomplete pair or region audit")
    for event, valid in reviewed_pixels():
        totals["reviewed_pair_pixels"] += int(valid.sum())
        for label, flags in zip(("s2", "v1", "v2"), pairs[event], strict=True):
            totals[label+"_flagged_on_either_date"] += int(flags.sum())
            totals[label+"_reviewed_flagged_on_either_date"] += int((flags & valid).sum())
    return dict(**totals, observations_sha256=data.digest(path), implementation=data.digest(__file__))


def main():
    args = prep.options(__doc__).parse_args()
    if args.worker_output:
        os.nice(10)
        data.finish(args.worker_output, audit(args.output))
    else:
        data.guarded_batch(__file__, args.output / "audit", 0)


if __name__ == "__main__":
    main()
