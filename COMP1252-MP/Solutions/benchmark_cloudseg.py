#!/usr/bin/env python3
"""Score four-class masks and compare cloud decisions on the fixed CloudSEN12+ roster."""

import argparse
import csv
import os
from pathlib import Path
import tempfile

import benchmark_cloudsen12 as base
import download_cloudsen12 as data
from download_cloudsen12 import require
import prepare_cloudsen12 as prep
import train_cloudsen12 as fit

REFERENCE = data.ROOT / "Docs/Reviews/CloudSEN12V1"
OUTPUT = prep.train.ROOT / "validation"
CLASSES = fit.CLASSES
CELLS = tuple(f"{actual}_as_{pred}" for actual in CLASSES for pred in CLASSES)


def reference():
    report = data.json_read(REFERENCE / "metadata.json")
    path = REFERENCE / "patches.csv"
    require(report["config"]["policy_id"] == base.POLICY and report["config"]["threshold"] == .4
            and report["config"]["benchmark_sha256"] == data.digest(base.__file__)
            and report["config"]["downloader_sha256"] == data.digest(data.__file__)
            and report["patches_sha256"] == data.digest(path), "Baseline changed")
    with path.open(newline="") as stream:
        rows = [{k: v if k in ("patch", "roi") else int(v) for k, v in row.items()}
                for row in csv.DictReader(stream)]
    require(len(rows) == 535 and base.summarise(rows) == report["results"], "Bad baseline counts")
    return report, rows


def compare(prediction, valid, target):
    """Retain the native expert labels. Rows of the matrix are reference classes."""
    import numpy as np
    require(prediction.shape == valid.shape and target.shape == tuple(k*2 for k in valid.shape)
            and np.all((target < 4) | (target == 99) | (target == 255))
            and np.all((prediction >= 0) & (prediction < 4)), "Invalid mask or label grid")
    pred = prediction.repeat(2, axis=0).repeat(2, axis=1).astype("uint8")
    keep = valid.repeat(2, axis=0).repeat(2, axis=1) & (target < 4)
    counts = np.bincount(target[keep]*4 + pred[keep], minlength=16)
    pred[~keep] = 255
    return pred, [int(v) for v in counts]


def binary(record, expected):
    values = [record[k] for k in CELLS]
    require((record["patch"], record["roi"]) == (expected["patch"], expected["roi"])
            and all(type(v) is int and v >= 0 for v in values), "Invalid patch counts")
    row = {key: expected[key] for key in ("patch", "roi", "unlabelled", "invalid")}
    for i, name in enumerate(CLASSES):
        group = values[4*i:4*i+4]
        require(sum(group) == expected[name], "Scored label support differs from baseline")
        row[name] = sum(group)
        row[name+"_flagged"] = group[1]+group[2]
    return row


def multiclass(records):
    flat = [sum(r[k] for r in records) for k in CELLS]
    cm = [flat[i:i+4] for i in range(0, 16, 4)]
    metrics = {}
    for i, name in enumerate(CLASSES):
        tp = cm[i][i]
        actual, predicted = sum(cm[i]), sum(row[i] for row in cm)
        metrics[name] = {"pixels": actual, "predicted": predicted,
                         "precision": base.ratio(tp, predicted), "recall": base.ratio(tp, actual),
                         "f1": base.ratio(2*tp, actual+predicted),
                         "iou": base.ratio(tp, actual+predicted-tp)}
    require(all(m["pixels"] for m in metrics.values()), "A reference class is absent")
    return {"order": list(CLASSES), "actual_rows_predicted_columns": cm,
            "accuracy": sum(cm[i][i] for i in range(4))/sum(flat),
            "macro_f1": sum(m["f1"] for m in metrics.values())/4,
            "mean_iou": sum(m["iou"] for m in metrics.values())/4, "classes": metrics}


def paired_regions(current, original):
    """Resample whole locations, keeping the same dates and paired predictions."""
    import numpy as np
    from collections import defaultdict
    grouped = defaultdict(list)
    for row, old in zip(current, original, strict=True):
        require(row["patch"] == old["patch"] and row["roi"] == old["roi"], "Unpaired scores")
        values = []
        for result in (row, old):
            tp, fp, fn, tn = base.confusion(result)
            values.extend([tp, fp+fn, 100*abs(fp-fn)/(tp+fp+fn+tn)])
        grouped[row["roi"]].append(values)
    require(len(grouped) == 107 and all(len(v) == 5 for v in grouped.values()), "Wrong region groups")
    totals = np.asarray([np.sum(vals, axis=0) for vals in grouped.values()])
    wins = int((totals[:, 2] < totals[:, 5]).sum())
    ties = int((totals[:, 2] == totals[:, 5]).sum())
    rng = np.random.default_rng(1252)
    draws = rng.multinomial(107, [1/107]*107, size=5000)
    tp, errors, cover, old_tp, old_errors, old_cover = (draws @ totals).T
    f1 = 2*tp/(2*tp+errors) - 2*old_tp/(2*old_tp+old_errors)
    mae = (cover-old_cover)/535
    return {"regions_lower_cover_mae": wins, "regions_same_cover_mae": ties,
            "regions_higher_cover_mae": 107-wins-ties, "draws": 5000, "seed": 1252,
            "f1_delta_95pct": np.quantile(f1, [.025, .975]).tolist(),
            "mae_pp_delta_95pct": np.quantile(mae, [.025, .975]).tolist()}


