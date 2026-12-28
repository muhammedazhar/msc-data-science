#!/usr/bin/env python3
"""Build a standalone human and AI agreement report after Cloud Review is locked."""

import argparse
import base64
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import webbrowser
from zipfile import BadZipFile

import cloud_agreement_inputs as inputs
import cloud_agreement_metrics as metrics
import cloud_fonts
from cloud_review_db import CLASSES, Conflict, UNCERTAIN
from prepare_cloud_review import DEFAULT, MODES, SIZE, data, folder, require

ASSETS = Path(__file__).with_name("cloud_agreement")
OUTPUT = DEFAULT.parent / "ua-agreement-v1"
COUNTS = ("total", "scored", "matches", "disagreed", "human_only_uncertain",
          "ai_only_uncertain", "both_uncertain")
RATES = ("agreement", "cloud_agreement", "kappa")


def example():
    """Fictional masks only. Include disagreement, exact agreement and no shared labels."""
    import numpy as np
    from scipy.ndimage import gaussian_filter

    rows, human, ai = [], {}, {}
    rng = np.random.default_rng(1234)

    def field(radius):
        noise = gaussian_filter(rng.standard_normal((SIZE, SIZE)), radius)
        return noise / noise.std()

    for i in range(8):
        key = f"demo-{i+1}"
        rows.append(dict(id=key, site="Example A" if i < 4 else "Example B",
                         date=f"Sample {i+1}"))
        layer = field(18) + field(5)*0.28 + field(1.5)*0.12
        edge = field(9)*0.3
        shade = np.roll(layer, (48, -28), axis=(0, 1))
        left = np.select([layer > 1.35, layer > .57, shade > 1.1], [1, 2, 3], 0)
        right = np.select([layer+edge > 1.05, layer+edge > .72, shade-edge > .86],
                          [1, 2, 3], 0)
        left[field(14) > 2] = UNCERTAIN
        right[field(12) > 2] = UNCERTAIN
        if i == 6:
            right = left.copy()
        if i == 7:
            left.fill(UNCERTAIN)
        human[key] = left.astype("uint8").tobytes()
        ai[key] = right.astype("uint8").tobytes()
    return rows, human, ai, {"source": "Synthetic demo only"}


def analyse(rows, human, ai, provenance, demo):
    keys = [r["id"] for r in rows]
    require(rows and len(set(keys)) == len(rows) and set(keys) == set(human) == set(ai),
            "The observation lists do not match")
    records = []
    for row in rows:
        key = row["id"]
        records.append(dict(id=key, site=row["site"], date=row["date"],
                            **metrics.compare(human[key], ai[key])))
    sites = {site: metrics.combine(r for r in records if r["site"] == site)
             for site in sorted({r["site"] for r in records})}
    return dict(demo=demo, provenance=provenance, size=SIZE, classes=CLASSES,
                matrix_rows="human", matrix_columns="AI", pooled=metrics.combine(records),
                sites=sites, records=records)


def write_csv(path, report):
    groups = [("pooled", "all", report["pooled"])]
    groups.extend(("site", site, result) for site, result in report["sites"].items())
    groups.extend(("observation", r["id"], r) for r in report["records"])
    with path.open("x", newline="", encoding="utf-8") as stream:
        out = csv.writer(stream)
        out.writerow(["source", "scope", "id", "site", "date", *COUNTS, *RATES,
                      "class", "human", "ai", "precision", "recall", "f1", "iou"])
        for scope, key, result in groups:
            for name in CLASSES:
                by_class = result["classes"][name]
                out.writerow(["synthetic" if report["demo"] else "locked", scope, key,
                              result.get("site", ""), result.get("date", ""),
                              *(result[k] for k in COUNTS+RATES), name,
                              *(by_class[k] for k in ("human", "ai", "precision", "recall", "f1", "iou"))])


def inline(value):
    """Keep embedded JSON inert, including text that might otherwise close a script tag."""
    return json.dumps(value, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")


def encoded(blob):
    return base64.b64encode(blob).decode("ascii")


def write_dashboard(path, report, human, ai, root):
    # Stream one observation at a time. The browser decodes only the selected pair.
    template = (ASSETS / "index.html").read_text(encoding="utf-8")
    before, after = template.split("<!-- DATA -->")
    with path.open("x", encoding="utf-8") as stream:
        styles = cloud_fonts.embedded_css() + "\n" + (ASSETS / "style.css").read_text(encoding="utf-8")
        stream.write(before.replace("/* STYLE */", styles))
        stream.write(f'<script type="application/json" id="report">{inline(report)}</script>\n')
        csv_text = path.with_name("agreement.csv").read_text(encoding="utf-8")
        stream.write(f'<script type="application/json" id="table-data">{inline(csv_text)}</script>\n')
        for i, row in enumerate(report["records"]):
            key = row["id"]
            record = dict(human=encoded(human[key]), ai=encoded(ai[key]))
            if not report["demo"]:
                directory = folder(root, i//8+1)
                for mode in MODES:
                    record[mode] = encoded((directory / f"{key}-{mode}.png").read_bytes())
            stream.write(f'<script type="application/json" id="pair-{i}">{inline(record)}</script>\n')
        stream.write(after.replace("/* SCRIPT */", (ASSETS / "dashboard.js").read_text(encoding="utf-8")))


def build(stage, demo=False, root=DEFAULT, reference=inputs.REFERENCE):
    rows, human, ai, provenance = example() if demo else inputs.load(root, reference)
    report = analyse(rows, human, ai, provenance, demo)
    data.json_write(stage / "agreement.json", report)
    write_csv(stage / "agreement.csv", report)
    write_dashboard(stage / "index.html", report, human, ai, root)
    files = {name: data.digest(stage / name) for name in ("agreement.json", "agreement.csv", "index.html")}
    sources = [Path(__file__), Path(inputs.__file__), Path(metrics.__file__),
               *(ASSETS / name for name in ("index.html", "style.css", "dashboard.js")),
               Path(cloud_fonts.__file__), cloud_fonts.CSS, cloud_fonts.LICENCE, *cloud_fonts.FONTS]
    data.finish(stage, dict(demo=demo, files=files, provenance=provenance,
                            implementation={p.name: data.digest(p) for p in sources},
                            observations=len(rows), scored=report["pooled"]["scored"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="Use fictional masks without reading either packet")
    parser.add_argument("--open", action="store_true", help="Open the finished report in a browser")
    parser.add_argument("--output", type=Path, help="New local directory for the report")
    parser.add_argument("--batch", type=int, help=argparse.SUPPRESS)
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker_output:
        os.nice(10)
        build(args.worker_output, args.demo)
        return
    if not args.demo:
        inputs.human_lock()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    target = (args.output or OUTPUT / (("demo-" if args.demo else "locked-") + stamp)).resolve()
    for packet in (DEFAULT, inputs.REFERENCE.parent, DEFAULT.parent / "ua-01-ai-drafts-v1"):
        require(not target.is_relative_to(packet.resolve()), "Choose an output outside the annotation packets")
    data.guarded_batch(__file__, target, 0)
    page = target / "index.html"
    print("Synthetic demo" if args.demo else "Locked review comparison", page)
    if args.open:
        webbrowser.open(page.as_uri())


if __name__ == "__main__":
    try:
        main()
    except (Conflict, ValueError, RuntimeError, OSError, sqlite3.Error, BadZipFile) as error:
        raise SystemExit(str(error)) from None
