#!/usr/bin/env python3
"""Display the June site-09 observations and two previously flagged July dates."""

from datetime import date
import os

import compare_ukraine_clouds as study
from compare_ukraine_clouds import data, prep, require

DAYS = ("2018-06-01", "2018-06-04", "2018-06-21", "2018-07-16", "2018-07-26")


def chart(root, stage):
    import numpy as np
    from matplotlib.colors import ListedColormap
    from matplotlib.figure import Figure
    from matplotlib.patches import Patch
    import matplotlib.patheffects as effects

    rows = prep.roster()
    inputs = prep.prepare(root, rows)
    config = study.settings()
    identity = data.object_hash([config, rows, inputs])
    for folder in ("s2cloudless", "v1", "v2"):
        outputs = prep.verified(root / "models" / folder, identity, [prep.name(r) for r in rows])
        identity = data.object_hash([identity, outputs])
    prep.verified(root / "comparison", identity, ["observations.csv", "results.json"])
    with np.load(root / "inputs/00/regions.npz", allow_pickle=False) as masks:
        target, control = masks["anchor_target"], masks["control"]
    colours = ["#e2eee6", "#24466c", "#60b8dd", "#953665", "#edefef", "#c36012", "#e1a337"]
    labels = ["Clear", "Thick cloud", "Thin cloud", "Shadow", "Unflagged", "Cloud", "Other QA flag"]
    cmap = ListedColormap(colours)
    headings = ("Sentinel-2 RGB", "s2cloudless", "V1", "V2", "Original QA")
    ink, body = "#163045", "#425968"
    fig = Figure(figsize=(13, 15), facecolor="white")
    axes = fig.subplots(len(DAYS), len(headings))
    fig.subplots_adjust(left=.097, right=.982, bottom=.065, top=.855, wspace=.065, hspace=.25)
    fig.text(.024, .962, "Site-09   /   Cloud and shadow over the forest study area",
             fontsize=20, color=ink, weight="bold")
    fig.text(.025, .935, "Ukraine, 2018    •    Each square covers 640 × 640 m. The outlines mark the target (solid) and control (dashed).",
             fontsize=12, color=body)
    fig.legend(handles=[Patch(color=c, label=n) for c, n in zip(colours, labels)], ncol=7,
               loc="upper left", bbox_to_anchor=(.016, .924), frameon=False, handlelength=1.25,
               fontsize=11, labelcolor=ink, columnspacing=1.75)
    for i, day in enumerate(DAYS):
        row, = [r for r in rows if r["site"] == "site-09" and r["date"] == day]
        binary, v1, v2 = study.predictions(root, row)
        with np.load(study.source(root, row), allow_pickle=False) as w:
            rgb = np.clip(w["rgb"].transpose(1, 2, 0)/.30, 0, 1)
            flags = w["buffer"] | w["shadow_risk"] | w["haze_risk"]
            qa = np.where(w["qa_cloud"], 5, np.where(flags, 6, 4))
        require(np.isfinite(rgb).all(), "Non-finite display values")
        for j, mask in enumerate((rgb, binary.astype("uint8")+4, v1, v2, qa)):
            ax = axes[i, j]
            ax.set_axis_off()
            if j == 0:
                ax.imshow(mask, interpolation="nearest")
                d = date.fromisoformat(day)
                ax.text(-.075, .5, f"{d.day} {d:%b}", transform=ax.transAxes, ha="right",
                        va="center", fontsize=12, color=ink, weight="bold")
            else:
                ax.imshow(mask, vmin=0, vmax=6, cmap=cmap, interpolation="nearest")
                for outline, style in ((target, "solid"), (control, "dashed")):
                    lines = ax.contour(outline, [.5], colors=[ink], linewidths=.9, linestyles=style)
                    lines.set_path_effects([effects.withStroke(linewidth=2, foreground="white")])
                if j == 1:
                    caption = f"{binary.mean():.1%} cloud"
                elif j == 4:
                    caption = f"{flags.mean():.1%} flagged"
                else:
                    caption = f"{np.isin(mask, (1, 2)).mean():.1%} cloud  ·  {(mask == 3).mean():.1%} shadow"
                ax.text(.5, -.046, caption, transform=ax.transAxes, ha="center", va="top",
                        fontsize=9.7, color=ink)
            if i == 0:
                ax.set_title(headings[j], fontsize=13, weight="bold", pad=10, color=ink)
    fig.text(.025, .013, "Percentages cover the whole crop. Original QA combines cloud, its 60 m buffer, shadow risk and haze risk.",
             fontsize=11, color=body)
    path = stage / "site-09.png"
    fig.savefig(path, dpi=140)
    data.finish(stage, {"dates": DAYS, "comparison": identity, "sha256": data.digest(path),
                        "implementation": data.digest(__file__)})


def main():
    args = prep.options(__doc__).parse_args()
    if args.worker_output:
        os.nice(10)
        chart(args.output, args.worker_output)
    else:
        data.guarded_batch(__file__, args.output / "figure", 0)


if __name__ == "__main__":
    main()
