"""Score the held-out predictions of all five folds and draw the figures.

Every sample is scored by the model that never saw its location, at the
threshold that model's validation fold chose. A two-rule NDVI baseline is
scored under the same protocol for comparison.

    python evaluate.py [--cache DIR]

Writes Results/metrics.json, Results/per_sample.csv and three figures.
"""

import argparse
import csv
import json
from pathlib import Path

import matplotlib
import numpy as np
from scipy import ndimage

import common as c
from train import load_samples

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BLUE, ORANGE, INK, MUTED, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6"
LEVELS = c.LEVELS
PRE_NDVI = np.round(np.arange(0.0, 0.91, 0.1), 1)       # baseline rule 1: NDVI before is at least this
DROP_EDGES = np.linspace(-1.0, 1.0, 401)                # baseline rule 2: NDVI fell by at least this
SIZES = [("under 0.1 ha", 0, 10), ("0.1 to 0.5 ha", 10, 50), ("0.5 to 1 ha", 50, 100), ("over 1 ha", 100, 10**9)]
MIN_ALARM = 5            # false-alarm regions smaller than this many pixels are not counted
DETECTED = 0.5           # share of a clear-cut's pixels that must be predicted to count as outlined
NEAR = 128               # side, in pixels, of the window around a clear-cut for the second pixel score
EIGHT = np.ones((3, 3), int)


def tail(hist):
    """Counts at or above each bin."""
    return np.cumsum(hist[..., ::-1], axis=-1)[..., ::-1]


def best_f1(pos, neg):
    """Index of the best-F1 cut over the last axis (and any leading axes)."""
    tp, fp = tail(pos), tail(neg)
    f1 = 2 * tp / np.maximum(tp + fp + pos.sum(axis=-1, keepdims=True), 1)
    return np.unravel_index(np.argmax(f1), f1.shape)


def interval(values):
    low, high = np.percentile(values, [2.5, 97.5])
    return [round(float(low), 4), round(float(high), 4)]


