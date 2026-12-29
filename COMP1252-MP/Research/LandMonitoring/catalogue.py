"""Small, optional Earth Search metadata audit. No authentication, assets or pixel reads."""
import argparse
import csv
from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path
import time
from urllib.parse import urlencode
from urllib.request import urlopen

# Fixed before comparative retrieval. Coarse regional probes, unrelated to pilot sites.
# An English API format check at 0.1 E, 52.5 N was excluded.
POINTS = {
    "East Anglia": [(0.3, 52.6), (0.9, 52.3), (1.3, 52.7)],
    "Maharashtra": [(74.6, 19.4), (75.5, 20.1), (76.6, 19.3)],
    "Mato Grosso": [(-57.1, -13.4), (-55.8, -12.6), (-54.5, -13.1)],
    "Western Ukraine": [(24.6, 49.8), (25.5, 49.2), (26.4, 49.6)],
}
URL = "https://earth-search.aws.element84.com/v1/search"
LIMIT = 1000


def read_year(lon, lat, year):
    delta = 0.0001
    box = (lon - delta, lat - delta, lon + delta, lat + delta)
    query = urlencode({
        "collections": "sentinel-2-l2a",
        "bbox": ",".join(f"{v:.4f}" for v in box),
        "datetime": f"{year}-01-01T00:00:00Z/{year}-12-31T23:59:59Z",
        "limit": LIMIT,
        "fields": "id,properties.datetime,properties.eo:cloud_cover,-assets,-geometry,-links,-bbox",
    })
    with urlopen(URL + "?" + query, timeout=25) as response:
        raw = response.read(1_000_001)
    if len(raw) > 1_000_000:
        raise ValueError("Response above one MB")
    page = json.loads(raw)
    features = page["features"]
    if not 0 < len(features) == page["numberMatched"] <= LIMIT:
        raise ValueError("Empty or incomplete results")
    records = []
    for item in features:
        props = item["properties"]
        stamp = props["datetime"]
        cover = float(props["eo:cloud_cover"])
        if not stamp.startswith(str(year)) or not stamp.endswith("Z") or not 0 <= cover <= 100:
            raise ValueError("Invalid date or cloud estimate")
        records.append((item["id"], stamp, cover))
    if len({r[0] for r in records}) != len(records):
        raise ValueError("Duplicate identifiers")
    return sorted(records)


def summarise(records, year):
    start = date(year, 1, 1)
    count = (date(year + 1, 1, 1) - start).days
    days = [[] for _ in range(count)]
    for _, stamp, cover in records:
        days[(date.fromisoformat(stamp[:10]) - start).days].append(cover)
    result = {"items": len(records), "windows": count - 13}
    for label, rule in [
        ("any", lambda values: True),
        ("loose", lambda values: min(values) <= 50),
        ("low", lambda values: min(values) <= 20),
        ("strict", lambda values: max(values) <= 20),
    ]:
        hits = [bool(day) and rule(day) for day in days]
        result[label + "_days"] = sum(hits)
        counts = [sum(hits[t:t+14]) for t in range(count - 13)]
        result[label + "_empty"] = counts.count(0)
        result[label + "_pairs"] = sum(n >= 2 for n in counts)
        run = longest = 0
        for hit in hits:
            run = 0 if hit else run + 1
            longest = max(longest, run)
        result[label + "_gap"] = longest
    return result


def collect(out):
    # Keep partial runs separate. Stop at the first failed or incomplete response.
    with out.open("x", newline="", encoding="utf-8") as handle:
        writer = None
        for region, points in POINTS.items():
            for lon, lat in points:
                for year in (2024, 2025):
                    time.sleep(1)
                    records = read_year(lon, lat, year)
                    digest = sha256(json.dumps(records, separators=(",", ":")).encode()).hexdigest()
                    row = dict(region=region, lon=lon, lat=lat, year=year,
                               **summarise(records, year), input_sha256=digest)
                    if writer is None:
                        writer = csv.DictWriter(handle, list(row), lineterminator="\n")
                        writer.writeheader()
                    writer.writerow(row)
                    handle.flush()
                    print(region, lon, lat, year, row["items"], flush=True)


def audit(path):
    with path.open(encoding="utf-8") as file:
        data = list(csv.DictReader(file))
    expected = {(k, x, y, t) for k, pts in POINTS.items() for x, y in pts for t in (2024, 2025)}
    actual = {(r["region"], float(r["lon"]), float(r["lat"]), int(r["year"])) for r in data}
    assert actual == expected and len(actual) == len(data)
    for region in POINTS:
        rows = [r for r in data if r["region"] == region]

        def total(key):
            return sum(int(r[key]) for r in rows)

        def share(key):
            return round(100 * total(key) / total("windows"), 1)

        for row in rows:
            assert int(row["windows"]) == (353 if row["year"] == "2024" else 352)
            for metric in ("days", "pairs", "empty", "gap"):
                values = [int(row[k + "_" + metric]) for k in ("any", "loose", "low", "strict")]
                assert values == sorted(values, reverse=metric in ("days", "pairs"))
        print(region, total("items"), total("any_days"), total("low_days"), total("windows"),
              *(share(k + "_pairs") for k in ("any", "loose", "low", "strict")),
              share("low_empty"), max(int(r["low_gap"]) for r in rows))
        for column in ("year", "lon"):
            for value in sorted({r[column] for r in rows}):
                group = [r for r in rows if r[column] == value]
                pairs = sum(int(r["low_pairs"]) for r in group)
                windows = sum(int(r["windows"]) for r in group)
                print(" ", column, value, round(100*pairs/windows, 1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--collect", type=Path, help="Optional live comparison in a fresh CSV")
    args = parser.parse_args()
    if args.collect:
        collect(args.collect)
    audit(args.collect or Path(__file__).with_name("catalogue-summary.csv"))
