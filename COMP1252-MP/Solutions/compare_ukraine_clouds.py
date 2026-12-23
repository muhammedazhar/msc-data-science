#!/usr/bin/env python3
"""Compare cloud cover and model agreement on matched Ukrainian forest crops."""

import csv
import os
import tempfile

import benchmark_cloudseg_v2 as cnn
import prepare_ukraine_clouds as prep
from prepare_ukraine_clouds import CENTRE, ROOT, baseline, data, qa, require

REPORT = ROOT / "Docs/Reviews/UkraineCloudsV1"
MODELS = {"v1": (cnn.v1, cnn.scores), "v2": (cnn.fit, cnn)}
LABELS = ("site", "date", "scene", "role", "region")


def settings():
    result = dict(baseline=baseline.identity(), selection=[prep.CASE_HASH, prep.TRAINING_HASH],
                  preparation=data.digest(prep.__file__), comparison=data.digest(__file__))
    for version, (training, inference) in MODELS.items():
        published = data.json_read(REPORT.parent / ("CloudSegmentation"+version.upper()) / "metadata.json")
        checkpoint = training.final_checkpoint(training.MODEL)
        require(data.digest(inference.__file__) == published["implementation"]
                and data.digest(checkpoint / "weights.pt") == published["weights_sha256"],
                "Inconsistent model or inference implementation")
        result[version] = {k: published[k] for k in ("weights_sha256", "implementation", "training_code")}
    return result


def source(root, row):
    return root / "inputs" / f"{1+row['index']//prep.BATCH:02}" / prep.name(row)


def expand(array):
    require(array.shape == (32, 32), "Expected a 32 by 32 decision grid")
    return array.repeat(2, 0).repeat(2, 1)


def s2cloudless(root, stage, rows):
    """The unbuffered detector is pixelwise. Reproduce all original probabilities."""
    import numpy as np

    with tempfile.TemporaryDirectory(dir=stage) as tmp:
        detector = qa.ObservationReader(tmp, qa.model_identity()).detector
        for row in rows:
            with np.load(source(root, row), allow_pickle=False) as window:
                core = np.ascontiguousarray(window["inputs"][CENTRE, CENTRE])
                prob = detector.get_cloud_probability_maps(core[None], num_threads=1)[0]
                require(np.isfinite(prob).all() and np.array_equal(expand(prob), window["archived"]),
                        f"Different s2cloudless probabilities for {row['site']} on {row['date']}")
                np.savez(stage / prep.name(row), probability=prob)


def segment(root, stage, rows, version):
    from run_pilot_checks import configure_cpu
    import numpy as np

    configure_cpu(1253)
    training, inference = MODELS[version]
    model = cnn.v1.network()
    cnn.v1.restore(training.final_checkpoint(training.MODEL), model)
    model.eval()
    for row in rows:
        with np.load(source(root, row), allow_pickle=False) as window:
            inputs, valid = window["inputs"], window["valid"]
        result = inference.predict(model, inputs, valid)
        if version == "v2":
            result, _ = result
        np.savez(stage / prep.name(row), mask=result[CENTRE, CENTRE].astype("uint8"))


def predictions(root, row):
    import numpy as np

    root = root / "models"
    with np.load(root / "s2cloudless" / prep.name(row), allow_pickle=False) as ref:
        s2 = expand(ref["probability"]) >= qa.CONFIG["cloud_probability_threshold"]
    with np.load(root / "v1" / prep.name(row), allow_pickle=False) as v1, \
            np.load(root / "v2" / prep.name(row), allow_pickle=False) as v2:
        return s2, expand(v1["mask"]), expand(v2["mask"])


