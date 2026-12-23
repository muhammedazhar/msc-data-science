#!/usr/bin/env python3
"""Plot the first mixed scene and the three published baseline error examples."""

import argparse
from datetime import datetime
import os
from pathlib import Path
import tempfile

import benchmark_cloudseg as score
from benchmark_cloudseg import base, data, require

# The first patch with over 5% per class, then the V1 examples in report order.
CASES = ("ROI_00009__20190528", "ROI_07047__20190620",
         "ROI_00626__20200414", "ROI_00225__20190326")


def draw(args):
    import numpy as np
    import rasterio
    from matplotlib.figure import Figure
    from matplotlib.colors import ListedColormap
    from matplotlib.patches import Patch

    source, rows = score.reference()
    cfg = base.identity()
    require(cfg == source["config"], "Different cloud model")
    colours = ["#d9e8de", "#193e68", "#60b7e0", "#9a4270", "#eeeeeb", "#bf5910", "#393b42"]
    names = ["Clear", "Thick cloud", "Thin cloud", "Shadow", "Non-cloud", "Cloud", "Excluded"]
    cmap = ListedColormap(colours)
    fig = Figure(figsize=(10, 13.6), facecolor="white")
    axes = fig.subplots(4, 3)
    fig.subplots_adjust(left=.16, right=.98, top=.87, bottom=.04, hspace=.22, wspace=.07)
    fig.text(.03, .965, "Cloud cover on four validation patches", size=19, weight="bold",
             color="#172d43")
    fig.text(.03, .94, "Percentages show the share of valid pixels classified as cloud.", size=11)
    fig.legend(handles=[Patch(color=c, label=n) for c, n in zip(colours, names)], ncol=7,
               loc="upper left", bbox_to_anchor=(.02, .932), frameon=False, handlelength=1.3,
               fontsize=10, columnspacing=1.35)
    examples = []
    with tempfile.TemporaryDirectory(dir=args.worker_output) as tmp:
        detector = base.qa.ObservationReader(tmp, base.qa.model_identity()).detector
        for i, prefix in enumerate(CASES):
            (index, reference), = [(j, row) for j, row in enumerate(rows)
                                   if row["patch"].startswith(prefix)]
            name = reference["patch"]
            batch = f"{index//data.BATCH:02d}"
            folder = args.dataset / batch
            with rasterio.open(folder / f"{name}-s2l1c.tif") as src:
                inputs, valid = base.model_grid(src.read(base.BAND_NUMBERS))
            with rasterio.open(folder / f"{name}-target.tif") as src:
                labels = src.read(1)
            with rasterio.open(args.results / batch / f"{name}.tif") as src:
                predicted = src.read(1)
            prob = detector.get_cloud_probability_maps(inputs[None], num_threads=1)[0]
            counts = base.compare(prob, valid, labels)
            require(all(reference[k] == v for k, v in counts.items()), "Baseline differs")
            binary = (prob >= cfg["threshold"]).repeat(2, 0).repeat(2, 1).astype("uint8")+4
            keep = valid.repeat(2, 0).repeat(2, 1) & (labels < 4)
            require(np.array_equal(predicted != 255, keep), "Mask coverage changed")
            record = data.json_read(args.results / batch / "metadata.json")
            require(record["masks"][name+".tif"] == data.digest(args.results / batch / (name+".tif")),
                    "Prediction differs from the scored mask")
            display = datetime.strptime(prefix.split("__")[1], "%Y%m%d").strftime("%d %b %Y")
            labels_for_row = ["Expert labels", "s2cloudless", "Four-class CNN"]
            fractions = []
            for j, mask in enumerate((labels, binary, predicted)):
                ax = axes[i, j]
                cloud = (mask == 5) if j == 1 else np.isin(mask, (1, 2))
                fraction = float(cloud[keep].mean())
                fractions.append(fraction)
                ax.imshow(np.where(keep, mask, 6), cmap=cmap, vmin=0, vmax=6, interpolation="nearest")
                ax.set_axis_off()
                ax.set_title(f"{labels_for_row[j]}   {fraction:.1%}", fontsize=11, color="#172d43")
                if j == 0:
                    ax.text(-.08, .53, prefix.split("__")[0], transform=ax.transAxes,
                            ha="right", va="bottom", size=11, weight="bold", color="#172d43")
                    ax.text(-.08, .49, display, transform=ax.transAxes,
                            ha="right", va="top", size=10, color="#425566")
            examples.append({"patch": name, "expert": fractions[0], "baseline": fractions[1],
                             "segmentation": fractions[2]})
    fig.savefig(args.worker_output / "examples.png", dpi=140)
    data.finish(args.worker_output, {"examples": examples, "implementation": data.digest(__file__)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=data.DATA)
    parser.add_argument("--results", type=Path, default=score.OUTPUT)
    parser.add_argument("--output", type=Path, default=score.prep.train.ROOT / "examples")
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker_output:
        os.nice(10)
        draw(args)
        return
    args.max_rss_mib, args.min_available_gib, args.max_seconds = 512, 1.5, 120
    data.run_guarded(args, script_path=__file__, operation="cloud-examples")


if __name__ == "__main__":
    main()
