#!/usr/bin/env python3
"""Compare the final context model with the fixed V1 and s2cloudless benchmarks."""

import argparse
from collections import defaultdict
import csv
import os
from pathlib import Path

import benchmark_cloudseg as scores
import download_cloudsen12 as data
from download_cloudsen12 import require
import train_cloudseg_v2 as fit
from train_cloudseg_v2 import v1, views

OUTPUT = views.ROOT / "validation"
SCALES = ((1, .4), (2, .3), (4, .3))


def reference():
    source, original = scores.reference()
    report = data.json_read(views.V1 / "metadata.json")
    counts = views.V1 / "patches.csv"
    require(report["baseline_patches_sha256"] == source["patches_sha256"] and
            report["weights_sha256"] == data.json_read(views.V1 / "training.json")["weights_sha256"]
            and report["patches_sha256"] == data.digest(counts) and
            report["implementation"] == data.digest(scores.__file__), "V1 reference changed")
    with counts.open(newline="") as stream:
        prior = [{k: int(v) if k in scores.CELLS else v for k, v in row.items()}
                 for row in csv.DictReader(stream)]
    old = [scores.binary(x, y) for x, y in zip(prior, original, strict=True)]
    require(scores.base.summarise(old) == report["results"]["binary"] and
            scores.multiclass(prior) == report["results"]["four_class"], "Invalid V1 results")
    return source, original, prior


