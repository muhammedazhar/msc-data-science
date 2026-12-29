"""Replay direct GRD and the two archived fallback routes at both UK review times."""
import argparse
from datetime import timedelta
from hashlib import sha256
import json
from math import isfinite
import os
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "delivery"))
from collect import validated
from compare import table
from acquire_land import field_sheet, for_deadline, save
from field_quality import utc
from field_round import assess, write_metadata
from land_sources.cache import iso
from land_sources.delivery import morning, source_id
from land_sources.grd import PROCESSING, files
from land_sources.radar_chain import choose
from land_sources.review import review

PRIOR = "f44562f10a7380e55398f66daaa6782a01da65ddd175787df46ac46e6f07f990"
MEASUREMENTS = "95a67e86acf245e0406f45f6bf27e8e05dc15fef67c4440c95888f1fc70ac800"


def load(folder, name):
    return json.loads((folder / (name + ".json")).read_bytes())


def observations(folder, original):
    """Check the fixed roster and reconstruct input times from actual file receipts."""
    if load(folder, "metadata")["incomplete"] or load(folder, "errors") or load(folder, "radar_issues"):
        raise ValueError("Use a complete direct run")
    data = load(folder, "measurements")
    versions = {}
    for receipt in load(folder, "receipts").values():
        url = receipt["request"]["url"]
        if versions.setdefault(url, receipt["modified"]) != receipt["modified"]:
            raise ValueError("Conflicting archive versions")
    expected = {(k.split("/")[0], source_id(v)[:-5]): v for k, v in original.items() if "vv" in v}
    seen, rows = set(), {}
    for key, row in data.items():
        if row.get("route") != "grd":
            continue
        box = key.split("/")[0]
        product = row["id"]
        match = expected.pop((box, product[:-5]), None)
        if (not match or key != box + "/" + product
                or any(match[k] != row[k] for k in ("pass_id", "direction", "orbit", "platform"))
                or abs((utc(match["sensed"]) - utc(row["sensed"])).total_seconds()) > 1):
            raise ValueError("Changed acquisition roster")
        inputs = {band: files(product, band) for band in ("vv", "vh")}
        required = [*inputs["vv"], *inputs["vh"], *row["terrain"]]
        ready = max(utc(row["published"]), *(utc(versions[url]) for url in required))
        if (inputs != row["inputs"] or len(set(required)) != 10 or utc(row["ready_inputs"]) != ready
                or utc(row["received"]) != ready + PROCESSING
                or row["modified"] != [versions[inputs[b][-1]] for b in ("vv", "vh")]
                or row["unit"] != "sigma0_db" or max(row["grid_error_px"].values()) >= 0.5):
            raise ValueError("Invalid GRD geometry or timing evidence")
        if bool(row["values"]) == bool(row["nonpositive"]):
            raise ValueError("Missing or improperly accepted quality result")
        if row["values"]:
            for block in ("target", "reference"):
                sample = row["values"][block]
                if sample["pixels"] != 36 or not all(isfinite(sample[b]) for b in ("vv", "vh")):
                    raise ValueError("Incomplete radar block")
        seen.add(product)
        rows[key] = row
    if expected or len(rows) != 20 or len(seen) != 8:
        raise ValueError("Missing matched observations")
    # Fallback downloads differ by deadline. Freeze only the matched primary evidence.
    if sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest() != MEASUREMENTS:
        raise ValueError("The matched GRD measurements changed. Investigate revisions separately.")
    return rows


def first_time(routes):
    times = [utc(r["earliest_pair_time"]) for r in routes.values() if r["earliest_pair_time"]]
    return min(times) if times else None


def decision(previous, local, direct):
    routes = {name: previous["routes"][name] for name in ("rtc", "uk_direct")}
    old_first = first_time(routes)
    _, previous_choice = choose(routes)
    routes["grd"] = local
    new_first = first_time(routes)
    selected, result = choose(routes)
    deadline = utc(previous["deadline"])
    optical = bool(previous["optical"])
    if (local["optical_series"] != previous["optical"] or local["original"] != previous["original"]
            or previous["action"] != previous_choice["assisted"]):
        raise ValueError("Inconsistent baseline")
    row = dict(box=previous["box"], window_end=previous["original_cutoff"][:10],
               deadline=previous["deadline"], previous=previous["action"], assisted=result["assisted"],
               source="optical" if optical else selected or "open", previous_source=previous["selected"],
               previous_first=iso(old_first) if old_first else None, first=iso(new_first) if new_first else None,
               earlier_minutes=round((old_first-new_first).total_seconds()/60, 2) if old_first and new_first else None)
    if selected == "grd":
        row["chosen_ready"] = iso(max(utc(direct[previous["box"] + "/" + i]["received"])
                                      for i in result["radar_pair"]))
    else:
        row["chosen_ready"] = None

    def supported(names, lag=0):
        return optical or any(routes[name]["assisted"] == "review_radar"
                              and utc(routes[name]["earliest_pair_time"]) + timedelta(hours=lag) <= deadline
                              for name in names)

    counts = dict(optical=optical, previous=supported(["rtc", "uk_direct"]), local=supported(["grd"]),
                  microsoft=supported(["rtc"]), ceda=supported(["uk_direct"]), combined=supported(routes),
                  no_microsoft=supported(["grd", "uk_direct"]), no_ceda=supported(["grd", "rtc"]),
                  delay_2h=supported(routes, 2), previous_2h=supported(["rtc", "uk_direct"], 2),
                  delay_24h=supported(routes, 24), previous_24h=supported(["rtc", "uk_direct"], 24),
                  changed=previous["action"] != result["assisted"])
    return dict(row=row, counts=counts, routes=routes)