def ndvi(sample):
    """NDVI on the first date and its fall by the second, for a whole block."""
    x = c.features(np.asarray(sample.pre), np.asarray(sample.post))
    return x[c.NDVI_PRE], x[c.NDVI_PRE] - x[c.NDVI_POST]


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(GRID)
    ax.tick_params(colors=MUTED, length=0, labelsize=9)
    ax.grid(color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--cache", type=Path, default=c.HERE / "cache")
    args = parser.parse_args()
    manifest = c.load_manifest()
    group = {s["id"]: s["group"] for s in manifest["samples"]}
    folds = [json.loads((c.RESULTS / f"fold{k}.json").read_text()) for k in range(c.FOLDS)]
    samples = load_samples(args.cache)

    # Pass 1: per-sample histograms, so that any threshold can be scored later.
    records = []
    for s in samples:
        truth, valid = np.asarray(s.ids) > 0, s.valid
        level = np.load(args.cache / "predictions" / f"{s.id}.npy")
        before, drop = ndvi(s)
        base = np.zeros((2, len(PRE_NDVI), len(DROP_EDGES) - 1), np.int64)
        for j, mask in enumerate((valid & truth, valid & ~truth)):
            for i, a in enumerate(PRE_NDVI):
                base[j, i] = np.histogram(drop[mask & (before >= a)], DROP_EDGES)[0]
        records.append(dict(
            sample=s, base=base,
            pos=np.bincount(level[valid & truth], minlength=LEVELS),
            neg=np.bincount(level[valid & ~truth], minlength=LEVELS)))

    # Pass 2: score each fold at thresholds chosen on its validation fold.
    rows, parts, alarms = [], [], []
    for k in range(c.FOLDS):
        cut = folds[k]["threshold_level"]
        chosen = [r for r in records if r["sample"].fold == (k + 1) % c.FOLDS]
        i, j = best_f1(sum(r["base"][0] for r in chosen), sum(r["base"][1] for r in chosen))
        folds[k]["baseline_rule"] = dict(ndvi_before_at_least=float(PRE_NDVI[i]),
                                         ndvi_drop_at_least=round(float(DROP_EDGES[j]), 3))
        for r in (r for r in records if r["sample"].fold == k):
            s = r["sample"]
            truth, valid = np.asarray(s.ids) > 0, s.valid
            pred = np.load(args.cache / "predictions" / f"{s.id}.npy") >= cut
            before, drop = ndvi(s)
            rule = (before >= PRE_NDVI[i]) & (drop >= DROP_EDGES[j])
            tp, fp, fn, tn = c.confusion(pred, truth, valid)
            btp, bfp, bfn, _ = c.confusion(rule, truth, valid)
            ids = np.asarray(s.ids)
            near = np.zeros_like(valid)
            for part in np.unique(ids[ids > 0]):
                inside = (ids == part) & valid
                if inside.any():
                    parts.append(dict(id=s.id, fold=k, pixels=int((ids == part).sum()),
                                      model=float(pred[inside].mean()), rule=float(rule[inside].mean()),
                                      where=[int(v) for v in np.argwhere(inside).mean(axis=0)]))
                    top, left = s.corner(parts[-1]["where"])
                    near[top:top + NEAR, left:left + NEAR] = True
            ntp, nfp, nfn, _ = c.confusion(pred, truth, valid & near)
            bntp, bnfp, bnfn, _ = c.confusion(rule, truth, valid & near)
            counts = {}
            for name, mask in (("model", pred), ("rule", rule)):
                regions, n = ndimage.label(mask & valid, structure=EIGHT)
                size = np.bincount(regions.ravel(), minlength=n + 1)
                hit = np.zeros(n + 1, bool)
                hit[np.unique(regions[truth])] = True
                false = [i for i in range(1, n + 1) if not hit[i] and size[i] >= MIN_ALARM]
                counts[name] = len(false)
                if name == "model":
                    alarms += [dict(id=s.id, pixels=int(size[i]),
                                    where=[int(v) for v in ndimage.center_of_mass(regions == i)])
                               for i in sorted(false, key=lambda i: -size[i])[:1]]
            rows.append(dict(id=s.id, fold=k, group=group[s.id], valid_pixels=int(valid.sum()),
                             positive_pixels=tp + fn, tp=tp, fp=fp, fn=fn, false_alarm_regions=counts["model"],
                             near_tp=ntp, near_fp=nfp, near_fn=nfn,
                             baseline_tp=btp, baseline_fp=bfp, baseline_fn=bfn,
                             baseline_near_tp=bntp, baseline_near_fp=bnfp, baseline_near_fn=bnfn,
                             baseline_false_alarm_regions=counts["rule"]))

    def total(subset, prefix=""):
        tp, fp, fn = (sum(r[prefix + k] for r in subset) for k in ("tp", "fp", "fn"))
        out = {k: round(v, 4) for k, v in c.scores(tp, fp, fn).items()}
        return dict(out, tp=tp, fp=fp, fn=fn)

    def detection(subset, key):
        table = {}
        for name, low, high in [("all", 0, 10**9)] + SIZES:
            chosen = [p for p in subset if low <= p["pixels"] < high]
            touched = sum(p[key] > 0 for p in chosen)
            outlined = sum(p[key] >= DETECTED for p in chosen)
            table[name] = dict(clear_cuts=len(chosen), touched=touched, outlined=outlined,
                               touched_share=round(touched / len(chosen), 4) if chosen else None,
                               outlined_share=round(outlined / len(chosen), 4) if chosen else None)
        return table

    # Bootstrap over location groups: resample whole groups with replacement.
    rng = np.random.default_rng(c.SEED)
    names = sorted({r["group"] for r in rows})
    by_group = {g: [r for r in rows if r["group"] == g] for g in names}
    draws = {m: {k: [] for k in ("precision", "recall", "f1", "iou")} for m in ("model", "baseline")}
    for _ in range(2000):
        picked = [r for g in rng.choice(names, len(names)) for r in by_group[g]]
        for m, prefix in (("model", ""), ("baseline", "baseline_")):
            for k, v in total(picked, prefix).items():
                if k in draws[m]:
                    draws[m][k].append(v)

    area = sum(r["valid_pixels"] for r in rows) / 1e6          # 100 km2 is one million 10 m pixels
    metrics = dict(
        samples=len(rows), location_groups=len(names),
        clear_cut_parts=len(parts), labelled_hectares=round(sum(r["positive_pixels"] for r in rows) / 100, 1),
        scored_area_km2=round(area * 100), labelled_share_of_pixels=round(
            sum(r["positive_pixels"] for r in rows) / sum(r["valid_pixels"] for r in rows), 6),
        model=dict(pixels=total(rows), interval_95={k: interval(v) for k, v in draws["model"].items()},
                   pixels_near_clear_cuts=total(rows, "near_"),
                   clear_cuts=detection(parts, "model"),
                   false_alarm_regions_per_100_km2=round(sum(r["false_alarm_regions"] for r in rows) / area, 1)),
        baseline=dict(pixels=total(rows, "baseline_"), pixels_near_clear_cuts=total(rows, "baseline_near_"),
                      interval_95={k: interval(v) for k, v in draws["baseline"].items()},
                      clear_cuts=detection(parts, "rule"),
                      false_alarm_regions_per_100_km2=round(
                          sum(r["baseline_false_alarm_regions"] for r in rows) / area, 1)),
        by_fold=[dict(fold=k, samples=sum(r["fold"] == k for r in rows), threshold_probability=folds[k]["threshold_probability"],
                      best_step=folds[k]["best_step"], baseline_rule=folds[k]["baseline_rule"],
                      model=total([r for r in rows if r["fold"] == k]),
                      baseline=total([r for r in rows if r["fold"] == k], "baseline_"))
                 for k in range(c.FOLDS)],
        by_tile={t: dict(samples=sum(r["id"].startswith(t) for r in rows),
                         model=total([r for r in rows if r["id"].startswith(t)]),
                         baseline=total([r for r in rows if r["id"].startswith(t)], "baseline_"))
                 for t in c.SOURCES},
        by_season={name: dict(samples=len(chosen), model=total(chosen), baseline=total(chosen, "baseline_"),
                              clear_cuts=detection([p for p in parts if (5 <= int(p["id"][11:13]) <= 9) == leafy],
                                                   "model"))
                   for name, leafy in (("May to September", True), ("October to April", False))
                   for chosen in [[r for r in rows if (5 <= int(r["id"][11:13]) <= 9) == leafy]]},
        settings=dict(near_window_pixels=NEAR, detected_share=DETECTED, min_false_alarm_pixels=MIN_ALARM, bootstrap_draws=2000))
    (c.RESULTS / "metrics.json").write_text(json.dumps(metrics, indent=1) + "\n")
    with open(c.RESULTS / "per_sample.csv", "w", newline="") as handle:
        writer = csv.DictWriter(handle, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    # Figure 1: precision against recall, pooled over the five held-out folds.
    pos, neg = sum(r["pos"] for r in records), sum(r["neg"] for r in records)
    tp, fp = tail(pos)[1:], tail(neg)[1:]
    bpos, bneg = sum(r["base"][0] for r in records), sum(r["base"][1] for r in records)
    usual = int(np.argmax(np.bincount([np.searchsorted(PRE_NDVI, f["baseline_rule"]["ndvi_before_at_least"])
                                       for f in folds])))
    btp, bfp = tail(bpos[usual]), tail(bneg[usual])
    fig, ax = plt.subplots(figsize=(6.4, 4.6), dpi=200)
    style(ax)
    keep = tp + fp > 0
    ax.plot(tp[keep] / pos.sum(), tp[keep] / (tp + fp)[keep], color=BLUE, linewidth=2)
    keep = (btp + bfp > 0) & (DROP_EDGES[:-1] >= 0)
    ax.plot(btp[keep] / bpos[usual].sum(), btp[keep] / (btp + bfp)[keep], color=ORANGE, linewidth=2)
    for name, colour, m in (("U-Net", BLUE, metrics["model"]["pixels"]),
                            ("NDVI rule", ORANGE, metrics["baseline"]["pixels"])):
        ax.scatter([m["recall"]], [m["precision"]], s=60, color=colour, edgecolor="white", linewidth=2, zorder=3)
        ax.annotate(f"{name}\nF1 {m['f1']:.2f}" if m["f1"] >= 0.01 else f"{name}\nF1 {m['f1']:.3f}",
                    (m["recall"], m["precision"]), xytext=(10, 8),
                    textcoords="offset points", color=INK, fontsize=9)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_xlabel("Recall (share of labelled pixels found)", color=MUTED, fontsize=9)
    ax.set_ylabel("Precision (share of flagged pixels that are labelled)", color=MUTED, fontsize=9)
    ax.set_title("Held-out locations: precision against recall, per pixel", color=INK, fontsize=11, loc="left")
    fig.tight_layout()
    fig.savefig(c.RESULTS / "precision_recall.png")
    plt.close(fig)

    # Figure 2: share of clear-cuts detected, by size.
    fig, ax = plt.subplots(figsize=(6.4, 3.8), dpi=200)
    style(ax)
    ax.grid(axis="x", visible=False)
    for offset, colour, key, name in ((-0.2, BLUE, "model", "U-Net"), (0.2, ORANGE, "baseline", "NDVI rule")):
        values = [metrics[key]["clear_cuts"][n]["touched_share"] or 0 for n, _, _ in SIZES]
        bars = ax.bar(np.arange(len(SIZES)) + offset, values, width=0.36, color=colour, label=name)
        ax.bar_label(bars, [f"{v:.0%}" for v in values], color=INK, fontsize=9, padding=2)
    ax.set_xticks(range(len(SIZES)), [f"{n}\n({metrics['model']['clear_cuts'][n]['clear_cuts']} clear-cuts)"
                                      for n, _, _ in SIZES])
    ax.set_ylim(0, 1)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1))
    ax.legend(frameon=False, fontsize=9, labelcolor=INK)
    ax.set_title("Held-out locations: share of labelled clear-cuts flagged, by size", color=INK, fontsize=11, loc="left")
    fig.tight_layout()
    fig.savefig(c.RESULTS / "recall_by_size.png")
    plt.close(fig)

    # Figure 3: examples chosen by fixed rules, not by eye.
    big = sorted((p for p in parts if p["pixels"] >= 20), key=lambda p: p["model"])
    found = [p for p in big if p["model"] >= DETECTED]
    missed = [p for p in big if p["model"] < DETECTED]
    picks = [("Detected, typical", found[len(found) // 2]), ("Detected, weakest", found[0]),
             ("Missed, typical", missed[len(missed) // 2]), ("Missed, largest", max(missed, key=lambda p: p["pixels"])),
             ("Largest false alarm", max(alarms, key=lambda a: a["pixels"])),
             ("Largest false alarm,\nMay to September",
              max((a for a in alarms if 5 <= int(a["id"][11:13]) <= 9), key=lambda a: a["pixels"]))]
    lookup = {r["sample"].id: r["sample"] for r in records}
    fig, axes = plt.subplots(len(picks), 3, figsize=(7.5, 2.55 * len(picks)), dpi=110)
    for row, (title, pick) in zip(axes, picks):
        s = lookup[pick["id"]]
        top, left = s.corner(pick["where"])
        window = np.s_[top:top + 128, left:left + 128]
        level = np.load(args.cache / "predictions" / f"{s.id}.npy")
        pred = level[window] >= folds[s.fold]["threshold_level"]
        truth = np.asarray(s.ids[window]) > 0
        rgb = [np.asarray(stack[(slice(0, 3),) + window])[::-1].astype(np.float32).transpose(1, 2, 0)
               for stack in (s.pre, s.post)]
        white = max(1800.0, 1.1 * float(np.percentile(np.stack(rgb), 90)))   # brighter scale for snow scenes
        for ax, image, name in zip(row, (rgb[0], rgb[1], rgb[1]), ("before", "after", "after, with outlines")):
            ax.imshow(np.clip(image / white, 0, 1) ** 0.8)
            ax.set_xticks([])
            ax.set_yticks([])
            ax.set_title(name, fontsize=8, color=MUTED)
        row[0].set_ylabel(f"{title}\n{s.id[:16]}", fontsize=8, color=INK)
        for mask, colour in ((truth, "white"), (pred, ORANGE)):   # dark casing keeps lines visible on snow
            if mask.any():
                row[2].contour(mask, levels=[0.5], colors=INK, linewidths=3.2)
                row[2].contour(mask, levels=[0.5], colors=colour, linewidths=1.5)
    fig.suptitle("White outline: published label.  Orange outline: prediction.  Each panel is 1.28 km wide.",
                 fontsize=9, color=INK, y=0.995)
    fig.tight_layout()
    fig.savefig(c.RESULTS / "examples.png")
    plt.close(fig)

    print(json.dumps({k: metrics[k] for k in ("samples", "location_groups", "clear_cut_parts", "model", "baseline")},
                     indent=1))


if __name__ == "__main__":
    main()
