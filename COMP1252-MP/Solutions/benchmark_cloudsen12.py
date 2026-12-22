#!/usr/bin/env python3
"""Evaluate the frozen cloud detector offline against CloudSEN12+ expert labels."""

from collections import Counter
import csv
import os
from pathlib import Path
import statistics
import tempfile

import assess_pixel_quality as qa
import download_cloudsen12 as data
from pixelqa_scene_metadata import CLOUD_BANDS

# Recorded in the site-09 V38 screen. Includes the model, package versions and QA code.
POLICY = "fe2472ec030f466bebbb9dc2cb033ed6175de489bcf022f650081dd8e9347560"
BAND_NUMBERS = tuple(data.BANDS.index(name) + 1 for name in CLOUD_BANDS)
CLASSES = ("clear", "thick", "thin", "shadow")
FIELDS = tuple(key for name in CLASSES for key in (name, name + "_flagged"))


def model_grid(dn):
    """Average the four aligned 10 m samples, then scale the pre-04 L1C DNs."""
    import numpy as np

    bands, height, width = dn.shape
    data.require(bands == len(CLOUD_BANDS) and not (height % 2 or width % 2),
                 "Expected ten bands and complete 2 by 2 cells")
    shape = height // 2, 2, width // 2, 2
    valid = ((dn > 0) & (dn < 65535)).all(axis=0).reshape(shape).all(axis=(1, 3))
    coarse = dn.astype("float32").reshape(bands, *shape).mean(axis=(2, 4))
    inputs = np.moveaxis(coarse, 0, -1) / 10000
    inputs[~valid] = 0
    return inputs, valid


def compare(probability, valid, target):
    """Keep 10 m human labels intact, including mixed cloud edges and shadows."""
    import numpy as np

    data.require(probability.shape == valid.shape and
                 target.shape == tuple(2 * n for n in valid.shape), "Incompatible grids")
    labelled = target <= 3
    data.require(np.all(labelled | (target == 99) | (target == 255)), "Unknown label code")
    valid = valid & np.isfinite(probability) & (probability >= 0) & (probability <= 1)
    cloud = probability >= qa.CONFIG["cloud_probability_threshold"]
    keep = labelled & valid.repeat(2, axis=0).repeat(2, axis=1)
    prediction = cloud.repeat(2, axis=0).repeat(2, axis=1)
    total = np.bincount(target[keep], minlength=4)
    flagged = np.bincount(target[keep & prediction], minlength=4)
    result = {"unlabelled": int((~labelled).sum()), "invalid": int((labelled & ~keep).sum())}
    for i, name in enumerate(CLASSES):
        result[name] = int(total[i])
        result[name + "_flagged"] = int(flagged[i])
    return result


def score_one(folder, row, detector):
    import rasterio

    name = row["tortilla:id"]
    with rasterio.open(folder / f"{name}-s2l1c.tif") as image:
        data.check_grid(image, row, "s2l1c")
        inputs, valid = model_grid(image.read(BAND_NUMBERS))
    probability = detector.get_cloud_probability_maps(inputs[None], num_threads=1)[0]
    with rasterio.open(folder / f"{name}-target.tif") as labels:
        data.check_grid(labels, row, "target")
        counts = compare(probability, valid, labels.read(1))
    return {"patch": name, "roi": row["roi_id"], **counts}


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def confusion(counts):
    # Cloud shadows remain a distinct negative subclass for cloud-only detection.
    tp = counts["thick_flagged"] + counts["thin_flagged"]
    fp = counts["clear_flagged"] + counts["shadow_flagged"]
    fn = counts["thick"] + counts["thin"] - tp
    tn = counts["clear"] + counts["shadow"] - fp
    return tp, fp, fn, tn