def counts(region, s2, v1, v2, window):
    """Use the common binary cloud definition. Neither shadow nor a QA buffer is cloud."""
    import numpy as np

    require(region.dtype == s2.dtype == bool and region.any()
            and all(m.shape == region.shape for m in (s2, v1, v2))
            and all(np.isin(m, range(4)).all() for m in (v1, v2)), "Invalid mask")
    def n(mask):
        return int(np.count_nonzero(mask & region))

    a, b = np.isin(v1, (1, 2)), np.isin(v2, (1, 2))
    values = dict(pixels=int(region.sum()), s2_cloud=n(s2))
    for name, mask in (("v1", v1), ("v2", v2)):
        for i, label in enumerate(baseline.CLASSES):
            values[name+"_"+label] = n(mask == i)
    values.update(v1_v2_same_class=n(v1 == v2), v1_v2_same_cloud=n(a == b),
                  v1_s2_same_cloud=n(a == s2), v2_s2_same_cloud=n(b == s2),
                  all_same_cloud=n((a == b) & (a == s2)),
                  v1_clear_to_thin=n((v1 == 0) & (v2 == 2)),
                  v1_clear_to_shadow=n((v1 == 0) & (v2 == 3)),
                  v1_masked_to_clear=n((v1 != 0) & (v2 == 0)),
                  qa_cloud=n(window["qa_cloud"]), qa_buffer=n(window["buffer"]),
                  qa_shadow_risk=n(window["shadow_risk"]), qa_haze_risk=n(window["haze_risk"]),
                  qa_flagged=n(window["buffer"] | window["shadow_risk"] | window["haze_risk"]))
    return values


def collect(root, rows):
    import numpy as np

    with np.load(root / "inputs/00/regions.npz", allow_pickle=False) as masks:
        regions = {key: masks[key] for key in prep.REGIONS}
    case = data.json_read(prep.CASE)
    result = []
    for row in rows:
        models = predictions(root, row)
        areas = {"crop": np.ones((64, 64), dtype=bool)}
        if row["site"] == "site-09":
            areas.update(regions)
        with np.load(source(root, row), allow_pickle=False) as window:
            for region, area in areas.items():
                values = counts(area, *models, window)
                if region != "crop":
                    t = case["timeline"][row["index"]]
                    detail = t["target_metrics" if region.startswith("anchor") else "control_detail"]
                    check = detail["context" if region.endswith("context") else "roi"]
                    require(values["pixels"] == check["region_pixels"]
                            and values["qa_flagged"] == check["unusable_pixels"]
                            and values["qa_buffer"] == check["cloud_buffer_pixels"],
                            "Original regional QA differs")
                info = {k: row[k] for k in LABELS if k != "region"}
                result.append(dict(**info, region=region, **values))
    return result


def summarise(records):
    crops = [r for r in records if r["region"] == "crop"]
    site = [r for r in crops if r["site"] == "site-09"]
    pilot = [r for r in crops if r["site"] != "site-09"]
    pairs = [r for r in pilot if r["role"] != "other"]
    require((len(site), len(pilot), len(pairs), len(records)) == (13, 136, 26, 201),
            "Unexpected comparison roster")
    results = {}
    for name, group in (("site-09", site), ("pilot", pilot), ("pilot_endpoints", pairs)):
        total = {k: sum(r[k] for r in group) for k in group[0] if k not in LABELS}
        for model in MODELS:
            total[model+"_fully_clear_crops"] = sum(r[model+"_clear"] == r["pixels"] for r in group)
        total["s2_no_cloud_crops"] = sum(r["s2_cloud"] == 0 for r in group)
        results[name] = dict(observations=len(group), **total)
    return results


def publish(root, stage, rows, config, identity):
    records = collect(root, rows)
    path = stage / "observations.csv"
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    data.json_write(stage / "results.json", dict(config=config, identity=identity,
                    observations_sha256=data.digest(path), results=summarise(records)))


def main():
    args = prep.options(__doc__).parse_args()
    if args.worker_output:
        os.nice(10)
    root, stage = args.output, args.worker_output
    rows = prep.roster()
    config = settings()
    hashes = prep.prepare(root, rows)
    identity = data.object_hash([config, rows, hashes])
    names = [prep.name(row) for row in rows]
    for i, folder in enumerate(("s2cloudless", "v1", "v2", "comparison")):
        path = root / "models" / folder if folder != "comparison" else root / folder
        files = names if folder != "comparison" else ["observations.csv", "results.json"]
        if stage and i == args.batch:
            if folder == "s2cloudless":
                s2cloudless(root, stage, rows)
            elif folder in MODELS:
                segment(root, stage, rows, folder)
            else:
                publish(root, stage, rows, config, identity)
            data.finish(stage, dict(identity=identity, files={k: data.digest(stage / k) for k in files}))
            return
        if not path.exists():
            require(not stage, "Missing prior stage")
            data.guarded_batch(__file__, path, i)
        outputs = prep.verified(path, identity, files)
        identity = data.object_hash([identity, outputs])
    print("Verified all 149 matched observations in", root / "comparison")


if __name__ == "__main__":
    main()
