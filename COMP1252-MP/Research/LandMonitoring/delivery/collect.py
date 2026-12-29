"""Fetch the bounded delivery experiment or replay its receipts offline."""
import argparse
from datetime import date
import json
from math import isclose
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "Solutions"))
sys.path.insert(0, str(HERE.parent / "acquisition"))
from acquire_land import save


def validated(folder):
    from check import audit

    expected = json.loads((HERE.parent / "acquisition/snapshot.json").read_bytes())
    if audit(folder) != expected:
        raise ValueError("Use the verified East Anglia acquisition snapshot")
    return json.loads((folder / "measurements.json").read_bytes())


def collect(args):
    import rasterio
    from field_round import write_metadata
    from land_sources import asf, cdse, ceda
    from land_sources.cache import Cache
    from land_sources.delivery import aws_grd, recent, source_id, timed_headers
    from land_sources.windows import measure, uk_radar
    from experiment import box, PROBES

    client = Cache(args.cache, args.download)
    cases = {f"EA{i}": box(i, *p, []) for i, p in enumerate(PROBES, 1)}
    samples = validated(args.original)
    roster = {}
    for key, sample in samples.items():
        if "vv" in sample:
            roster.setdefault(source_id(sample), []).append(key)
    if len(roster) != 8:
        raise ValueError("Expected the eight original acquisitions")

    output = args.worker_output
    live = recent(client, args.recent_until, PROBES[0])
    save(output, "recent.json", live)
    print("Recent AWS probe", live["end"], live["transfer"], flush=True)
    counts = {"april": cdse.rtc_count(client, date(2025, 4, 1), date(2025, 4, 14)),
              "july": cdse.rtc_count(client, date(2025, 7, 15), date(2025, 7, 28)),
              "control": cdse.rtc_count(client, date(2025, 4, 1), date(2025, 4, 1), worldwide=True)}
    save(output, "rtc_counts.json", counts)
    records, uk_samples = {}, {}
    with rasterio.Env(GDAL_NUM_THREADS="1", GDAL_CACHEMAX=8 * 1024**2,
                      GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_PAM_ENABLED="NO", PROJ_NETWORK="OFF"):
        for product, keys in sorted(roster.items(), key=lambda item: item[0][17:32]):
            print("Reading", product, flush=True)
            scene = samples[keys[0]]
            copernicus = cdse.publication(client, product)
            alaska = asf.publication(client, product)
            aws = aws_grd(client, product)
            aws["transfer"] = timed_headers(client, [aws["vv"], aws["vh"]])
            rtc = timed_headers(client, [scene["vv"], scene["vh"]])
            direct = ceda.direct(client, aws)
            transfer = timed_headers(client, [direct["url"]])
            xml, = [r for r in client.receipts.values() if r["request"]["url"] == direct["metadata_url"]]
            for key in keys:
                case = cases[key.split("/")[0]]
                original = samples[key]
                fresh = measure(client, case, original, "radar")
                if any(fresh[k] != original[k] for k in fresh):
                    raise ValueError("Original radar pixels or file versions changed")
                uk_samples[key] = uk_radar(client, case, direct["url"])
            # Query the UK catalogue only after the independent route has read the pixels.
            uk = ceda.lookup(client, product)
            if (any(uk[k] != direct[k] for k in direct)
                    or (uk["orbit"], uk["direction"]) != (scene["orbit"], scene["direction"])):
                raise ValueError("UK catalogue and direct route disagree")
            for key in keys:
                observed = uk_samples[key]
                if (list(observed["shape"]) != uk["shape"] or observed["epsg"] != uk["epsg"]
                        or not all(isclose(a, b, rel_tol=0, abs_tol=1e-5)
                                   for a, b in zip(observed["transform"], uk["transform"][:6], strict=True))):
                    raise ValueError("UK raster grid disagrees with its catalogue")
            uk.update(transfer=transfer, xml_modified=xml["modified"])
            records[product] = dict(cdse=copernicus, asf=alaska, aws=aws, rtc=rtc, uk=uk)
    save(output, "routes.json", records)
    save(output, "uk_measurements.json", uk_samples)
    save(output, "receipts.json", client.receipts)
    write_metadata(output, dict(download=args.download, calls=client.calls, transferred=client.transferred,
                                responses=len(client.receipts), products=len(records), samples=len(uk_samples)))


if __name__ == "__main__":
    from validate_sample import run_guarded

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--recent-until", default="2026-12-29T22:49:00Z", help="Recent EA1 probe cut-off")
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    args.max_seconds, args.max_rss_mib, args.min_available_gib = 300, 512, 1.5
    if args.worker_output:
        os.nice(10)
        collect(args)
    else:
        run_guarded(args, script_path=__file__, operation="delivery", gdal_cache_mib=8, warp_memory_mib=0)
