#!/usr/bin/env python3
"""Download all dense CloudSEN12+ L1C training pairs from the pinned release."""

import argparse
import asyncio
import hashlib
import os
from pathlib import Path
import re
import shutil

import download_cloudsen12 as data
from download_cloudsen12 import require

ROOT = data.DATA.parents[1] / "segmentation-v1"
TRAIN = ROOT / "train"
# Part size, Parquet offset and size, index SHA-256, dense training records.
PARTS = {
    0: (19999240917, 19998414207, 813515,
        "de4a52ca482ca3e681a0f890545187a7af61c9b5ed8e23993c513980d7f2b8e8", 8490),
    3: (19982513492, 19981741001, 759296,
        "6bb95cc164ede3e19db9bb2265db7d140bf346d9d19af7c1bd3fa076f3b8f4bd", 359),
    4: (data.PART_SIZE, data.INDEX_START, data.INDEX_BYTES, data.INDEX_SHA256, 326),
}
KEYS = ["tortilla:id", "tortilla:data_split", "tortilla:offset", "tortilla:length",
        "stac:crs", "stac:geotransform", "stac:raster_shape", "s2_id", "roi_id",
        "label_type", "real_proj_shape"]
# One low-priority process, one event loop, bounded in-flight HTTP requests.
GROUP = {0: 20, 3: 2, 4: 2}
CONNECTIONS = 6
BATCHES = [(part, i, min(i + GROUP[part]*CONNECTIONS, details[-1]))
           for part, details in PARTS.items()
           for i in range(0, details[-1], GROUP[part]*CONNECTIONS)]


def url(part):
    return data.URL.replace("0004.part", f"{part:04}.part")


def index_path(root, part):
    return root / "index" / f"{part}.parquet"


def read_index(root, part):
    raw = index_path(root, part).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == PARTS[part][3], "Training index changed")
    return data.parquet_rows(raw, KEYS, 13000)


def roster(root, part):
    rows = [r for r in read_index(root, part) if r["tortilla:data_split"] == "train"
            and r["label_type"] == "high"]
    require(len(rows) == PARTS[part][-1] == len({r["tortilla:id"] for r in rows}),
            "Unexpected training roster")
    size, side = (509, 512) if part == 0 else (2000, 2048)
    end = rows[0]["tortilla:offset"]
    for row in rows:
        require(re.fullmatch(r'[A-Z0-9_]+', row["tortilla:id"]) and
                row["real_proj_shape"] == size and row["stac:raster_shape"] == [side, side]
                and row["tortilla:offset"] == end and 0 < row["tortilla:length"] < 32*2**20,
                "Unexpected record in dense training range")
        end += row["tortilla:length"]
    require(end <= PARTS[part][1], "Training range outside archive")
    return rows


async def transfer(session, part, start, size, path):
    """Stream into staging only. Never accept a full-archive response."""
    import aiohttp

    end = start + size - 1
    require(0 <= start <= end < PARTS[part][0] and size <= 64*2**20, "Invalid training range")
    expected = f"bytes {start}-{end}/{PARTS[part][0]}"
    headers = {"Range": f"bytes={start}-{end}", "Accept-Encoding": "identity"}
    for attempt in range(3):
        try:
            async with session.get(url(part), headers=headers) as response:
                if response.status in (408, 429, 500, 502, 503, 504):
                    raise ConnectionError
                require(response.status == 206 and response.headers.get("Content-Range") == expected,
                        f"Unexpected training response at {start}, HTTP {response.status}")
                length = 0
                with path.open("wb") as out:
                    async for block in response.content.iter_chunked(256*1024):
                        length += len(block)
                        require(length <= size, "Too many bytes in training range")
                        out.write(block)
                if length == size:
                    return
        except (aiohttp.ClientError, asyncio.TimeoutError, ConnectionError):
            pass
        if attempt < 2:
            await asyncio.sleep(2**attempt)
    raise RuntimeError(f"Training range failed in part {part} at {start}")


async def acquire(stage, number, rows):
    import aiohttp

    timeout = aiohttp.ClientTimeout(total=72, sock_read=35)
    async with aiohttp.ClientSession(timeout=timeout, cookie_jar=aiohttp.DummyCookieJar(),
                                     auto_decompress=False) as session:
        if number == -1:
            for part, (_, start, size, sha, _) in PARTS.items():
                dest = stage / f"{part}.parquet"
                await transfer(session, part, start, size, dest)
                require(data.digest(dest) == sha, "Wrong training index")
            return {"revision": data.REVISION}
        part = BATCHES[number][0]
        total = sum(r["tortilla:length"] for r in rows)
        require(shutil.disk_usage(stage).free > 2*total + 2*2**30, "Keep 2 GiB of free disk")
        groups = {stage / f"block-{i}": rows[i:i+GROUP[part]]
                  for i in range(0, len(rows), GROUP[part])}
        await asyncio.gather(*(transfer(session, part, group[0]["tortilla:offset"],
                                        sum(r["tortilla:length"] for r in group), path)
                               for path, group in groups.items()))
    files = {}
    for path, group in groups.items():
        with path.open("rb") as stream:
            for row in group:
                record = stream.read(row["tortilla:length"])
                for name, raw in data.unpack(record):
                    filename = f"{row['tortilla:id']}-{name}.tif"
                    with (stage / filename).open("xb") as member:
                        member.write(raw)
                    files[filename] = hashlib.sha256(raw).hexdigest()
                    del raw
                del record
            require(not stream.read(1), "Unaccounted training bytes")
        path.unlink()
    return {"source": url(part), "record_bytes": total, "patches": len(rows),
            "selection_sha256": data.object_hash(rows), "files": files}


def folder(root, number):
    return root / ("index" if number == -1 else f"{number:03d}")


def verify(root, number, rows):
    path = folder(root, number)
    record = data.json_read(path / "metadata.json")
    require(record["source"] == url(BATCHES[number][0])
            and record["selection_sha256"] == data.object_hash(rows)
            and record["patches"] == len(rows)
            and len(record["files"]) == 2*len(rows), "Wrong training batch")
    for row in rows:
        for name in data.MEMBERS:
            filename = f"{row['tortilla:id']}-{name}.tif"
            require(data.digest(path / filename) == record["files"].get(filename),
                    f"Training checksum failed for {filename}")
    return data.object_hash(record["files"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=TRAIN)
    parser.add_argument("--batches", type=int, choices=range(1, len(BATCHES)+1), default=len(BATCHES))
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--batch", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker_output:
        os.nice(10)
        rows = []
        if args.batch != -1:
            part, start, end = BATCHES[args.batch]
            rows = roster(args.output, part)[start:end]
        receipt = asyncio.run(acquire(args.worker_output, args.batch, rows))
        data.finish(args.worker_output, receipt)
        return
    if not folder(args.output, -1).exists():
        data.guarded_batch(__file__, folder(args.output, -1), -1)
    part = None
    for number, (source, start, end) in enumerate(BATCHES[:args.batches]):
        if part != source:
            part = source
            rows = roster(args.output, part)
        dest = folder(args.output, number)
        if not dest.exists():
            data.guarded_batch(__file__, dest, number)
        verify(args.output, number, rows[start:end])
    print(f"Verified {sum(e-s for _,s,e in BATCHES[:args.batches])} dense training pairs.")


if __name__ == "__main__":
    main()
