"""Rerun the fixed optical and radar checks with next-morning availability."""
import argparse
import csv
from datetime import timedelta
import json
import os
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from collect import validated
from acquire_land import field_sheet, save
from field_quality import utc
from field_round import assess, write_metadata
from land_sources.cache import iso
from land_sources.delivery import compare_routes, morning


def aggregate(rows):
    def options(name):
        return sum(r["routes"][name]["assisted"] == "review_radar" for r in rows)

    optical = sum(bool(row["optical"]) for row in rows)
    delay = sum(r["original"] == "review" and any(result["radar_after_delay"]
                for result in r["routes"].values()) for r in rows)
    counts = dict(assessments=len(rows), optical=optical, rtc_only=optical + options("rtc"),
                uk_index_only=optical + options("uk_index"), uk_direct_only=optical + options("uk_direct"),
                combined=optical + sum(bool(r["selected"]) for r in rows), delayed=optical + delay)
    # Diagnostic only. Hold the original sensing, geometry and decision gate fixed.
    for hours in (1, 2, 4, 5, 24):
        extra = timedelta(hours=hours)
        counts[f"lag_{hours}h"] = optical + sum(
            r["original"] == "review" and any(
                result["radar_pair"] and utc(result["earliest_pair_time"]) + extra <= utc(r["deadline"])
                for result in r["routes"].values())
            for r in rows)
    if counts["lag_24h"] != counts["delayed"]:
        raise ValueError("Receipt time diagnostic disagrees with delayed eligibility")
    return counts


def durations(routes, receipts):
    """One observation per original acquisition, independent of how many boxes it covers."""
    times = []
    for key, data in sorted(routes.items(), key=lambda entry: entry[0][17:32]):
        cdse, aws, rtc, uk, asf = (data[k] for k in ("cdse", "aws", "rtc", "uk", "asf"))
        end = utc(cdse["end"])

        def minutes(stamp):
            if not stamp:
                return None
            seconds = (utc(stamp) - end).total_seconds()
            if seconds < 0:
                raise ValueError("Availability precedes acquisition end")
            return round(seconds / 60, 3)

        def reads(prefix):
            matches = [r for r in receipts.values() if r["request"]["range"] is not None
                       and prefix in r["request"]["url"]]
            if not matches:
                raise ValueError("No transfer receipts")
            return round(sum(r["seconds"] for r in matches), 6)

        if (cdse["product"] != key or rtc["modified"] != rtc["created"]
                or cdse["alternate"]["product"] != aws["product"]):
            raise ValueError("Check the RTC archive version and source identity")
        times.append(dict(source=key, end=cdse["end"], cdse_cog_minutes=minutes(cdse["published"]),
                          cdse_standard_minutes=minutes(cdse["alternate"]["published"]),
                          asf_insert_minutes=minutes((asf["alternate"] or asf)["inserted"]),
                          aws_file_minutes=minutes(aws["transfer"]["modified"]),
                          aws_index_minutes=minutes(aws["indexed"]),
                          rtc_minutes=minutes(rtc["created"]),
                          uk_files_minutes=minutes(max(uk["transfer"]["modified"], uk["xml_modified"], key=utc)),
                          uk_index_minutes=minutes(uk["created"]),
                          aws_headers_seconds=aws["transfer"]["seconds"], rtc_headers_seconds=rtc["seconds"],
                          uk_header_seconds=uk["transfer"]["seconds"],
                          rtc_ranges_seconds=reads("/"+key+"/measurement/"),
                          uk_ranges_seconds=reads(uk["url"])))
    stats = {}
    for metric in times[0]:
        if metric.endswith(("_minutes", "_seconds")):
            series = [row[metric] for row in times if row[metric] is not None]
            if series:
                stats[metric] = dict(n=len(series), low=min(series), median=round(median(series), 5), high=max(series))
    return times, stats


def table(folder, name, rows):
    with (folder / name).open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def compare(args):
    import experiment
    from render import page

    samples = validated(args.original)
    output = args.worker_output

    def load(name):
        return json.loads((args.delivery / (name + ".json")).read_bytes())

    routes, uk = load("routes"), load("uk_measurements")
    if len(routes) != 8 or set(uk) != {k for k, v in samples.items() if "vv" in v}:
        raise ValueError("Incomplete acquisition comparison")
    results = {"original": [], "morning": []}
    old_reports = {}
    with TemporaryDirectory() as temp:
        base = Path(temp).resolve()
        for name, spec, start in experiment.sheets(None, base, args.masks):
            cutoff = utc(spec["as_of"])
            for stage, deadline in [("original", cutoff), ("morning", morning(cutoff))]:
                sheet = field_sheet(spec, start)
                sheet["as_of"] = iso(deadline)
                for case in sheet["cases"]:
                    case["scenes"] = [s for s in case["scenes"] if utc(s["sensed"]) <= cutoff]
                report = assess(sheet, base)
                if stage == "original":
                    old_reports[name] = report
                for checked in report["cases"]:
                    results[stage].append(compare_routes(checked, samples, uk, routes, start, cutoff, deadline))
    if experiment.baseline(old_reports) != json.loads((args.original / "baseline.json").read_bytes()):
        raise ValueError("Original worksheet or paper choices changed")
    old = json.loads((args.original / "decisions.json").read_bytes())
    pairs = []
    for original, later, expected in zip(results["original"], results["morning"], old, strict=True):
        if (original["routes"]["rtc"] != {k: expected[k] for k in original["routes"]["rtc"]}
                or original["box"] != later["box"] or original["box"] != expected["box"]
                or original["original_cutoff"][:10] != expected["deadline"]):
            raise ValueError("Prior radar comparison or roster changed")
        pairs.append(dict(box=original["box"], day_end=original["deadline"], morning=later["deadline"],
                          previous=original["action"], next_morning=later["action"],
                          selected=later["selected"], **{key: r["earliest_pair_time"]
                                                         for key, r in later["routes"].items()}))
    summary = {name: aggregate(rows) for name, rows in results.items()}
    summary["changed"] = sum(r["previous"] != r["next_morning"] for r in pairs)
    timings, stats = durations(routes, load("receipts"))
    summary.update(timings=stats, recent=load("recent"), rtc_counts=load("rtc_counts"))
    table(output, "decisions.csv", pairs)
    table(output, "timings.csv", timings)
    save(output, "evidence.json", results)
    save(output, "summary.json", summary)
    (output / "index.html").write_text(page(summary, pairs), encoding="utf-8")
    write_metadata(output, dict(requests=0, inputs="Original four deadlines and fixed observation windows"))
    print(json.dumps({k: summary[k] for k in ("original", "morning", "changed")}, indent=2))


if __name__ == "__main__":
    from validate_sample import run_guarded

    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("original", "masks", "delivery", "output"):
        parser.add_argument("--" + option, type=Path, required=True)
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    args.max_seconds, args.max_rss_mib, args.min_available_gib = 120, 512, 1.5
    if args.worker_output:
        os.nice(10)
        compare(args)
    else:
        run_guarded(args, script_path=__file__, operation="morning", gdal_cache_mib=8, warp_memory_mib=0)
