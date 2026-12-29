"""Acquire free land evidence once and replay it without internet access."""
import argparse
from datetime import date
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
EXPERIMENT = ROOT / "Research/LandMonitoring/acquisition"


def save(folder, name, data):
    with (folder / name).open("x", encoding="utf-8") as output:
        json.dump(data, output, indent=2, sort_keys=True, allow_nan=False)
        output.write("\n")


def field_sheet(spec, start, discover=False):
    """Keep the public search point separate from the strict local quality contract."""
    cases = []
    for case in spec["cases"]:
        row = case.copy()
        probe = row.pop("probe", None)
        if row.get("state", "open") == "open":
            if (not isinstance(probe, (tuple, list)) or len(probe) != 2
                    or any(type(x) not in (int, float) for x in probe)
                    or not -1 <= probe[0] <= 2 or not 51 <= probe[1] <= 54):
                raise ValueError("Expected an East Anglia longitude and latitude probe")
            if discover and "scenes" in row:
                raise ValueError("Choose discovery or local masks")
            if not discover and not row.get("scenes"):
                raise ValueError("Supply local scenes or select --discover")
            if any(date.fromisoformat(r["sensed"][:10]) < start for r in row.get("scenes", [])):
                raise ValueError("Mask before the declared observation window")
        cases.append(row)
    return dict(spec, cases=cases)


def for_deadline(spec, cutoff, deadline):
    """Extend delivery only. Keep later acquisitions out of optical and radar review."""
    from field_quality import utc
    from land_sources.cache import iso

    cases = []
    for case in spec["cases"]:
        row = case.copy()
        if "scenes" in row:
            row["scenes"] = [s for s in row["scenes"] if utc(s["sensed"]) <= cutoff]
        cases.append(row)
    return dict(spec, as_of=iso(deadline), cases=cases)


def worker(args, folder):
    import rasterio
    from field_quality import utc
    from field_quality_input import _local_tiff
    from field_round import assess, write_metadata
    from land_sources.cache import Cache, iso
    from land_sources.delivery import morning
    from land_sources.optical import discover
    from land_sources.pipeline import Acquisition, SOURCES
    from land_sources.report import page, save_table, summarise

    sources = args.sources or list(SOURCES)
    if not set(sources).issubset(SOURCES):
        raise ValueError("Unknown sources. Choose from " + ", ".join(SOURCES))
    client = Cache(args.cache, args.download)
    acquisition = Acquisition(client, sources, direct_radar=args.direct_radar)
    reports, decisions, manifests, masks = {}, [], {}, {}
    original_reports, prepared = {}, []
    with TemporaryDirectory() as temp, rasterio.Env(GDAL_NUM_THREADS="1", GDAL_CACHEMAX=8 * 1024**2,
            GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_PAM_ENABLED="NO", PROJ_NETWORK="OFF"):
        if args.east_anglia:
            sys.path.insert(0, str(EXPERIMENT))
            import experiment
            base = Path(temp).resolve()
            sheets = list(experiment.sheets(client, base, args.masks))
        else:
            if args.input.stat().st_size > 2**20:
                raise ValueError("Local manifest exceeds 1 MiB")
            base = Path(temp).resolve() if args.discover else args.input.resolve().parent
            sheets = [("local", json.loads(args.input.read_bytes()), date.fromisoformat(args.start))]
        ends = {}
        for name, spec, start in sheets:
            cutoff = utc(spec["as_of"])
            deadline = morning(cutoff) if args.morning else cutoff
            if not 0 <= (cutoff.date() - start).days < 14:
                raise ValueError("Use a window of 1 to 14 days")
            ends[start] = max(ends.get(start, start), cutoff.date())
            if args.discover:
                field_sheet(spec, start, discover=True)
                for case in spec["cases"]:
                    if case.get("state", "open") == "open":
                        case["scenes"] = discover(client, case["probe"], start, spec["as_of"], base,
                                                  receive_until=deadline)
            manifests[name] = sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
            if args.morning:
                if args.east_anglia:
                    original_reports[name] = assess(field_sheet(spec, start), base)
                spec = for_deadline(spec, cutoff, deadline)
            reports[name] = assess(field_sheet(spec, start), base)
            prepared.append((name, spec, start, cutoff, deadline))
            for case in spec["cases"]:
                if case.get("state", "open") != "open":
                    continue
                for item in case["scenes"]:
                    path = item["path"]
                    if utc(item["received"]) <= deadline and path not in masks:
                        masks[path] = sha256(_local_tiff(base, path).read_bytes()).hexdigest()
        baseline = experiment.baseline(original_reports or reports) if args.east_anglia else None
        for name, spec, start, cutoff, deadline in prepared:
            report = reports[name]
            for case, checked in zip(spec["cases"], report["cases"], strict=True):
                result = acquisition.assess(case, checked, start, ends[start], deadline, cutoff=cutoff)
                if args.direct_radar:
                    result.update(sensing_cutoff=iso(cutoff), review_time=iso(deadline))
                decisions.append(result)
    save(folder, "baseline.json", baseline or reports)
    save(folder, "masks.json", masks)
    save(folder, "context.json", acquisition.context)
    save(folder, "inventory.json", acquisition.candidates)
    save(folder, "measurements.json", acquisition.samples)
    save(folder, "receipts.json", client.receipts)
    save(folder, "errors.json", acquisition.errors)
    if args.direct_radar:
        save(folder, "radar_issues.json", acquisition.radar_issues)
    save(folder, "decisions.json", decisions)
    summary = summarise(decisions)
    summary["incomplete"] = bool(acquisition.errors)
    save(folder, "summary.json", summary)
    save_table(folder, decisions)
    report = page(summary, decisions, baseline, acquisition.errors, sources, acquisition.samples)
    (folder / "index.html").write_text(report, encoding="utf-8")
    files = [Path(__file__), *sorted((ROOT / "Solutions/land_sources").glob("*.py"))]
    if args.east_anglia:
        files.append(EXPERIMENT / "experiment.py")
    implementation = {p.name: sha256(p.read_bytes()).hexdigest() for p in files}
    write_metadata(folder, dict(sources=sources, manifests=manifests, incomplete=bool(acquisition.errors),
                                morning=args.morning, direct_radar=args.direct_radar,
                                implementation=implementation,
                                requests=client.calls, downloaded_bytes=client.transferred,
                                assets=len(client.receipts), errors=len(acquisition.errors)))
    if acquisition.radar_issues:
        print(f"{len(acquisition.radar_issues)} radar source issues. See radar_issues.json for details.")
    print(f"{len(decisions)} decisions, {len(acquisition.errors)} unresolved source errors, "
          f"{client.calls} requests, {client.transferred} downloaded bytes")