def summarise(records):
    totals = Counter()
    errors = []
    for row in records:
        totals.update({key: row[key] for key in (*FIELDS, "invalid", "unlabelled")})
        tp, fp, fn, tn = confusion(row)
        if tp + fp + fn + tn:
            errors.append(100 * (fp - fn) / (tp + fp + fn + tn))
    data.require(errors, "No valid labelled pixels")
    tp, fp, fn, tn = confusion(totals)
    return {
        "patches": len(records), "locations": len({r["roi"] for r in records}),
        "patches_without_scores": len(records) - len(errors),
        "scored_pixels": tp + fp + fn + tn,
        "unlabelled_pixels": totals["unlabelled"], "invalid_labelled_pixels": totals["invalid"],
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": ratio(tp, tp+fp), "recall": ratio(tp, tp+fn),
        "f1": ratio(2*tp, 2*tp+fp+fn), "iou": ratio(tp, tp+fp+fn),
        "accuracy": ratio(tp+tn, tp+fp+fn+tn),
        "cloud_cover_mae_pp": statistics.mean(map(abs, errors)),
        "cloud_cover_bias_pp": statistics.mean(errors),
        "classes": {name: {"pixels": totals[name], "flagged": totals[name+"_flagged"],
                           "flagged_fraction": ratio(totals[name+"_flagged"], totals[name])}
                    for name in CLASSES},
    }


def identity():
    model = qa.model_identity()
    data.require(qa.policy_id(model) == POLICY, "Frozen QA model or environment changed")
    return {"policy_id": POLICY, "model_sha256": model["model_sha256"],
            "s2cloudless": model["s2cloudless_version"], "lightgbm": model["lightgbm_version"],
            "bands": list(CLOUD_BANDS), "threshold": qa.CONFIG["cloud_probability_threshold"],
            "benchmark_sha256": qa.digest(__file__), "downloader_sha256": qa.digest(data.__file__)}


def score_batch(args):
    os.nice(10)
    rows = data.batch_rows(args.dataset, args.batch)
    source = data.verify(args.dataset, args.batch, rows)
    config = identity()
    with tempfile.TemporaryDirectory(dir=args.worker_output) as tmp:
        # Reuse the project's exact detector constructor. No SAFE readers or forest weights.
        detector = qa.ObservationReader(tmp, qa.model_identity()).detector
        folder = args.dataset / f"{args.batch:02d}"
        records = [score_one(folder, row, detector) for row in rows]
    data.finish(args.worker_output, {"config": config, "source_sha256": source,
                                     "records": records, "records_sha256": qa.object_hash(records)})


def checked_records(receipt, config, source, rows):
    records = receipt["records"]
    data.require(receipt["config"] == config and receipt["source_sha256"] == source
                 and receipt["records_sha256"] == qa.object_hash(records),
                 "Incompatible benchmark batch or corrupt counts")
    data.require([(r["patch"], r["roi"]) for r in records] ==
                 [(r["tortilla:id"], r["roi_id"]) for r in rows], "Different validation roster")
    for record in records:
        data.require(all(type(record[k]) is int and record[k] >= 0
                         for k in (*FIELDS, "invalid", "unlabelled"))
                     and all(record[k+"_flagged"] <= record[k] for k in CLASSES)
                     and sum(record[k] for k in CLASSES) + record["invalid"] +
                     record["unlabelled"] == 512**2, "Unbalanced pixel counts")
    return records


def main():
    parser = data.options(__doc__, data.DATA.parent / "benchmark")
    parser.add_argument("--dataset", type=Path, default=data.DATA)
    args = parser.parse_args()
    if args.worker_output:
        score_batch(args)
        return
    config = identity()
    records, sources = [], []
    report = args.output / f"summary-{args.batches:02d}"
    for number in range(args.batches):
        folder = args.output / f"{number:02d}"
        if not folder.exists():
            data.guarded_batch(__file__, folder, number)
        rows = data.batch_rows(args.dataset, number)
        source = data.verify(args.dataset, number, rows)
        sources.append(source)
        receipt = qa.json_read(folder / "metadata.json")
        records.extend(checked_records(receipt, config, source, rows))

    summary = {"source": data.URL, "index_sha256": data.INDEX_SHA256,
               "source_batch_sha256": sources, "config": config,
               "scope": "validation, high, 509 px stored on 512 grid, cloud classifier only",
               "complete_509_validation": len(records) == data.COUNT,
               "results": summarise(records)}
    with tempfile.TemporaryDirectory(dir=args.output) as tmp:
        stage = Path(tmp)
        with (stage / "patches.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(records)
        summary["patches_sha256"] = qa.digest(stage / "patches.csv")
        qa.json_write(stage / "metadata.json", summary)
        if report.exists():
            data.require(qa.json_read(report / "metadata.json") == summary and
                         qa.digest(report / "patches.csv") == summary["patches_sha256"],
                         "Existing summary does not match replay")
        else:
            stage.rename(report)
    print(f"Verified {len(records)} patches: {report}", flush=True)


if __name__ == "__main__":
    main()
