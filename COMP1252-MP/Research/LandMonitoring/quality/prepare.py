"""Reproduce the East Anglia test boxes. Only --download contacts the public archive."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.request import urlopen

from pyproj import Transformer

HERE = Path(__file__).resolve().parent
ROOT = "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/31/U/"
PROBES = [(0.3, 52.6), (0.9, 52.3), (1.3, 52.7)]
LIMIT = 8 * 2**20


def save_tile(folder, row, download):
    item = row["item"]
    if not re.fullmatch(r"S2[ABC]_31UC[TU]_20250[47][012][0-9]_[01]_L2A", item):
        raise ValueError("Unexpected benchmark item")
    path = folder / (item + ".tif")
    if not path.exists() and download:
        _, tile, day, _, _ = item.split("_")
        url = f"{ROOT}{tile[3:]}/2025/{int(day[4:6])}/{item}/SCL.tif"
        with urlopen(url, timeout=25) as response:
            data = response.read(LIMIT + 1)
        if len(data) > LIMIT or not data.startswith(b"II*"):
            raise ValueError("Expected a bounded SCL GeoTIFF")
        if sha256(data).hexdigest() != row["sha256"]:
            raise ValueError("SCL source changed")
        with path.open("xb") as target:
            target.write(data)
    if not path.is_file() or path.stat().st_size > LIMIT:
        raise ValueError(f"Missing or oversized tile {item}. Use --download for first retrieval.")
    digest = sha256(path.read_bytes()).hexdigest()
    if digest != row["sha256"]:
        raise ValueError(f"Incorrect digest for {item}")
    print(item, digest, flush=True)
    return dict(path=path.name, pass_id=row["pass_id"], sensed=row["sensed"],
                received=row["created"])


def box(number, lon, lat, items):
    x, y = Transformer.from_crs(4326, 32631, always_xy=True).transform(lon, lat)
    inverse = Transformer.from_crs(32631, 4326, always_xy=True)
    left, bottom = int(x // 20) * 20 - 100, int(y // 20) * 20 - 40

    def polygon(a, b, c, d):
        corners = [(a,b), (c,b), (c,d), (a,d), (a,b)]
        points = [inverse.transform(left + i * 20, bottom + j * 20) for i, j in corners]
        return {"type": "Polygon", "coordinates": [points]}

    scenes = [row for row in items if number == 2 or "_31UCU_" in row["path"]]
    return dict(id=f"EA{number}", label=f"Public test box {number}", field=polygon(0,0,10,5),
                target=polygon(1,1,4,4), reference=polygon(6,1,9,4), scenes=scenes)


def prepare(args, month, name, days):
    with (HERE / f"{name}.csv").open(encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    if len(rows) != 16 or len({row["item"] for row in rows}) != 16:
        raise ValueError("Expected the 16 original scenes")
    args.folder.mkdir(parents=True, exist_ok=True)
    items = [save_tile(args.folder, row, args.download) for row in rows]
    fields = [box(n, x, y, items) for n, (x, y) in enumerate(PROBES, 1)]
    for day in days:
        spec = dict(title="East Anglia · public test boxes", as_of=f"2025-{month:02}-{day:02}T23:59:59Z",
                    source="Contains modified Copernicus Sentinel data 2025. Artificial boundaries. "
                           "Catalogue creation time approximates availability.", cases=fields)
        path = args.folder / f"{name}-{day}.json"
        data = json.dumps(spec, indent=2) + "\n"
        if not path.exists():
            with path.open("x", encoding="utf-8") as target:
                target.write(data)
        elif path.read_text(encoding="utf-8") != data:
            raise ValueError("Choose a fresh folder for a changed input")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    prepare(args, 7, "july", (21, 28))
    prepare(args, 4, "april", (7, 14))