def summary(records, original):
    matched = [binary(row, ref) for row, ref in zip(records, original, strict=True)]
    current = base.summarise(matched)
    previous = base.summarise(original)
    keys = ("precision", "recall", "f1", "iou", "accuracy", "cloud_cover_bias_pp",
            "cloud_cover_mae_pp")
    return {"four_class": multiclass(records), "binary": current, "s2cloudless": previous,
            "difference": {key: current[key]-previous[key] for key in keys},
            "paired_regions": paired_regions(matched, original)}


def predict(model, inputs, valid):
    import torch
    with torch.inference_mode():
        x = torch.from_numpy(prep.features(inputs, valid)).unsqueeze(0)
        logits = model(x)
        require(torch.isfinite(logits).all(), "Invalid segmentation scores")
        return logits[0].argmax(dim=0).numpy()


def score(args, final, expected):
    from run_pilot_checks import configure_cpu
    configure_cpu(fit.SEED)
    import rasterio

    model = fit.network()
    meta = fit.restore(final, model)
    model.eval()
    records, masks = [], {}
    path = args.dataset / f"{args.batch:02d}"
    for ref in expected:
        name = ref["patch"]
        with rasterio.open(path / f"{name}-s2l1c.tif") as image:
            inputs, valid = base.model_grid(image.read(base.BAND_NUMBERS))
        prediction = predict(model, inputs, valid)
        with rasterio.open(path / f"{name}-target.tif") as labels:
            mask, cells = compare(prediction, valid, labels.read(1))
            dest = args.worker_output / f"{name}.tif"
            with rasterio.open(dest, "w", driver="GTiff", height=labels.height,
                               width=labels.width, count=1, dtype="uint8", nodata=255,
                               crs=labels.crs, transform=labels.transform, compress="deflate") as out:
                out.write(mask, 1)
                out.set_band_description(1, "0 clear, 1 thick, 2 thin, 3 shadow, 255 excluded")
        row = {"patch": name, "roi": ref["roi"], **dict(zip(CELLS, cells))}
        binary(row, ref)
        masks[dest.name] = data.digest(dest)
        records.append(row)
    data.finish(args.worker_output, {"implementation": data.digest(__file__),
                "weights_sha256": meta["weights_sha256"], "records": records,
                "records_sha256": data.object_hash(records), "masks": masks})


def publish(output, report, rows):
    path = output / "summary"
    with tempfile.TemporaryDirectory(dir=output) as stage:
        tmp = Path(stage)
        with (tmp / "patches.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        report["patches_sha256"] = data.digest(tmp / "patches.csv")
        data.json_write(tmp / "metadata.json", report)
        if path.exists():
            require(data.json_read(path / "metadata.json") == report and
                    data.digest(path / "patches.csv") == report["patches_sha256"],
                    "Existing comparison differs")
        else:
            tmp.rename(path)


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
    source, expected = reference()
    final = fit.final_checkpoint(args.model)
    if args.worker_output:
        i = args.batch*data.BATCH
        score(args, final, expected[i:i+data.BATCH])
        return
    weights = data.digest(final / "weights.pt")
    records = []
    for n in range(data.BATCHES):
        rows = data.batch_rows(args.dataset, n)
        require(data.verify(args.dataset, n, rows) == source["source_batch_sha256"][n],
                "Baseline inputs differ")
        path = args.output / f"{n:02d}"
        if not path.exists():
            data.guarded_batch(__file__, path, n)
        record = data.json_read(path / "metadata.json")
        require(record["weights_sha256"] == weights and record["implementation"] == data.digest(__file__)
                and data.object_hash(record["records"]) == record["records_sha256"]
                and len(record["records"]) == len(rows), "Incompatible segmentation result")
        for row in rows:
            name = row["tortilla:id"]+".tif"
            require(data.digest(path / name) == record["masks"][name], "Changed prediction")
        records.extend(record["records"])
    report = {"results": summary(records, expected), "weights_sha256": weights,
              "baseline_patches_sha256": source["patches_sha256"],
              "implementation": data.digest(__file__), "training_code": data.digest(fit.__file__)}
    publish(args.output, report, records)
    print(f"Verified comparison for {len(records)} patches in {args.output / 'summary'}")


if __name__ == "__main__":
    main()
