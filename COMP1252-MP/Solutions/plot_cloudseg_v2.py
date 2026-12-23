#!/usr/bin/env python3
"""Show the fixed V1 examples and the validation patch with the most shadow."""

import argparse
from datetime import datetime
import os
from pathlib import Path
import tempfile

import benchmark_cloudseg_v2 as comparison
from plot_cloudseg import CASES, base, data, require, score


def prediction(root, batch, name, valid):
    import numpy as np
    import rasterio

    path = root / batch / (name+".tif")
    receipt = data.json_read(path.parent / "metadata.json")
    require(data.digest(path) == receipt["masks"][path.name], "Prediction changed")
    with rasterio.open(path) as src:
        mask = src.read(1)
    require(np.array_equal(mask != 255, valid), "Different pixel support")
    return mask


def chart(args):
    import numpy as np
    import rasterio
    from matplotlib.colors import ListedColormap
    from matplotlib.figure import Figure
    from matplotlib.patches import Patch

    source, rows, _ = comparison.reference()
    config = base.identity()
    require(config == source["config"], "Different s2cloudless settings")
    most_shadow = max(rows, key=lambda r: r["shadow"]/sum(r[k] for k in score.CLASSES))
    examples = (CASES[0], most_shadow["patch"][:19], *CASES[1:])
    colours = ["#d9e8de", "#193e68", "#60b7e0", "#9a4270", "#eeeeeb", "#bf5910", "#393b42"]
    names = ["Clear", "Thick cloud", "Thin cloud", "Shadow", "Non-cloud", "Cloud", "Excluded"]
    cmap = ListedColormap(colours)
    fig = Figure(figsize=(12, 16), facecolor="white")
    axes = fig.subplots(len(examples), 4)
    fig.subplots_adjust(left=.134, right=.98, top=.862, bottom=.027, hspace=.27, wspace=.08)
    fig.text(.03, .963, "Cloud and shadow on five validation patches",
             fontsize=20, weight="bold", color="#172d43")
    fig.text(.03, .938, "Percentages show total cloud and shadow cover.  s2cloudless reports cloud only.",
             fontsize=11)
    fig.legend(handles=[Patch(color=c, label=n) for c, n in zip(colours, names)], ncol=7,
               loc="upper left", bbox_to_anchor=(.02, .93), frameon=False, handlelength=1.3,
               fontsize=11, columnspacing=1.6)
    results = []
    with tempfile.TemporaryDirectory(dir=args.worker_output) as tmp:
        detector = base.qa.ObservationReader(tmp, base.qa.model_identity()).detector
        for i, prefix in enumerate(examples):
            (index, ref), = [(j, row) for j, row in enumerate(rows) if row["patch"].startswith(prefix)]
            name = ref["patch"]
            batch = f"{index//data.BATCH:02d}"
            folder = args.dataset / batch
            with rasterio.open(folder / f"{name}-s2l1c.tif") as src:
                inputs, valid = base.model_grid(src.read(base.BAND_NUMBERS))
            with rasterio.open(folder / f"{name}-target.tif") as src:
                labels = src.read(1)
            prob = detector.get_cloud_probability_maps(inputs[None], num_threads=1)[0]
            require(all(ref[k] == v for k, v in base.compare(prob, valid, labels).items()),
                    "Different s2cloudless predictions")
            binary = (prob >= config["threshold"]).repeat(2, 0).repeat(2, 1).astype("uint8")+4
            keep = valid.repeat(2, 0).repeat(2, 1) & (labels < 4)
            older = prediction(args.previous, batch, name, keep)
            newer = prediction(args.results, batch, name, keep)
            site, stamp = name.split("__")
            date = datetime.strptime(stamp[:8], "%Y%m%d").strftime("%d %b %Y")
            record = {"patch": name}
            headings = ["Expert labels", "s2cloudless", "Original CNN", "Retrained CNN"]
            for j, mask in enumerate((labels, binary, older, newer)):
                ax = axes[i, j]
                cloud = (mask == 5) if j == 1 else np.isin(mask, (1, 2))
                fraction = float(cloud[keep].mean())
                shadow = None if j == 1 else float((mask[keep] == 3).mean())
                record[headings[j]] = {"cloud": fraction, "shadow": shadow}
                ax.imshow(np.where(keep, mask, 6), cmap=cmap, vmin=0, vmax=6, interpolation="nearest")
                ax.set_axis_off()
                if i == 0:
                    ax.set_title(headings[j], size=13, color="#172d43", pad=10, weight="bold")
                if j == 0:
                    ax.text(-.09, .53, site, transform=ax.transAxes, ha="right", va="bottom",
                            size=11, weight="bold", color="#172d43")
                    ax.text(-.09, .49, date, transform=ax.transAxes, ha="right", va="top",
                            size=10, color="#425566")
                text = f"{fraction:.1%} cloud"
                if shadow is not None:
                    text += f"  ·  {shadow:.1%} shadow"
                ax.text(.5, -.05, text, transform=ax.transAxes, ha="center", va="top",
                        size=10, color="#172d43")
            results.append(record)
    fig.savefig(args.worker_output / "examples.png", dpi=135)
    data.finish(args.worker_output, {"examples": results, "implementation": data.digest(__file__)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=data.DATA)
    parser.add_argument("--previous", type=Path, default=score.OUTPUT)
    parser.add_argument("--results", type=Path, default=comparison.OUTPUT)
    parser.add_argument("--output", type=Path, default=comparison.views.ROOT / "examples")
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker_output:
        os.nice(10)
        chart(args)
        return
    args.max_rss_mib, args.min_available_gib, args.max_seconds = 512, 1.5, 120
    data.run_guarded(args, script_path=__file__, operation="cloud-comparison")


if __name__ == "__main__":
    main()
