#!/usr/bin/env python3
"""Cache three private predictions for each fixed annotation image, one model per worker."""

import argparse
import os
from pathlib import Path
import tempfile

import compare_ukraine_clouds as study
import prepare_cloud_review as packet
from prepare_cloud_review import data, require

MODELS = ("s2cloudless", "v1", "v2")
CENTRE = slice(64, 192)
SELECTION = "0d0941193841e2d16e6c13f936d3763aaaf5d2b1987aff9065a3533325375519"


def predictor(name, temp):
    import numpy as np
    if name == "s2cloudless":
        detector = study.qa.ObservationReader(temp, study.qa.model_identity()).detector

        def binary(inputs):
            core = np.ascontiguousarray(inputs[CENTRE, CENTRE])
            prob = detector.get_cloud_probability_maps(core[None], num_threads=1)[0]
            require(np.isfinite(prob).all() and prob.min() >= 0 and prob.max() <= 1,
                    "Invalid s2cloudless probabilities")
            return prob >= study.qa.CONFIG["cloud_probability_threshold"]
        return binary

    from run_pilot_checks import configure_cpu
    configure_cpu(1253)
    training, inference = study.MODELS[name]
    model = study.cnn.v1.network()
    study.cnn.v1.restore(training.final_checkpoint(training.MODEL), model)
    model.eval()

    def segment(inputs):
        valid = np.ones(inputs.shape[:2], dtype=bool)
        result = inference.predict(model, inputs, valid)
        if name == "v2":
            result, _ = result
        return result[CENTRE, CENTRE]
    return segment


def configuration():
    config = study.settings()
    return {k: config[k] for k in ("baseline", "v1", "v2")}


def source(root, rows):
    require(data.object_hash(rows) == SELECTION, "Wrong review locations or dates")
    return dict(selection=SELECTION, inputs=data.object_hash(packet.verify(root, rows)),
                implementation=data.digest(__file__), models=configuration())


def run(stage, root, rows, name, identity):
    import numpy as np

    files = {}
    with tempfile.TemporaryDirectory(dir=stage) as temp:
        predict = predictor(name, temp)
        for i, row in enumerate(rows):
            path = packet.folder(root, i//8+1) / (row["id"]+".npy")
            inputs = np.load(path, allow_pickle=False)
            require(inputs.shape == (256, 256, 10) and np.isfinite(inputs).all(), "Bad input")
            values = predict(inputs)
            require(values.shape == (128, 128) and np.isin(values, range(2 if name == MODELS[0] else 4)).all(),
                    "Bad model output")
            dest = stage / (row["id"]+".bin")
            dest.write_bytes(values.astype("uint8").tobytes())
            files[dest.name] = data.digest(dest)
    data.finish(stage, dict(identity=identity, files=files))


def verify(root, rows, config, create=False):
    hashes = {}
    for i, name in enumerate(MODELS):
        path = root / "private" / name
        if create and not path.exists():
            data.guarded_batch(__file__, path, i)
        hashes[name] = packet.ua.verified(path, data.object_hash([config, name]),
                                          [row["id"]+".bin" for row in rows])
    return hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=packet.DEFAULT)
    parser.add_argument("--batch", type=int, help=argparse.SUPPRESS)
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker_output:
        os.nice(10)
    root = args.output
    rows = packet.verified_rows(root)
    config = source(root, rows)
    if args.worker_output:
        name = MODELS[args.batch]
        run(args.worker_output, root, rows, name, data.object_hash([config, name]))
        return
    hashes = verify(root, rows, config, create=True)
    record = dict(config=config, predictions=data.object_hash(hashes))
    path = root / "packet.json"
    if path.exists():
        require(data.json_read(path) == record, "Packet changed")
    else:
        data.json_write(path, record)
    print("Verified 192 private masks. No annotations or accuracy estimates created.")


if __name__ == "__main__":
    main()
