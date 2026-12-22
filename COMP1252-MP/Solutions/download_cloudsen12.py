#!/usr/bin/env python3
"""Download CloudSEN12+ validation imagery and expert labels in bounded batches."""

import argparse
import hashlib
from http.client import IncompleteRead
import io
import os
from pathlib import Path
import resource
import shutil
import struct
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from assess_pixel_quality import ROOT, digest, json_read, json_write, object_hash
from validate_sample import run_guarded

DATA = ROOT / "Datasets/CloudSEN12/v1/data"
REVISION = "f9490f7de11b4f387f72ef800e73ccbb754711de"
URL = (f"https://huggingface.co/datasets/tacofoundation/cloudsen12/resolve/{REVISION}/"
       "cloudsen12-l1c.0004.part.taco")
# This revision places all 509-pixel high-quality validation examples in part 4.
PART_SIZE = 14_894_892_547
INDEX_START, INDEX_BYTES = 14_894_619_166, 260_186
INDEX_SHA256 = "4a17cfcfa35a34707c569e8752800edf5689e2e69a2336f42c24053cc10f97be"
COUNT, BATCH = 535, 50
BATCHES = (COUNT + BATCH - 1) // BATCH
MEMBERS = ("s2l1c", "target")
BANDS = ("B01", "B02", "B03", "B04", "B05", "B06", "B07", "B08",
         "B8A", "B09", "B10", "B11", "B12")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fetch(start, size):
    """Reject a server ignoring Range *before* reading its multi-GB response."""
    end = start + size - 1
    require(0 <= start <= end < PART_SIZE and size <= 24 * 2**20, "Invalid byte range")
    request = Request(URL, headers={"Range": f"bytes={start}-{end}", "Accept-Encoding": "identity"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=30) as response:
                require(response.status == 206 and
                        response.headers.get("Content-Range") == f"bytes {start}-{end}/{PART_SIZE}",
                        "Wrong response range or archive size")
                data = response.read(size + 1)
                if len(data) != size:
                    raise IncompleteRead(b"")
                return data
        except HTTPError as error:
            if error.code not in (408, 429, 500, 502, 503, 504) or attempt == 2:
                raise RuntimeError(f"CloudSEN12+ HTTP {error.code} at byte {start}") from None
        except (URLError, TimeoutError, ConnectionError, IncompleteRead):
            if attempt == 2:
                raise RuntimeError(f"CloudSEN12+ transfer failed at byte {start}") from None
        time.sleep(2 ** attempt)


def parquet_rows(data, columns, maximum):
    import pyarrow as pa
    import pyarrow.parquet as pq

    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    table = pq.ParquetFile(io.BytesIO(data))
    require(0 < table.metadata.num_rows <= maximum, "Unexpected TACO index size")
    return table.read(columns=columns, use_threads=False).to_pylist()


def selected(row):
    return (row["tortilla:data_split"] == "validation" and row["label_type"] == "high"
            and row["real_proj_shape"] == 509 and row["stac:raster_shape"] == [512, 512])


def roster(index):
    """Read only metadata. No cloud percentages or predictions influence selection."""
    require(hashlib.sha256(index).hexdigest() == INDEX_SHA256, "Index checksum mismatch")
    keys = ["tortilla:id", "tortilla:data_split", "tortilla:offset", "tortilla:length",
            "stac:crs", "stac:geotransform", "stac:raster_shape", "s2_id", "roi_id",
            "label_type", "real_proj_shape"]
    rows = [r for r in parquet_rows(index, keys, 4000) if selected(r)]
    require(len(rows) == COUNT and len({r["tortilla:id"] for r in rows}) == COUNT,
            "The validation roster changed")
    require(len({r["roi_id"] for r in rows}) == 107, "Unexpected number of locations")
    for row in rows:
        require(row["s2_id"].split("_")[3] in {"N0206", "N0207", "N0208", "N0209"}
                and 0 < row["tortilla:length"] < 3 * 2**20, "Unexpected baseline or record")
    return rows


def unpack(record):
    """Each nested TACO record has a 200-byte header and a local Parquet directory."""
    require(len(record) >= 200 and record[:2] == b"#y", "Invalid nested TACO header")
    offset, size = struct.unpack_from("<QQ", record, 2)
    require(200 < offset and size <= 65536 and offset + size == len(record),
            "Invalid nested TACO directory")
    keys = ["tortilla:id", "tortilla:offset", "tortilla:length", "tortilla:file_format"]
    members = parquet_rows(record[offset:], keys, 2)
    require([r["tortilla:id"] for r in members] == list(MEMBERS), "Missing image or target")
    end = 200
    for member in members:
        start = member["tortilla:offset"]
        require(start == end and member["tortilla:file_format"] == "GTiff",
                "Unexpected archive member")
        end = start + member["tortilla:length"]
        require(start < end <= offset, "Invalid member length")
        yield member["tortilla:id"], record[start:end]
    require(end == offset, "Unaccounted bytes in record")


def check_grid(src, row, name):
    dtype, bands = ("uint16", BANDS) if name == "s2l1c" else ("uint8", ("target",))
    require(src.driver == "GTiff" and src.shape == (512, 512) and src.descriptions == bands
            and src.dtypes == (dtype,) * len(bands), f"Unexpected {name} raster layout")
    require(str(src.crs) == row["stac:crs"] and
            list(src.transform.to_gdal()) == row["stac:geotransform"],
            f"Misregistered {name} raster")


def download(rows, stage):
    import rasterio

    total = sum(r["tortilla:length"] for r in rows)
    require(shutil.disk_usage(stage).free > total + 2 * 2**30, "Keep 2 GiB of free disk")
    files = {}
    for i in range(0, len(rows), 10):
        # Adjacent records share one request. Never fetch a gap between selected records.
        group = rows[i:i+10]
        start = group[0]["tortilla:offset"]
        end = start
        for row in group:
            require(row["tortilla:offset"] == end, "Non-contiguous selection")
            end += row["tortilla:length"]
        block = fetch(start, end-start)
        for row in group:
            pos = row["tortilla:offset"] - start
            record = block[pos:pos + row["tortilla:length"]]
            for name, data in unpack(record):
                filename = f"{row['tortilla:id']}-{name}.tif"
                with rasterio.MemoryFile(data) as image, image.open() as src:
                    check_grid(src, row, name)
                with (stage / filename).open("xb") as stream:
                    stream.write(data)
                files[filename] = hashlib.sha256(data).hexdigest()
        del block
    return {"source": URL, "index_sha256": INDEX_SHA256, "selection_sha256": object_hash(rows),
            "patches": len(rows), "record_bytes": total, "files": files}


def batch_rows(root, number):
    return roster((root / "00/index.parquet").read_bytes())[number*BATCH:(number+1)*BATCH]


def verify(root, number, rows):
    path = root / f"{number:02d}"
    receipt = json_read(path / "metadata.json")
    expected = {f"{r['tortilla:id']}-{m}.tif" for r in rows for m in MEMBERS}
    require(receipt["source"] == URL and receipt["index_sha256"] == INDEX_SHA256
            and receipt["selection_sha256"] == object_hash(rows)
            and receipt["patches"] == len(rows) and set(receipt["files"]) == expected,
            "Batch does not match its pinned roster")
    for name, checksum in receipt["files"].items():
        require(digest(path / name) == checksum, f"Checksum mismatch for {name}")
    return object_hash(receipt["files"])


def guarded_batch(script, target, number):
    """Pass the batch number to the existing guarded subprocess, as in assess_pixel_quality."""
    original = sys.argv
    try:
        sys.argv = original + ["--batch", str(number)]
        limits = argparse.Namespace(output=target, max_rss_mib=512, min_available_gib=1.5,
                                    max_seconds=300)
        run_guarded(limits, script_path=script, operation="cloudsen12", quiet=True)
    finally:
        sys.argv = original
    resources = json_read(target / "metadata.json")["resources"]
    print(f"{target.name} complete in {resources['elapsed_seconds']} s, "
          f"peak {resources['worker_high_water_rss_mib']} MiB", flush=True)


def options(description, default_output):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--output", type=Path, default=default_output)
    parser.add_argument("--batches", type=int, choices=range(1, BATCHES+1), default=BATCHES,
                        help="Process the first N batches of up to 50 patches (default all)")
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--batch", type=int, choices=range(BATCHES), help=argparse.SUPPRESS)
    return parser


def finish(stage, metadata):
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    metadata["worker_high_water_rss_mib"] = round(peak/(2**20 if sys.platform == "darwin" else 1024), 2)
    json_write(stage / "metadata.json", metadata)


def main():
    args = options(__doc__, DATA).parse_args()
    if args.worker_output:
        os.nice(10)
        if args.batch == 0:
            index = fetch(INDEX_START, INDEX_BYTES)
            rows = roster(index)[:BATCH]
            (args.worker_output / "index.parquet").write_bytes(index)
        else:
            rows = batch_rows(args.output, args.batch)
        finish(args.worker_output, download(rows, args.worker_output))
        return
    for number in range(args.batches):
        target = args.output / f"{number:02d}"
        if target.exists():
            verify(args.output, number, batch_rows(args.output, number))
            print(f"{target.name} verified locally", flush=True)
        else:
            guarded_batch(__file__, target, number)


if __name__ == "__main__":
    main()
