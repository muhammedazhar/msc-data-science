"""Prepare a local text worksheet independently of the automated field reader."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import resource
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "Solutions"))


def worksheet(folder, period):
    import rasterio
    from rasterio.windows import Window
    from rasterio.warp import transform

    with (HERE / f"{period}.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    lines = ["Box,day,pass,tile,target,reference"]
    for n, (lon, lat) in enumerate(((0.3, 52.6), (0.9, 52.3), (1.3, 52.7)), 1):
        x, y = transform("EPSG:4326", "EPSG:32631", [lon], [lat])
        for row in rows:
            name = row["item"]
            if n != 2 and "_31UCT_" in name:
                continue
            path = folder / (name + ".tif")
            if path.stat().st_size > 8 * 2**20 or hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
                raise ValueError("Input does not match saved digest")
            with rasterio.open(path) as src:
                r, c = src.index(x[0], y[0])
                pair = []
                for start in (c-4, c+1):
                    cells = src.read(1, window=Window(start, r-1, 3, 3))
                    if cells.shape != (3, 3):
                        raise ValueError("Incomplete reference window")
                    pair.append("".join(format(int(v), "x") for v in cells.flat))
            lines.append(",".join([str(n), row["sensed"][8:10], row["pass_id"], name[4:9], *pair]))
    return "\n".join(lines) + "\n"


def main():
    from validate_sample import run_guarded
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--period", required=True, choices=("july", "april"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    args.max_seconds, args.max_rss_mib, args.min_available_gib = 120, 512, 1.5
    if not args.worker_output:
        run_guarded(args, script_path=__file__, operation="manual-check", warp_memory_mib=0)
        return
    os.nice(10)
    (args.worker_output / "grid.csv").write_text(worksheet(args.folder, args.period), encoding="utf-8")
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    metadata = {"worker_high_water_rss_mib": peak/(2**20 if sys.platform == "darwin" else 1024)}
    (args.worker_output / "metadata.json").write_text(json.dumps(metadata), encoding="utf-8")


if __name__ == "__main__":
    main()