def run(args):
    import experiment
    from grd_page import page

    original = validated(args.original)
    direct = observations(args.direct, original)
    if observations(args.morning, original) != direct:
        raise ValueError("Direct observations differ by deadline")
    pinned = (args.prior / "evidence.json").read_bytes()
    if sha256(pinned).hexdigest() != PRIOR:
        raise ValueError("Restore the verified morning comparison")
    prior = json.loads(pinned)
    out, old_reports = args.worker_output, {}
    results = {"original": [], "morning": []}
    with TemporaryDirectory() as temp:
        base = Path(temp).resolve()
        for name, spec, start in experiment.sheets(None, base, args.masks):
            cutoff = utc(spec["as_of"])
            for stage, deadline in (("original", cutoff), ("morning", morning(cutoff))):
                sheet = field_sheet(for_deadline(spec, cutoff, deadline), start)
                report = assess(sheet, base)
                if stage == "original":
                    old_reports[name] = report
                for checked in report["cases"]:
                    previous = prior[stage][len(results[stage])]
                    if previous["box"] != checked["id"] or utc(previous["deadline"]) != deadline:
                        raise ValueError("Changed box or deadline")

                    def eligible(items):
                        return [v for k, v in items.items() if k.split("/")[0] == checked["id"]
                                and start <= utc(v["sensed"]).date() and utc(v["sensed"]) <= cutoff]

                    optical = [r for r in eligible(original) if "nir" in r]
                    local = review(checked, eligible(direct), optical, start, deadline)
                    results[stage].append(decision(previous, local, direct))
    if experiment.baseline(old_reports) != load(args.original, "baseline"):
        raise ValueError("Changed worksheet or paper choices")
    for stage, folder in (("original", args.direct), ("morning", args.morning)):
        for item, row in zip(results[stage], load(folder, "decisions"), strict=True):
            record = item["row"]
            source, outcome = choose(item["routes"])
            if (row["box"] != record["box"] or row["review_time"] != record["deadline"]
                    or row["sensing_cutoff"] != record["window_end"] + "T23:59:59Z" or row["radar_source"] != source
                    or any(row[k] != outcome[k] for k in ("assisted", "original", "optical_series", "radar_pair"))):
                raise ValueError("Operational and reconstructed decisions disagree")
    summary = {stage: {k: sum(r["counts"][k] for r in rows) for k in rows[0]["counts"]}
               for stage, rows in results.items()}
    scenes = {r["id"]: r for r in direct.values()}
    minutes = [(utc(r["received"])-utc(r["end"])).total_seconds()/60 for r in scenes.values()]
    summary.update(assessments=len(results["morning"]), products=len(scenes), samples=len(direct),
                   accepted=sum(bool(r["values"]) for r in direct.values()),
                   invalid_centres=sum(sum(r["nonpositive"].values()) for r in direct.values()),
                   max_error_px=max(max(r["grid_error_px"].values()) for r in direct.values()),
                   processing_allowance_s=int(PROCESSING.total_seconds()),
                   ready_minutes=[round(f(minutes), 2) for f in (min, median, max)])
    rows = [item["row"] for items in results.values() for item in items]
    table(out, "decisions.csv", rows)
    save(out, "evidence.json", results)
    save(out, "summary.json", summary)
    (out / "index.html").write_text(page(summary, results), encoding="utf-8")
    write_metadata(out, dict(requests=0, direct_sha256=MEASUREMENTS, prior_sha256=PRIOR))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    from validate_sample import run_guarded
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("original", "masks", "direct", "morning", "prior", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    args.max_seconds, args.max_rss_mib, args.min_available_gib = 120, 512, 1.5
    if args.worker_output:
        os.nice(10)
        run(args)
    else:
        run_guarded(args, script_path=__file__, operation="grd-review", gdal_cache_mib=8, warp_memory_mib=0)