def scale_scores(model, x, stride):
    """Interleave all sampling offsets so every output belongs to its original cell."""
    import torch

    channels, h, w = x.shape
    require(h == w and h % (8*stride) == 0, "Expected a square grid aligned to the encoder")
    side = h//stride
    grids = x.reshape(channels, side, stride, side, stride).permute(2, 4, 0, 1, 3)
    grids = grids.reshape(stride**2, channels, side, side)
    if side > 128:
        # Aligned 40-cell margins cover the network's receptive field at the join.
        require(side == 256, "Expected a 256-cell decision grid")
        logits = x.new_empty(1, 4, side, side)
        for i in (0, 128):
            for j in (0, 128):
                y, z = max(i-40, 0), max(j-40, 0)
                tile = model(grids[:, :, y:i+168, z:j+168].contiguous())
                logits[:, :, i:i+128, j:j+128] = tile[:, :, i-y:i-y+128, j-z:j-z+128]
    else:
        limit = (128//side)**2
        logits = torch.cat([model(g.contiguous()) for g in grids.split(limit)])
    probs = logits.softmax(dim=1).reshape(stride, stride, 4, side, side)
    return probs.permute(2, 3, 0, 4, 1).reshape(4, h, w)


def predict(model, inputs, valid):
    """Return the fixed multiscale decision and the native-only diagnostic."""
    import torch
    with torch.inference_mode():
        x = torch.from_numpy(views.prep.features(inputs, valid))
        result = x.new_zeros(4, *valid.shape)
        native = None
        for grid, mirrored in ((x, False), (x.flip(-1), True)):
            for stride, weight in SCALES:
                values = scale_scores(model, grid, stride)
                if stride == 1 and not mirrored:
                    native = values.argmax(0).numpy()
                result.add_(values.flip(-1) if mirrored else values, alpha=weight/2)
        require(torch.isfinite(result).all() and (result.sum(0)-1).abs().max().item() < 1e-5,
                "Invalid class probabilities")
        return result.argmax(0).numpy(), native


def class_intervals(current, previous):
    """Paired percentile intervals for the two priority classes, grouped by region."""
    import numpy as np
    by_roi = defaultdict(list)
    for row, old in zip(current, previous, strict=True):
        require((row["roi"], row["patch"]) == (old["roi"], old["patch"]), "Mismatched pair")
        by_roi[row["roi"]].append([[r[k] for k in scores.CELLS] for r in (row, old)])
    require(len(by_roi) == 107 and all(len(v) == 5 for v in by_roi.values()), "Unexpected groups")
    totals = np.asarray([np.sum(group, axis=0) for group in by_roi.values()]).reshape(107, 32)
    draws = np.random.default_rng(1252).multinomial(107, [1/107]*107, size=5000)
    matrices = (draws @ totals).reshape(-1, 2, 4, 4)
    result = {}
    for i in (2, 3):
        tp = matrices[:, :, i, i]
        actual = matrices[:, :, i, :].sum(axis=2)
        predicted = matrices[:, :, :, i].sum(axis=2)
        require((actual > 0).all() and (predicted > 0).all(), "Absent bootstrap class")
        metrics = {"precision": tp/predicted, "recall": tp/actual, "f1": 2*tp/(actual+predicted)}
        result[scores.CLASSES[i]] = {k: np.quantile(v[:, 0]-v[:, 1], [.025, .975]).tolist()
                                      for k, v in metrics.items()}
    return result


def compare(records, original, previous):
    new = [scores.binary(x, y) for x, y in zip(records, original, strict=True)]
    old = [scores.binary(x, y) for x, y in zip(previous, original, strict=True)]
    local = [dict(patch=r["patch"], roi=r["roi"],
                  **{k: r["local_"+k] for k in scores.CELLS}) for r in records]
    local_binary = [scores.binary(x, y) for x, y in zip(local, original, strict=True)]
    return {"v2": scores.multiclass(records), "v1": scores.multiclass(previous),
            "native_control": {"four_class": scores.multiclass(local),
                               "binary": scores.base.summarise(local_binary)},
            "binary": {"v2": scores.base.summarise(new), "v1": scores.base.summarise(old),
                       "s2cloudless": scores.base.summarise(original)},
            "v2_minus_v1_95pct": class_intervals(records, previous),
            "paired_vs_v1": scores.paired_regions(new, old),
            "paired_vs_s2cloudless": scores.paired_regions(new, original)}


def score(args, expected):
    from run_pilot_checks import configure_cpu
    configure_cpu(fit.SEED)
    import rasterio

    model = v1.network()
    meta = v1.restore(fit.final_checkpoint(args.model), model)
    model.eval()
    path = args.dataset / f"{args.batch:02d}"
    records, masks = [], {}
    for ref in expected:
        name = ref["patch"]
        with rasterio.open(path / f"{name}-s2l1c.tif") as image:
            inputs, valid = scores.base.model_grid(image.read(scores.base.BAND_NUMBERS))
        prediction, native = predict(model, inputs, valid)
        with rasterio.open(path / f"{name}-target.tif") as labels:
            target = labels.read(1)
            mask, flat = scores.compare(prediction, valid, target)
            _, local = scores.compare(native, valid, target)
            dest = args.worker_output / (name+".tif")
            with rasterio.open(dest, "w", driver="GTiff", height=labels.height,
                               width=labels.width, count=1, dtype="uint8", nodata=255,
                               crs=labels.crs, transform=labels.transform, compress="deflate") as out:
                out.write(mask, 1)
                out.set_band_description(1, "0 clear, 1 thick, 2 thin, 3 shadow, 255 excluded")
        row = {"patch": name, "roi": ref["roi"], **dict(zip(scores.CELLS, flat))}
        row.update({"local_"+k: v for k, v in zip(scores.CELLS, local)})
        scores.binary(row, ref)
        records.append(row)
        masks[dest.name] = data.digest(dest)
    data.finish(args.worker_output, {"weights_sha256": meta["weights_sha256"],
                "implementation": data.digest(__file__), "records": records,
                "records_sha256": data.object_hash(records), "masks": masks})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=data.DATA)
    parser.add_argument("--model", type=Path, default=fit.MODEL)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--batch", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker_output:
        os.nice(10)
    source, original, prior = reference()
    if args.worker_output:
        start = args.batch*data.BATCH
        score(args, original[start:start+data.BATCH])
        return
    weights = data.digest(fit.final_checkpoint(args.model) / "weights.pt")
    records = []
    for n in range(data.BATCHES):
        rows = data.batch_rows(args.dataset, n)
        require(data.verify(args.dataset, n, rows) == source["source_batch_sha256"][n],
                "Validation files differ")
        path = args.output / f"{n:02d}"
        if not path.exists():
            data.guarded_batch(__file__, path, n)
        batch = data.json_read(path / "metadata.json")
        require(batch["weights_sha256"] == weights and batch["implementation"] == data.digest(__file__)
                and data.object_hash(batch["records"]) == batch["records_sha256"]
                and len(batch["records"]) == len(rows), "Changed evaluation batch")
        for r in rows:
            name = r["tortilla:id"]+".tif"
            require(data.digest(path / name) == batch["masks"][name], "Changed mask")
        records.extend(batch["records"])
    report = {"results": compare(records, original, prior), "weights_sha256": weights,
              "v1_patches_sha256": data.digest(views.V1 / "patches.csv"),
              "baseline_patches_sha256": source["patches_sha256"],
              "implementation": data.digest(__file__), "training_code": data.digest(fit.__file__)}
    scores.publish(args.output, report, records)
    print(f"Verified all {len(records)} patches and both references.")


if __name__ == "__main__":
    main()
