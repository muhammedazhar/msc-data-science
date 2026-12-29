"""Compare offline field checks with recorded decisions and a separate SCL desk reading."""
import argparse
from collections import Counter
import csv
from datetime import date
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "Solutions"))
ROSTER = ("july-21", "july-28", "april-7", "april-14")
READS = 5


def table(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def visits(demo):
    """Only score decisions within scope. No public survey is a visit."""
    records = table(HERE.parent / "rehearsal/allocations.csv")
    ordinary, = [r for r in records if r["reader"] == "C" and r["stage"] == "ordinary"]
    manual, = [r for r in records if r["reader"] == "C" and r["stage"] == "manual"]
    decisions = []
    for case in demo["cases"]:
        if not case["quality"]:
            continue
        key = case["id"]
        prior = f"V{case['slot']}" if case["slot"] else ""
        proposed = f"V{case['proposed_slot']}" if case["proposed_slot"] else ""
        baseline = ordinary[key] if ordinary[key] in ("V1", "V2") else ""
        reviewed = manual[key] if manual[key] in ("V1", "V2") else ""
        if prior != baseline:
            raise ValueError("Demo no longer starts from the recorded ordinary plan")
        decisions.append(dict(case=key, ordinary=baseline, proposed=proposed, manual=reviewed))
    if {r["case"] for r in decisions} != {"F2", "F3", "F4", "L3"}:
        raise ValueError("Paper comparison roster changed")
    return decisions


def rate_check(report, case, manual):
    q = case["quality"]
    history = q["history"]
    cutoff = date.fromisoformat(report["as_of"][:10])

    def days(condition):
        return sorted({int(h["date"][-2:]) for h in history if condition(h)})

    clear = days(lambda h: h["clear"])
    pairs = days(lambda h: h["clear"] and h["reference_clear"])
    conflicts = days(lambda h: h["conflicting"] > 0)
    disputed = sum(h["disputed_target_shadow"] + h["disputed_reference_shadow"] for h in history)
    expected_clear = [int(day) for day in manual["clear_days"].split()]
    expected_last = cutoff.replace(day=expected_clear[-1]).isoformat() if expected_clear else None
    expected_pairs = [int(day) for day in manual["paired_days"].split()]
    # In these fixed 3 x 3 regions each qualifying pass uses the identical footprint.
    # Test a more permissive policy only on these boxes and fortnight windows.
    older_ok = len(pairs) >= 3 and cutoff.day - pairs[-1] <= 7
    matches = {
        "geometry": (q["field_pixels"], q["interior_pixels"], q["target_pixels"],
                     q["reference_pixels"], q["shape_ok"]) == (50, 24, 9, 9, True),
        "visibility": clear == expected_clear and q["last_clear"] == expected_last,
        "identity": all(q[k] == int(manual[k]) for k in ("files", "passes", "dates")),
        "shadow": (q["shadow_target"] == int(manual["target_shadow"])
                   and q["shadow_reference"] == int(manual["reference_shadow"])
                   and sum(h["target_shadow"] + h["reference_shadow"] for h in history)
                   == int(manual["history_shadow"])
                   and conflicts == [int(day) for day in manual["conflict_days"].split()]
                   and disputed == int(manual["disputed_shadow"])),
        "pairs": pairs == expected_pairs,
        "comparison": q["comparable"] == (manual["comparable"] == "yes"),
    }
    return dict(deadline=cutoff.isoformat(), box=case["id"], files=q["files"], passes=q["passes"],
                dates=q["dates"], last_clear=q["last_clear"], usable_pair_days=pairs,
                latest_pass_required=q["comparable"], allow_older_pair_dates=older_ok,
                status=q["status"], matches=matches)


def score(reports, demo):
    desk = table(HERE / "desk.csv")
    lookup = {(row["deadline"], row["box"]): row for row in desk}
    results = []
    for report in reports.values():
        for case in report["cases"]:
            key = report["as_of"][:10], case["id"]
            results.append(rate_check(report, case, lookup.pop(key)))
    if lookup or len(results) != len(desk) or len(results) != 12:
        raise ValueError("Every box at both deadlines in both fortnights is required")
    correct = Counter()
    for result in results:
        correct.update(result["matches"])
    choices = visits(demo)
    return dict(attribution="Contains modified Copernicus Sentinel data 2025",
                reference="AI desk reading of SCL, not field truth or human adviser timing",
                decisions=choices, manual_slot_matches=sum(d["proposed"] == d["manual"] for d in choices),
                ordinary_slot_matches=sum(d["ordinary"] == d["manual"] for d in choices),
                checks_matched=dict(correct), box_deadlines=len(results),
                comparable=sum(row["latest_pass_required"] for row in results),
                older_allowed=sum(row["allow_older_pair_dates"] for row in results), records=results)


def run(folder, output):
    from contextlib import redirect_stdout
    from io import StringIO
    from types import SimpleNamespace
    from field_quality_demo import example
    from field_round import assess, save_report, write_metadata
    from overview import index_page
    from prepare import prepare

    # Recheck pinned masks and manifests before timing. Never fetch during a benchmark.
    settings = SimpleNamespace(folder=folder, download=False)
    with redirect_stdout(StringIO()):
        prepare(settings, 7, "july", (21, 28))
        prepare(settings, 4, "april", (7, 14))

    def evaluate():
        reports = {}
        for key in ROSTER:
            spec = json.loads((folder / f"{key}.json").read_text(encoding="utf-8"))
            reports[key] = assess(spec, folder)
        return reports

    reports = evaluate()  # Untimed warm-up
    times = []
    for _ in range(READS):
        start = perf_counter()
        repeated = evaluate()
        times.append(round(perf_counter() - start, 6))
        if reports != repeated:
            raise ValueError("Non-repeatable field evidence")

    demo = example()
    summary = score(reports, demo)
    summary["seconds_per_12"] = times
    summary["median_seconds_per_12"] = median(times)
    for key, report in {**reports, "paper": demo}.items():
        subdir = output / key
        subdir.mkdir()
        save_report(report, subdir)
    (output / "comparison.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (output / "index.html").write_text(index_page(summary, reports), encoding="utf-8")
    files = [HERE / name for name in ("april.csv", "july.csv", "desk.csv", "benchmark.py",
                                      "prepare.py", "manual_packet.py", "overview.py")]
    files.append(HERE.parent / "rehearsal/allocations.csv")
    files.extend(sorted((HERE.parents[2] / "Solutions").glob("field_*.py")))
    write_metadata(output, dict(inputs={f.name: sha256(f.read_bytes()).hexdigest() for f in files},
                                warmups=1, repeat_batches=READS))
    print(json.dumps({k: v for k, v in summary.items() if k != "records"}, indent=2))


def main():
    from validate_sample import run_guarded

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    args.max_seconds, args.max_rss_mib, args.min_available_gib = 180, 512, 1.5
    if args.worker_output:
        os.nice(10)
        run(args.folder, args.worker_output)
    else:
        run_guarded(args, script_path=__file__, operation="east-anglia", gdal_cache_mib=8, warp_memory_mib=0)


if __name__ == "__main__":
    main()
