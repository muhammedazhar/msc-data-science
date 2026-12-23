#!/usr/bin/env python3
"""Score the locked review set on common, human-labelled 10 m pixels."""

import argparse
import os
from pathlib import Path

import predict_cloud_review as predictions
from cloud_review_db import CLASSES, Labels, UNCERTAIN
from prepare_cloud_review import DEFAULT, SIZE, data, require, verified_rows

MODELS = predictions.MODELS


def packet_info(root):
    rows = verified_rows(root)
    packet = data.json_read(root / "packet.json")
    config = predictions.source(root, rows)
    require(packet["config"] == config, "Inputs or model identity changed")
    hashes = predictions.verify(root, rows, config)
    require(data.object_hash(hashes) == packet["predictions"], "Predictions changed")
    return rows, data.object_hash(packet)


def ratio(n, d):
    return n/d if d else None


def metrics(tp, fp, fn, tn):
    return dict(tp=tp, fp=fp, fn=fn, tn=tn, support=tp+fn, precision=ratio(tp, tp+fp),
                recall=ratio(tp, tp+fn), f1=ratio(2*tp, 2*tp+fp+fn), iou=ratio(tp, tp+fp+fn),
                accuracy=ratio(tp+tn, tp+tn+fp+fn))


def describe(matrix):
    """Rows are human classes. s2cloudless has only non-cloud and cloud columns."""
    import numpy as np

    def measure(actual, predicted):
        tp = fp = fn = tn = 0
        for i, row in enumerate(matrix.tolist()):
            for j, n in enumerate(row):
                if i in actual:
                    if j in predicted:
                        tp += n
                    else:
                        fn += n
                elif j in predicted:
                    fp += n
                else:
                    tn += n
        return metrics(tp, fp, fn, tn)

    require(matrix.shape in ((4, 2), (4, 4)), "Unexpected class count")
    cnn = matrix.shape[1] == 4
    cloud = measure((1, 2), (1, 2) if cnn else (1,))
    result = dict(cloud=cloud, matrix=matrix.tolist())
    if cnn:
        result["classes"] = {name: measure((i,), (i,)) for i, name in enumerate(CLASSES)}
        result["clear_rejected"] = ratio(int(matrix[0, 1:].sum()), int(matrix[0].sum()))
        result["accuracy"] = ratio(int(np.trace(matrix)), int(matrix.sum()))
    return result


def confusion(labels, prediction, columns):
    import numpy as np

    require(labels.shape == (SIZE, SIZE) and prediction.shape == (SIZE//2, SIZE//2)
            and np.isin(labels, [0, 1, 2, 3, UNCERTAIN]).all()
            and np.isin(prediction, range(columns)).all(), "Unexpected or incomplete labels")
    use = labels != UNCERTAIN
    pred = prediction.repeat(2, 0).repeat(2, 1)
    return np.bincount(labels[use]*columns+pred[use], minlength=4*columns).reshape(4, columns)


def score(root, rows, masks):
    import numpy as np

    totals = {k: np.zeros((4, 2 if k == "s2cloudless" else 4), dtype="int64") for k in MODELS}
    records = []
    for row in rows:
        key = row["id"]
        labels = np.frombuffer(masks[key], dtype="uint8").reshape(SIZE, SIZE)
        models = {}
        for name, total in totals.items():
            path = root / "private" / name / (key+".bin")
            prediction = np.fromfile(path, dtype="uint8").reshape(SIZE//2, SIZE//2)
            matrix = confusion(labels, prediction, total.shape[1])
            total += matrix
            models[name] = describe(matrix)
        records.append(dict(id=key, site=row["site"], date=row["date"],
                            scored=int((labels != UNCERTAIN).sum()), models=models))
    n = sum(row["scored"] for row in records)
    require(n > 0 and all(a.sum() == n for a in totals.values()), "No common support")
    return dict(observations=len(rows), locations=len({r["site"] for r in rows}),
                scored=n, uncertain=len(rows)*SIZE*SIZE-n, classes=CLASSES,
                models={k: describe(v) for k, v in totals.items()}, records=records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT)
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--batch", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not args.worker_output:
        data.guarded_batch(__file__, args.root / "benchmark", 0)
        return
    os.nice(10)
    rows, packet = packet_info(args.root)
    state, masks = Labels(args.root, rows, packet).snapshot(require_frozen=True)
    report = score(args.root, rows, masks)
    path = args.worker_output / "scores.json"
    data.json_write(path, dict(packet=packet, frozen=state["frozen"], **report))
    data.finish(args.worker_output, dict(implementation=data.digest(__file__), scores=data.digest(path)))


if __name__ == "__main__":
    main()