def main():
    from validate_sample import run_guarded
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--east-anglia", action="store_true", help="Replay the 12 fixed public assessments")
    mode.add_argument("--input", type=Path, help="Local field manifest with a probe per open field")
    parser.add_argument("--discover", action="store_true", help="Find native SCLs for --input via Earth Search")
    parser.add_argument("--direct-radar", action="store_true",
                        help="Process Copernicus GRD from AWS first, with Microsoft and CEDA fallbacks")
    parser.add_argument("--morning", action="store_true",
                        help="With --direct-radar, allow delivery until 08:00 UK time next day")
    parser.add_argument("--start", help="First UTC date in the local manifest")
    parser.add_argument("--masks", type=Path, help="Reuse the verified East Anglia SCL folder")
    parser.add_argument("--sources", nargs="+", help="Select adapters listed in the acquisition guide")
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--download", action="store_true", help="Fetch uncached public requests")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.direct_radar and args.sources and "radar" not in args.sources:
        parser.error("--direct-radar requires radar in the selected sources")
    if args.morning and not args.direct_radar:
        parser.error("Use --morning with --direct-radar")
    if bool(args.input) != bool(args.start) or (args.input and args.masks) or (args.discover and not args.input):
        parser.error("Use --start with --input only, and --masks with --east-anglia only")
    args.max_seconds, args.max_rss_mib, args.min_available_gib = 300, 512, 1.5
    if args.worker_output:
        os.nice(10)
        worker(args, args.worker_output)
    else:
        run_guarded(args, script_path=__file__, operation="land", gdal_cache_mib=8, warp_memory_mib=0)
        if json.loads((args.output / "summary.json").read_bytes())["incomplete"]:
            parser.exit(2, "Incomplete run. Inspect errors.json before using this report.\n")


if __name__ == "__main__":
    main()
